#!/usr/bin/env python3
"""Search the exercise catalogue from the command line.

Thin wrapper around `core.catalogue`, the same implementation the web API uses,
so the CLI and the app can never disagree. Standard library only.

    uv run python .ai/tools/exercise_search.py "pull-up progression"
    uv run python .ai/tools/exercise_search.py --muscle chest --home-only
    uv run python .ai/tools/exercise_search.py band --equipment resistance_band --json
"""

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.catalogue import (  # noqa: E402
    BODYWEIGHT_ALIASES,
    load_base,
    load_catalogue,
    search,
)


def format_results(results):
    if not results:
        return "no match in the exercise catalogue."
    lines = []
    for index, record in enumerate(results, start=1):
        equipment = record.get("equipment") or []
        lines.append("%d. %s (%s)" % (index, record.get("name"), record.get("id")))
        lines.append(
            "   %s | %s | %s | %s"
            % (
                record.get("pattern"),
                record.get("level"),
                ", ".join(equipment) if equipment else "bodyweight",
                ", ".join(record.get("primaryMuscles") or []),
            )
        )
        cues = record.get("cues") or []
        if cues:
            lines.append("   cue: %s" % cues[0])
    return "\n".join(lines)


def to_json(results):
    keys = ("id", "name", "score", "pattern", "level", "mechanics", "equipment",
            "homeFriendly", "primaryMuscles", "secondaryMuscles", "curated", "sets")
    payload = []
    for record in results:
        item = {key: record.get(key) for key in keys}
        item["score"] = record.get("_score", 0)
        payload.append(item)
    return json.dumps(payload, indent=2)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Search the exercise catalogue.")
    parser.add_argument("query", nargs="*", help="free-text terms")
    parser.add_argument("--catalogue", default=os.path.join(ROOT, "data", "exercises.json"))
    parser.add_argument("--muscle", help="filter by muscle, e.g. chest or lats")
    parser.add_argument("--equipment", help="filter by equipment, or 'bodyweight'")
    parser.add_argument("--pattern", help="filter by movement pattern")
    parser.add_argument("--level", help="beginner, intermediate or advanced")
    parser.add_argument("--home-only", action="store_true", help="only homeFriendly entries")
    parser.add_argument("--curated-only", action="store_true", help="only authored entries")
    parser.add_argument("--any", dest="any_term", action="store_true",
                        help="match any term instead of all")
    parser.add_argument("--include-base", action="store_true",
                        help="also search the public-domain base dataset (marked uncurated)")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    records = load_catalogue(args.catalogue)
    if args.include_base:
        base_path = os.path.join(ROOT, "data", "exercises_base.json")
        if os.path.exists(base_path):
            known = {r["id"] for r in records}
            records = records + [r for r in load_base(base_path) if r["id"] not in known]

    query = " ".join(args.query)
    results = search(
        records,
        query,
        muscle=args.muscle,
        equipment=args.equipment,
        pattern=args.pattern,
        level=args.level,
        curated_only=args.curated_only,
        home_only=args.home_only,
        any_term=args.any_term,
        limit=args.limit,
    )

    if args.json:
        print(to_json(results))
    else:
        print(format_results(results))
    return 0 if results else 1


if __name__ == "__main__":
    sys.exit(main())
