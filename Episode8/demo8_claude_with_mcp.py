"""
Episode 8, Demo 2: Claude uses the tools from an MCP server.

Flow:
  1. Start the MCP server (demo8_server.py) and ask it for its tools.
  2. Convert each MCP tool into the format the Claude API expects.
  3. Send the customer question and the tools to Claude.
  4. When Claude asks for a tool, send the request to the MCP server.
  5. Send the server's answer back to Claude, and repeat until Claude answers.

You need an API key. On a Mac, set it in the terminal first:
  export ANTHROPIC_API_KEY=your_key_here
Do not write the key into this file.
"""

import asyncio
import sys

import anthropic
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

SERVER_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo8_server.py")
MODEL = "claude-haiku-4-5"
MAX_STEPS = 5  # a safety limit, so the loop cannot run forever

QUESTIONS = [
    "Where is my order A1001?",
    "Can I return electronics I bought last week?",
]


def mcp_tools_to_claude(mcp_tools):
    """Convert MCP tool definitions into the Claude API tool format."""
    return [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": tool.inputSchema,
        }
        for tool in mcp_tools
    ]


async def run_agent(claude, session, tools, question):
    """Let Claude answer one question, using MCP tools when it asks for them."""
    messages = [{"role": "user", "content": question}]

    for step in range(MAX_STEPS):
        response = claude.messages.create(
            model=MODEL,
            max_tokens=1024,
            tools=tools,
            messages=messages,
        )

        if response.stop_reason != "tool_use":
            # Claude gave a final answer. Return its text.
            return "".join(block.text for block in response.content if block.type == "text")

        # Keep Claude's request in the conversation, then answer each tool request.
        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            print(f"    step {step + 1}: Claude asks for {block.name} with {block.input}")
            mcp_result = await session.call_tool(block.name, block.input)
            results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": mcp_result.content[0].text,
                "is_error": bool(mcp_result.isError),
            })
        messages.append({"role": "user", "content": results})

    return "Stopped: the step limit was reached before Claude gave an answer."


async def main():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Set ANTHROPIC_API_KEY first. See the note at the top of this file.")
        sys.exit(1)

    claude = anthropic.Anthropic()
    params = StdioServerParameters(command=sys.executable, args=[SERVER_FILE])

    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            listing = await session.list_tools()
            tools = mcp_tools_to_claude(listing.tools)

            for question in QUESTIONS:
                print(f"QUESTION: {question}")
                answer = await run_agent(claude, session, tools, question)
                print(f"  ANSWER: {answer}\n")


if __name__ == "__main__":
    asyncio.run(main())
