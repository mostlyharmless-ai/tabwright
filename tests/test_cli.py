import json

import pytest

from tabwright import cli, model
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


def _named():
    """Two windows; the title "docs" is used in both, "work" only in the first."""
    T, G, W = model.Tab, model.Group, model.Window
    return model.Session(
        windows=[
            W(
                items=[
                    T("https://a.example/inbox", "Inbox"),
                    G(
                        "work",
                        tabs=[T("https://git.example/org/repo", "repo"), T("https://ci.example/", "CI")],
                    ),
                    G("docs", tabs=[T("https://docs.example/a", "A")]),
                    T("https://a.example/late", "Late"),
                ]
            ),
            W(items=[G("Docs", tabs=[T("https://docs.example/b", "B"), T("https://git.example/x/t2", "x")])]),
        ]
    )


def _cli(tmp_path, capsys, *argv):
    f = tmp_path / "s.json"
    f.write_text(model.dumps(_named()))
    try:
        cli.main([argv[0], "-f", str(f), *argv[1:]])
        code = "0"
    except SystemExit as e:
        code = str(e.code)
    cap = capsys.readouterr()
    return code, cap.out, cap.err


def test_selectors_resolve_one_node_or_refuse_with_candidates():
    s = _named()
    w0, w1 = s.windows
    assert model.find(s, "group:WORK") is w0.items[1]
    assert model.find(s, "group:work/t1") is w0.items[1].tabs[1]
    assert model.find(s, "w1/group:docs") is w1.items[0]
    assert model.find(s, "tab:git.example/org") is w0.items[1].tabs[0]  # TEXT may hold slashes
    assert model.find(s, "group:work/tab:ci") is w0.items[1].tabs[1]
    assert model.find(s, "w0/g1/tab:REPO") is w0.items[1].tabs[0]
    assert model.find(s, "w1/tab:git") is w1.items[0].tabs[1]
    assert model.find(s, "w0/t3") is w0.items[2].tabs[0]  # index paths are untouched
    for bad, said in [
        ("group:docs", "2 matches"),  # never the first match
        ("tab:git.example", "2 matches"),
        ("group:nope", "no match"),
        ("w0/group:work/tab:late", "no match"),  # the scope holds
    ]:
        with pytest.raises(SystemExit) as e:
            model.find(s, bad)
        assert said in str(e.value)
    with pytest.raises(SystemExit) as e:
        model.find(s, "group:docs")
    assert "w0/g2 [docs]" in str(e.value) and "w1/g0 [Docs]" in str(e.value)
    # a title that really ends in /t1 wins over the index reading, and its ambiguity is a refusal
    s.windows[1].items += [model.Group("work/t1"), model.Group("work/t1")]
    with pytest.raises(SystemExit) as e:
        model.find(s, "group:work/t1")
    assert "2 matches" in str(e.value)
    for bad in ["", "w9", "group:work/t7"]:
        with pytest.raises(KeyError):
            model.find(s, bad)


def test_list_path_and_tab_paths(tmp_path, capsys):
    code, out, _ = _cli(tmp_path, capsys, "list", "--json")
    assert code == "0" and out == model.dumps(_named())  # no path: the whole session, unchanged
    code, out, _ = _cli(tmp_path, capsys, "list", "--json", "group:work")
    assert json.loads(out)["kind"] == "group" and len(json.loads(out)["tabs"]) == 2
    code, out, _ = _cli(tmp_path, capsys, "list", "group:work")
    assert out.splitlines() == [
        "  w0/g1 [work] grey (2)",
        "      w0/g1/t0   repo | https://git.example/org/repo",
        "      w0/g1/t1   CI | https://ci.example/",
    ]
    code, out, _ = _cli(tmp_path, capsys, "list", "--tabs")
    assert "  w0/t0   Inbox |" in out and "  w0/t4   Late |" in out and "      w1/g0/t1   x |" in out
    for line in out.splitlines():  # every line names a path that resolves
        model.find(_named(), line.split()[0].rstrip(":"))
    code, out, _ = _cli(tmp_path, capsys, "list", "group:docs")
    assert code != "0" and "2 matches" in code
    code, out, _ = _cli(tmp_path, capsys, "export", "group:work", "--format", "urls")
    assert out == "https://git.example/org/repo\nhttps://ci.example/\n"


