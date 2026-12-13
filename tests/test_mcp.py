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
        assert names == {"run", "snapshot", "push"}
        assert {t.name: bool(t.output_schema) for t in (await c.list_tools()).tools} == {
            "run": True,
            "snapshot": True,
            "push": True,
        }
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
