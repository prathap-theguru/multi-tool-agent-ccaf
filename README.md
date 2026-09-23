# Multi-Tool Agent with Escalation Logic

## Overview

This project is a banking customer-service agent, built in Python on Claude Sonnet through the Anthropic API. It helps a customer open, close, or check the status of a credit card account, with eligibility checked live through a real MCP (Model Context Protocol) server rather than a mocked or hardcoded check.

The agent is designed less as a finished product and more as a demonstration of how well an agent handles the fundamentals of tool use in a real-world, multi-step workflow. It covers the following capabilities:

- **Parallel tool calls** — When a customer's request touches independent concerns, like checking an account's status and their credit score in the same message, the agent runs both tool calls together instead of one at a time, then combines the results into a single response.

- **Sequential, dependent tool calls** — When one action depends on another, such as closing an existing account before opening a new one, the agent runs the tool calls in the correct order rather than in parallel.

- **Tool disambiguation** — The agent can tell apart two similarly-shaped tools, such as closing an account (a destructive action) versus simply checking its status (a read-only lookup), and picks the right one based on the request.

- **Error handling and retries** — Tool failures are returned as structured errors. Temporary failures, like a simulated credit-bureau timeout, are retried automatically, while genuine errors (invalid input, permission issues) are explained clearly to the user instead of being retried.

- **Business rule enforcement** — Hard business rules, like blocking any credit limit request over $10,000, are enforced directly in code before a tool runs. This means the rule can't be bypassed no matter how the request is phrased to the agent.

## Getting Started

1. Create a `.env` file in this folder containing your Anthropic API key:
   ```
   ANTHROPIC_API_KEY=your-key-here
   ```
2. Run the launcher script:
   ```
   ./run.sh
   ```
   On first run, this sets up a Python virtual environment and installs dependencies automatically. On later runs, it starts the agent directly.
3. Once running, interact with the agent in the terminal as if you were a customer — for example, asking to open an account, close one, or check a credit score.

## Use Case and Test Cases

The full use case description, architecture flow, and the complete set of test cases (mapped to the specific behaviors they validate) are documented in [Multi-Tool-Agent-Functional-Specification.md](Multi-Tool-Agent-Functional-Specification.md). Refer to that file for the exact prompts to try and what each one is meant to demonstrate.
