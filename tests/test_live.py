import json
import os
import struct
import threading

import pytest

from tabwright import cli, live, model, native_host
from tests.test_snss import sample


def fake_extension(host_in, host_out, replies):
    """Play the browser side of the native pipe: answer each request with replies[op](msg)."""
    with open(host_in, "wb", buffering=0) as w, open(host_out, "rb", buffering=0) as r:
        native_host.write_msg(w, {"hello": "test"})
        while (msg := native_host.read_msg(r)) is not None:
            if msg["op"] not in replies:
                native_host.write_msg(w, {"id": msg["id"], "ok": False, "error": "no such op"})
                break
            native_host.write_msg(w, {"id": msg["id"], "ok": True, "result": replies[msg["op"]](msg)})


def bridge(tmp_path, monkeypatch, replies):
    sock = tmp_path / "t.sock"
    monkeypatch.setenv("TABWRIGHT_SOCKET", str(sock))
    r_in, w_in = os.pipe()  # extension -> host
    r_out, w_out = os.pipe()  # host -> extension
    ready = threading.Event()
    t = threading.Thread(
        target=native_host.serve,
        args=(sock, open(r_in, "rb", buffering=0), open(w_out, "wb", buffering=0), None, ready),  # noqa: SIM115
        daemon=True,
    )
    t.start()
    e = threading.Thread(target=fake_extension, args=(w_in, r_out, replies), daemon=True)
    e.start()
    assert ready.wait(5)
    return t


def test_snapshot_apply_and_cli(tmp_path, monkeypatch, capsys):
    snap = model.to_dict(sample())
    seen = {}

    def apply(msg):
        seen["session"] = msg["session"]
        return msg["session"]

    bridge(
        tmp_path,
        monkeypatch,
        {"snapshot": lambda m: snap, "apply": apply, "ping": lambda m: {"id": "x", "version": "0"}},
    )
    s = live.snapshot("brave")
    assert len(s.windows) == 2 and s.browser == "brave"
    cli.main(["live", "status"])
    cap = capsys.readouterr()
    assert "companion 0" in cap.out and "predates the close guard" in cap.err  # no `guard` in the ping
    cli.main(["dedupe", "--live", "--apply"])
    assert "applied live" in capsys.readouterr().err
    assert len(seen["session"]["windows"]) == 2


def test_error_and_disconnect(tmp_path, monkeypatch):
    t = bridge(tmp_path, monkeypatch, {})
    try:
        live.request("snapshot", "brave")
    except SystemExit as e:
        assert "no such op" in str(e)
    else:
        raise AssertionError("expected refusal")
    t.join(5)  # extension closed the pipe after the failure -> host exits
    assert not t.is_alive()


def test_framing_roundtrip(tmp_path):
    p = tmp_path / "f"
    with open(p, "wb") as f:
        native_host.write_msg(f, {"a": 1})
    raw = p.read_bytes()
    assert struct.unpack("=I", raw[:4])[0] == len(raw) - 4 and json.loads(raw[4:]) == {"a": 1}
    with open(p, "rb") as f:
        assert native_host.read_msg(f) == {"a": 1} and native_host.read_msg(f) is None


