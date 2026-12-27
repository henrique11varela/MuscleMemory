"""Pure training calculators: plate math and 1RM estimates."""

from __future__ import annotations

DEFAULT_PLATES = (25.0, 20.0, 15.0, 10.0, 5.0, 2.5, 1.25)


def plate_math(target_kg, bar_weight=20.0, plates=None, max_per_side=10):
    """Greedy per-side plate breakdown for a target weight."""
    target = float(target_kg)
    bar = float(bar_weight)
    inventory = sorted(
        [float(p) for p in (plates if plates is not None else DEFAULT_PLATES)
         if float(p) > 0],
        reverse=True,
    )
    if target < bar:
        return {
            "bar_kg": bar,
            "target_kg": target,
            "per_side_kg": 0.0,
            "plates": [],
            "loaded_kg": bar,
            "remainder_kg": round(target - bar, 2),
        }
    per_side = round((target - bar) / 2.0, 4)
    chosen = []
    remaining = per_side
    for plate in inventory:
        count = 0
        while remaining + 1e-9 >= plate and count < max_per_side:
            chosen.append(plate)
            remaining = round(remaining - plate, 4)
            count += 1
    loaded = round(bar + 2 * sum(chosen), 4)
    return {
        "bar_kg": bar,
        "target_kg": target,
        "per_side_kg": per_side,
        "plates": [int(p) if float(p).is_integer() else p for p in chosen],
        "loaded_kg": int(loaded) if float(loaded).is_integer() else loaded,
        "remainder_kg": round(target - loaded, 2),
    }


def epley_1rm(weight, reps):
    if weight is None or reps is None:
        return None
    return float(weight) * (1 + float(reps) / 30.0)


def brzycki_1rm(weight, reps):
    if weight is None or reps is None:
        return None
    reps = float(reps)
    if reps >= 37:
        return float(weight)
    return float(weight) * 36.0 / (37.0 - reps)


def percent_table(one_rm, percents=None):
    if one_rm is None:
        return []
    percents = percents if percents is not None else list(range(100, 45, -5))
    return [
        {"percent": int(p), "weight_kg": round(float(one_rm) * p / 100.0, 1)}
        for p in percents
    ]
