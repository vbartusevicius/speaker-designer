"""File helpers. Standard library only: scripts/sync_drivers.py loads this without numpy."""
from __future__ import annotations

import uuid
from pathlib import Path


def write_text_atomic(path: Path, text: str) -> None:
    """Readers and crashes see either the old file or the new one, never half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    try:
        tmp.write_text(text)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
