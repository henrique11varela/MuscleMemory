"""Prescription parsing for plan targets (catalogue `sets` strings)."""

import json
import os

from core.prescriptions import DEFAULT_PRESCRIPTION, default_sets, parse_prescription

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_parse_sets_and_reps_range():
    parsed = parse_prescription("3x10-15")
    assert parsed == {"sets": 3, "reps_min": 10, "reps_max": 15, "per_side": False}


def test_parse_per_side():
    parsed = parse_prescription("3x15-20 per side")
    assert parsed["per_side"] is True
    assert parsed["reps_min"] == 15 and parsed["reps_max"] == 20


def test_parse_single_rep_target():
    parsed = parse_prescription("4x5")
    assert parsed == {"sets": 4, "reps_min": 5, "reps_max": 5, "per_side": False}


def test_parse_rejects_non_prescription_text():
    assert parse_prescription("hold for time") is None
    assert parse_prescription("") is None


def test_default_sets_expands_a_prescription():
    exercise = {"sets": {"hypertrophy": "3x8-12"}}
    sets = default_sets(exercise)
    assert len(sets) == 3
    assert all(s["reps_min"] == 8 and s["reps_max"] == 12 for s in sets)
    assert all(s["weight"] is None and s["per_side"] is False for s in sets)


def test_default_sets_falls_back_when_goal_missing():
    sets = default_sets({"sets": {}})
    assert len(sets) == DEFAULT_PRESCRIPTION["sets"]
    assert sets[0]["reps_min"] == 8 and sets[0]["reps_max"] == 12


def test_default_sets_handles_per_side():
    sets = default_sets({"sets": {"hypertrophy": "3x15-20 per side"}})
    assert len(sets) == 3
    assert all(s["per_side"] for s in sets)


def test_every_catalogue_hypertrophy_prescription_parses():
    with open(os.path.join(ROOT, "data", "exercises.json"), encoding="utf-8") as fh:
        catalogue = json.load(fh)
    for entry in catalogue:
        text = (entry.get("sets") or {}).get("hypertrophy")
        if text:
            assert parse_prescription(text) is not None, entry["id"]
