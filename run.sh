#!/usr/bin/env bash
# Starts the local app: microphone -> live drafts -> SQLite.
set -euo pipefail
cd "$(dirname "$0")"
exec .venv/bin/python -m collection serve "$@"
