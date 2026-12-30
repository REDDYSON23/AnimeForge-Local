"""Real MCP stdio protocol smoke test: safe, read-only, no GPU or external calls."""
import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT=Path(__file__).resolve().parents[1]

async def main():
    params=StdioServerParameters(command=sys.executable,args=[str(ROOT/"mcp_server.py")],cwd=str(ROOT))
    async with stdio_client(params) as (reader,writer):
        async with ClientSession(reader,writer) as session:
            await session.initialize()
            response=await session.list_tools()
            names={t.name for t in response.tools}
            assert {"studio_status","list_assets","render_clip","job_status","export_project"}<=names
            status=await session.call_tool("studio_status",{})
            assert not status.isError
            assert status.structuredContent["render_enabled"] is False
            assert status.structuredContent["offline_engine"] is True, "Set DEPLOYMENT_MODE=local in .env."
            print("MCP connection OK —",len(names),"tools discovered; read-only mode.")
            print("Ready for an authorized Secure MCP Tunnel.")

if __name__=="__main__":
    asyncio.run(main())
