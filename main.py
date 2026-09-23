"""
REPL entry point for the multi-tool banking agent.

Connects to the credit-score MCP server once, then loops reading user
input and running it through the agentic loop — conversation history
persists across turns for the lifetime of this process.

Run with:
    python main.py
"""

import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv
from anthropic import AsyncAnthropic
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from agent.loop import run_turn, get_mcp_tool_schemas, LOCAL_TOOL_SCHEMAS

load_dotenv()

SERVER_SCRIPT = Path(__file__).parent / "mcp_server" / "credit_score_server.py"


async def main():
    client = AsyncAnthropic()
    server_params = StdioServerParameters(command=sys.executable, args=[str(SERVER_SCRIPT)])

    print("Connecting to the credit-score MCP server...")
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as mcp_session:
            await mcp_session.initialize()

            tools = LOCAL_TOOL_SCHEMAS + await get_mcp_tool_schemas(mcp_session)
            print(f"Ready. Loaded tools: {[t['name'] for t in tools]}")
            print("Type your request, or 'exit' to quit.\n")

            messages = []  # persists across turns for this whole session

            while True:
                user_input = input("You: ").strip()
                if user_input.lower() in {"exit", "quit"}:
                    break
                if not user_input:
                    continue

                # "new application" is a stand-in for a structural entry point
                # (e.g. a "Start New Application" button) where the flow's
                # first step is known in advance — so we force it with
                # tool_choice instead of leaving it to the model to infer
                # from phrasing. See agent/loop.py's run_turn for how the
                # forced choice is scoped to only the first API call.
                initial_tool_choice = None
                if "new application" in user_input.lower():
                    initial_tool_choice = {"type": "tool", "name": "check_credit_score"}
                    print("[tool_choice] Forcing check_credit_score on the first response.")

                messages.append({"role": "user", "content": user_input})
                try:
                    final_text = await run_turn(
                        client, mcp_session, tools, messages, initial_tool_choice
                    )
                except Exception as exc:
                    # Drop the turn that failed so the session can continue with
                    # a clean history instead of exiting and losing all state.
                    messages.pop()
                    print(f"\nTurn failed ({type(exc).__name__}: {exc}). Try again.\n")
                    continue
                print(f"\nAgent: {final_text}\n")


if __name__ == "__main__":
    asyncio.run(main())
