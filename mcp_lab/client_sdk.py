"""A client written with the OFFICIAL MCP Python SDK (v2).

    pip install "mcp[cli]"
    python -m mcp_lab.client_sdk                   # talks to mcp_lab/server_sdk.py (launched as a subprocess)
    python -m mcp_lab.client_sdk --reference-time  # talks to an official REFERENCE server: `uvx mcp-server-time`

`Client(StdioServerParameters(...))` launches the server, negotiates the protocol version automatically
(it probes for the modern protocol and falls back to the classic handshake for older servers),
and closes everything when the `async with` block ends.
"""
import argparse
import json
import sys
import tempfile
import shutil
from pathlib import Path

import anyio
from mcp import Client, MCPError, StdioServerParameters
from mcp.types import TextContent, TextResourceContents

ROOT = Path(__file__).resolve().parent.parent


def text_of(result) -> str:
    return " ".join(block.text for block in result.content if isinstance(block, TextContent))


async def explore(client: Client) -> None:
    print("server_info     :", client.server_info)
    print("protocol_version:", client.protocol_version)
    print("capabilities    :", client.server_capabilities)
    print("instructions    :", client.instructions)

    print("\n== tools ==")
    for tool in (await client.list_tools()).tools:
        print(f"- {tool.name:<14} {tool.title or '':<18} {tool.description}")

    print("\n== resources ==")
    for resource in (await client.list_resources()).resources:
        print("-", resource.uri)
    for template in (await client.list_resource_templates()).resource_templates:
        print("- template", template.uri_template)

    print("\n== prompts ==")
    for prompt in (await client.list_prompts()).prompts:
        print("-", prompt.name, [a.name for a in (prompt.arguments or [])])


async def run_sandbox_demo() -> None:
    sandbox = Path(tempfile.mkdtemp(prefix="mcp_lab_sdk_"))
    shutil.copytree(ROOT / "sandbox" / "docs", sandbox / "docs")
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "mcp_lab.server_sdk"],
        env={"PYTHONPATH": str(ROOT), "MCP_LAB_SANDBOX": str(sandbox)},   # the child does NOT inherit your environment
    )
    try:
        async with Client(params) as client:
            await explore(client)

            print("\n== tool calls ==")
            for name, args in [("calculator", {"expression": "12*(3+4)"}),
                               ("search_docs", {"query": "vacation days per year"}),
                               ("add_note", {"text": "Design review on Friday"}),
                               ("calculator", {"expression": "1/0"})]:
                result = await client.call_tool(name, args)
                print(f"{name} {json.dumps(args)}\n   is_error={result.is_error} structured={result.structured_content} text={text_of(result)!r}")

            print("\n== read a resource / get a prompt ==")
            doc = await client.read_resource("docs://handbook.md")
            for contents in doc.contents:
                if isinstance(contents, TextResourceContents):
                    print(contents.text.splitlines()[0])
            prompt = await client.get_prompt("explain_concept", {"concept": "MCP resources"})
            print(prompt.messages[0].role, prompt.messages[0].content)

            try:
                await client.read_resource("docs://../secret.md")
            except MCPError as exc:
                print("\npath traversal rejected:", exc)
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)


async def run_reference_time_demo() -> None:
    """Connect to an official reference server (needs `uv`: https://docs.astral.sh/uv/)."""
    params = StdioServerParameters(command="uvx", args=["mcp-server-time"])
    async with Client(params) as client:
        await explore(client)
        names = [t.name for t in (await client.list_tools()).tools]
        if "get_current_time" in names:       # discovered, not assumed: check the tool list first
            result = await client.call_tool("get_current_time", {"timezone": "UTC"})
            print("\nget_current_time ->", text_of(result), result.structured_content)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference-time", action="store_true", help="use the official `mcp-server-time` reference server")
    args = parser.parse_args()
    anyio.run(run_reference_time_demo if args.reference_time else run_sandbox_demo)


if __name__ == "__main__":
    main()
