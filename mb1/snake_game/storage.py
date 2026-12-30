"""Persistent JSON high score storage for the Snake Game."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile

DEFAULT_HIGH_SCORE_PATH = Path(__file__).resolve().parent / "high_score.json"


def _is_valid_score(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def load_high_score(path: Path | str = DEFAULT_HIGH_SCORE_PATH) -> int:
    """Load the saved high score, returning 0 if missing or invalid."""
    target = Path(path)
    try:
        raw = target.read_text(encoding="utf-8")
    except OSError:
        return 0

    try:
        data = json.loads(raw)
    except (ValueError, TypeError):
        return 0

    if not isinstance(data, dict):
        return 0

    score = data.get("high_score")
    if not _is_valid_score(score):
        return 0
    return int(score)


def save_high_score(score: int, path: Path | str = DEFAULT_HIGH_SCORE_PATH) -> bool:
    """Persist ``score`` if it is higher than the stored high score.

    Returns True on success, or False (after warning to stderr) on I/O errors.
    """
    if not _is_valid_score(score):
        raise ValueError("score must be a non-negative integer")

    target = Path(path)
    current = load_high_score(target)
    best = max(current, score)

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"high_score": best}, indent=2) + "\n"
        fd, temp_name = tempfile.mkstemp(dir=target.parent, prefix=".high_score_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
                tmp_file.write(payload)
            os.replace(temp_name, target)
        except Exception:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise
    except OSError as exc:
        print(f"Warning: could not save high score to {target}: {exc}", file=sys.stderr)
        return False

    return True
