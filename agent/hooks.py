"""
Programmatic business-rule hook.

This runs in Python, before any tool actually executes — it is NOT a
suggestion left to Claude's judgment. Even if Claude phrases or retries a
request differently, this check re-runs every time and cannot be bypassed.
"""

ESCALATION_THRESHOLD = 10_000


def enforce_business_rules(tool_name: str, tool_input: dict) -> dict | None:
    """Check a requested tool call against business rules before it runs.

    Args:
        tool_name: Name of the tool Claude wants to call.
        tool_input: The arguments Claude wants to call it with.

    Returns:
        None if no rule is triggered (safe to execute the tool normally).
        A structured "permission" error dict if the call is blocked.
    """
    if tool_name == "open_credit_card_account":
        requested_limit = tool_input.get("requested_limit", 0)
        if requested_limit > ESCALATION_THRESHOLD:
            print(
                f"ESCALATION: open_credit_card_account blocked — "
                f"requested_limit={requested_limit} exceeds ${ESCALATION_THRESHOLD:,} threshold"
            )
            return {
                "status": "error",
                "errorCategory": "permission",
                "isRetryable": False,
                "message": (
                    f"Requested credit limit (${requested_limit:,.0f}) exceeds the "
                    f"${ESCALATION_THRESHOLD:,} threshold and requires manual approval. "
                    "This request has been routed to escalation review."
                ),
            }

    return None
