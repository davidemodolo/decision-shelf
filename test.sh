#!/usr/bin/env sh
# Runs the test suite in a throwaway container: no GPU, models or local venv needed.
set -e
cd "$(dirname "$0")"
docker run --rm -v "$PWD":/app -w /app python:3.12-slim sh -c \
  "pip install -q pytest rapidfuzz numpy fastapi httpx >/dev/null 2>&1 && python -m pytest -q -p no:cacheprovider $*"