def test_find_reports_every_match_with_its_place(tmp_path, capsys):
    code, out, _ = _cli(tmp_path, capsys, "find", "GIT.example")
    assert out.splitlines() == [
        "w0/g1/t0  [work]  repo | https://git.example/org/repo",
        "w1/g0/t1  [Docs]  x | https://git.example/x/t2",
    ]
    code, out, _ = _cli(tmp_path, capsys, "find", "a.example", "--json")
    r = json.loads(out)
    assert r["count"] == 2 and "text" not in r
    assert r["matches"][0] == {
        "path": "w0/t0",
        "window": "w0",
        "group": None,
        "title": "Inbox",
        "url": "https://a.example/inbox",
    }
    code, out, _ = _cli(tmp_path, capsys, "find", "example", "w1")  # scoped to a window
    assert [line.split()[0] for line in out.splitlines()] == ["w1/g0/t0", "w1/g0/t1"]
    from tabwright import tools

    assert tools.find_tabs(_named(), text=None)["count"] == 7  # an empty GUI field: every tab
    code, out, _ = _cli(tmp_path, capsys, "find", "nowhere")
    assert code == "0" and out == ""


def test_group_tabs_carry_kind_and_edited_json_loads(tmp_path, capsys):
    d = model.to_dict(_named())
    assert all(
        t["kind"] == "tab"
        for w in d["windows"]
        for it in w["items"]
        if it["kind"] == "group"
        for t in it["tabs"]
    )
    # move a group tab out to the window, as an agent editing the JSON would
    w0 = d["windows"][0]["items"]
    w0.insert(2, w0[1]["tabs"].pop(0))
    f = tmp_path / "e.json"
    f.write_text(json.dumps(d))
    cli.main(["list", "-f", str(f), "--tabs"])
    assert "  w0/t2   repo | https://git.example/org/repo" in capsys.readouterr().out

    # files from before this change: no kind on tabs, inside groups or loose
    old = model.to_dict(_named())
    for w in old["windows"]:
        for it in w["items"]:
            for t in it["tabs"] if it["kind"] == "group" else [it]:
                t.pop("kind")
    assert model.from_dict(old) == _named()

    # a malformed session is reported as such, exit 1, not as a missing node
    for bad, said in [
        ({"kind": "session", "windows": [{"kind": "window"}]}, "a window needs 'items'"),
        ({"kind": "session", "windows": [{"items": []}]}, "a node without a kind"),
        ({"kind": "session", "windows": [{"kind": "window", "items": [{"kind": "tab"}]}]}, "bad tab"),
        ({"kind": "planet"}, "unknown kind"),
        ({"kind": "session", "windows": [], "extra": None}, "extra has the wrong type"),
        (
            {"kind": "session", "windows": [{"kind": "window", "items": [{"url": "u", "pinned": "yes"}]}]},
            "pinned",
        ),
    ]:
        f.write_text(json.dumps(bad))
        with pytest.raises(SystemExit) as e:
            cli.main(["list", "-f", str(f)])
        assert "not a valid session" in str(e.value) and said in str(e.value), e.value
    f.write_text("{not json")
    with pytest.raises(SystemExit) as e:
        cli.main(["list", "-f", str(f)])
    assert "not a valid session" in str(e.value)


