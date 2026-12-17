"""Dropped database controls must not be documented as live ones.

Migration d1e2f3a4b5c6 (#88) dropped CHECK ``gps_requires_consent``; five
documents kept presenting it as an implemented control (#96). A document may
still name the constraint, but only as history: together with the migration
that dropped it.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
SKIP_DIRS = {"node_modules", ".git", "venv", ".venv", "dist", "build", "htmlcov"}

DROPPED_CONSTRAINT = "gps_requires_consent"
REMOVED_BY = "d1e2f3a4b5c6"


def test_removed_constraint_is_history():
    unmarked = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if not name.endswith(".md"):
                continue
            path = Path(dirpath) / name
            text = path.read_text(encoding="utf-8", errors="replace")
            if DROPPED_CONSTRAINT in text and REMOVED_BY not in text:
                unmarked.append(str(path.relative_to(ROOT)))

    assert not unmarked, (
        f"CHECK {DROPPED_CONSTRAINT!r} was dropped by migration {REMOVED_BY}, "
        "these documents still name it without the removal: "
        + ", ".join(unmarked)
    )
