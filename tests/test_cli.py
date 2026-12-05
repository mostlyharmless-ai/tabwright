import json

from tabwright import cli
from tabwright.adapters import snss
from tests.test_snss import sample


def test_drop_window_with_rescue(tmp_path, capsys):
    s = sample()
    s.windows[1].items.append(sample().windows[0].items[0])  # duplicate of X in w1
    src = tmp_path / "Session_1"
    snss.write_commands(str(src), snss.build(s))
    cli.main(["drop", "-f", str(src), "w1", "--rescue-to", "w0", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert len(out["windows"]) == 1
    urls = [
        t["url"] for i in out["windows"][0]["items"] for t in (i["tabs"] if i["kind"] == "group" else [i])
    ]
    assert urls[-1] == "https://z.example/" and urls.count("https://x.example/") == 1


def test_save_compose(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    src = tmp_path / "Session_1"
    snss.write_commands(str(src), snss.build(sample()))
    cli.main(["save", "-f", str(src), "work", "w0/g1"])
    cli.main(["save", "-f", str(src), "win1", "w1"])
    cli.main(["compose", "work", "work", "win1", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert [w["kind"] for w in out["windows"]] == ["window", "window"]
    assert [i["kind"] for i in out["windows"][1]["items"]] == ["group", "group"]
