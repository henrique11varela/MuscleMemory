#!/usr/bin/env python3
"""Validate data/exercises.json against data/vocab.json and data/sources.json.

Stdlib only. Exit code 0 when the catalogue is valid, 1 otherwise.

    uv run python .ai/tools/validate_exercises.py
    uv run python .ai/tools/validate_exercises.py --catalogue data/exercises.json
"""

import argparse
import json
import os
import re
import sys

ALLOWED_TRACKING = {"weight_reps", "reps", "duration", "distance"}

REQUIRED_KEYS = [
    "id",
    "name",
    "pattern",
    "primaryMuscles",
    "secondaryMuscles",
    "equipment",
    "homeFriendly",
    "unilateral",
    "level",
    "mechanics",
    "cues",
    "commonMistakes",
    "regressions",
    "progressions",
    "sets",
    "safety",
    "tags",
    "sources",
    "curated",
    "media",
]

ID_RE = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")

MIN_CUES = 2
MIN_MISTAKES = 1


def slugify(name):
    """Fallback id for a base-dataset exercise name."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _exists(relative_path):
    return os.path.exists(os.path.join(REPO_ROOT, relative_path))


def validate(catalogue, vocab, source_ids, known_ids):
    """Return a list of human-readable errors; an empty list means valid."""
    errors = []
    if not isinstance(catalogue, list):
        return ["catalogue must be a JSON list of exercises"]

    seen = set()
    patterns = set(vocab.get("patterns", []))
    levels = set(vocab.get("levels", []))
    mechanics = set(vocab.get("mechanics", []))
    equipment = set(vocab.get("equipment", []))
    muscles = set(vocab.get("muscles", []))
    set_schemes = set(vocab.get("set_schemes", []))

    for entry in catalogue:
        name = entry.get("name", "?") if isinstance(entry, dict) else "?"
        label = entry.get("id", name) if isinstance(entry, dict) else "?"
        if not isinstance(entry, dict):
            errors.append("entry is not an object: %r" % (entry,))
            continue

        for key in REQUIRED_KEYS:
            if key not in entry:
                errors.append("%s: missing required key %r" % (label, key))

        exercise_id = entry.get("id")
        if not isinstance(exercise_id, str) or not ID_RE.match(exercise_id):
            errors.append("%s: id format must be snake_case" % label)
        elif exercise_id in seen:
            errors.append("%s: duplicate id" % exercise_id)
        else:
            seen.add(exercise_id)

        if entry.get("pattern") not in patterns:
            errors.append("%s: unknown pattern %r" % (label, entry.get("pattern")))
        if entry.get("level") not in levels:
            errors.append("%s: unknown level %r" % (label, entry.get("level")))
        if "mechanics" in entry and entry["mechanics"] not in mechanics:
            errors.append("%s: unknown mechanics %r" % (label, entry["mechanics"]))
        if "tracking" in entry and entry["tracking"] not in ALLOWED_TRACKING:
            errors.append("%s: unknown tracking %r" % (label, entry["tracking"]))

        for field in ("primaryMuscles", "secondaryMuscles"):
            for muscle in entry.get(field) or []:
                if muscle not in muscles:
                    errors.append("%s: unknown muscle %r in %s" % (label, muscle, field))

        for item in entry.get("equipment") or []:
            if item not in equipment:
                errors.append("%s: unknown equipment %r" % (label, item))

        if isinstance(entry.get("homeFriendly"), bool) and isinstance(entry.get("equipment"), list):
            if not entry["equipment"] and not entry["homeFriendly"]:
                errors.append(
                    "%s: homeFriendly must be true when no equipment is required" % label
                )

        cues = entry.get("cues")
        if not isinstance(cues, list) or len(cues) < MIN_CUES:
            errors.append("%s: needs at least %d cues" % (label, MIN_CUES))
        elif any(not isinstance(c, str) or len(c.strip()) < 10 for c in cues):
            errors.append("%s: every cue needs to be a real sentence" % label)

        mistakes = entry.get("commonMistakes")
        if not isinstance(mistakes, list) or len(mistakes) < MIN_MISTAKES:
            errors.append("%s: needs at least %d commonMistakes" % (label, MIN_MISTAKES))

        for field in ("regressions", "progressions"):
            for ref in entry.get(field) or []:
                if ref not in known_ids:
                    errors.append("%s: dangling %s reference %r" % (label, field, ref))
                if ref == exercise_id:
                    errors.append("%s: %s references itself" % (label, field))

        sets = entry.get("sets")
        if isinstance(sets, dict):
            for scheme, value in sets.items():
                if scheme not in set_schemes:
                    errors.append("%s: unknown sets scheme %r" % (label, scheme))
                elif not isinstance(value, str) or not value.strip():
                    errors.append("%s: sets.%s must be a prescription string" % (label, scheme))
        elif "sets" in entry:
            errors.append("%s: sets must be an object" % label)

        for source in entry.get("sources") or []:
            if source not in source_ids:
                errors.append("%s: unknown source %r" % (label, source))

        media = entry.get("media")
        if not isinstance(media, list):
            errors.append("%s: media must be a list (possibly empty)" % label)
        else:
            for index, item in enumerate(media):
                if not isinstance(item, dict):
                    errors.append("%s: media[%d] must be an object" % (label, index))
                    continue
                for key in ("url", "license"):
                    if not item.get(key):
                        errors.append("%s: media[%d] needs %r" % (label, index, key))
                url = str(item.get("url") or "")
                if url and not url.startswith(("http://", "https://")) and not _exists(url):
                    errors.append("%s: media[%d] file does not exist: %s"
                                  % (label, index, url))

        if "curated" in entry and not isinstance(entry["curated"], bool):
            errors.append("%s: curated must be a boolean" % label)

        for tag in entry.get("tags") or []:
            if not isinstance(tag, str) or not ID_RE.match(tag):
                errors.append("%s: tag %r must be snake_case" % (label, tag))

    return errors


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def main(argv=None):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    parser = argparse.ArgumentParser(description="Validate the exercise catalogue.")
    parser.add_argument("--catalogue", default=os.path.join(root, "data", "exercises.json"))
    parser.add_argument("--vocab", default=os.path.join(root, "data", "vocab.json"))
    parser.add_argument("--sources", default=os.path.join(root, "data", "sources.json"))
    parser.add_argument("--base", default=os.path.join(root, "data", "exercises_base.json"))
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    catalogue = load_json(args.catalogue)
    vocab = load_json(args.vocab)
    source_ids = {s["id"] for s in load_json(args.sources).get("sources", [])}

    known_ids = {e.get("id") for e in catalogue if isinstance(e, dict)}
    if os.path.exists(args.base):
        for entry in load_json(args.base):
            name = entry.get("name")
            if name:
                known_ids.add(slugify(name))

    errors = validate(catalogue, vocab=vocab, source_ids=source_ids, known_ids=known_ids)

    if errors:
        for error in errors:
            print("FAIL %s" % error)
        print("\n%d error(s) in %s" % (len(errors), args.catalogue))
        return 1

    if not args.quiet:
        curated = sum(1 for e in catalogue if e.get("curated"))
        print(
            "OK: %d exercises validated (%d curated, %d long tail)"
            % (len(catalogue), curated, len(catalogue) - curated)
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
