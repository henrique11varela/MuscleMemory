"""Photo coverage and provenance contract for the curated catalogue."""

import hashlib
import json
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))


class PhotoContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "data", "exercises.json"), encoding="utf-8") as fh:
            cls.catalogue = json.load(fh)
        with open(os.path.join(ROOT, "data", "sources.json"), encoding="utf-8") as fh:
            cls.sources = {item["id"] for item in json.load(fh)["sources"]}

    @staticmethod
    def _gif_frame_count(path):
        with open(path, "rb") as fh:
            data = fh.read()
        if data[:6] not in (b"GIF87a", b"GIF89a"):
            raise ValueError("not a GIF")
        pos = 10
        packed = data[pos]
        pos += 3  # rest of logical screen descriptor (GIF header bytes 11-13)
        if packed & 0x80:
            pos += 3 * (2 ** ((packed & 0x07) + 1))
        frames = 0
        while pos < len(data):
            marker = data[pos]
            pos += 1
            if marker == 0x3B:
                break
            if marker == 0x21:
                pos += 1  # extension label
                while pos < len(data):
                    size = data[pos]
                    pos += 1
                    if size == 0:
                        break
                    pos += size
            elif marker == 0x2C:
                frames += 1
                packed = data[pos + 8]
                pos += 9
                if packed & 0x80:
                    pos += 3 * (2 ** ((packed & 0x07) + 1))
                pos += 1  # LZW minimum code size
                while pos < len(data):
                    size = data[pos]
                    pos += 1
                    if size == 0:
                        break
                    pos += size
            else:
                break
        return frames

    def test_every_exercise_has_gif_first_photo_then_diagram_last(self):
        missing_gif, missing_photo = [], []
        for entry in self.catalogue:
            media = entry.get("media") or []
            self.assertTrue(media, entry["id"])
            gifs = [m for m in media if m["url"].endswith(".gif")]
            diagrams = [m for m in media if m["url"].endswith(".svg")]
            photos = [m for m in media if not m["url"].endswith((".svg", ".gif"))]
            if not gifs:
                missing_gif.append(entry["id"])
            if not photos:
                missing_photo.append(entry["id"])
            self.assertEqual(len(gifs), 1, entry["id"])
            self.assertEqual(len(diagrams), 1, entry["id"])
            if gifs:
                self.assertEqual(media[0]["url"], "media/gifs/%s.gif" % entry["id"])
            self.assertEqual(media[-1]["url"], "media/diagrams/%s.svg" % entry["id"])
            self.assertEqual(media[-1]["license"], "CC0")
        self.assertEqual(missing_gif, [], "exercises without a GIF: %s" % missing_gif)
        self.assertEqual(missing_photo, [], "exercises without a local photo: %s" % missing_photo)

    def test_every_gif_is_local_animated_small_and_provenanced(self):
        with open(os.path.join(ROOT, "data", "media_map.json"), encoding="utf-8") as fh:
            mapping = json.load(fh)
        for entry in self.catalogue:
            gifs = [m for m in entry.get("media") or [] if m["url"].endswith(".gif")]
            self.assertEqual(len(gifs), 1, entry["id"])
            gif = gifs[0]
            url = gif["url"]
            path = os.path.join(ROOT, url)
            self.assertFalse(url.startswith(("http://", "https://")), entry["id"])
            self.assertTrue(os.path.exists(path), "%s missing GIF %s" % (entry["id"], url))
            size = os.path.getsize(path)
            self.assertGreater(size, 1000, "%s GIF too small" % entry["id"])
            self.assertLessEqual(size, 2 * 1024 * 1024, "%s GIF over 2 MB" % entry["id"])
            with open(path, "rb") as fh:
                head = fh.read(6)
            self.assertIn(head, (b"GIF87a", b"GIF89a"), "%s GIF header" % entry["id"])
            self.assertGreater(self._gif_frame_count(path), 1,
                               "%s GIF must animate" % entry["id"])
            for key in ("license", "attribution", "page", "original_url", "checked_at"):
                self.assertTrue(gif.get(key), "%s GIF missing %s" % (entry["id"], key))
            self.assertIn(gif.get("source"), self.sources,
                          "%s GIF unknown source %r" % (entry["id"], gif.get("source")))
            mapped = (mapping.get(entry["id"]) or {}).get("gif") or {}
            self.assertEqual(mapped.get("url"), url)
            for key in ("license", "attribution", "source", "page", "original_url", "checked_at"):
                self.assertEqual(mapped.get(key), gif.get(key),
                                 "%s GIF map/catalogue %s mismatch" % (entry["id"], key))

    def test_every_photo_is_local_licensed_and_provenanced(self):
        for entry in self.catalogue:
            for index, item in enumerate(entry.get("media") or []):
                url = item["url"]
                self.assertFalse(url.startswith(("http://", "https://")),
                                 "%s media[%d] external URL %s" % (entry["id"], index, url))
                self.assertTrue(os.path.exists(os.path.join(ROOT, url)),
                                "%s media[%d] missing file %s" % (entry["id"], index, url))
                self.assertTrue(item.get("license"), "%s media[%d] license" % (entry["id"], index))
                self.assertTrue(item.get("attribution"), "%s media[%d] attribution" % (entry["id"], index))
                self.assertIn(item.get("source"), self.sources,
                              "%s media[%d] unknown source %r" % (entry["id"], index, item.get("source")))
                if not url.endswith(".svg"):
                    self.assertTrue(item.get("checked_at"), "%s photo checked_at" % entry["id"])
                    self.assertTrue(item.get("page"), "%s photo page provenance" % entry["id"])
                    self.assertTrue(item.get("original_url"), "%s photo original_url" % entry["id"])
                if index < len(entry["media"]) - 1:
                    self.assertNotIn("diagram", item.get("url", ""))

    def test_no_photo_is_reused_across_exercises(self):
        by_hash = {}
        for entry in self.catalogue:
            for item in entry.get("media") or []:
                url = item["url"]
                if url.endswith((".svg", ".gif")):
                    continue
                with open(os.path.join(ROOT, url), "rb") as fh:
                    digest = hashlib.md5(fh.read()).hexdigest()
                by_hash.setdefault(digest, set()).add(entry["id"])
        reused = {tuple(sorted(ids)) for ids in by_hash.values() if len(ids) > 1}
        self.assertEqual(sorted(reused), [],
                         "photo files reused across exercises: %s" % sorted(reused))

    def test_no_variation_photos_or_notes(self):
        with open(os.path.join(ROOT, "data", "media_map.json"), encoding="utf-8") as fh:
            mapping = json.load(fh)
        bad = []
        for exercise_id, entry in mapping.items():
            note = (entry.get("note") or "").lower()
            if "variation" in note or "closest" in note:
                bad.append(exercise_id)
        self.assertEqual(bad, [], "variation photos still noted: %s" % sorted(bad))


if __name__ == "__main__":
    unittest.main()
