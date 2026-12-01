"""HTTP-level auth tests. These spawn the real server as a subprocess because
`DEVFLOW_AUTH_TOKEN` is read at import time, and in-memory clients bypass HTTP
auth entirely."""

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastmcp import Client

REPO_ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def devflow_server(tmp_path, request):
    """Start the server subprocess on a free port.

    Parametrize with indirect: request.param is the token string, or None for
    local (no-auth) mode.
    """
    token = request.param
    port = _free_port()
    env = dict(os.environ)
    env.update({
        "DEVFLOW_HOST": "127.0.0.1",
        "DEVFLOW_PORT": str(port),
        "DEVFLOW_HOME": str(tmp_path),
        "DEVFLOW_AUTH_TOKEN": token or "",
    })
    proc = subprocess.Popen(
        [sys.executable, "-m", "devflow_mcp"],
        cwd=REPO_ROOT, env=env,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    url = f"http://127.0.0.1:{port}/mcp"
    try:
        deadline = time.time() + 20
        while time.time() < deadline:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                    break
            except OSError:
                if proc.poll() is not None:
                    raise RuntimeError(f"server died: {proc.stderr.read().decode()}")
                time.sleep(0.25)
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)


@pytest.mark.parametrize("devflow_server", ["test-token-123"], indirect=True)
def test_no_token_is_rejected_401(devflow_server):
    response = httpx.post(devflow_server, json={"jsonrpc": "2.0", "id": 1})
    assert response.status_code == 401


@pytest.mark.parametrize("devflow_server", ["test-token-123"], indirect=True)
async def test_with_token_lists_16_tools(devflow_server):
    async with Client(devflow_server, auth="test-token-123") as client:
        tools = await client.list_tools()
    assert len(tools) == 16


@pytest.mark.parametrize("devflow_server", ["test-token-123"], indirect=True)
async def test_wrong_token_is_rejected(devflow_server):
    with pytest.raises(Exception):
        async with Client(devflow_server, auth="wrong-token") as client:
            await client.list_tools()


@pytest.mark.parametrize("devflow_server", [None], indirect=True)
async def test_local_mode_connects_without_auth(devflow_server):
    async with Client(devflow_server) as client:
        tools = await client.list_tools()
    assert len(tools) == 16
