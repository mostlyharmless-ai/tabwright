import json

import pytest

pytest.importorskip("mcp")
from mcp import Client

from tabwright import model
from tabwright.adapters import snss
from tabwright.mcp_server import server
from tests.test_snss import sample


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_run_snapshot_push(tmp_path):
    src = tmp_path / "Session_1"
    snss.write_commands(str(src), snss.build(sample()))
    async with Client(server) as c:
        names = {t.name for t in (await c.list_tools()).tools}
        assert names == {"run", "snapshot", "push", "apply"}
        listed = {t.name: t for t in (await c.list_tools()).tools}
        assert all(t.output_schema for t in listed.values())
        assert listed["run"].annotations.read_only_hint and listed["snapshot"].annotations.read_only_hint
        assert listed["push"].annotations.destructive_hint and listed["apply"].annotations.destructive_hint
        assert not listed["push"].annotations.read_only_hint
        r = (await c.call_tool("run", {"args": ["list", "-f", str(src), "--json"]})).structured_content
        assert r["code"] == 0 and len(json.loads(r["stdout"])["windows"]) == 2
        r = (await c.call_tool("run", {"args": ["nonsense"]})).structured_content
        assert r["code"] == 2
        r = (await c.call_tool("run", {"args": ["drop", "-f", str(src), "w9", "--json"]})).structured_content
        assert r["code"] == 1 and r["stderr"]
        out = tmp_path / "out"
        res = await c.call_tool(
            "push",
            {"session": model.to_dict(sample()), "browser": "brave", "data_dir": str(out), "dry_run": True},
        )
        assert res.structured_content["code"] == 0 and "w1:" in res.structured_content["stderr"]
        push = next(t for t in (await c.list_tools()).tools if t.name == "push")
        assert push.input_schema["properties"]["replace"]["default"] is False
        sch = await c.read_resource("tabwright://schema")
        assert json.loads(sch.contents[0].text)["model"]["title"] == "tabwright session"


@pytest.mark.anyio
async def test_run_is_read_only_and_apply_does_the_rest(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))  # the library lives here
    monkeypatch.setenv("TABWRIGHT_SOCKET", str(tmp_path / "none.sock"))
    src, out = tmp_path / "Session_1", tmp_path / "out"
    snss.write_commands(str(src), snss.build(sample()))
    f = ["-f", str(src)]
    async with Client(server) as c:

        async def call(tool, args):
            return (await c.call_tool(tool, {"args": args})).structured_content

        assert (await call("apply", ["save", *f, "keep"]))["code"] == 0
        refused = [
            ["dedupe", *f, "--apply"],  # the browser profile
            ["drop", *f, "w0", "--out", str(out)],  # a file
            ["push", *f, "--live"],  # the running browser
            ["stop"],  # a process
            ["stop", "--force"],
            ["start"],
            ["live", "extension", "abc", "--disable"],  # an extension
            ["live", "install"],
            ["save", *f, "other"],  # the library
            ["rename", "keep", "kept"],
            ["delete", "keep"],
            ["check-urls", *f],  # the network
            ["gui"],  # would block the server
            ["mcp"],
        ]
        for args in refused:
            r = await call("run", args)
            assert r["code"] == 1 and "read-only" in r["stderr"], args
        assert not out.exists()
        assert "keep" in (await call("run", ["library"]))["stdout"]  # nothing was renamed or deleted

        for args in [
            ["list", *f, "--tabs"],
            ["find", *f, "example"],
            ["stats", *f, "--json"],
            ["dedupe", *f, "--dry-run"],
            ["drop", *f, "w0", "--json"],
            ["schema"],
            ["policy", "--block", "abc"],
        ]:
            assert (await call("run", args))["code"] == 0, args
        assert (await call("run", ["nonsense"]))["code"] == 2  # usage errors still come from the CLI

        assert (await call("apply", ["drop", *f, "w0", "--out", str(out)]))["code"] == 0 and out.exists()
        assert (await call("apply", ["delete", "keep"]))["code"] == 0
        assert "keep" not in (await call("run", ["library"]))["stdout"]
        for blocked in (["gui"], ["mcp"], ["--", "gui"], ["--", "mcp"]):
            assert (await call("apply", blocked))["code"] == 1
            assert (await call("run", blocked))["code"] == 1
        # the GUI port: `gui get` is a read, `gui stage` a change; neither starts a GUI
        monkeypatch.setenv("TABWRIGHT_GUI_SOCKET", str(tmp_path / "none.sock"))
        r = await call("run", ["gui", "get"])
        assert r["code"] == 1 and "no tabwright gui is listening" in r["stderr"]
        r = await call("run", ["gui", "stage", "-"])
        assert r["code"] == 1 and "replaces the running GUI's tree" in r["stderr"]
        r = await call("apply", ["gui", "stage", "-"])
        assert r["code"] == 1 and "stdin" in r["stderr"]
        staged = tmp_path / "staged.json"
        staged.write_text(model.dumps(sample()))
        r = await call("apply", ["gui", "stage", str(staged)])
        assert r["code"] == 1 and "no tabwright gui is listening" in r["stderr"]


def test_snapshot_prefers_live_and_says_its_source(tmp_path, monkeypatch):
    from tabwright import mcp_server
    from tests.test_live import _live, bridge

    sessions = tmp_path / "Default" / "Sessions"
    sessions.mkdir(parents=True)
    snss.write_commands(str(sessions / "Session_1"), snss.build(sample()))
    monkeypatch.setenv("TABWRIGHT_SOCKET", str(tmp_path / "none.sock"))
    doc = mcp_server.snapshot(data_dir=str(tmp_path))  # no companion: the session file
    assert doc["extra"]["source"] == "file" and len(doc["windows"]) == 2
    with pytest.raises(RuntimeError):
        mcp_server.snapshot(data_dir=str(tmp_path), live=True)  # asked for live, none there

    bridge(tmp_path, monkeypatch, {"snapshot": lambda m: _live(1, 2)})
    doc = mcp_server.snapshot(data_dir=str(tmp_path))
    assert doc["extra"]["source"] == "live" and doc["extra"]["seen"] == [1, 2]
    assert mcp_server.snapshot(data_dir=str(tmp_path), live=False)["extra"]["source"] == "file"
