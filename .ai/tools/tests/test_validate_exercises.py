"""Tests for .ai/tools/validate_exercises.py — written before the implementation."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import validate_exercises as v  # noqa: E402

VOCAB = {
    "patterns": ["horizontal_push", "vertical_pull"],
    "levels": ["beginner", "advanced"],
    "mechanics": ["compound", "isolation", "static"],
    "equipment": ["pull_up_bar", "dumbbell"],
    "muscles": ["chest", "triceps", "lats", "biceps"],
    "set_schemes": ["hypertrophy", "strength", "endurance", "skill"],
}

SOURCE_IDS = {"free_exercise_db", "original"}


def exercise(**overrides):
    base = {
        "id": "push_up",
        "name": "Push-Up",
        "pattern": "horizontal_push",
        "primaryMuscles": ["chest"],
        "secondaryMuscles": ["triceps"],
        "equipment": [],
        "homeFriendly": True,
        "unilateral": False,
        "level": "beginner",
        "mechanics": "compound",
        "cues": ["Keep a straight line from heels to head.", "Elbows at 45 degrees."],
        "commonMistakes": ["Letting the hips sag."],
        "regressions": ["incline_push_up"],
        "progressions": [],
        "sets": {"hypertrophy": "3x8-12"},
        "safety": [],
        "tags": ["push"],
        "sources": ["original"],
        "curated": True,
        "media": [],
    }
    base.update(overrides)
    return base


class ValidateTests(unittest.TestCase):
    def run_validate(self, catalogue, base_ids=None):
        return v.validate(
            catalogue,
            vocab=VOCAB,
            source_ids=SOURCE_IDS,
            known_ids=base_ids if base_ids is not None else {"incline_push_up"},
        )

    def test_valid_catalogue_has_no_errors(self):
        self.assertEqual(self.run_validate([exercise()]), [])

    def test_duplicate_ids_are_rejected(self):
        errors = self.run_validate([exercise(), exercise(name="Push-Up 2")])
        self.assertTrue(any("duplicate id" in e for e in errors), errors)

    def test_id_format_is_snake_case(self):
        errors = self.run_validate([exercise(id="Push-Up!")])
        self.assertTrue(any("id format" in e for e in errors), errors)

    def test_unknown_pattern_is_rejected(self):
        errors = self.run_validate([exercise(pattern="yoga")])
        self.assertTrue(any("pattern" in e for e in errors), errors)

    def test_unknown_muscle_is_rejected(self):
        errors = self.run_validate([exercise(primaryMuscles=["spleen"])])
        self.assertTrue(any("muscle" in e for e in errors), errors)

    def test_unknown_equipment_is_rejected(self):
        errors = self.run_validate([exercise(equipment=["trap_bar"])])
        self.assertTrue(any("equipment" in e for e in errors), errors)

    def test_unknown_source_is_rejected(self):
        errors = self.run_validate([exercise(sources=["darebee"])])
        self.assertTrue(any("source" in e for e in errors), errors)

    def test_dangling_progression_reference_is_rejected(self):
        errors = self.run_validate([exercise(progressions=["one_arm_push_up"])])
        self.assertTrue(any("one_arm_push_up" in e for e in errors), errors)

    def test_dangling_regression_reference_is_rejected(self):
        errors = self.run_validate([exercise(regressions=["wall_push_up"])])
        self.assertTrue(any("wall_push_up" in e for e in errors), errors)

    def test_missing_required_key_is_rejected(self):
        broken = exercise()
        del broken["cues"]
        errors = self.run_validate([broken])
        self.assertTrue(any("cues" in e for e in errors), errors)

    def test_thin_coaching_content_is_rejected(self):
        errors = self.run_validate([exercise(cues=["Do it."], commonMistakes=[])])
        self.assertTrue(any("cues" in e for e in errors), errors)
        self.assertTrue(any("commonMistakes" in e for e in errors), errors)

    def test_unknown_set_scheme_is_rejected(self):
        errors = self.run_validate([exercise(sets={"cardio": "3x10"})])
        self.assertTrue(any("sets" in e for e in errors), errors)

    def test_media_entries_need_url_and_license(self):
        errors = self.run_validate([exercise(media=[{"source": "musclewiki"}])])
        self.assertTrue(any("media" in e for e in errors), errors)

    def test_bodyweight_flag_must_match_equipment(self):
        errors = self.run_validate([exercise(homeFriendly=False, equipment=[])])
        self.assertTrue(any("homeFriendly" in e for e in errors), errors)

    def test_local_media_must_exist_on_disk(self):
        errors = self.run_validate([exercise(media=[{
            "url": "media/diagrams/does_not_exist.svg", "license": "CC0"}])])
        self.assertTrue(any("does not exist" in e for e in errors), errors)

    def test_remote_media_needs_no_file(self):
        errors = self.run_validate([exercise(media=[{
            "url": "https://example.test/a.jpg", "license": "CC BY 4.0"}])])
        self.assertEqual(errors, [])

    def test_cli_reports_failure_on_invalid_catalogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = {
                "catalogue": os.path.join(tmp, "exercises.json"),
                "vocab": os.path.join(tmp, "vocab.json"),
                "sources": os.path.join(tmp, "sources.json"),
                "base": os.path.join(tmp, "base.json"),
            }
            with open(paths["catalogue"], "w") as fh:
                json.dump([exercise(pattern="nope")], fh)
            with open(paths["vocab"], "w") as fh:
                json.dump(VOCAB, fh)
            with open(paths["sources"], "w") as fh:
                json.dump({"sources": [{"id": "original"}]}, fh)
            with open(paths["base"], "w") as fh:
                json.dump([{"name": "Incline Push-Up"}], fh)
            code = v.main(["--catalogue", paths["catalogue"], "--vocab", paths["vocab"],
                           "--sources", paths["sources"], "--base", paths["base"]])
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
