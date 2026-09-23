#!/usr/bin/env bash
# One-command launcher: sets up the virtual environment on first run,
# then starts the banking agent.   Usage:  ./run.sh
set -euo pipefail

cd "$(dirname "$0")"

# 1. Make sure the API key is available (from .env or the environment).
if [ ! -f .env ] && [ -z "${ANTHROPIC_API_KEY:-}" ]; then
    echo "No API key found. Create a file named .env in this folder containing:"
    echo "    ANTHROPIC_API_KEY=your-key-here"
    exit 1
fi

# 2. Create the virtual environment on first run (needs Python 3.10 or newer).
if [ ! -x .venv/bin/python ]; then
    PYTHON=""
    for candidate in python3.13 python3.12 python3.11 python3.10; do
        if command -v "$candidate" >/dev/null 2>&1; then
            PYTHON="$candidate"
            break
        fi
    done
    if [ -z "$PYTHON" ]; then
        echo "Python 3.10 or newer is required but was not found."
        echo "Install one (e.g. 'brew install python@3.11') and run ./run.sh again."
        exit 1
    fi
    echo "Creating virtual environment with $PYTHON ..."
    "$PYTHON" -m venv .venv
fi

# 3. Install dependencies (quick no-op if they are already installed).
.venv/bin/python -m pip install --quiet -r requirements.txt

# 4. Launch the agent.
exec .venv/bin/python main.py
