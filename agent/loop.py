"""
The agentic loop: sends messages to Claude, branches on stop_reason, runs
tool calls (through the escalation hook, with retry on transient errors),
and feeds results back — until Claude produces a final answer (end_turn).
"""

import asyncio
import json
import os

from agent.hooks import enforce_business_rules
from tools.account_tools import (
    open_credit_card_account,
    close_credit_card_account,
    get_account_status,
)

MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5")
MAX_TOOL_ITERATIONS = 10  # guards against a runaway tool-call loop
MAX_TRANSIENT_RETRIES = 2

# Local tools are plain Python functions we call directly (no MCP involved).
LOCAL_TOOL_FUNCTIONS = {
    "open_credit_card_account": open_credit_card_account,
    "close_credit_card_account": close_credit_card_account,
    "get_account_status": get_account_status,
}

# Tool descriptions given to Claude for tool selection. Written to be
# precise about purpose and boundary conditions, and to disambiguate
# close_credit_card_account from get_account_status (same input shape,
# very different consequences).
LOCAL_TOOL_SCHEMAS = [
    {
        "name": "open_credit_card_account",
        "description": (
            "Open a new credit card account for a customer who has already passed "
            "check_credit_score. Fails if the customer already has an open account. "
            "Requests with requested_limit over $10,000 require manual escalation "
            "review and will not be approved automatically."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {"type": "string", "description": "Unique customer identifier."},
                "requested_limit": {"type": "number", "description": "Requested credit limit in USD."},
            },
            "required": ["customer_id", "requested_limit"],
        },
    },
    {
        "name": "close_credit_card_account",
        "description": (
            "Irreversibly CLOSES an existing, active credit card account. This is a "
            "destructive state change — only call this when the user clearly asks to "
            "close or cancel an account. To only check an account's status without "
            "changing it, use get_account_status instead."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string", "description": "The account to close, e.g. 'ACC-1000'."},
            },
            "required": ["account_id"],
        },
    },
    {
        "name": "get_account_status",
        "description": (
            "READ-ONLY lookup of an existing account's current status (active/closed) "
            "and credit limit. Does not modify the account in any way. Use this for "
            "status questions; use close_credit_card_account only when the user "
            "explicitly wants the account closed."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "account_id": {"type": "string", "description": "The account to look up, e.g. 'ACC-1000'."},
            },
            "required": ["account_id"],
        },
    },
]


async def get_mcp_tool_schemas(mcp_session) -> list[dict]:
    """Fetch tool definitions from the MCP server and convert them to the
    {name, description, input_schema} shape the Claude API expects."""
    result = await mcp_session.list_tools()
    return [
        {"name": t.name, "description": t.description, "input_schema": t.inputSchema}
        for t in result.tools
    ]


async def call_tool_once(tool_name: str, tool_input: dict, mcp_session) -> dict:
    """Execute a tool exactly once, with no retry logic — dispatches to a
    local Python function or, for check_credit_score, the MCP server."""
    if tool_name in LOCAL_TOOL_FUNCTIONS:
        return LOCAL_TOOL_FUNCTIONS[tool_name](**tool_input)

    if tool_name == "check_credit_score":
        result = await mcp_session.call_tool(tool_name, arguments=tool_input)
        return json.loads(result.content[0].text)

    raise ValueError(f"Unknown tool requested: {tool_name}")


async def execute_tool(tool_name: str, tool_input: dict, mcp_session) -> dict:
    """Run one tool call through the escalation hook, then execute it,
    automatically retrying transient errors up to MAX_TRANSIENT_RETRIES times."""
    hook_result = enforce_business_rules(tool_name, tool_input)
    if hook_result is not None:
        return hook_result

    attempt = 0
    while True:
        try:
            result = await call_tool_once(tool_name, tool_input, mcp_session)
        except Exception as exc:
            # An unexpected crash (bad arguments, malformed MCP payload, unknown
            # tool) becomes a structured error like any other, so one bad tool
            # call can't take down the whole session.
            return {
                "status": "error",
                "errorCategory": "transient",
                "isRetryable": False,
                "message": f"{tool_name} failed unexpectedly: {type(exc).__name__}: {exc}",
            }

        is_transient = result.get("errorCategory") == "transient" and result.get("isRetryable")
        if is_transient and attempt < MAX_TRANSIENT_RETRIES:
            attempt += 1
            print(f"[retry] {tool_name} hit a transient error — retry {attempt}/{MAX_TRANSIENT_RETRIES}")
            continue

        return result


async def run_turn(
    client,
    mcp_session,
    tools: list[dict],
    messages: list[dict],
    initial_tool_choice: dict | None = None,
) -> str:
    """Run one user turn to completion: keep calling tools while Claude's
    stop_reason is 'tool_use', and return the final text once it's 'end_turn'.

    `messages` is mutated in place so the caller's conversation history
    stays up to date across turns.

    `initial_tool_choice`, if given, is forced on the FIRST API call of this
    turn only (e.g. {"type": "tool", "name": "check_credit_score"}) — useful
    when the entry point into a flow is known structurally (a "new
    application" button, say) and shouldn't depend on Claude inferring
    intent from phrasing. Every call after the first uses the default
    {"type": "auto"}, so the rest of the turn behaves normally.
    """
    for iteration in range(MAX_TOOL_ITERATIONS):
        create_kwargs = dict(model=MODEL, max_tokens=1024, tools=tools, messages=messages)
        if iteration == 0 and initial_tool_choice is not None:
            create_kwargs["tool_choice"] = initial_tool_choice

        response = await client.messages.create(**create_kwargs)
        print(f"[stop_reason: {response.stop_reason}]")

        if response.stop_reason == "tool_use":
            tool_use_blocks = [block for block in response.content if block.type == "tool_use"]
            print(f"Claude requested: {[b.name for b in tool_use_blocks]}")

            # Multiple tool_use blocks in one turn are independent by
            # construction (Claude only bundles them together when they
            # don't depend on each other), so we run them concurrently.
            results = await asyncio.gather(
                *[execute_tool(b.name, b.input, mcp_session) for b in tool_use_blocks]
            )

            tool_result_blocks = [
                {"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result)}
                for block, result in zip(tool_use_blocks, results)
            ]
            # Appended together: the API rejects a tool_use block that has no
            # matching tool_result, so history must never hold one without the other.
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_result_blocks})
            continue  # loop again with the updated history

        # end_turn (or stop_sequence/max_tokens as edge cases): done.
        messages.append({"role": "assistant", "content": response.content})
        return "".join(block.text for block in response.content if block.type == "text")

    return "Reached the maximum number of tool-call iterations without a final response."