def test_install_writes_manifest(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    wrapper, manifest = live.install("brave")
    assert manifest.parent == tmp_path / "config/BraveSoftware/Brave-Browser/NativeMessagingHosts"
    m = json.loads(manifest.read_text())
    assert m["path"] == str(wrapper) and os.access(wrapper, os.X_OK)
    assert m["allowed_origins"] == [f"chrome-extension://{live.extension_id()}/"]
    assert len(live.extension_id()) == 32 and set(live.extension_id()) <= set("abcdefghijklmnop")
    assert wrapper.read_text().endswith("native_host brave\n")


def test_push_json(tmp_path, monkeypatch, capsys):
    seen = {}
    empty = {"kind": "session", "windows": []}  # nothing open, so nothing unseen to close
    bridge(
        tmp_path,
        monkeypatch,
        {"apply": lambda m: seen.setdefault("s", m["session"]), "snapshot": lambda m: empty},
    )
    f = tmp_path / "s.json"
    f.write_text(model.dumps(sample()))
    cli.main(["push", "-f", str(f), "--live"])
    assert "applied live" in capsys.readouterr().err and len(seen["s"]["windows"]) == 2


def test_request_id_param_does_not_clobber_sequence(tmp_path, monkeypatch):
    bridge(tmp_path, monkeypatch, {"set_extension": lambda m: {"ext": m["ext"], "seq": m["id"]}})
    r = live.set_extension("abc", False, "brave")
    assert r["ext"] == "abc" and isinstance(r["seq"], int)


def test_firefox_install_and_policy(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    _wrapper, manifest = live.install("firefox")
    assert manifest == tmp_path / ".mozilla/native-messaging-hosts/com.mostlyharmless.tabwright.json"
    assert json.loads(manifest.read_text())["allowed_extensions"] == [live.GECKO_ID]
    cli.main(["policy", "-b", "firefox", "--force", "uBlock0@raymondhill.net", "--block", "bad@x"])
    out = json.loads(capsys.readouterr().out)
    assert out["policies"]["ExtensionSettings"]["bad@x"]["installation_mode"] == "blocked"
    cli.main(["policy", "-b", "brave", "--block", "abc"])
    assert json.loads(capsys.readouterr().out) == {"ExtensionInstallBlocklist": ["abc"]}


def _live(*ids):
    """A one-window live session whose tabs carry the given ids."""
    tabs = [{"kind": "tab", "url": f"https://e/{i}", "title": f"t{i}", "extra": {"tabId": i}} for i in ids]
    return {"kind": "session", "windows": [{"kind": "window", "items": tabs, "extra": {"windowId": 1}}]}


def test_change_reports_close_open_move_and_unseen():
    s = model.from_dict(_live(1, 2, 3))
    s.extra["seen"] = [1, 2, 3]
    w = s.windows[0]
    del w.items[0]  # close tab 1, which the snapshot saw
    w.items.reverse()  # [3, 2]: tab 3 moves to the front, tab 2 stays at index 1
    w.items.append(model.Tab("https://new/"))
    ch = live.change(s, model.from_dict(_live(1, 2, 3, 4)))  # tab 4 opened since the snapshot
    assert [t["url"] for t in ch["close"]] == ["https://e/1", "https://e/4"]
    assert [t["url"] for t in ch["unseen"]] == ["https://e/4"]
    assert [t["url"] for t in ch["open"]] == ["https://new/"]
    assert ch["move"] == 1 and ch["regroup"] == 0 and ch["reorder"] == 1


def test_move_counts_regroups_and_reorders_not_shifts():
    def grouped():  # window 1: tabs 1, 2, then group 9 holding tabs 3, 4
        d = _live(1, 2)
        tabs = [
            {"kind": "tab", "url": f"https://e/{i}", "title": f"t{i}", "extra": {"tabId": i}} for i in (3, 4)
        ]
        d["windows"][0]["items"].append(
            {
                "kind": "group",
                "title": "g",
                "color": "red",
                "collapsed": False,
                "tabs": tabs,
                "extra": {"groupId": 9},
            }
        )
        return model.from_dict(d)

    now = grouped()
    s = grouped()
    del s.windows[0].items[0]  # tab 1 closes: tabs 2, 3, 4 shift left but nothing moves
    ch = live.change(s, now)
    assert (ch["move"], ch["regroup"], ch["reorder"]) == (0, 0, 0)
    tab2 = s.windows[0].items.pop(0)
    s.windows[0].items[0].tabs.append(tab2)  # tab 2 joins the group, at its end
    s.windows[0].items[0].title = "renamed"  # a renamed group keeps its id: not a regroup
    assert (live.change(s, now)["regroup"], live.change(s, now)["reorder"]) == (1, 0)
    s.windows[0].items[0].tabs.reverse()  # [2, 4, 3]: one more tab out of order
    assert live.change(s, now)["reorder"] == 1

    now0, s = grouped(), grouped()
    for x in (now0, s):
        x.windows[0].extra["windowId"] = 0
        x.windows[0].items[2].extra["groupId"] = 0
    s.windows[0].items[2].title = "renamed"  # ids of 0 still match: a rename is no regroup
    assert live.change(s, now0)["move"] == 0

    s = grouped()
    s.windows[0].items.append(s.windows[0].items.pop(0))  # tab 1 moves past tab 2 and the group
    s.windows[0].items.insert(0, s.windows[0].items.pop(1))  # and the group moves to the front
    ch = live.change(s, now)  # [group 9 (3, 4), 2, 1]: keep 3 and 4, move 2 and 1
    assert (ch["regroup"], ch["reorder"]) == (0, 2)


def _run(argv):
    try:
        cli.main(argv)
    except SystemExit as e:
        return str(e.code)
    return ""


def test_guard_refuses_unseen_closes_and_dry_run_says_so(tmp_path, monkeypatch, capsys):
    now = {"s": _live(1, 2)}
    applied = []

    def apply(m):
        applied.append(m["session"])
        return m["session"]

    bridge(tmp_path, monkeypatch, {"snapshot": lambda m: now["s"], "apply": apply})
    f = tmp_path / "s.json"
    cli.main(["list", "--live", "--json"])
    f.write_text(capsys.readouterr().out)
    assert json.loads(f.read_text())["extra"]["seen"] == [1, 2]

    now["s"] = _live(1, 2, 3)  # a tab opens after the snapshot
    assert "refused" in _run(["push", "-f", str(f), "--live"]) and not applied
    cli.main(["push", "-f", str(f), "--live", "--dry-run", "--json"])
    cap = capsys.readouterr()
    assert [t["url"] for t in json.loads(cap.out)["unseen"]] == ["https://e/3"]
    assert "close 1" in cap.err and "close: t3" in cap.err and "refused" in cap.err and not applied
    assert _run(["push", "-f", str(f), "--live", "--replace"]) == "" and len(applied) == 1
    assert applied[0]["extra"]["seen"] == [1, 2]  # the companion repeats the check from this

    # a tab the snapshot saw and the edit removed is closed without complaint
    s = json.loads(f.read_text())
    del s["windows"][0]["items"][0]
    f.write_text(json.dumps(s))
    now["s"] = _live(1, 2)
    assert _run(["push", "-f", str(f), "--live"]) == "" and len(applied) == 2

    # a session that was never read live carries no seen-list: closing anything needs --replace
    g = tmp_path / "file.json"
    g.write_text(model.dumps(sample()))
    assert "not read from the running browser" in _run(["push", "-f", str(g), "--live"])
    assert len(applied) == 2
    # the in-process transform path still applies: its snapshot is seconds old
    assert _run(["dedupe", "--live", "--apply"]) == "" and len(applied) == 3


def test_apply_reports_groups_kept_created_and_fallback(tmp_path, monkeypatch, capsys):
    reports = iter([{"kept": 3, "created": 1, "fallback": 0}, {"kept": 0, "created": 4, "fallback": 1}])

    def apply(m):
        return {**m["session"], "extra": {**m["session"]["extra"], "reconcile": next(reports)}}

    bridge(tmp_path, monkeypatch, {"snapshot": lambda m: _live(1, 2), "apply": apply})
    cli.main(["dedupe", "--live", "--apply"])
    assert capsys.readouterr().err.strip().endswith("groups kept 3, created 1")
    cli.main(["dedupe", "--live", "--apply"])
    assert "groups kept 0, created 4; 1 window(s) rebuilt by the fallback" in capsys.readouterr().err


def test_version(capsys):
    assert _run(["--version"]) == "0" and capsys.readouterr().out.startswith("tabwright 0.")


def test_mcp_push_forwards_replace(tmp_path, monkeypatch):
    mcp_server = pytest.importorskip("tabwright.mcp_server")
    applied = []
    bridge(
        tmp_path,
        monkeypatch,
        {"snapshot": lambda m: _live(1), "apply": lambda m: applied.append(m["replace"]) or m["session"]},
    )
    doc = model.to_dict(sample())  # never read live: no seen-list
    r = mcp_server.push(doc, live=True)
    assert r["code"] == 1 and "refused" in r["stderr"] and not applied
    assert mcp_server.push(doc, live=True, replace=True)["code"] == 0 and applied == [True]


def test_open_appends_through_the_companion(tmp_path, monkeypatch, capsys):
    from tabwright import library

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    g = model.Group(
        "reading", "blue", tabs=[model.Tab("https://r/1", extra={"tabId": 1})]
    )  # names a live tab
    library.save("reading", g)
    cli.main(["new-set", "news", "--group", "News", "https://n/1"])
    cli.main(["new-set", "dash", "--window", "https://d/1", "https://d/2"])
    sent = []

    def open_(m):
        sent.append(m["windows"])
        groups = sum(1 for w in m["windows"] for it in w["items"] if it["kind"] == "group")
        tabs = sum(len(it.get("tabs", [it])) for w in m["windows"] for it in w["items"])
        return {
            **_live(1, 2),
            "extra": {"opened": {"windows": [9] * len(m["windows"]), "tabs": tabs, "groups": groups}},
        }

    bridge(tmp_path, monkeypatch, {"open": open_})
    cli.main(["open", "reading", "news", "--dry-run"])
    assert "would open 1 window(s), 2 tab(s); nothing else changes" in capsys.readouterr().err and not sent

    cli.main(["open", "reading", "news"])  # two groups collect into one new window
    assert len(sent[-1]) == 1  # only the new window is sent: nothing existing is part of the request
    items = sent[-1][0]["items"]
    assert [g["title"] for g in items] == ["reading", "News"] and items[0]["tabs"][0]["extra"] == {}
    assert "opened 1 window(s), 2 tab(s), 2 group(s)" in capsys.readouterr().err

    cli.main(["open", "reading", "news", "--separate"])  # one window each
    assert len(sent[-1]) == 2
    cli.main(["open", "dash"])  # a window set opens as a window
    assert [t["url"] for t in sent[-1][0]["items"]] == ["https://d/1", "https://d/2"]


def test_open_falls_back_to_reconcile_on_an_older_companion(tmp_path, monkeypatch, capsys):
    from tabwright import library

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    library.save("one", model.Window(items=[model.Tab("https://o/")]))

    def old(*a, **k):
        raise SystemExit("browser refused open: unknown op open")

    calls = []

    def apply(session, browser="brave", data_dir=None, replace=False):
        calls.append([w.extra.get("windowId") for w in session.windows])
        if len(calls) == 1:
            raise SystemExit("browser refused apply: refused: applying would close 1 open tab(s)")
        return session

    monkeypatch.setattr(live, "open_windows", old)
    monkeypatch.setattr(live, "snapshot", lambda b, d: model.from_dict(_live(1)))
    monkeypatch.setattr(live, "apply", apply)
    cli.main(["open", "one"])
    err = capsys.readouterr().err
    assert "predates append-only open" in err and "opened 1 window(s), 1 tab(s), 0 group(s)" in err
    assert calls == [[1, None], [1, None]]  # read again once after the guard refused
    monkeypatch.setattr(
        live, "apply", lambda *a, **k: (_ for _ in ()).throw(SystemExit("refused: applying would close 1"))
    )
    assert "refused" in _run(["open", "one"])


def test_new_set_from_urls(tmp_path, monkeypatch, capsys):
    import io

    from tabwright import library

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    cli.main(
        ["new-set", "news", "--group", "News", "--color", "red", "--collapsed", "https://a/", "https://b/"]
    )
    g = library.load("news")
    assert (g.title, g.color, g.collapsed, [t.url for t in g.tabs]) == (
        "News",
        "red",
        True,
        ["https://a/", "https://b/"],
    )
    monkeypatch.setattr("sys.stdin", io.StringIO("https://x/\n\n  https://y/  \n"))
    cli.main(["new-set", "list", "--window", "-"])
    assert [t.url for t in library.load("list").tabs()] == ["https://x/", "https://y/"]
    assert "exists" in _run(["new-set", "news", "--window", "https://c/"])
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    assert "at least one URL" in _run(["new-set", "empty", "--window", "-"])
