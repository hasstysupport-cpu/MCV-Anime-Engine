import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

@unittest.skipUnless(importlib.util.find_spec("mcp"),"optional official MCP SDK not installed")
class MCPProtocolTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_stdio_session(self):
        from mcp import ClientSession,StdioServerParameters
        from mcp.client.stdio import stdio_client
        with tempfile.TemporaryDirectory() as temp:
            params=StdioServerParameters(command=sys.executable,args=["-m","studio.mcp_server"],env={**os.environ,"MCV_PROJECTS_ROOT":temp,"MCV_ALLOW_GPU":"0","MCV_ALLOW_LOCAL_MODELS":"0"})
            async with stdio_client(params) as (read,write):
                async with ClientSession(read,write) as session:
                    await session.initialize()
                    tools=await session.list_tools()
                    names={x.name for x in tools.tools}
                    self.assertTrue({"list_styles","write_plan","run_stage","preflight","accept_clip"}<=names)
                    result=await session.call_tool("list_styles",{})
                    self.assertFalse(result.isError)
                    self.assertIn("Midnight Ink",str(result))
                    plan=json.loads(Path("examples/studio/project.json").read_text())
                    result=await session.call_tool("write_plan",{"project":"Pilot","plan":plan})
                    self.assertFalse(result.isError)
                    result=await session.call_tool("preflight",{"project":"Pilot"})
                    self.assertFalse(result.isError)
                    result=await session.call_tool("run_stage",{"project":"Pilot","stage":"screenplay"})
                    self.assertFalse(result.isError)
                    self.assertTrue((Path(temp)/"Pilot/preproduction/screenplay.md").is_file())
                    result=await session.call_tool("run_stage",{"project":"Pilot","stage":"design"})
                    self.assertTrue(result.isError)
                    result=await session.call_tool("write_plan",{"project":"../outside","plan":plan})
                    self.assertTrue(result.isError)
