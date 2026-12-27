"""Tests for .ai/tools/fetch_photos.py — written before the implementation."""

import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import fetch_photos as f  # noqa: E402


class PathTests(unittest.TestCase):
    def test_local_path_keeps_the_extension(self):
        path = f.local_path("push_up", "start", "https://example.test/Pushups/0.jpg")
        self.assertEqual(path, "media/photos/push_up/start.jpg")

    def test_local_path_handles_query_strings_and_png(self):
        path = f.local_path("plank", "start",
                            "https://thumb.wikimedia.org/x/Plank.png?utm_source=api")
        self.assertEqual(path, "media/photos/plank/start.png")

    def test_local_path_falls_back_to_jpg(self):
        path = f.local_path("plank", "start", "https://example.test/no-extension")
        self.assertEqual(path, "media/photos/plank/start.jpg")

    def test_frame_defaults_to_its_index(self):
        self.assertEqual(f.frame_name(0), "start")
        self.assertEqual(f.frame_name(1), "end")
        self.assertEqual(f.frame_name(2), "frame3")


class RewriteTests(unittest.TestCase):
    def test_rewrite_points_url_at_the_local_file_and_keeps_the_origin(self):
        entry = {"photos": [{"url": "https://example.test/a.jpg", "license": "CC0",
                             "attribution": "x", "source": "wikimedia_commons"}],
                 "note": ""}
        rewritten = f.rewrite_entry("plank", entry, downloaded={"https://example.test/a.jpg"})
        photo = rewritten["photos"][0]
        self.assertEqual(photo["url"], "media/photos/plank/start.jpg")
        self.assertEqual(photo["original_url"], "https://example.test/a.jpg")
        self.assertEqual(photo["license"], "CC0")
        self.assertEqual(photo["attribution"], "x")

    def test_rewrite_leaves_already_local_entries_alone(self):
        entry = {"photos": [{"url": "media/photos/plank/start.jpg", "license": "CC0"}]}
        rewritten = f.rewrite_entry("plank", entry, downloaded=set())
        self.assertEqual(rewritten["photos"][0]["url"], "media/photos/plank/start.jpg")

    def test_rewrite_skips_photos_that_were_not_downloaded(self):
        entry = {"photos": [{"url": "https://example.test/a.jpg", "license": "CC0"}]}
        rewritten = f.rewrite_entry("plank", entry, downloaded=set())
        self.assertEqual(rewritten["photos"][0]["url"], "https://example.test/a.jpg")

    def test_plan_lists_every_remote_photo_once(self):
        mapping = {
            "a": {"photos": [{"url": "https://x/1.jpg"}, {"url": "https://x/2.jpg"}]},
            "b": {"photos": [{"url": "https://x/1.jpg"}]},
            "c": {"photos": [{"url": "media/photos/c/start.jpg"}]},
        }
        plan = f.plan(mapping)
        self.assertEqual(sorted(plan), ["https://x/1.jpg", "https://x/2.jpg"])


class CliTests(unittest.TestCase):
    def test_dry_run_reports_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            map_path = os.path.join(tmp, "media_map.json")
            with open(map_path, "w") as fh:
                json.dump({"plank": {"photos": [{"url": "https://example.test/a.jpg",
                                                "license": "CC0"}]}}, fh)
            out_dir = os.path.join(tmp, "photos")
            code = f.main(["--map", map_path, "--root", tmp, "--dry-run"])
            self.assertEqual(code, 0)
            self.assertFalse(os.path.exists(out_dir))


if __name__ == "__main__":
    unittest.main()
