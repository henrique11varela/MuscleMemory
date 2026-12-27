"""Tests for .ai/tools/render_diagrams.py — written before the implementation."""

import json
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import render_diagrams as r  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def load(path):
    with open(path) as fh:
        return json.load(fh)


class PoseTests(unittest.TestCase):
    def test_every_pattern_has_a_renderer(self):
        vocab = load(os.path.join(ROOT, "data", "vocab.json"))
        missing = [p for p in vocab["patterns"] if p not in r.RENDERERS]
        self.assertEqual(missing, [], "no diagram renderer for: %s" % missing)

    def test_pose_pair_returns_two_frames_with_all_joints(self):
        start, end = r.pose_pair("squat", "bodyweight")
        for frame in (start, end):
            for joint in ("hip", "neck", "head", "knee", "ankle", "elbow", "wrist"):
                self.assertIn(joint, frame)
                x, y = frame[joint]
                self.assertTrue(0 <= x <= r.FRAME_W)
                self.assertTrue(0 <= y <= r.FRAME_H)

    def test_squat_bottom_is_lower_than_the_start(self):
        start, end = r.pose_pair("squat", "bodyweight")
        self.assertGreater(end["hip"][1], start["hip"][1])

    def test_press_starts_at_the_shoulder_and_ends_overhead(self):
        start, end = r.pose_pair("vertical_push", "press")
        self.assertGreater(start["wrist"][1], start["neck"][1])   # wrist below shoulder
        self.assertLess(end["wrist"][1], end["neck"][1])          # wrist above shoulder

    def test_unknown_variant_falls_back_to_the_default(self):
        start, end = r.pose_pair("squat", "not-a-variant")
        self.assertTrue(any("fallback" in w for w in r.last_warnings()))

    def test_render_svg_contains_frames_labels_and_name(self):
        svg = r.render_svg({"id": "push_up", "name": "Push-Up", "pattern": "horizontal_push"})
        self.assertIn("<svg", svg)
        self.assertIn("Push-Up", svg)
        self.assertIn("start", svg)
        self.assertIn("end", svg)
        self.assertIn("stroke-linecap", svg)

    def test_render_svg_draws_equipment_props(self):
        svg = r.render_svg({"id": "pull_up", "name": "Pull-Up", "pattern": "vertical_pull",
                            "equipment": ["pull_up_bar"]})
        self.assertIn("bar", svg.lower())


