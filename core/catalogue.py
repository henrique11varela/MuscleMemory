"""Catalogue logic, shared by the Flask app and the command-line tools.

Standard library only: `.ai/tools/` must keep working without the app's
dependencies, and the API must never disagree with the CLI.
"""

from __future__ import annotations

import json
import re

WEIGHT_NAME = 6
WEIGHT_MUSCLE = 4
WEIGHT_TAG = 4
WEIGHT_CLASSIFICATION = 3
WEIGHT_BODY = 1
WEIGHT_NAME_PREFIX = 2

BODYWEIGHT_ALIASES = {"bodyweight", "body_weight", "none", "no_equipment"}

BASE_MUSCLES = {
    "abdominals": "core",
    "middle back": "upper_back",
    "lower back": "lower_back",
    "shoulders": "anterior_deltoid",
    "glutes": "glute_max",
}

BASE_EQUIPMENT = {
    "body only": [],
    "dumbbell": ["dumbbell"],
    "barbell": ["barbell"],
    "e-z curl bar": ["barbell"],
    "kettlebells": ["kettlebell"],
    "bands": ["resistance_band"],
}

BASE_HOME_EQUIPMENT = {"dumbbell", "kettlebells", "bands", "body only"}


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")


# --------------------------------------------------------------------------- #
# public-domain base dataset


def _map_muscles(names):
    mapped = []
    for name in names or []:
        key = str(name).lower()
        muscle = BASE_MUSCLES.get(key, key.replace(" ", "_"))
        if muscle not in mapped:
            mapped.append(muscle)
    return mapped


def _base_pattern(entry, muscles):
    name = str(entry.get("name") or "").lower()
    force = str(entry.get("force") or "").lower()
    if "abdominals" in muscles:
        return "core"
    if "squat" in name:
        return "squat"
    if "lunge" in name:
        return "lunge"
    if force == "push":
        return "horizontal_push" if "chest" in muscles else "vertical_push"
    if force == "pull":
        return "vertical_pull" if {"lats", "biceps"} & muscles else "horizontal_pull"
    if force == "static":
        return "skill"
    if {"hamstrings", "glutes"} & muscles:
        return "hinge"
    return "accessory"


def load_base(path):
    """Load the public-domain dataset and normalise it into catalogue shape."""
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)

    records = []
    for entry in raw:
        raw_equipment = str(entry.get("equipment") or "").lower()
        records.append({
            "id": slugify(entry.get("name")),
            "name": entry.get("name"),
            "pattern": _base_pattern(
                entry, {str(m).lower() for m in entry.get("primaryMuscles") or []}),
            "level": "advanced" if entry.get("level") == "expert" else entry.get("level"),
            "mechanics": entry.get("mechanic"),
            "primaryMuscles": _map_muscles(entry.get("primaryMuscles")),
            "secondaryMuscles": _map_muscles(entry.get("secondaryMuscles")),
            "equipment": BASE_EQUIPMENT.get(raw_equipment, []),
            "homeFriendly": raw_equipment in BASE_HOME_EQUIPMENT,
            "tags": ["uncurated"],
            "cues": list(entry.get("instructions") or []),
            "commonMistakes": [],
            "curated": False,
            "sources": ["free_exercise_db"],
        })
    return records


def load_catalogue(path):
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise SystemExit("catalogue must be a JSON list: %s" % path)
    return data


# --------------------------------------------------------------------------- #
# search


def _haystack(record):
    def text(value):
        return str(value).lower() if value is not None else ""

    body = [text(record.get("name"))]
    for field in ("cues", "commonMistakes", "safety", "regressions", "progressions"):
        for item in record.get(field) or []:
            body.append(text(item))

    return {
        WEIGHT_NAME: text(record.get("name")) + " " + " ".join(
            text(alias) for alias in record.get("aliases") or []),
        WEIGHT_MUSCLE: " ".join(
            text(m) for m in (record.get("primaryMuscles") or [])
            + (record.get("secondaryMuscles") or [])),
        WEIGHT_TAG: " ".join(text(t) for t in record.get("tags") or []),
        WEIGHT_CLASSIFICATION: " ".join([
            text(record.get("pattern")), text(record.get("level")),
            text(record.get("mechanics")),
            " ".join(text(e) for e in record.get("equipment") or []),
        ]),
        WEIGHT_BODY: " ".join(body),
    }


