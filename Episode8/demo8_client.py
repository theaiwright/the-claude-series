"""
Episode 8, Demo 1 (client side): connect to the MCP server and use its tools.

Run this file in VS Code. It starts demo8_server.py as a child process,
asks the server for its list of tools, and calls each tool once.
No API key is needed for this file.
"""

import asyncio
import os
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo8_server.py")


async def main():
    params = StdioServerParameters(command=sys.executable, args=[SERVER_FILE])

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            # Step 1: ask the server what tools it offers.
            listing = await session.list_tools()
            print("TOOLS THE SERVER OFFERS")
            for tool in listing.tools:
                print(f"  name:        {tool.name}")
                print(f"  description: {tool.description.splitlines()[0]}")
                print(f"  inputs:      {list(tool.inputSchema['properties'].keys())}")
            print()

            # Step 2: call each tool with a sample input.
            print("CALLING THE TOOLS")
            result = await session.call_tool("order_status", {"order_id": "A1001"})
            print("  order_status(A1001) ->", result.content[0].text)

            result = await session.call_tool("order_status", {"order_id": "Z9"})
            print("  order_status(Z9)    ->", result.content[0].text)
            print("  is_error flag:", result.isError)

            result = await session.call_tool("return_policy", {"category": "electronics"})
            print("  return_policy(electronics) ->", result.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