def test_schema_version_written_read_and_guarded(tmp_path, capsys):
    f = tmp_path / "s.json"
    f.write_text(model.dumps(_named()))
    cli.main(["list", "-f", str(f), "--json"])
    doc = json.loads(capsys.readouterr().out)
    assert doc["schema_version"] == model.SCHEMA_VERSION and doc["kind"] == "session"
    assert "schema_version" not in json.dumps(doc["windows"])  # top level only
    cli.main(["list", "-f", str(f), "--json", "group:work"])
    assert json.loads(capsys.readouterr().out)["schema_version"] == model.SCHEMA_VERSION
    cli.main(["schema"])
    assert json.loads(capsys.readouterr().out)["schema_version"] == model.SCHEMA_VERSION

    assert model.loads(model.dumps(_named())) == _named()  # round trip
    old = model.to_dict(_named())  # an unversioned file, as written before
    assert "schema_version" not in old and model.from_dict(old) == _named()

    newer = {**json.loads(model.dumps(_named())), "schema_version": model.SCHEMA_VERSION + 1}
    f.write_text(json.dumps(newer))
    with pytest.raises(SystemExit) as e:
        cli.main(["list", "-f", str(f)])
    assert "written by a newer tabwright" in str(e.value)


def _twins():
    """w0: loose X, group G[X], loose Y, loose X — the three X tabs are equal but distinct."""
    T = model.Tab
    return model.Session(
        windows=[
            model.Window(
                items=[
                    T("https://x/", "X"),
                    model.Group("G", tabs=[T("https://x/", "X")]),
                    T("https://y/", "Y"),
                    T("https://x/", "X"),
                ]
            ),
            model.Window(items=[T("https://z/", "Z")]),
        ]
    )


def _out(tmp_path, capsys, *argv):
    f = tmp_path / "t.json"
    f.write_text(model.dumps(_twins()))
    cli.main([argv[0], "-f", str(f), *argv[1:], "--json"])
    return model.loads(capsys.readouterr().out)


def test_drop_move_and_color_act_on_the_named_twin(tmp_path, capsys):
    s = _out(tmp_path, capsys, "drop", "w0/g1/t0")  # the grouped X
    w = s.windows[0]
    assert [t.url for t in w.items if isinstance(t, model.Tab)] == ["https://x/", "https://y/", "https://x/"]
    assert w.items[1].tabs == []  # it left the group; the loose twins stayed

    s = _out(tmp_path, capsys, "move", "w0/g1/t0", "w1")
    assert s.windows[0].items[1].tabs == [] and len(s.windows[0].tabs()) == 3
    assert [t.url for t in s.windows[1].items] == ["https://z/", "https://x/"]

    s = _out(tmp_path, capsys, "move", "w1/t0", "w0", "--before", "w0/t3")  # before the second loose X
    assert [getattr(t, "url", None) for t in s.windows[0].items] == [
        "https://x/",
        None,
        "https://y/",
        "https://z/",
        "https://x/",
    ]

    s = _out(tmp_path, capsys, "color", "w0/g1/t0", "red")  # the grouped X: its group is coloured
    w = s.windows[0]
    assert w.items[1].color == "red" and isinstance(w.items[0], model.Tab)  # the loose twin not wrapped


def test_a_closed_pipe_exits_quietly(tmp_path):
    import subprocess
    import sys

    from tabwright import model

    # `tabwright list ... | head -1` over more output than a pipe buffers (64 KiB): the reader
    # closes after one line while tabwright still writes; no traceback may follow.
    tabs = [model.Tab(f"https://example.com/{i}", f"tab {i} " + "x" * 80) for i in range(3000)]
    f = tmp_path / "big.json"
    f.write_text(model.dumps(model.Session(windows=[model.Window(items=tabs)])))
    big = f"from tabwright.cli import main; main(['list', '--tabs', '-f', {str(f)!r}])"
    p = subprocess.Popen([sys.executable, "-c", big], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    p.stdout.readline()
    p.stdout.close()
    err = p.stderr.read().decode()
    assert p.wait(timeout=30) == 1 and "Traceback" not in err and "BrokenPipe" not in err, err


def test_a_pipe_closed_before_small_output_exits_quietly():
    import subprocess
    import sys

    # Output that fits in Python's buffer fails only when flushed: at exit, unless main flushes.
    code = "from tabwright.cli import main; main(['tools'])"
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    p.stdout.close()  # the reader is gone before anything is written
    err = p.stderr.read().decode()
    assert p.wait(timeout=30) == 1 and "Traceback" not in err and "BrokenPipe" not in err, err
