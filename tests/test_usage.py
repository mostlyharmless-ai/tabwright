import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

import pytest

from tabwright import cli, library, model, native_host, usage
from tabwright.mcp_server import _parse, _why_not_read

S = 1000  # ms


def sync(t, active, focused=1, extra=None, idle="active"):
    tabs = [
        {"tab": 1, "win": 1, "url": "https://a.example/x", "title": "A", "group": 7, "active": active == 1},
        {"tab": 2, "win": 1, "url": "https://b.example/", "title": "B", "group": -1, "active": active == 2},
    ]
    for x in tabs:
        x.update((extra or {}).get(x["tab"], {}))
    return {
        "t": t,
        "ev": "sync",
        "focused": focused,
        "idle": idle,
        "tabs": tabs,
        "groups": [{"group": 7, "title": "work", "color": "blue"}],
    }


def test_looks_are_counted_while_focused_and_not_idle():
    pages = usage.fold(
        [
            sync(0, active=1),
            {"t": 10 * S, "ev": "focus", "tab": 2, "win": 1},
            {"t": 20 * S, "ev": "idle", "state": "idle"},  # away: B's look ends
            {"t": 50 * S, "ev": "idle", "state": "active"},  # back: a new look at B
            {"t": 55 * S, "ev": "window", "win": None},  # another app focused
            {"t": 58 * S, "ev": "window", "win": 1},
            {"t": 60 * S, "ev": "close", "tab": 2},
        ],
        now_ms=70 * S,
    )
    a, b = pages["https://a.example/x"], pages["https://b.example"]
    assert (a.uses, a.focus_ms, a.last_used) == (1, 10 * S, 10 * S)
    assert (b.uses, b.focus_ms, b.last_used) == (3, 10 * S + 5 * S + 2 * S, 60 * S)
    assert a.group == {"title": "work", "color": "blue"} and b.group is None


def test_navigation_is_a_new_look_and_a_title_change_is_not():
    pages = usage.fold(
        [
            sync(0, active=1),
            {"t": 5 * S, "ev": "url", "tab": 1, "url": "https://a.example/x#top", "title": "(2) A"},
            {"t": 8 * S, "ev": "url", "tab": 1, "url": "https://c.example/?utm_source=x", "title": "C"},
        ],
        now_ms=10 * S,
    )
    a, c = pages["https://a.example/x"], pages["https://c.example"]
    assert (a.uses, a.focus_ms, a.title) == (1, 8 * S, "(2) A")
    assert (c.uses, c.focus_ms, c.title) == (1, 2 * S, "C")


def test_browser_record_and_unreported_tabs():
    pages = usage.fold(
        [
            sync(100 * S, active=1, focused=None, extra={2: {"lastAccessed": 40 * S}}),
            {"t": 101 * S, "ev": "focus", "tab": 9, "win": 2},  # a private window's tab: never reported
            {"t": 101 * S, "ev": "window", "win": 2},
        ],
        now_ms=200 * S,
    )
    assert pages["https://b.example"].last_used == 40 * S and pages["https://b.example"].uses == 0
    assert pages["https://b.example"].score == usage.look_score(40 * S, 0, 200 * S)  # one look, credited once
    assert list(pages) == ["https://b.example"]  # A: never looked at, no record of the browser's


def test_one_look_is_capped():
    pages = usage.fold([sync(0, active=1)], now_ms=10 * usage.CAP_MS)
    assert pages["https://a.example/x"].focus_ms == usage.CAP_MS


