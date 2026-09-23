"""
MCP server exposing a single tool: check_credit_score.

Why this lives in its own MCP server (instead of a plain Python function):
the exercise requires the credit check to run as a real MCP tool, so the
agent talks to it over the Model Context Protocol rather than calling a
local function directly.

Run standalone for testing with:
    mcp dev mcp_server/credit_score_server.py
"""

import random
import sys
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("credit-score-server")


@mcp.tool()
def check_credit_score(ssn: str) -> dict:
    """Run a credit bureau check for a customer applying for a new credit card.

    Must be called BEFORE open_credit_card_account — the account opening
    tool requires a passing credit score check first.

    Args:
        ssn: Customer's Social Security Number (digits, with or without dashes).

    Returns on success:
        {"status": "ok", "credit_score": int, "qualified": bool}

    Returns on failure:
        {"status": "error", "errorCategory": "validation" | "transient",
         "isRetryable": bool, "message": str}
        - "validation" (isRetryable=False): ssn has fewer than 9 digits.
        - "transient" (isRetryable=True): simulated bureau timeout — safe to retry.
    """
    digits = "".join(ch for ch in ssn if ch.isdigit())

    if len(digits) < 9:
        return {
            "status": "error",
            "errorCategory": "validation",
            "isRetryable": False,
            "message": f"SSN must have at least 9 digits; received {len(digits)}.",
        }

    # ~5% simulated bureau timeout.
    # Kept isolated to this one tool so it doesn't add complexity elsewhere.
    if random.random() < 0.05:
        return {
            "status": "error",
            "errorCategory": "transient",
            "isRetryable": True,
            "message": "Credit bureau service timed out. This is safe to retry.",
        }

    # Deterministic "score" derived from the SSN so the same customer gets
    # the same result across calls (easier to reason about while testing).
    score = 300 + (int(digits) % 551)  # range: 300-850
    return {
        "status": "ok",
        "credit_score": score,
        "qualified": score >= 620,
    }


if __name__ == "__main__":
    # stdout is reserved for the MCP protocol messages — never print() here.
    print("Starting credit-score MCP server (stdio transport)...", file=sys.stderr)
    mcp.run(transport="stdio")
