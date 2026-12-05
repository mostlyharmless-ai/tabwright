import struct

from tabwright import model
from tabwright.adapters import snss


def sample() -> model.Session:
    g = model.Group(
        title="work",
        color="blue",
        collapsed=True,
        tabs=[model.Tab("https://a.example/1", "A1"), model.Tab("https://a.example/2", "A2")],
    )
    w0 = model.Window(
        items=[
            model.Tab("https://x.example/", "X", pinned=True),
            g,
            model.Tab("https://y.example/", "Y", active=True),
        ]
    )
    w1 = model.Window(items=[model.Tab("https://z.example/", "Z ☃", active=True)])
    return model.Session(windows=[w0, w1], browser="brave")


def strip(s: model.Session) -> dict:
    """Model without adapter extras, for comparison."""
    d = model.to_dict(s)

    def walk(n):
        if isinstance(n, dict):
            n.pop("extra", None)
            n.pop("geometry", None)  # defaults are filled in by adapters
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)

    walk(d)
    return d


def test_build_parse_roundtrip(tmp_path):
    s = sample()
    path = tmp_path / "Session_1"
    snss.write_commands(str(path), snss.build(s))
    version, cmds = snss.read_commands(str(path))
    assert version == snss.VERSION
    back = snss.parse(cmds, browser="brave")
    assert strip(back) == strip(s)
    assert back.windows[0].items[1].extra["token"]


def test_write_read_bytes_identical(tmp_path):
    cmds = snss.build(sample())
    p = tmp_path / "s"
    snss.write_commands(str(p), cmds)
    assert snss.read_commands(str(p))[1] == cmds


def test_closed_tabs_and_windows_are_dropped(tmp_path):
    cmds = snss.build(sample())
    # close window 2 (second window) and the pinned tab (first tab id, 2)
    cmds.insert(-1, (snss.WINDOW_CLOSED, struct.pack("<i", 6)))
    cmds.insert(-1, (snss.TAB_CLOSED, struct.pack("<i", 2)))
    back = snss.parse(cmds)
    assert len(back.windows) == 1
    assert [t.url for t in back.windows[0].tabs()] == [
        "https://a.example/1",
        "https://a.example/2",
        "https://y.example/",
    ]


def test_model_json_roundtrip():
    s = sample()
    assert model.to_dict(model.loads(model.dumps(s))) == model.to_dict(s)


def test_find():
    s = sample()
    assert model.find(s, "w0/g1/t1").url == "https://a.example/2"
    assert model.find(s, "w0/t3").url == "https://y.example/"
    assert isinstance(model.find(s, "w1"), model.Window)
