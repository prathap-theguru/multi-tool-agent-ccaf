# Multi-Tool Agent with Escalation Logic — Functional Specification

2026-09-16 · @Someone

## Use Case

A bank customer-service agent, built in **Python** with **Claude Sonnet**, helps a customer open or close a credit card account. Opening an account requires a credit score check, which runs in a real **MCP server** — the agent is an MCP client, not just a wrapper around local functions.

**The four tools:** `check_credit_score` (MCP) verifies eligibility via SSN; `open_credit_card_account` opens an account given a `requested_limit`; `close_credit_card_account` closes an existing account; `get_account_status` looks up an account read-only. The last two are the intentionally similar pair — one is a destructive state change, the other a read-only lookup — disambiguated by precise tool descriptions so Claude picks correctly.

**Agentic loop:** each user turn is sent with full conversation history. While `stop_reason == "tool_use"`, the agent runs every requested tool call — independent concerns in parallel, dependent ones sequentially — then feeds results back and loops. `stop_reason == "end_turn"` ends the loop and returns Claude's synthesized answer. A max-iteration cap guards against runaway loops.

**Structured errors:** every tool failure returns `{errorCategory: transient|validation|permission, isRetryable, message}`. Transient failures (e.g., a simulated credit-bureau timeout) are retried automatically (capped at 2); validation and permission failures are not retried — Claude explains them to the user.

**Escalation hook:** before any tool executes, a Python-level check blocks `open_credit_card_account` requests with `requested_limit` over **$10,000**, returning a `permission` error and printing a console status line. This is enforced in code, so it cannot be bypassed by how Claude phrases the request.

## Flow Diagram

```
1. User types a request                          (main.py)
   ↓
2. Send full history to Claude                    (agent/loop.py)
   ↓
3. Check stop_reason                              (agent/loop.py)
   │
   ├─ "tool_use"
   │    ↓
   │  4. Run escalation hook                       (agent/hooks.py)
   │    ↓
   │  5. Execute the requested tool:
   │       - open/close/status → local function     (tools/account_tools.py)
   │       - credit check → call over MCP           (mcp_server/credit_score_server.py)
   │    ↓
   │  6. Retry if transient error (up to 2x)        (agent/loop.py)
   │    ↓
   │  7. Append tool result to history              (agent/loop.py)
   │    ↓
   │    ↻ back to step 2 (loop continues)
   │
   └─ "end_turn"
        ↓
      8. Show final synthesized answer              (main.py)
        ↓
      9. Wait for next user message → back to step 1
```

## Test Cases Mapped to CCAF Domains

| Test Case | What It Validates | Domain(s) |
| --- | --- | --- |
| Parallel concerns: check account status + credit score in one message (test #10) | Parallel `tool_use` handling; independent tool calls executed together and synthesized into one response | Domain 1 (Orchestration), Domain 2 (Tool Integration) |
| Sequential concerns: close an account, then open a new one (test #11) | Ordered tool execution for dependent operations, not parallelized | Domain 1 (Orchestration) |
| Mixed error outcome: status check on a nonexistent account + a valid account opening (test #12) | Structured `validation` error explained to the user while the other concern still succeeds; partial-success synthesis | Domain 2 (Tool Integration), Domain 5 (Context Management & Reliability) |
| Invalid SSN (< 9 digits) passed to `check_credit_score` (test #8) | Boundary-condition handling; `validation` error, not retryable | Domain 2 (Tool Integration), Domain 5 (Reliability) |
| Opening a second account for a customer who already has one (test #2) | Boundary-condition handling; `validation` error, not retryable | Domain 2 (Tool Integration) |
| Status check on an account that doesn't exist (test #7) | Boundary-condition handling; `validation` error, not retryable | Domain 2 (Tool Integration) |
| Simulated credit-bureau timeout (test #9, random ~5% chance per attempt) | `transient` error triggers automatic retry (capped at 2); on rare bad luck all 3 attempts can still fail, and the agent explains the timeout to the user instead | Domain 5 (Context Management & Reliability) |
| `open_credit_card_account` with `requested_limit` > $10,000 (test #4) | Programmatic escalation hook blocks execution before the tool runs; non-bypassable business rule enforcement | Domain 1 (Orchestration), Domain 2 (Tool Integration) |
| `close_credit_card_account` vs. `get_account_status` on the same account (tests #3, #5, #6) | Tool-selection disambiguation between two similarly-shaped tools via precise descriptions | Domain 2 (Tool Integration) |

## Test Cases

Run in order (in-memory state persists only within one `python main.py` session).

## 1. Boundary conditions

| # | Input |
|---|---|
| 1 | Open a credit card account for customer CUST-1 with a $5,000 limit.
| 2 | Open a credit card account for customer CUST-2 with a $15,000 limit.
| 3 | Close account ACC-1000.
| 4 | Close account ACC-1000 again.
| 5 | Check my credit score. My SSN is 123.
| 6 | Check my credit score. My SSN is 111-22-3333.

## 2. Multi-concern scenarios

| # | Input | Validates |
|---|---|---|
| 10 | Check the status of account ACC-1000, and also check my credit score using SSN 111-22-3333. | Parallel tool_use handling
| 11 | Close my account ACC-1000, and then open a new one for customer CUST-3 with a $4,000 limit. | Sequential, dependent tool calls