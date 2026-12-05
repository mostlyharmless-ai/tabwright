import json
import os

from tabwright import cli, model
from tabwright.adapters import firefox
from tests.test_snss import sample


def test_lz4_roundtrip_and_known_vector():
    for data in (b"", b"abc", b"x" * 300, os.urandom(5000)):
        assert firefox.lz4_decompress(firefox.lz4_compress(data)) == data
    # one literal + a 4-byte overlapping match ("ab" repeated): token 0x20, "ab", offset 2, ml 4
    assert firefox.lz4_decompress(bytes([0x20]) + b"ab" + bytes([2, 0])) == b"ababab"


def test_mozlz4_file(tmp_path):
    p = tmp_path / "s.jsonlz4"
    firefox.mozlz4_write(p, {"a": [1, 2]})
    assert p.read_bytes()[:8] == firefox.MAGIC and firefox.mozlz4_read(p) == {"a": [1, 2]}


def test_sessionstore_roundtrip(tmp_path):
    s = sample()
    d = firefox.build(s)
    assert d["windows"][0]["groups"][0]["name"] == s.windows[0].groups()[0].title
    assert any("groupId" in t for t in d["windows"][0]["tabs"])
    back = firefox.parse(d)
    assert (
        model.to_dict(back)["windows"][0]["items"][0]["url"]
        == model.to_dict(s)["windows"][0]["items"][0]["url"]
    )
    assert [len(w.tabs()) for w in back.windows] == [len(w.tabs()) for w in s.windows]
    assert [g.title for g in back.windows[0].groups()] == [g.title for g in s.windows[0].groups()]
    assert [t.active for t in back.windows[0].tabs()] == [t.active for t in s.windows[0].tabs()]


def test_parse_real_shape_and_url_change():
    d = {
        "version": ["sessionrestore", 1],
        "windows": [
            {
                "tabs": [
                    {
                        "entries": [{"url": "https://a/", "title": "A"}, {"url": "https://b/", "title": "B"}],
                        "index": 2,
                    },
                    {"entries": [{"url": "https://c/"}], "index": 1, "pinned": True, "groupId": "g1"},
                ],
                "groups": [{"id": "g1", "name": "Work", "color": "gray", "collapsed": True}],
                "selected": 2,
                "width": 800,
            }
        ],
        "session": {"recentCrashes": 3},
    }
    s = firefox.parse(d)
    w = s.windows[0]
    assert w.tabs()[0].url == "https://b/" and w.tabs()[1].pinned and w.tabs()[1].active
    assert w.groups()[0].color == "grey" and w.groups()[0].collapsed and w.geometry["width"] == 800
    w.tabs()[0].url = "https://z/"
    out = firefox.build(s)
    t0 = out["windows"][0]["tabs"][0]
    assert t0["entries"] == [{"url": "https://z/", "title": "B"}] and t0["index"] == 1
    assert out["windows"][0]["groups"][0]["color"] == "gray" and out["session"]["recentCrashes"] == 0


def test_profile_resolution_and_apply(tmp_path, monkeypatch):
    root = tmp_path / "ff"
    (root / "abc.default").mkdir(parents=True)
    (root / "profiles.ini").write_text(
        "[Profile0]\nName=default\nIsRelative=1\nPath=abc.default\nDefault=1\n"
    )
    monkeypatch.setitem(firefox.BROWSERS, "firefox", ([root], ["firefox"]))
    assert firefox.profile_dir("firefox") == root / "abc.default"
    assert firefox.profile_dir("firefox", "default") == root / "abc.default"
    firefox.write(sample(), root / "abc.default")
    assert (
        json.loads((root / "abc.default/sessionCheckpoints.json").read_text()) == firefox.CRASHED_CHECKPOINTS
    )
    s = firefox.read_profile("firefox")
    assert len(s.windows) == 2
    # CLI path: convert an SNSS-born sample to a Firefox file via --out
    f = tmp_path / "s.json"
    f.write_text(model.dumps(sample()))
    cli.main(["push", "-b", "firefox", "-f", str(f), "-o", str(tmp_path / "out.jsonlz4")])
    assert firefox.mozlz4_read(tmp_path / "out.jsonlz4")["windows"][1]["tabs"]