class RendererTests(unittest.TestCase):
    def test_all_poses_have_valid_joints(self):
        for variant in r.POSES:
            start, end = r.pose_pair("squat", variant)
            for frame in (start, end):
                for joint in ("shoulder", "neck", "hip", "head", "head_r",
                              "knee", "ankle", "elbow", "wrist", "hand", "foot"):
                    self.assertIn(joint, frame, "%s missing %s" % (variant, joint))
                    if joint == "head_r":
                        continue
                    x, y = frame[joint]
                    self.assertTrue(0 <= x <= r.FRAME_W,
                                    "%s %s x out of frame: %s" % (variant, joint, x))
                    self.assertTrue(0 <= y <= r.FRAME_H,
                                    "%s %s y out of frame: %s" % (variant, joint, y))
                self.assertTrue(frame.get("desc"), "%s has no description" % variant)

    def test_every_frame_has_a_description(self):
        for variant in r.POSES:
            start, end = r.pose_pair("squat", variant)
            self.assertTrue(isinstance(start.get("desc"), str) and start["desc"].strip())
            self.assertEqual(start["desc"], end["desc"])

    def test_all_limbs_are_within_human_reach(self):
        for variant in r.POSES:
            start, end = r.pose_pair("squat", variant)
            for index, frame in enumerate((start, end)):
                self.assertEqual(frame.get("clamped"), [],
                                 "%s[%d] has out-of-reach limbs: %s"
                                 % (variant, index, frame.get("clamped")))
                for part, (joint, end) in (("arm", pair) for pair in frame["arms"]):
                    self.assertTrue(0 < joint[0] < r.FRAME_W and 0 < joint[1] < r.FRAME_H,
                                    "%s[%d] elbow out of frame" % (variant, index))

    def test_straight_limbs_are_not_foreshortened(self):
        for variant in r.POSES:
            start, end = r.pose_pair("squat", variant)
            for index, frame in enumerate((start, end)):
                for i, (elbow, hand) in enumerate(frame["arms"]):
                    shoulder = frame["shoulder"] if i == 0 else frame["shoulder2"]
                    d = math.hypot(hand[0] - shoulder[0], hand[1] - shoulder[1])
                    straight = abs((elbow[0] - shoulder[0]) * (hand[1] - shoulder[1])
                                   - (elbow[1] - shoulder[1]) * (hand[0] - shoulder[0]))\
                        / max(d, 1e-6) < 1.5
                    if straight:
                        self.assertGreaterEqual(
                            d, 45.0,
                            "%s[%d] arm %d looks straight but is only %.1f long"
                            % (variant, index, i, d))
                for i, (knee, foot) in enumerate(frame["legs"]):
                    hip = frame["hip"] if i == 0 else frame["hip2"]
                    d = math.hypot(foot[0] - hip[0], foot[1] - hip[1])
                    straight = abs((knee[0] - hip[0]) * (foot[1] - hip[1])
                                   - (knee[1] - hip[1]) * (foot[0] - hip[0]))\
                        / max(d, 1e-6) < 1.5
                    if straight:
                        self.assertGreaterEqual(
                            d, 66.0,
                            "%s[%d] leg %d looks straight but is only %.1f long"
                            % (variant, index, i, d))

    def test_torso_lengths_are_anatomical(self):
        for variant in r.POSES:
            start, end = r.pose_pair("squat", variant)
            for index, frame in enumerate((start, end)):
                ts, th = frame["torso_shoulder"], frame["torso_hip"]
                length = math.hypot(ts[0] - th[0], ts[1] - th[1])
                self.assertTrue(42.0 <= length <= 58.0,
                                "%s[%d] torso length %.1f out of range"
                                % (variant, index, length))

    def test_catalogue_resolves_without_fallback_warnings(self):
        catalogue = load(os.path.join(ROOT, "data", "exercises.json"))
        overrides = load(os.path.join(ROOT, "data", "diagrams.json"))
        specs = r.resolve_specs(catalogue, overrides)
        for exercise in catalogue:
            spec = specs[exercise["id"]]
            self.assertIn(spec["variant"], r.POSES,
                          "%s uses unknown variant %r" % (exercise["id"], spec["variant"]))
            r.pose_pair(exercise["pattern"], spec["variant"])
        self.assertEqual(r.last_warnings(), [])

    def test_squat_keeps_feet_on_the_ground(self):
        start, end = r.pose_pair("squat", "bodyweight")
        self.assertGreater(end["hip"][1], start["hip"][1])
        self.assertAlmostEqual(start["foot"][1], end["foot"][1], delta=2)
        self.assertAlmostEqual(start["foot"][1], r.GROUND - 2, delta=6)

    def test_pull_up_raises_the_body_toward_the_bar(self):
        start, end = r.pose_pair("vertical_pull", "pull_up")
        self.assertLess(end["head"][1], start["head"][1] - 12)
        self.assertLess(end["hip"][1], start["hip"][1] - 12)
        self.assertAlmostEqual(start["hand"][1], end["hand"][1], delta=2)
        self.assertLessEqual(start["hand"][1], start["head"][1] + 6)

    def test_plank_body_is_straight_and_above_the_floor(self):
        start, _ = r.pose_pair("core", "plank")
        shoulder, hip, ankle = start["shoulder"], start["hip"], start["ankle"]
        # hip stays near the straight line from shoulder to ankle
        line_y = shoulder[1] + (ankle[1] - shoulder[1]) * (
            (hip[0] - shoulder[0]) / (ankle[0] - shoulder[0]))
        self.assertAlmostEqual(hip[1], line_y, delta=8)
        self.assertLess(hip[1], r.GROUND - 20)
        self.assertLessEqual(shoulder[1], hip[1] + 8)

    def test_push_up_lowers_the_chest_and_keeps_hands_planted(self):
        start, end = r.pose_pair("horizontal_push", "floor")
        self.assertGreater(end["shoulder"][1], start["shoulder"][1] + 8)
        self.assertAlmostEqual(start["hand"][0], end["hand"][0], delta=2)
        self.assertAlmostEqual(start["hand"][1], end["hand"][1], delta=2)

    def test_bridge_lifts_the_hips(self):
        start, end = r.pose_pair("hinge", "bridge")
        self.assertLess(end["hip"][1], start["hip"][1] - 10)

    def test_handstand_has_hands_on_the_floor_and_feet_up(self):
        for frame in r.pose_pair("skill", "handstand_h"):
            self.assertAlmostEqual(frame["hand"][1], r.GROUND - 2, delta=8)
            self.assertLess(frame["foot"][1], frame["head"][1])

    def test_side_plank_stays_on_one_side(self):
        start, _ = r.pose_pair("core", "side_plank")
        self.assertLess(start["shoulder"][0], start["hip"][0])
        self.assertLess(start["hip"][0], start["ankle"][0])

    def test_torso_rotation_changes_the_hand_position(self):
        start, end = r.pose_pair("core", "rotation")
        self.assertGreater(abs(end["hand"][0] - start["hand"][0]), 12)


