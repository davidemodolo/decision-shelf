#!/usr/bin/env sh
# Runs the test suite in a throwaway container (no GPU, models or local venv needed); arguments go to pytest.
# The repository is mounted read-only and the container runs as you, so it leaves no files behind.
set -e
cd "$(dirname "$0")"
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$PWD":/app:ro -w /app python:3.12-slim sh -c \
  'pip install -q --user --disable-pip-version-check --no-warn-script-location -c requirements.lock pytest httpx2 rapidfuzz numpy fastapi &&
   python -m pytest -q -p no:cacheprovider "$@"' pytest "$@"
