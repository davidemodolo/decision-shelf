"""Minimal .env loader, run on package import so every entry point sees the same configuration."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_ENV_FILE = ROOT / ".env"


def load_env(path: Path | None = None) -> dict[str, str]:
    """Read KEY=VALUE pairs into os.environ without overriding real env vars."""
    path = path or _ENV_FILE
    loaded: dict[str, str] = {}
    if not path.exists():
        return loaded
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        if key.startswith("export "):
            key = key[len("export "):].strip()
        value = value.strip().strip('"').strip("'")
        loaded[key] = value
        os.environ.setdefault(key, value)
    return loaded


def data_paths() -> Path:
    """Folder for the database, catalogue and exports (``./data``, ``/data`` in Docker)."""
    data = Path(os.environ.get("COLLECTION_DATA") or ROOT / "data")
    data.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("COLLECTION_DB", str(data / "collection.db"))
    os.environ.setdefault("COLLECTION_CATALOG", str(data / "catalog.db"))
    return data


load_env()
DATA_DIR = data_paths()
