"""Read KEY=VALUE lines from the repository's .env file (local development only; never committed).

Values already in the environment win. Lambda gets its settings from infra/template.yaml instead.
"""
from __future__ import annotations

import os
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[2] / ".env"


def load(path: Path = DEFAULT) -> list[str]:
    """Set variables from `path`; return the names that were set (never the values)."""
    if not path.exists():
        return []
    names = []
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip().removeprefix("export ").strip(), value.strip().strip('"').strip("'")
        if key and value and key not in os.environ:
            os.environ[key] = value
            names.append(key)
    return names