def test_log_is_private_monthly_and_skips_torn_lines(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    usage.append("brave", {"t": 1_767_225_600_000, "ev": "idle", "state": "idle"})  # 2026-01-01 UTC
    usage.append("brave", {"t": 1_764_547_200_000, "ev": "idle", "state": "active"})  # 2025-12-01
    usage.append("brave-1234abcd", {"t": 1_764_547_200_000, "ev": "close", "tab": 1})
    d = tmp_path / "tabwright" / "usage"
    with open(d / "brave-2026-01.jsonl", "a") as f:
        f.write('{"t": 1, "ev"')  # a write cut short
    assert sorted(p.name for p in d.iterdir()) == [
        "brave-1234abcd-2025-12.jsonl",
        "brave-2025-12.jsonl",
        "brave-2026-01.jsonl",
    ]
    assert (d / "brave-2026-01.jsonl").stat().st_mode & 0o777 == 0o600
    assert [e["state"] for e in usage.events("brave")] == ["active", "idle"]


def test_host_logs_usage_events_even_mid_request(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    sock = tmp_path / "t.sock"
    monkeypatch.setenv("TABWRIGHT_SOCKET", str(sock))
    r_in, w_in = os.pipe()
    r_out, w_out = os.pipe()
    ready = threading.Event()
    host = threading.Thread(
        target=native_host.serve,
        args=(sock, open(r_in, "rb", buffering=0), open(w_out, "wb", buffering=0), None, ready, "brave"),  # noqa: SIM115
        daemon=True,
    )
    host.start()

    def extension():
        with open(w_in, "wb", buffering=0) as w, open(r_out, "rb", buffering=0) as r:
            native_host.write_msg(w, {"usage": {"t": 1, "ev": "window", "win": 1}})
            msg = native_host.read_msg(r)
            native_host.write_msg(w, {"usage": {"t": 2, "ev": "window", "win": None}})  # before the reply
            native_host.write_msg(w, {"id": msg["id"], "ok": True, "result": {"pong": 1}})

    ext = threading.Thread(target=extension, daemon=True)
    ext.start()
    assert ready.wait(5)
    from tabwright import live

    assert live.request("ping") == {"pong": 1}
    ext.join(5)
    host.join(5)
    assert [e["win"] for e in usage.events("brave")] == [1, None]


def test_usage_command_reports_oldest_first(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    now = 1_767_225_600_000
    usage.append("brave", sync(now - 3 * 86400 * S, active=1))
    usage.append("brave", {"t": now - 3 * 86400 * S + 120 * S, "ev": "window", "win": None})
    s = model.Session(
        browser="brave",
        windows=[
            model.Window(
                items=[
                    model.Group(title="work", tabs=[model.Tab(url="https://a.example/x/", title="A")]),
                    model.Tab(url="https://b.example", title="B", extra={"lastAccessed": now - 3600 * S}),
                    model.Tab(url="https://new.example", title="N"),
                ]
            )
        ],
    )
    f = tmp_path / "s.json"
    f.write_text(model.dumps(s))
    monkeypatch.setattr("time.time", lambda: now / 1000)
    cli.main(["usage", "-f", str(f), "--json"])
    rows = json.loads(capsys.readouterr().out)["tabs"]
    assert [(r["path"], r["uses"], r["focus_s"], r["group"]) for r in rows] == [
        ("w0/t2", 0, 0, None),  # never used
        ("w0/g0/t0", 1, 120, "work"),  # three days ago, for two minutes
        ("w0/t1", 0, 0, None),  # the browser's own record: an hour ago
    ]
    cli.main(["usage", "-f", str(f)])
    out = capsys.readouterr().out
    assert "never" in out and "2d ago" in out and "1h ago" in out  # 3 days less 2 minutes, rounded down


def test_usage_fields_stay_out_of_sets():
    t = library.template(
        model.Session(
            extra={"usage_key": "brave"},
            windows=[model.Window(items=[model.Tab(url="u", extra={"lastAccessed": 1})])],
        )
    )
    assert t.extra == {} and t.windows[0].items[0].extra == {}


def test_mcp_run_may_read_usage():
    assert _why_not_read(_parse(["usage", "--live", "group:work"])) is None


def test_a_gap_in_the_log_is_no_use():
    day = 86400 * S
    pages = usage.fold([sync(0, active=1), sync(3 * day, active=2, idle="locked")], now_ms=10 * day)
    a = pages["https://a.example/x"]
    assert (a.focus_ms, a.last_used) == (usage.CAP_MS, usage.CAP_MS)  # not the next sync, not now
    assert "https://b.example" not in pages  # the reconnect found the screen locked: no look


def test_an_offline_read_uses_its_own_profiles_log(tmp_path, monkeypatch):
    from tabwright import live

    seen = {}
    monkeypatch.setattr(cli.adapters.get("brave"), "read_profile", lambda *a: model.Session(browser="brave"))
    monkeypatch.setattr(usage, "events", lambda key: seen.setdefault("key", key) and [])
    cli.main(["usage", "--data-dir", str(tmp_path), "--json"])
    assert seen["key"] == live.key("brave", tmp_path) != "brave"


def test_a_replaced_tab_carries_on_under_its_new_id():
    pages = usage.fold(
        [
            sync(0, active=1),
            {
                "t": 4 * S,
                "ev": "replace",
                "old": 1,
                "tab": 11,
                "win": 1,
                "url": "https://d.example",
                "title": "D",
            },
            {
                "t": 6 * S,
                "ev": "replace",
                "old": 11,
                "tab": 12,
                "win": 1,
                "url": "https://d.example/",
                "title": "D",
            },
            {"t": 9 * S, "ev": "close", "tab": 12},
        ],
        now_ms=10 * S,
    )
    assert pages["https://a.example/x"].focus_ms == 4 * S
    d = pages["https://d.example"]
    assert (d.uses, d.focus_ms, d.last_used, d.group) == (1, 5 * S, 9 * S, {"title": "work", "color": "blue"})


@pytest.mark.parametrize("harness", ["companion_usage.mjs", "companion_recall.mjs"])
def test_companion_in_a_stub_browser(harness):
    """Runs the real background.js under Node against a stubbed `chrome`; see tests/js."""
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    here = Path(__file__).parent
    ext = here.parent / "src/tabwright/extension/background.js"
    r = subprocess.run(
        ["node", str(here / "js" / harness), str(ext)],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert r.returncode == 0, r.stdout + r.stderr


DAY = 86400 * S


def test_score_counts_a_minute_per_look_plus_its_length_halved_every_two_weeks():
    now = 100 * DAY
    assert usage.look_score(now, 4 * 60 * S, now) == 5
    assert usage.look_score(now - 28 * DAY, 4 * 60 * S, now) == 1.25
    pages = usage.fold(
        [sync(now - 28 * DAY, active=1), {"t": now - 28 * DAY + 240 * S, "ev": "window", "win": None}], now
    )
    assert pages["https://a.example/x"].score == 1.25


def cull_session(now):
    def tab(name, days_ago=None, **kw):
        extra = {"lastAccessed": now - days_ago * DAY} if days_ago is not None else {}
        return model.Tab(url=f"https://{name}.example", title=name, extra=extra, **kw)

    return model.Session(
        browser="brave",
        windows=[
            model.Window(
                items=[
                    model.Group(title="work", tabs=[tab("old", 40), tab("recent", 1)]),
                    tab("untracked"),
                    tab("pinned", 90, pinned=True),
                    tab("current", 90, active=True),
                    model.Group(title="Keepme", tabs=[tab("kept", 90)]),
                    model.Group(title="stale", tabs=[tab("stale", 50)]),
                ]
            ),
            model.Window(items=[tab("alone", 90), tab("alone2", 80)]),
        ],
    )


def run_cull(tmp_path, monkeypatch, capsys, log_began_days_ago, *args):
    now = 1_767_225_600_000
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setattr("time.time", lambda: now / 1000)
    usage.append("brave", {"t": now - log_began_days_ago * DAY, "ev": "idle", "state": "active"})
    f = tmp_path / "s.json"
    f.write_text(model.dumps(cull_session(now)))
    cli.main(["cull", "-f", str(f), "--json", *args])
    out, err = capsys.readouterr()
    left = [t.title for t in model.loads(out).tabs()]
    return left, json.loads(err)


def test_cull_closes_unused_tabs_and_spares_the_rest(tmp_path, monkeypatch, capsys):
    left, report = run_cull(tmp_path, monkeypatch, capsys, 60, "--keep", "keepme")
    assert left == ["recent", "pinned", "current", "kept", "alone2"]
    assert sorted(r["title"] for r in report["closed"]) == ["alone", "old", "stale", "untracked"]
    assert all("node" not in r for r in report["closed"])  # the report is plain data


def test_cull_removes_the_groups_it_empties_and_keeps_a_window_alive(tmp_path, monkeypatch, capsys):
    now = 1_767_225_600_000
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setattr("time.time", lambda: now / 1000)
    s = cull_session(now)
    from tabwright import tools

    tools.cull(s.windows[0].items[5], session=s)  # scope: the "stale" group alone
    assert [it.title for it in s.windows[0].groups()] == ["work", "Keepme"]
    tools.cull(s.windows[1], session=s)  # both tabs unused: the more recent one stays
    assert [t.title for t in s.windows[1].tabs()] == ["alone2"]


def test_cull_spares_untracked_tabs_while_the_log_is_young(tmp_path, monkeypatch, capsys):
    left, _ = run_cull(tmp_path, monkeypatch, capsys, 5)
    assert "untracked" in left and "old" not in left and "kept" not in left  # no --keep: kept goes


def test_cull_holds_untracked_tabs_to_the_score_too(tmp_path, monkeypatch, capsys):
    left, _ = run_cull(tmp_path, monkeypatch, capsys, 60, "--min-score", "0")
    assert "untracked" in left and "old" in left  # nothing scores under 0


def test_the_look_a_sync_finds_is_credited_once():
    now = 100 * DAY
    pages = usage.fold(
        [
            sync(now - 240 * S, active=1, extra={1: {"lastAccessed": now - 300 * S}}),
            {"t": now, "ev": "window", "win": None},
        ],
        now,
    )
    assert round(pages["https://a.example/x"].score, 6) == round(
        usage.look_score(now - 240 * S, 240 * S, now), 6
    )


def test_cull_decides_on_the_exact_score(tmp_path, monkeypatch, capsys):
    from tabwright import tools

    now = 1_767_225_600_000
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setattr("time.time", lambda: now / 1000)
    s = model.Session(
        browser="brave",
        windows=[
            model.Window(
                items=[
                    model.Tab(url=f"https://{n}.example", extra={"lastAccessed": now - 196 * DAY})
                    for n in "ab"
                ]
            )
        ],
    )
    r = tools.cull(s.windows[0], session=s, min_score=0.00001)  # 196 days: about 0.00006
    assert r["count"] == 0


def test_recent_lists_closed_pages_with_their_last_group(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    now = 1_767_225_600_000
    monkeypatch.setattr("time.time", lambda: now / 1000)
    for e in [
        sync(now - 3600 * S, active=2),
        {"t": now - 3000 * S, "ev": "close", "tab": 1},  # A, in "work"
        {
            "t": now - 2000 * S,
            "ev": "url",
            "tab": 5,
            "win": 1,
            "url": "https://a.example/x",
            "title": "A",
            "group": -1,
        },
        {"t": now - 1000 * S, "ev": "close", "tab": 5},  # A again, reopened loose: still "work"
        {
            "t": now - 950 * S,
            "ev": "url",
            "tab": 7,
            "win": 1,
            "url": "https://b.example/",
            "title": "B",
            "group": -1,
        },
        {"t": now - 900 * S, "ev": "close", "tab": 2},  # B, never grouped: still open in tab 7
        {"t": now - 800 * S, "ev": "close", "tab": 7},  # now B is closed
        {
            "t": now - 100 * S,
            "ev": "url",
            "tab": 6,
            "win": 1,
            "url": "https://b.example",
            "title": "B",
            "group": -1,
        },
    ]:
        usage.append("brave", e)
    cli.main(["recent", "--json"])
    rows = json.loads(capsys.readouterr().out)
    assert [(r["url"], r["group"] and r["group"]["title"]) for r in rows] == [
        ("https://a.example/x", "work")
    ]  # B is open again
    assert rows[0]["closed"] == now - 1000 * S
    cli.main(["recent", "zzz"])
    assert capsys.readouterr().out == ""
    assert _why_not_read(_parse(["recent", "a"])) is None


def test_recent_keeps_a_background_tabs_group_and_sees_replacements(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    now = 1_767_225_600_000
    monkeypatch.setattr("time.time", lambda: now / 1000)
    for e in [
        sync(now - 3600 * S, active=1),
        {
            "t": now - 3000 * S,
            "ev": "url",
            "tab": 8,
            "win": 1,
            "url": "https://bg.example",
            "title": "BG",
            "group": 7,
        },
        {"t": now - 2900 * S, "ev": "group", "tab": 8, "group": -1},  # ungrouped before ever being looked at
        {"t": now - 2800 * S, "ev": "close", "tab": 8},
        {"t": now - 2000 * S, "ev": "close", "tab": 2},  # B closed...
        {
            "t": now - 1000 * S,
            "ev": "replace",
            "old": 1,
            "tab": 9,
            "win": 1,
            "url": "https://b.example",
            "title": "B",
        },
    ]:
        usage.append("brave", e)
    cli.main(["recent", "--json"])
    rows = json.loads(capsys.readouterr().out)
    assert [(r["url"], r["group"] and r["group"]["title"]) for r in rows] == [
        ("https://bg.example", "work")
    ]  # B is open again


def test_recent_keeps_a_group_by_name_across_browser_sessions(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    now = 1_767_225_600_000
    monkeypatch.setattr("time.time", lambda: now / 1000)
    restart = sync(now - 2000 * S, active=2)
    restart["groups"] = [{"group": 7, "title": "shopping", "color": "red"}]  # a new session reuses id 7
    restart["tabs"] = [x for x in restart["tabs"] if x["tab"] != 1]  # A stays closed
    for e in [
        sync(now - 3600 * S, active=2),  # A open in work (id 7)
        {"t": now - 3000 * S, "ev": "close", "tab": 1},
        restart,
        {
            "t": now - 1500 * S,
            "ev": "url",
            "tab": 5,
            "win": 1,
            "url": "https://a.example/x",
            "title": "A",
            "group": -1,
        },
        {"t": now - 1000 * S, "ev": "close", "tab": 5},  # reopened loose and closed again
    ]:
        usage.append("brave", e)
    cli.main(["recent", "--json"])
    rows = json.loads(capsys.readouterr().out)
    assert rows[0]["url"] == "https://a.example/x" and rows[0]["group"]["title"] == "work"


def test_recent_keeps_a_page_reopened_then_navigated_away_from(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    now = 1_767_225_600_000
    monkeypatch.setattr("time.time", lambda: now / 1000)
    for e in [
        sync(now - 3600 * S, active=2),
        {"t": now - 3000 * S, "ev": "close", "tab": 1},  # A closed
        {
            "t": now - 2000 * S,
            "ev": "url",
            "tab": 5,
            "win": 1,
            "url": "https://a.example/x",
            "title": "A",
            "group": -1,
        },
        {
            "t": now - 1000 * S,
            "ev": "url",
            "tab": 5,
            "win": 1,
            "url": "https://z.example",
            "title": "Z",
            "group": -1,
        },
    ]:
        usage.append("brave", e)
    cli.main(["recent", "--json"])
    rows = json.loads(capsys.readouterr().out)
    assert [r["url"] for r in rows] == ["https://a.example/x"]  # not open any more: still recent


def test_recent_gives_the_address_that_reopens_the_page(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    now = 1_767_225_600_000
    monkeypatch.setattr("time.time", lambda: now / 1000)
    route = "https://www.docs.example/#/documents/123"
    for e in [
        sync(now - 3600 * S, active=2),
        {"t": now - 3000 * S, "ev": "url", "tab": 5, "win": 1, "url": route, "title": "Doc", "group": -1},
        {"t": now - 2000 * S, "ev": "close", "tab": 5},
    ]:
        usage.append("brave", e)
    cli.main(["recent", "documents", "--json"])
    assert [r["url"] for r in json.loads(capsys.readouterr().out)] == [route]


def test_a_hash_route_names_a_page_and_an_anchor_does_not():
    assert usage.norm("https://docs.example/#/documents/123") != usage.norm(
        "https://docs.example/#/documents/456"
    )
    assert usage.norm("https://docs.example/a#intro") == usage.norm("https://docs.example/a")


def test_sound_keeps_a_look_going_while_idle():
    looks = []
    usage.fold(
        [
            sync(0, active=1, extra={1: {"audible": True}}),  # a video plays in A
            {"t": 300 * S, "ev": "idle", "state": "idle"},  # no input, but A plays: still looking
            {"t": 600 * S, "ev": "audio", "tab": 1, "on": False},  # the video ends: the look ends
            {"t": 700 * S, "ev": "focus", "tab": 2, "win": 1},  # idle, silent: no look at B
            {"t": 800 * S, "ev": "audio", "tab": 2, "on": True},  # B starts playing: looked at
            {"t": 900 * S, "ev": "idle", "state": "active"},  # back: the same look goes on
            {"t": 950 * S, "ev": "window", "win": None},
        ],
        1000 * S,
        looks,
    )
    assert [(s // S, ms // S, url) for s, ms, url, *_ in looks] == [
        (0, 600, "https://a.example/x"),
        (800, 150, "https://b.example"),
    ]


def test_usage_by_totals_the_whole_log_closed_tabs_included(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    now = int(time.mktime((2026, 1, 1, 0, 0, 0, 0, 0, -1))) * 1000  # local midnight
    start = now - 10 * 60 * S  # 23:50 the day before
    for e in [
        sync(start, active=1),  # A, in work, for 20 minutes: across the hour and midnight
        {"t": start + 1200 * S, "ev": "focus", "tab": 2, "win": 1},  # B, loose, 5 minutes
        {"t": start + 1500 * S, "ev": "close", "tab": 2},
        {"t": start + 1500 * S, "ev": "window", "win": None},
    ]:
        usage.append("brave", e)
    s = model.Session(browser="brave", windows=[model.Window(items=[model.Tab(url="https://z.example")])])
    f = tmp_path / "s.json"
    f.write_text(model.dumps(s))
    monkeypatch.setattr("time.time", lambda: (now + 3600 * S) / 1000)

    def by(what):
        cli.main(["usage", "-f", str(f), "--by", what, "--json"])
        return [(r["key"], r["focus_s"], r["looks"]) for r in json.loads(capsys.readouterr().out)["rows"]]

    assert by("group") == [("work", 1200, 1), (None, 300, 1)]
    assert by("site") == [("a.example", 1200, 1), ("b.example", 300, 1)]  # B is closed, still counted
    assert by("day") == [("2025-12-31", 600, 1), ("2026-01-01", 900, 1)]
    assert by("hour") == [(0, 900, 1), (23, 600, 1)]
    cli.main(["usage", "-f", str(f), "--by", "group"])
    assert "[work]" in capsys.readouterr().out
    with pytest.raises(SystemExit, match="whole log"):
        cli.main(["usage", "-f", str(f), "w0", "--by", "site"])


def test_a_locked_screen_ends_a_look_even_with_sound():
    looks = []
    usage.fold(
        [
            sync(0, active=1, extra={1: {"audible": True}}),
            {"t": 300 * S, "ev": "idle", "state": "locked"},
            {"t": 900 * S, "ev": "idle", "state": "active"},
            {"t": 960 * S, "ev": "window", "win": None},
        ],
        1000 * S,
        looks,
    )
    assert [(s // S, ms // S) for s, ms, *_ in looks] == [(0, 300), (900, 60)]


def test_a_sync_while_idle_with_sound_credits_the_look_once():
    now = 100_000 * S
    pages = usage.fold(
        [
            sync(
                now - 600 * S,
                active=1,
                idle="idle",
                extra={1: {"audible": True, "lastAccessed": now - 700 * S}},
            ),
            {"t": now - 540 * S, "ev": "window", "win": None},
        ],
        now,
    )
    assert pages["https://a.example/x"].score == pytest.approx(usage.look_score(now - 600 * S, 60 * S, now))


def test_a_look_is_split_where_its_tab_changes_group():
    looks = []
    usage.fold(
        [
            sync(0, active=1),  # A in work (7)
            {"t": 60 * S, "ev": "group", "tab": 1, "group": -1},
            {"t": 180 * S, "ev": "window", "win": None},
        ],
        1000 * S,
        looks,
    )
    assert [(s // S, ms // S, g, first) for s, ms, _, g, first in looks] == [
        (0, 60, "work", True),
        (60, 120, None, False),
    ]
    rows = usage.totals(looks, "group")
    assert [(r["key"], r["ms"] // S, r["looks"]) for r in rows] == [(None, 120, 0), ("work", 60, 1)]
    assert sum(r["looks"] for r in usage.totals(looks, "day")) == 1


def test_a_momentary_look_counts_in_every_total():
    looks = [(1_767_225_600_000, 0, "https://a.example/x", None, True)]
    assert {by: sum(r["looks"] for r in usage.totals(looks, by)) for by in usage.BY} == dict.fromkeys(
        usage.BY, 1
    )


def test_a_group_change_carried_by_a_url_event_splits_the_look_too():
    looks = []
    usage.fold(
        [
            sync(0, active=1),
            # the companion reports a title change with the new group, then the group change
            {
                "t": 60 * S,
                "ev": "url",
                "tab": 1,
                "win": 1,
                "url": "https://a.example/x",
                "title": "A2",
                "group": -1,
            },
            {"t": 60 * S, "ev": "group", "tab": 1, "group": -1},
            {"t": 180 * S, "ev": "window", "win": None},
        ],
        1000 * S,
        looks,
    )
    assert [(ms // S, g) for _, ms, _, g, _ in looks] == [(60, "work"), (120, None)]


def test_a_look_keeps_the_group_title_it_had_when_a_rename_comes_later():
    looks = []
    usage.fold(
        [
            sync(0, active=1),  # A in work
            {"t": 60 * S, "ev": "group", "tab": 1, "group": -1},  # ungrouped
            {"t": 90 * S, "ev": "groupinfo", "group": 7, "title": "renamed", "color": "blue"},
            {"t": 120 * S, "ev": "window", "win": None},
        ],
        1000 * S,
        looks,
    )
    assert [(ms // S, g) for _, ms, _, g, _ in looks] == [(60, "work"), (60, None)]


def test_a_momentary_look_keeps_its_group():
    looks = []
    usage.fold(
        [sync(0, active=1), {"t": 0, "ev": "window", "win": None}],
        1000 * S,
        looks,
    )
    assert [(ms, g) for _, ms, _, g, _ in looks] == [(0, "work")]


def test_a_group_whose_title_comes_after_the_move_is_named():
    looks = []
    usage.fold(
        [
            sync(0, active=2),  # B, loose
            {"t": 60 * S, "ev": "group", "tab": 2, "group": 9},  # into a new group, not yet described
            {"t": 61 * S, "ev": "groupinfo", "group": 9, "title": "new", "color": "red"},
            {"t": 120 * S, "ev": "window", "win": None},
        ],
        1000 * S,
        looks,
    )
    assert [(ms // S, g) for _, ms, _, g, _ in looks] == [(60, None), (60, "new")]


@pytest.mark.skipif(not Path("/usr/share/zoneinfo/America/Nuuk").exists(), reason="no tz database")
def test_days_split_at_local_midnight_across_a_clock_change(monkeypatch):
    monkeypatch.setenv("TZ", "America/Nuuk")
    time.tzset()
    try:
        start = int(time.mktime((2026, 3, 28, 22, 45, 0, 0, 0, -1))) * 1000  # the clock skips 23:00
        rows = usage.totals([(start, 3600 * S, "https://a.example", None, True)], "day")
        assert [(r["key"], r["ms"] // 60_000) for r in rows] == [("2026-03-28", 15), ("2026-03-29", 45)]
    finally:
        monkeypatch.undo()
        time.tzset()


@pytest.mark.skipif(not Path("/usr/share/zoneinfo/Europe/Berlin").exists(), reason="no tz database")
def test_hours_split_across_a_repeated_hour(monkeypatch):
    monkeypatch.setenv("TZ", "Europe/Berlin")
    time.tzset()
    try:
        start = 1_761_435_000_000  # 2025-10-26 01:30 +0200; at 03:00 the clock goes back to 02:00
        rows = usage.totals([(start, 3600 * S, "https://a.example", None, True)], "hour")
        assert [(r["key"], r["ms"] // 60_000) for r in rows] == [(1, 30), (2, 30)]
    finally:
        monkeypatch.undo()
        time.tzset()


def test_an_untitled_group_renamed_mid_look_keeps_its_empty_title():
    looks = []
    ev = sync(0, active=1)
    ev["groups"] = [{"group": 7, "title": "", "color": "blue"}]
    usage.fold(
        [
            ev,
            {"t": 60 * S, "ev": "groupinfo", "group": 7, "title": "named", "color": "blue"},
            {"t": 120 * S, "ev": "window", "win": None},
        ],
        1000 * S,
        looks,
    )
    assert [g for *_, g, _ in looks] == [""]


def test_a_silent_replacement_does_not_inherit_sound():
    looks = []
    usage.fold(
        [
            sync(0, active=1, extra={1: {"audible": True}}),
            {"t": 300 * S, "ev": "idle", "state": "idle"},  # A plays on: still looked at
            {
                "t": 400 * S,
                "ev": "replace",
                "old": 1,
                "tab": 11,
                "win": 1,
                "url": "https://a.example/y",
                "title": "A2",
                "group": 7,
                "audible": False,
            },
            {"t": 900 * S, "ev": "idle", "state": "active"},
            {"t": 960 * S, "ev": "window", "win": None},
        ],
        1000 * S,
        looks,
    )
    assert [(s // S, ms // S) for s, ms, *_ in looks] == [(0, 400), (900, 60)]


@pytest.mark.skipif(not Path("/usr/share/zoneinfo/Pacific/Chatham").exists(), reason="no tz database")
def test_hours_split_at_a_clock_change_within_the_hour(monkeypatch):
    monkeypatch.setenv("TZ", "Pacific/Chatham")
    time.tzset()
    try:
        start = (
            int(time.mktime((2026, 9, 27, 2, 30, 0, 0, 0, -1))) * 1000
        )  # at 02:45 the clock jumps to 03:45
        rows = usage.totals([(start, 3600 * S, "https://a.example", None, True)], "hour")
        assert [(r["key"], r["ms"] // 60_000) for r in rows] == [(2, 15), (3, 15), (4, 30)]
    finally:
        monkeypatch.undo()
        time.tzset()
