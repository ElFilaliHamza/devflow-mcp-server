"""Migration tests: devflow_mcp.server runs on standalone FastMCP 4.x.

Pins the wiring that changed in the fastmcp migration:
- `mcp` is a standalone FastMCP 4.x instance named "DevFlow" (no host/port
  constructor kwargs — those move to `run()`).
- `main()` reads DEVFLOW_HOST / DEVFLOW_PORT and passes them to
  `mcp.run(transport="http", ...)`.
- The server is usable through an in-memory FastMCP client.
"""

import asyncio

import pytest
from fastmcp import Client, FastMCP

from devflow_mcp import server
from devflow_mcp.config_store import load_config


def test_mcp_is_standalone_fastmcp_named_devflow():
    assert isinstance(server.mcp, FastMCP)
    assert server.mcp.name == "DevFlow"


def test_main_passes_devflow_host_port_to_run(monkeypatch):
    captured = {}

    def fake_run(transport, host, port):
        captured.update(transport=transport, host=host, port=port)

    monkeypatch.setattr(server.mcp, "run", fake_run)
    monkeypatch.setenv("DEVFLOW_HOST", "0.0.0.0")
    monkeypatch.setenv("DEVFLOW_PORT", "9099")

    server.main()

    assert captured == {"transport": "http", "host": "0.0.0.0", "port": 9099}


def test_main_defaults_to_localhost_8080(monkeypatch):
    captured = {}

    def fake_run(transport, host, port):
        captured.update(transport=transport, host=host, port=port)

    monkeypatch.setattr(server.mcp, "run", fake_run)
    monkeypatch.delenv("DEVFLOW_HOST", raising=False)
    monkeypatch.delenv("DEVFLOW_PORT", raising=False)

    server.main()

    assert captured == {"transport": "http", "host": "127.0.0.1", "port": 8080}


def test_in_memory_client_lists_all_tools():
    async def go():
        async with Client(server.mcp) as client:
            tools = await client.list_tools()
            return sorted(t.name for t in tools)

    names = asyncio.run(go())

    assert len(names) == 16
    for expected in (
        "project_onboard",
        "project_list",
        "project_set_current",
        "client_add",
        "client_list",
        "client_set_styleguide",
        "client_get_styleguide",
        "standards_check",
        "kb_save_snippet",
        "kb_search_snippets",
        "kb_save_insight",
        "kb_list_insights",
        "runbook_add",
        "runbook_list",
        "runbook_run",
        "runbook_status",
    ):
        assert expected in names


def test_in_memory_client_call_tool(tmp_data_dir):
    async def go():
        async with Client(server.mcp) as client:
            return await client.call_tool(
                "client_add",
                {"name": "acme-corp", "website": "acme.example", "notes": "friendly"},
            )

    result = asyncio.run(go())

    assert "Registered client 'acme-corp'" in result.content[0].text
    cfg = load_config()
    assert "acme-corp" in cfg["clients"]
    assert cfg["clients"]["acme-corp"]["website"] == "acme.example"


def test_tool_decorators_return_plain_functions():
    # FastMCP 4 decorators return the original function, so existing tests
    # that call tools directly keep working.
    assert callable(server.client_add)
    assert server.client_add.__name__ == "client_add"