def _score(record, terms, any_term):
    haystack = _haystack(record)
    name = str(record.get("name") or "").lower()
    total = 0
    matched = 0
    for term in terms:
        term_score = 0
        for weight, text in haystack.items():
            if term in text:
                term_score += weight
        if name.startswith(term):
            term_score += WEIGHT_NAME_PREFIX
        if term_score:
            matched += 1
            total += term_score
        elif not any_term:
            return 0
    if not any_term and matched != len(terms):
        return 0
    return total


def search(records, query="", muscle=None, equipment=None, pattern=None, level=None,
           curated_only=False, home_only=False, any_term=False, limit=5):
    terms = [t for t in str(query).lower().replace(",", " ").split() if t]
    results = []

    for record in records:
        if muscle and muscle.lower() not in [
                m.lower() for m in (record.get("primaryMuscles") or [])
                + (record.get("secondaryMuscles") or [])]:
            continue
        if pattern and (record.get("pattern") or "").lower() != pattern.lower():
            continue
        if level and (record.get("level") or "").lower() != level.lower():
            continue
        if curated_only and not record.get("curated"):
            continue
        if home_only and not record.get("homeFriendly"):
            continue
        if equipment:
            wanted = equipment.lower().replace(" ", "_")
            if wanted in BODYWEIGHT_ALIASES:
                if record.get("equipment"):
                    continue
            elif wanted not in [e.lower() for e in record.get("equipment") or []]:
                continue

        score = _score(record, terms, any_term)
        if terms and score == 0:
            continue
        results.append((score, record))

    results.sort(key=lambda pair: (-pair[0], (pair[1].get("name") or "").lower()))
    if limit and limit > 0:
        results = results[:limit]
    return [record for _, record in results]


# --------------------------------------------------------------------------- #
# catalogue object used by the app


class Catalogue:
    """Loaded exercise catalogue with search, facets and ladder lookup."""

    def __init__(self, entries):
        self.entries = list(entries)
        self.by_id = {entry["id"]: entry for entry in self.entries}

    @classmethod
    def load(cls, path):
        return cls(load_catalogue(path))

    @property
    def count(self):
        return len(self.entries)

    def get(self, exercise_id):
        return self.by_id.get(exercise_id)

    def search(self, query="", **kwargs):
        return search(self.entries, query, **kwargs)

    def facets(self):
        def unique(values):
            return sorted({value for value in values if value})

        muscles, equipment, patterns, levels = [], [], [], []
        for entry in self.entries:
            muscles.extend(entry.get("primaryMuscles") or [])
            muscles.extend(entry.get("secondaryMuscles") or [])
            equipment.extend(entry.get("equipment") or [])
            patterns.append(entry.get("pattern"))
            levels.append(entry.get("level"))
        return {
            "muscles": unique(muscles),
            "equipment": unique(equipment),
            "patterns": unique(patterns),
            "levels": unique(levels),
        }

    def related(self, exercise_id):
        entry = self.get(exercise_id) or {}
        out = {}
        for field in ("regressions", "progressions", "aliases"):
            if field == "aliases":
                continue
            resolved = []
            for ref in entry.get(field) or []:
                target = self.get(ref)
                if target:
                    resolved.append(target)
            out[field] = resolved
        return out

    def stats(self):
        with_photos = sum(1 for e in self.entries if len(e.get("media") or []) > 1)
        bodyweight = sum(1 for e in self.entries if not e.get("equipment"))
        home = sum(1 for e in self.entries if e.get("homeFriendly"))
        return {
            "total": self.count,
            "with_photos": with_photos,
            "bodyweight": bodyweight,
            "home_friendly": home,
        }
