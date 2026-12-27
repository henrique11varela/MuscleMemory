"""Tests for .ai/tools/build_catalogue.py — written before the implementation."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import build_catalogue as b  # noqa: E402


def entry(exercise_id, pattern="horizontal_push", name=None):
    return {"id": exercise_id, "name": name or exercise_id.replace("_", " ").title(),
            "pattern": pattern}


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.parts = os.path.join(self.tmp.name, "parts")
        os.makedirs(self.parts)

    def tearDown(self):
        self.tmp.cleanup()

    def write_part(self, name, payload):
        path = os.path.join(self.parts, name)
        with open(path, "w") as fh:
            json.dump(payload, fh)
        return path

    def test_parts_are_merged(self):
        self.write_part("01_a.json", [entry("alpha")])
        self.write_part("02_b.json", [entry("bravo")])
        merged = b.build(b.part_paths(self.parts))
        self.assertEqual([e["id"] for e in merged], ["alpha", "bravo"])

    def test_output_is_sorted_by_pattern_then_name(self):
        self.write_part("01_a.json", [entry("zed", pattern="squat", name="Zed")])
        self.write_part("02_b.json", [entry("alpha", pattern="squat", name="Alpha")])
        self.write_part("03_c.json", [entry("mid", pattern="hinge", name="Mid")])
        merged = b.build(b.part_paths(self.parts))
        self.assertEqual([e["id"] for e in merged], ["mid", "alpha", "zed"])

    def test_local_diagram_is_attached_as_media(self):
        self.write_part("01_a.json", [entry("alpha")])
        merged = b.build(b.part_paths(self.parts))
        media = merged[0]["media"]
        self.assertEqual(len(media), 1)
        self.assertTrue(media[0]["url"].endswith("alpha.svg"))
        self.assertEqual(media[0]["license"], "CC0")
        self.assertEqual(media[0]["source"], "original")

    def test_existing_media_is_preserved(self):
        published = entry("alpha")
        published["media"] = [{"url": "https://example.test/a.png", "license": "CC BY 4.0"}]
        self.write_part("01_a.json", [published])
        merged = b.build(b.part_paths(self.parts))
        self.assertEqual(merged[0]["media"][0]["url"], "https://example.test/a.png")

    def test_mapped_photos_precede_the_diagram(self):
        self.write_part("01_a.json", [entry("alpha")])
        media_map = {"alpha": {"photos": [
            {"url": "https://example.test/0.jpg", "license": "CC BY-SA 3.0",
             "attribution": "someone", "source": "wikimedia_commons", "frame": "start"},
        ], "note": "photo note"}}
        merged = b.build(b.part_paths(self.parts), media_map=media_map)
        media = merged[0]["media"]
        self.assertEqual(len(media), 2)
        self.assertEqual(media[0]["url"], "https://example.test/0.jpg")
        self.assertEqual(media[0]["kind"], "image")
        self.assertTrue(media[-1]["url"].endswith("alpha.svg"))

    def test_gif_comes_first_then_photos_then_diagram(self):
        self.write_part("01_a.json", [entry("alpha")])
        media_map = {"alpha": {
            "gif": {"url": "media/gifs/alpha.gif", "license": "personal-use",
                    "attribution": "site", "source": "site", "frame": "gif",
                    "page": "https://example.test/alpha-video",
                    "original_url": "https://video.test/alpha.mp4",
                    "checked_at": "2026-12-16"},
            "photos": [
                {"url": "media/photos/alpha/start.jpg", "license": "personal-use",
                 "attribution": "site", "source": "site", "frame": "start",
                 "checked_at": "2026-12-16"},
            ],
        }}
        merged = b.build(b.part_paths(self.parts), media_map=media_map)
        media = merged[0]["media"]
        self.assertEqual(len(media), 3)
        self.assertTrue(media[0]["url"].endswith("media/gifs/alpha.gif"))
        self.assertEqual(media[0]["page"], "https://example.test/alpha-video")
        self.assertEqual(media[0]["original_url"], "https://video.test/alpha.mp4")
        self.assertTrue(media[1]["url"].endswith("media/photos/alpha/start.jpg"))
        self.assertTrue(media[2]["url"].endswith("alpha.svg"))

    def test_mapped_photos_keep_page_and_original_url(self):
        self.write_part("01_a.json", [entry("alpha")])
        media_map = {"alpha": {"photos": [
            {"url": "media/photos/alpha/start.jpg", "license": "personal-use",
             "attribution": "site", "source": "site", "frame": "start",
             "page": "https://example.test/alpha", "original_url": "https://cdn.test/a.jpg",
             "checked_at": "2026-12-16"},
        ]}}
        merged = b.build(b.part_paths(self.parts), media_map=media_map)
        photo = merged[0]["media"][0]
        self.assertEqual(photo["page"], "https://example.test/alpha")
        self.assertEqual(photo["original_url"], "https://cdn.test/a.jpg")

    def test_entries_without_photos_only_get_the_diagram(self):
        self.write_part("01_a.json", [entry("alpha")])
        merged = b.build(b.part_paths(self.parts), media_map={})
        self.assertEqual(len(merged[0]["media"]), 1)
        self.assertTrue(merged[0]["media"][0]["url"].endswith(".svg"))

    def test_duplicate_ids_across_parts_are_rejected(self):
        self.write_part("01_a.json", [entry("same")])
        self.write_part("02_b.json", [entry("same")])
        with self.assertRaises(ValueError) as ctx:
            b.build(b.part_paths(self.parts))
        self.assertIn("same", str(ctx.exception))

    def test_main_writes_the_catalogue(self):
        self.write_part("01_a.json", [entry("alpha")])
        out = os.path.join(self.tmp.name, "exercises.json")
        code = b.main(["--parts", self.parts, "--out", out])
        self.assertEqual(code, 0)
        with open(out) as fh:
            self.assertEqual([e["id"] for e in json.load(fh)], ["alpha"])

    def test_main_fails_on_duplicates(self):
        self.write_part("01_a.json", [entry("same")])
        self.write_part("02_b.json", [entry("same")])
        out = os.path.join(self.tmp.name, "exercises.json")
        self.assertEqual(b.main(["--parts", self.parts, "--out", out]), 1)


if __name__ == "__main__":
    unittest.main()
