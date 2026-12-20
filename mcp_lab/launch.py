"""Helpers to launch the servers of THIS repository (repo-only; the notebook has its own launcher)."""
import sys
from pathlib import Path
from typing import Optional

from mcp_lab.client_raw import minimal_env
from mcp_lab.host import ServerConfig

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def raw_server_config(name: str = "sandbox", sandbox: Optional[str] = None, legacy_only: bool = False) -> ServerConfig:
    command = [sys.executable, "-m", "mcp_lab.server_raw"] + (["--legacy-only"] if legacy_only else [])
    extra = {"PYTHONPATH": str(PROJECT_ROOT)}
    if sandbox:
        extra["MCP_LAB_SANDBOX"] = str(sandbox)
    return ServerConfig(name=name, command=command, env=minimal_env(extra), cwd=str(PROJECT_ROOT))
