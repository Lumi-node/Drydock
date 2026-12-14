"""The MCP server starts and answers over stdio on the installed `mcp` version.

`mcp` 2.x removed `mcp.server.fastmcp`, which made the server exit at start
against a fresh install. These tests skip when `mcp` is not installed.
"""

from __future__ import annotations

import asyncio
import json
import sys

import pytest

pytest.importorskip("mcp")

from drydock.core.registry import available  # noqa: E402
from drydock.mcp import build_server  # noqa: E402


def test_build_server_registers_every_analyzer_and_the_hand_written_tools():
    server = build_server()
    tools = asyncio.run(server.list_tools())
    names = {t.name for t in tools}
    assert {f"drydock_{n}" for n in available()} <= names
    assert {"drydock_extract", "drydock_catalog_search", "drydock_catalog_ingest"} <= names


def test_stdio_round_trip(tmp_path):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    (tmp_path / "proj").mkdir()
    (tmp_path / "proj" / "a.py").write_text("from b import f\n")
    (tmp_path / "proj" / "b.py").write_text("def f():\n    return 1\n")
    project = str(tmp_path / "proj")

    async def run():
        params = StdioServerParameters(command=sys.executable, args=["-m", "drydock.mcp"])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                listed = await session.list_tools()
                result = await session.call_tool("drydock_structure", {"project_path": project})
                return [t.name for t in listed.tools], result

    names, result = asyncio.run(asyncio.wait_for(run(), 60))
    assert "drydock_structure" in names
    assert not (getattr(result, "isError", None) or getattr(result, "is_error", None))
    payload = json.loads(result.content[0].text)
    assert payload["meta"]["files_walked"] == 2
