"""Catalogue tracking modes (weight_reps, reps, duration, distance)."""

import importlib.util
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALLOWED = {"weight_reps", "reps", "duration", "distance"}


def _catalogue():
    with open(os.path.join(ROOT, "data", "exercises.json"), encoding="utf-8") as fh:
        return json.load(fh)


def _validator():
    path = os.path.join(ROOT, ".ai", "tools", "validate_exercises.py")
    spec = importlib.util.spec_from_file_location("validate_exercises_mod", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_exercise_has_a_tracking_mode():
    catalogue = _catalogue()
    assert len(catalogue) == 204
    assert all(entry.get("tracking") in ALLOWED for entry in catalogue)
    by_id = {entry["id"]: entry for entry in catalogue}
    assert by_id["push_up"]["tracking"] == "reps"
    assert by_id["db_rdl"]["tracking"] == "weight_reps"
    assert by_id["plank"]["tracking"] == "duration"
    assert by_id["db_farmer_carry"]["tracking"] == "distance"


def test_validator_rejects_unknown_tracking():
    validator = _validator()
    with open(os.path.join(ROOT, "data", "vocab.json"), encoding="utf-8") as fh:
        vocab = json.load(fh)
    entry = _catalogue()[0].copy()
    entry["tracking"] = "teleport"
    errors = validator.validate([entry], vocab=vocab, source_ids={"original"},
                                known_ids=set())
    assert any("tracking" in err for err in errors)
