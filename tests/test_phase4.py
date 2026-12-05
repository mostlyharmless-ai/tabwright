import json

from tabwright import cli, model, tools
from tabwright.adapters import firefox, snss
from tests.test_snss import sample


def test_geometry_roundtrips_snss_and_firefox():
    s = sample()
    s.windows[0].geometry = {"x": 100, "y": 50, "width": 1200, "height": 900, "state": "maximized"}
    back = snss.parse(snss.build(s))
    assert back.windows[0].geometry == s.windows[0].geometry
    assert back.windows[1].geometry == {"x": 0, "y": 0, "width": 1600, "height": 1000, "state": "normal"}
    ff = firefox.parse(firefox.build(s))
    assert ff.windows[0].geometry == s.windows[0].geometry
    assert firefox.build(s)["windows"][0]["sizemode"] == "maximized"
    assert ff.windows[1].geometry is None and "screenX" not in firefox.build(s)["windows"][1]
    assert model.from_dict(json.loads(model.dumps(s))).windows[0].geometry == s.windows[0].geometry


def test_move_index_and_before():
    s = sample()
    urls = lambda w: [t.url for t in s.windows[w].tabs()]
    last = s.windows[0].tabs()[-1].url
    tools.move(s, f"w0/t{len(s.windows[0].tabs()) - 1}", "w0", index=0)
    assert urls(0)[0] == last
    first_w1 = s.windows[1].tabs()[0].url
    tools.move(s, "w1/t0", "w0", before="w0/t0")
    assert urls(0)[:2] == [first_w1, last]


def test_color_tab_and_group(capsys):
    s = sample()
    n_items = len(s.windows[1].items)
    tools.color(s, "w1/t0", "red")
    assert isinstance(s.windows[1].items[0], model.Group) and s.windows[1].items[0].color == "red"
    assert len(s.windows[1].items) == n_items and len(s.windows[1].tabs()) == n_items
    tools.color(s, "w1/g0", "cyan")
    assert s.windows[1].items[0].color == "cyan"
    tools.color(s, "w1/g0/t0", "pink")  # tab already grouped: recolours its group
    assert s.windows[1].items[0].color == "pink"


def test_schema_command(capsys):
    cli.main(["schema"])
    doc = json.loads(capsys.readouterr().out)
    assert doc["model"]["$defs"]["window"]["properties"]["geometry"]
    assert "dedupe" in doc["tools"] and "firefox" in doc["browsers"]
