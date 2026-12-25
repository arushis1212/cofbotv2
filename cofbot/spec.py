"""Read-only access to spec/machine.json."""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SPEC_PATH = ROOT / "spec" / "machine.json"
RESULTS = ROOT / "results"


def _freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(v) for v in value)
    return value


@lru_cache(maxsize=1)
def load_spec() -> Mapping[str, Any]:
    """Return the machine spec as a nested read-only mapping."""
    return _freeze(json.loads(SPEC_PATH.read_text()))


def save_result(name: str, payload: Mapping[str, Any]) -> Path:
    """Write a simulation result as stable, diff-friendly JSON."""
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return path
