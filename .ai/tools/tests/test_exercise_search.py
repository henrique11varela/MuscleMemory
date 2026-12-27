"""Tests for .ai/tools/exercise_search.py — written before the implementation."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import exercise_search as s  # noqa: E402

CATALOGUE = [
    {
        "id": "pull_up",
        "name": "Pull-Up",
        "pattern": "vertical_pull",
        "level": "intermediate",
        "primaryMuscles": ["lats", "biceps"],
        "equipment": ["pull_up_bar"],
        "homeFriendly": True,
        "tags": ["pull", "bar"],
        "cues": ["Start from a dead hang.", "Drive the elbows down."],
        "commonMistakes": ["Kipping the hips."],
        "curated": True,
    },
    {
        "id": "db_row",
        "name": "Dumbbell Row",
        "pattern": "horizontal_pull",
        "level": "beginner",
        "primaryMuscles": ["upper_back", "lats"],
        "equipment": ["dumbbell"],
        "homeFriendly": True,
        "tags": ["pull", "dumbbell"],
        "cues": ["Brace one hand on a bench."],
        "commonMistakes": ["Shrugging the shoulder."],
        "curated": True,
    },
    {
        "id": "handstand_hold",
        "name": "Handstand Hold",
        "pattern": "skill",
        "level": "advanced",
        "primaryMuscles": ["anterior_deltoid"],
        "equipment": [],
        "homeFriendly": True,
        "tags": ["skill", "balance"],
        "cues": ["Stack wrists, shoulders and hips."],
        "commonMistakes": ["Letting the ribs flare."],
        "curated": False,
    },
]


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "exercises.json")
        with open(self.path, "w") as fh:
            json.dump(CATALOGUE, fh)
        self.records = s.load_catalogue(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = s.main(["--catalogue", self.path, *argv])
        return code, buf.getvalue()

    def test_name_match_ranks_first(self):
        results = s.search(self.records, "pull-up")
        self.assertEqual(results[0]["id"], "pull_up")

    def test_all_terms_must_match_by_default(self):
        self.assertEqual(s.search(self.records, "pull-up handstand"), [])

    def test_any_mode_returns_partial_matches(self):
        ids = {r["id"] for r in s.search(self.records, "pull-up handstand", any_term=True)}
        self.assertEqual(ids, {"pull_up", "handstand_hold"})

    def test_muscle_filter(self):
        ids = {r["id"] for r in s.search(self.records, "", muscle="lats")}
        self.assertEqual(ids, {"pull_up", "db_row"})

    def test_equipment_filter_accepts_bodyweight_keyword(self):
        ids = {r["id"] for r in s.search(self.records, "", equipment="bodyweight")}
        self.assertEqual(ids, {"handstand_hold"})

    def test_level_and_pattern_filters(self):
        self.assertEqual([r["id"] for r in s.search(self.records, "", level="advanced")],
                         ["handstand_hold"])
        self.assertEqual([r["id"] for r in s.search(self.records, "", pattern="horizontal_pull")],
                         ["db_row"])

    def test_curated_only_filter(self):
        ids = {r["id"] for r in s.search(self.records, "", curated_only=True)}
        self.assertEqual(ids, {"pull_up", "db_row"})

    def test_limit_truncates(self):
        self.assertEqual(len(s.search(self.records, "pull", limit=2)), 2)
        self.assertEqual(len(s.search(self.records, "pull", limit=1)), 1)
        self.assertEqual(len(s.search(self.records, "", limit=1)), 1)

    def test_home_only_filter_applies_before_the_limit(self):
        records = CATALOGUE + [{
            "id": "gym_dip",
            "name": "Gym Dip",
            "pattern": "horizontal_pull",
            "level": "beginner",
            "primaryMuscles": ["lats"],
            "equipment": ["dip_bars"],
            "homeFriendly": False,
            "tags": ["pull"],
            "curated": True,
        }]
        results = s.search(records, "pull", home_only=True, limit=2)
        self.assertTrue(all(r["homeFriendly"] for r in results), results)
        self.assertNotIn("gym_dip", {r["id"] for r in results})

    def test_no_match_returns_empty_and_exit_code_one(self):
        self.assertEqual(s.search(self.records, "zzzz"), [])
        code, out = self.run_cli("zzzz")
        self.assertEqual(code, 1)
        self.assertIn("no match", out.lower())

    def test_json_output_shape(self):
        code, out = self.run_cli("pull-up", "--json")
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertIsInstance(payload, list)
        for key in ("id", "name", "score", "pattern", "level", "equipment", "primaryMuscles"):
            self.assertIn(key, payload[0])

    def test_human_output_shows_id_name_and_url_free_details(self):
        code, out = self.run_cli("handstand")
        self.assertEqual(code, 0)
        self.assertIn("handstand_hold", out)
        self.assertIn("Handstand Hold", out)

    def test_base_dataset_is_normalised_into_the_same_shape(self):
        base_path = os.path.join(self.tmp.name, "base.json")
        with open(base_path, "w") as fh:
            json.dump([{
                "name": "3/4 Sit-Up",
                "force": "pull",
                "level": "beginner",
                "mechanic": "compound",
                "equipment": "body only",
                "primaryMuscles": ["abdominals"],
                "secondaryMuscles": [],
                "instructions": ["Lie down and curl up."],
            }], fh)
        records = s.load_base(base_path)
        record = records[0]
        self.assertEqual(record["id"], "3_4_sit_up")
        self.assertEqual(record["equipment"], [])
        self.assertEqual(record["primaryMuscles"], ["core"])
        self.assertEqual(record["pattern"], "core")
        self.assertFalse(record["curated"])
        self.assertEqual(record["sources"], ["free_exercise_db"])
        self.assertIn("Lie down", record["cues"][0])


if __name__ == "__main__":
    unittest.main()
