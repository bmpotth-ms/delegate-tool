"""Cursor state persistence — tracks the last-processed chat message per executive.

The state is stored as a JSON file in STATE_DIR. The interface is kept simple
so it can be swapped for Azure Table Storage or Cosmos DB in a future iteration.
"""

import json
import os
from dataclasses import dataclass, asdict
from pathlib import Path


@dataclass
class CursorState:
    """Tracks where we left off for a given executive's chat feed."""
    executive_upn: str
    last_message_id: str | None = None
    last_created_datetime: str | None = None  # ISO-8601 UTC string


class JsonStateStore:
    """Read/write cursor state from a JSON file in state_dir."""

    def __init__(self, state_dir: str):
        self._dir = Path(state_dir)
        self._dir.mkdir(parents=True, exist_ok=True)

    def _path(self, executive_upn: str) -> Path:
        safe = executive_upn.replace("@", "_at_").replace(".", "_")
        return self._dir / f"cursor_{safe}.json"

    def load(self, executive_upn: str) -> CursorState:
        path = self._path(executive_upn)
        if path.exists():
            with path.open() as f:
                data = json.load(f)
            return CursorState(**data)
        return CursorState(executive_upn=executive_upn)

    def save(self, state: CursorState) -> None:
        path = self._path(state.executive_upn)
        with path.open("w") as f:
            json.dump(asdict(state), f, indent=2)