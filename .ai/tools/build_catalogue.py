#!/usr/bin/env python3
"""Merge the authored parts in data/parts/ into data/exercises.json.

The parts are hand-written and stay small and reviewable; the merged catalogue
is generated so ordering and duplicate detection are never manual.

    uv run python .ai/tools/build_catalogue.py
"""

import argparse
import glob
import json
import os
import sys


def part_paths(parts_dir):
    return sorted(glob.glob(os.path.join(parts_dir, "*.json")))


MEDIA_DIR = "media/diagrams"
MEDIA_CHECKED = "2026-12-13"


def diagram_item(entry):
    return {
        "kind": "image",
        "url": "%s/%s.svg" % (MEDIA_DIR, entry["id"]),
        "license": "CC0",
        "attribution": "Authored for this project",
        "source": "original",
        "checked_at": MEDIA_CHECKED,
    }


def media_item(media, default_checked=MEDIA_CHECKED):
    item = {"kind": "image", "url": media["url"], "license": media["license"],
            "attribution": media.get("attribution", ""),
            "source": media.get("source", ""),
            "checked_at": media.get("checked_at", default_checked)}
    if media.get("frame"):
        item["frame"] = media["frame"]
    if media.get("page"):
        item["page"] = media["page"]
    if media.get("original_url"):
        item["original_url"] = media["original_url"]
    return item


def attach_media(entry, mapping):
    """GIF first, then photos, then the diagram as fallback."""
    if entry.get("media"):
        return entry
    entry = dict(entry)
    mapped = (mapping or {}).get(entry["id"]) or {}
    items = []
    if mapped.get("gif"):
        gif = media_item(mapped["gif"])
        gif["frame"] = "gif"
        items.append(gif)
    for photo in mapped.get("photos") or []:
        item = media_item(photo)
        if mapped.get("note"):
            item["note"] = mapped["note"]
        items.append(item)
    entry["media"] = items + [diagram_item(entry)]
    return entry


def build(paths, media_map=None):
    merged = []
    seen = {}
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            payload = json.load(fh)
        if not isinstance(payload, list):
            raise ValueError("%s must contain a JSON list" % path)
        for entry in payload:
            exercise_id = entry.get("id")
            if not exercise_id:
                raise ValueError("%s: entry without id: %r" % (path, entry.get("name")))
            if exercise_id in seen:
                raise ValueError(
                    "duplicate id %r in %s and %s" % (exercise_id, seen[exercise_id], path)
                )
            seen[exercise_id] = path
            merged.append(attach_media(entry, media_map))
    merged.sort(key=lambda e: ((e.get("pattern") or ""), (e.get("name") or "").lower()))
    return merged


def main(argv=None):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    parser = argparse.ArgumentParser(description="Build data/exercises.json from data/parts/*.json")
    parser.add_argument("--parts", default=os.path.join(root, "data", "parts"))
    parser.add_argument("--out", default=os.path.join(root, "data", "exercises.json"))
    parser.add_argument("--media-map", default=os.path.join(root, "data", "media_map.json"))
    args = parser.parse_args(argv)

    paths = part_paths(args.parts)
    if not paths:
        print("no parts found in %s" % args.parts)
        return 1

    media_map = {}
    if os.path.exists(args.media_map):
        with open(args.media_map, encoding="utf-8") as fh:
            media_map = json.load(fh)

    try:
        merged = build(paths, media_map=media_map)
    except ValueError as error:
        print("FAIL %s" % error)
        return 1

    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(merged, fh, indent=2, ensure_ascii=False)
        fh.write("\n")

    curated = sum(1 for e in merged if e.get("curated"))
    print("wrote %s: %d exercises from %d parts (%d curated)"
          % (args.out, len(merged), len(paths), curated))
    return 0


if __name__ == "__main__":
    sys.exit(main())
