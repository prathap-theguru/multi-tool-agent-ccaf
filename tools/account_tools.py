"""
Local (non-MCP) tools for account management.

An in-memory dict stands in for a real accounts database — good enough for
this exercise, and easy to inspect while testing. Keyed by customer_id.
"""

# customer_id -> {"account_id": str, "status": "active" | "closed", "limit": int}
_accounts: dict[str, dict] = {}

_next_account_number = 1000


def open_credit_card_account(customer_id: str, requested_limit: float) -> dict:
    """Open a new credit card account for a customer.

    Assumes the caller has already run check_credit_score and confirmed the
    customer qualifies — this tool does not re-check credit score itself.
    The $10,000 requested_limit escalation rule is enforced by the
    programmatic hook BEFORE this function is called, not here.

    Args:
        customer_id: Unique identifier for the customer.
        requested_limit: The credit limit being requested for the new account.

    Returns on success:
        {"status": "ok", "account_id": str, "limit": float}

    Returns on failure:
        {"status": "error", "errorCategory": "validation", "isRetryable": False,
         "message": str}
        - Customer already has an open (active) account.
    """
    global _next_account_number

    existing = _accounts.get(customer_id)
    if existing and existing["status"] == "active":
        return {
            "status": "error",
            "errorCategory": "validation",
            "isRetryable": False,
            "message": f"Customer {customer_id} already has an open account "
                       f"({existing['account_id']}). Close it before opening a new one.",
        }

    account_id = f"ACC-{_next_account_number}"
    _next_account_number += 1

    _accounts[customer_id] = {
        "account_id": account_id,
        "status": "active",
        "limit": requested_limit,
    }

    return {
        "status": "ok",
        "account_id": account_id,
        "limit": requested_limit,
    }


def _find_by_account_id(account_id: str) -> dict | None:
    """Look up an account record by its account_id (the dict is keyed by customer_id)."""
    for record in _accounts.values():
        if record["account_id"] == account_id:
            return record
    return None


def close_credit_card_account(account_id: str) -> dict:
    """Close an existing, active credit card account.

    This is a destructive, irreversible state change — only call it when the
    user clearly asks to close/cancel the account. For a read-only check,
    use get_account_status instead.

    Args:
        account_id: The account to close, e.g. "ACC-1000".

    Returns on success:
        {"status": "ok", "account_id": str, "closed": True}

    Returns on failure:
        {"status": "error", "errorCategory": "validation", "isRetryable": False,
         "message": str}
        - Account does not exist, or is already closed.
    """
    record = _find_by_account_id(account_id)

    if record is None:
        return {
            "status": "error",
            "errorCategory": "validation",
            "isRetryable": False,
            "message": f"Account {account_id} does not exist.",
        }

    if record["status"] == "closed":
        return {
            "status": "error",
            "errorCategory": "validation",
            "isRetryable": False,
            "message": f"Account {account_id} is already closed.",
        }

    record["status"] = "closed"
    return {"status": "ok", "account_id": account_id, "closed": True}


def get_account_status(account_id: str) -> dict:
    """Look up the current status of an existing account. Read-only — does
    not modify the account. Use close_credit_card_account to actually close one.

    Args:
        account_id: The account to look up, e.g. "ACC-1000".

    Returns on success:
        {"status": "ok", "account_id": str, "account_status": "active" | "closed",
         "limit": float}

    Returns on failure:
        {"status": "error", "errorCategory": "validation", "isRetryable": False,
         "message": str}
        - Account does not exist.
    """
    record = _find_by_account_id(account_id)

    if record is None:
        return {
            "status": "error",
            "errorCategory": "validation",
            "isRetryable": False,
            "message": f"Account {account_id} does not exist.",
        }

    return {
        "status": "ok",
        "account_id": account_id,
        "account_status": record["status"],
        "limit": record["limit"],
    }