class PropAnchorTests(unittest.TestCase):
    def test_bench_sits_under_the_back_for_a_bench_press(self):
        start, _ = r.pose_pair("horizontal_push", "supine_press")
        bench = start["anchors"]["bench"]
        self.assertGreaterEqual(bench[1], start["shoulder"][1])
        self.assertLessEqual(bench[1], start["hip"][1] + 14)
        self.assertLessEqual(bench[0], start["shoulder"][0])
        self.assertGreaterEqual(bench[2], start["hip"][0])

    def test_step_up_box_is_under_the_raised_foot(self):
        start, end = r.pose_pair("lunge", "step_up")
        box = end["anchors"]["box"]
        raised = min(start["foot"][1], end["foot"][1])
        self.assertAlmostEqual(box[1], raised, delta=8)
        self.assertLessEqual(box[0], end["foot"][0] + 30)
        self.assertGreaterEqual(box[2], end["foot"][0] - 10)

    def test_wall_push_up_puts_the_wall_at_the_hands(self):
        start, _ = r.pose_pair("horizontal_push", "wall")
        wall_x = start["anchors"]["wall"]
        self.assertLessEqual(wall_x, start["hand"][0] + 4)
        self.assertGreaterEqual(wall_x, start["hand"][0] - 14)

    def test_band_curl_anchors_the_band_at_the_feet(self):
        start, _ = r.pose_pair("accessory", "curl")
        anchor = start["anchors"]["band"]
        self.assertAlmostEqual(anchor[1], start["foot"][1], delta=8)
        self.assertLess(abs(anchor[0] - start["foot"][0]), 20)

    def test_pull_up_bar_sits_at_the_hands(self):
        start, end = r.pose_pair("vertical_pull", "pull_up")
        bar_y = start["anchors"]["bar"][1]
        self.assertLessEqual(bar_y, start["hand"][1] + 2)
        self.assertLessEqual(bar_y, end["hand"][1] + 2)

    def test_render_svg_marks_props_for_rings_wheel_and_dumbbells(self):
        cases = [
            ({"equipment": ["rings"], "pattern": "horizontal_pull"},
             "prop-rings"),
            ({"equipment": ["ab_wheel"], "pattern": "core"}, "prop-wheel"),
            ({"equipment": ["dumbbell"], "pattern": "accessory"}, "prop-dumbbell"),
            ({"equipment": ["bench"], "pattern": "horizontal_push"}, "prop-bench"),
        ]
        for exercise, marker in cases:
            exercise = dict(exercise, id="x", name="X")
            svg = r.render_svg(exercise)
            self.assertIn(marker, svg)

    def test_svg_has_accessibility_text_and_motion_arrow(self):
        svg = r.render_svg({"id": "push_up", "name": "Push-Up",
                            "pattern": "horizontal_push"})
        self.assertIn("<title>", svg)
        self.assertIn("<desc>", svg)
        self.assertIn("marker", svg)
        self.assertIn("arrow", svg)
        self.assertNotIn("href=\"http", svg)
        self.assertNotIn("url(http", svg)
        self.assertNotIn("<image", svg)

    def test_render_uses_description_from_pose(self):
        svg = r.render_svg({"id": "push_up", "name": "Push-Up",
                            "pattern": "horizontal_push"})
        _, desc = r.pose_pair("horizontal_push", None)
        self.assertIn(desc["desc"], svg)

    def test_svg_distinguishes_near_and_far_limbs(self):
        svg = r.render_svg({"id": "push_up", "name": "Push-Up",
                            "pattern": "horizontal_push"})
        self.assertIn("class=\"limb near\"", svg)
        self.assertIn("class=\"limb far\"", svg)


class CoverageTests(unittest.TestCase):
    def test_every_catalogue_exercise_gets_a_diagram_spec(self):
        catalogue = load(os.path.join(ROOT, "data", "exercises.json"))
        specs = r.resolve_specs(catalogue, overrides={})
        missing = [e["id"] for e in catalogue if e["id"] not in specs]
        self.assertEqual(missing, [], "no diagram spec for: %s" % missing)

    def test_overrides_win_over_the_pattern_default(self):
        catalogue = [{"id": "pistol_squat", "name": "Pistol Squat", "pattern": "squat"}]
        specs = r.resolve_specs(catalogue, overrides={"pistol_squat": {"variant": "single_leg"}})
        self.assertEqual(specs["pistol_squat"]["variant"], "single_leg")

    def test_cli_writes_one_svg_per_exercise(self):
        with tempfile.TemporaryDirectory() as tmp:
            catalogue = [
                {"id": "push_up", "name": "Push-Up", "pattern": "horizontal_push", "equipment": []},
                {"id": "pull_up", "name": "Pull-Up", "pattern": "vertical_pull",
                 "equipment": ["pull_up_bar"]},
            ]
            catalogue_path = os.path.join(tmp, "exercises.json")
            with open(catalogue_path, "w") as fh:
                json.dump(catalogue, fh)
            code = r.main(["--catalogue", catalogue_path, "--out", os.path.join(tmp, "diagrams")])
            self.assertEqual(code, 0)
            written = sorted(os.listdir(os.path.join(tmp, "diagrams")))
            self.assertEqual(written, ["pull_up.svg", "push_up.svg"])

    def test_check_mode_reports_missing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            catalogue_path = os.path.join(tmp, "exercises.json")
            with open(catalogue_path, "w") as fh:
                json.dump([{"id": "push_up", "name": "Push-Up",
                            "pattern": "horizontal_push"}], fh)
            missing = r.missing_diagrams(catalogue_path, os.path.join(tmp, "diagrams"))
            self.assertEqual(missing, ["push_up"])
            code = r.main(["--catalogue", catalogue_path,
                           "--out", os.path.join(tmp, "diagrams"), "--check"])
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
