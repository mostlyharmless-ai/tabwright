import http.server
import json
import threading

from tabwright import cli, model, tools
from tabwright.adapters import snss
from tests.test_snss import sample


def dup_session():
    s = sample()
    s.windows[0].items.append(model.Tab("https://a.example/1?utm_source=x&id=7", "dup-ish"))
    s.windows[0].items.append(model.Tab("https://x.example/", "X again"))
    s.windows[1].items.append(model.Tab("https://x.example/", "X in w1"))
    return s


def test_find_duplicates_scopes():
    s = dup_session()
    assert tools.find_duplicates(s)["count"] == 2
    assert tools.find_duplicates(s.windows[0])["count"] == 1
    assert tools.find_duplicates(s.windows[0].items[1])["count"] == 0


def test_dedupe_keeps_first_and_groups_intact():
    s = dup_session()
    r = tools.dedupe(s)
    assert r["count"] == 2
    urls = [t.url for t in s.tabs()]
    assert urls.count("https://x.example/") == 1 and len(s.windows[0].items[1].tabs) == 2


def test_strip_tracking_params():
    s = dup_session()
    r = tools.strip_tracking_params(s)
    assert r["count"] == 1 and r["changed"][0]["to"] == "https://a.example/1?id=7"


def test_sort_keeps_group_position():
    s = sample()
    tools.sort(s.windows[0], by="url")
    kinds = [type(i).__name__ for i in s.windows[0].items]
    assert kinds == ["Tab", "Group", "Tab"]
    assert [i.url for i in s.windows[0].items if isinstance(i, model.Tab)] == [
        "https://x.example/",
        "https://y.example/",
    ]


def test_group_by_domain():
    s = sample()
    w = s.windows[0]
    w.items += [model.Tab("https://y.example/2"), model.Tab("https://y.example/3")]
    r = tools.group_by_domain(w, min=2)
    assert r["groups"] == [{"domain": "y.example", "tabs": 3}]
    assert len(w.groups()) == 2 and len(w.tabs()) == 6


def test_move_tab_into_group_and_group_into_window():
    s = sample()
    tools.move(s, "w1/t0", "w0/g1")
    assert [t.url for t in s.windows[0].items[1].tabs][-1] == "https://z.example/"
    tools.move(s, "w0/g1", "w1")
    assert isinstance(s.windows[1].items[-1], model.Group) and len(s.windows[0].groups()) == 0


def test_export_md():
    text = tools.export(sample().windows[0])["text"]
    assert "### work" in text and "- [A1](https://a.example/1)" in text
    assert tools.export(sample(), format="urls")["text"].splitlines()[0] == "https://x.example/"


class Handler(http.server.BaseHTTPRequestHandler):
    def do_HEAD(self):
        code = {"/ok": 200, "/gone": 404, "/nohead": 405, "/moved": 302}[self.path]
        self.send_response(code)
        if code == 302:
            self.send_header("Location", "/ok")
        self.end_headers()

    def do_GET(self):
        self.send_response(200 if self.path in ("/nohead", "/ok") else 404)
        self.end_headers()

    def log_message(self, *a):
        pass


def test_check_urls():
    srv = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    w = model.Window(items=[model.Tab(f"{base}{p}") for p in ("/ok", "/gone", "/nohead", "/moved")])
    r = tools.check_urls(w, timeout=5, workers=4)
    srv.shutdown()
    by = {x["url"].rsplit("/", 1)[1]: x for x in r["results"]}
    assert by["ok"]["status"] == 200 and by["gone"]["status"] == 404 and by["nohead"]["status"] == 200
    assert [x["url"] for x in r["bad"]] == [f"{base}/gone"]
    assert r["redirected"][0]["final_url"] == f"{base}/ok"


def test_cli_transform_on_scope(tmp_path, capsys):
    src = tmp_path / "Session_1"
    snss.write_commands(str(src), snss.build(dup_session()))
    cli.main(["dedupe", "-f", str(src), "w0", "--json"])
    out = json.loads(capsys.readouterr().out)
    w0 = [i for i in out["windows"][0]["items"]]
    assert [i["url"] for i in w0 if i["kind"] == "tab"].count("https://x.example/") == 1
    assert len(out["windows"][1]["items"]) == 2  # other window untouched


def test_cli_scope_mismatch(tmp_path):
    src = tmp_path / "Session_1"
    snss.write_commands(str(src), snss.build(sample()))
    try:
        cli.main(["group-by-domain", "-f", str(src), "w0/g1"])
    except SystemExit as e:
        assert "not on a group" in str(e)
    else:
        raise AssertionError("expected refusal")
