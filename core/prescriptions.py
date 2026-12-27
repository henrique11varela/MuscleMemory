"""Parse catalogue prescription strings like "3x10-15 per side".

Standard library only: shared by the app and maintenance tools.
"""

from __future__ import annotations

import re

DEFAULT_PRESCRIPTION = {
    "sets": 3,
    "reps_min": 8,
    "reps_max": 12,
    "per_side": False,
}

_PRESCRIPTION_RE = re.compile(
    r"^\s*(\d+)\s*[xX×]\s*(\d+)(?:\s*[-–—]\s*(\d+))?\s*[A-Za-z]*\s*(per\s+side)?\s*$",
    re.IGNORECASE,
)


def parse_prescription(text):
    """Return {sets, reps_min, reps_max, per_side} or None when unparseable."""
    if not isinstance(text, str):
        return None
    match = _PRESCRIPTION_RE.match(text)
    if not match:
        return None
    sets = int(match.group(1))
    reps_min = int(match.group(2))
    reps_max = int(match.group(3) or match.group(2))
    if sets < 1 or reps_min < 1 or reps_max < reps_min:
        return None
    return {
        "sets": sets,
        "reps_min": reps_min,
        "reps_max": reps_max,
        "per_side": bool(match.group(4)),
    }


def default_sets(exercise, goal="hypertrophy"):
    """Expand an exercise's catalogue prescription into target-set dicts."""
    sets_map = (exercise or {}).get("sets") or {}
    parsed = parse_prescription(sets_map.get(goal)) if goal in sets_map else None
    if parsed is None:
        for key in (goal, "hypertrophy", "strength", "endurance"):
            parsed = parse_prescription(sets_map.get(key))
            if parsed:
                break
    if parsed is None:
        parsed = dict(DEFAULT_PRESCRIPTION)
    return [
        {
            "reps_min": parsed["reps_min"],
            "reps_max": parsed["reps_max"],
            "weight": None,
            "per_side": parsed["per_side"],
        }
        for _ in range(parsed["sets"])
    ]
