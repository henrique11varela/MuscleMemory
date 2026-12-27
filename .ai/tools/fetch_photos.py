#!/usr/bin/env python3
"""Download the remote exercise photos into media/photos/ and relink them.

`data/media_map.json` records where each photo comes from. This tool fetches
those files once, stores them next to the diagrams, and rewrites the map so the
app never depends on a third-party host at runtime. The origin URL is kept as
`original_url`, and licence/attribution are untouched.

    uv run python .ai/tools/fetch_photos.py --dry-run
    uv run python .ai/tools/fetch_photos.py
"""

import argparse
import concurrent.futures
import json
import os
import re
import sys
import urllib.error
import urllib.request

PHOTO_DIR = "media/photos"
UA = "muscle-memory/0.1 (local personal project)"
EXTENSIONS = (".jpg", ".jpeg", ".png", ".gif", ".webp")


def frame_name(index):
    if index == 0:
        return "start"
    if index == 1:
        return "end"
    return "frame%d" % (index + 1)


def local_path(exercise_id, frame, url):
    clean = str(url).split("?")[0].split("#")[0]
    ext = os.path.splitext(clean)[1].lower()
    if ext not in EXTENSIONS:
        ext = ".jpg"
    if ext == ".jpeg":
        ext = ".jpg"
    return "%s/%s/%s%s" % (PHOTO_DIR, exercise_id, frame, ext)


def is_remote(url):
    return str(url).startswith(("http://", "https://"))


def plan(mapping):
    """Every remote photo URL in the map, de-duplicated."""
    urls = []
    for entry in mapping.values():
        for photo in entry.get("photos") or []:
            url = photo.get("url")
            if url and is_remote(url) and url not in urls:
                urls.append(url)
    return urls


def rewrite_entry(exercise_id, entry, downloaded):
    photos = []
    for index, photo in enumerate(entry.get("photos") or []):
        photo = dict(photo)
        url = photo.get("url")
        if url and url in downloaded and is_remote(url):
            photo["original_url"] = url
            photo["url"] = local_path(exercise_id, photo.get("frame") or frame_name(index), url)
        photos.append(photo)
    out = dict(entry)
    out["photos"] = photos
    return out


def download(url, root, verbose=False):
    clean = url.split("?")[0]
    ext = os.path.splitext(clean)[1].lower()
    if ext not in EXTENSIONS:
        ext = ".jpg"
    if ext == ".jpeg":
        ext = ".jpg"
    target_dir = os.path.join(root, PHOTO_DIR, "_cache")
    os.makedirs(target_dir, exist_ok=True)
    cached = os.path.join(target_dir, re.sub(r"[^A-Za-z0-9]+", "_", clean)[-120:] + ext)
    if os.path.exists(cached) and os.path.getsize(cached) > 1000:
        return cached
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(request, timeout=45) as response, open(cached, "wb") as fh:
            fh.write(response.read())
        return cached
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as error:
        print("FAIL %s (%s)" % (url, error), file=sys.stderr)
        return None


def main(argv=None):
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    parser = argparse.ArgumentParser(description="Vendor remote exercise photos locally.")
    parser.add_argument("--map", default=os.path.join(root, "data", "media_map.json"))
    parser.add_argument("--root", default=root)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args(argv)

    with open(args.map, encoding="utf-8") as fh:
        mapping = json.load(fh)

    urls = plan(mapping)
    print("%d remote photo(s) to fetch" % len(urls))
    if args.dry_run:
        for url in urls[:5]:
            print("  would fetch", url)
        return 0

    downloaded = set()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        results = pool.map(lambda u: (u, download(u, args.root)), urls)
        cached = {}
        for url, path in results:
            if path:
                downloaded.add(url)
                cached[url] = path

    written = 0
    total_bytes = 0
    for exercise_id, entry in mapping.items():
        for index, photo in enumerate(entry.get("photos") or []):
            url = photo.get("url")
            if url not in cached:
                continue
            frame = photo.get("frame") or frame_name(index)
            target = os.path.join(args.root, local_path(exercise_id, frame, url))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(cached[url], "rb") as src, open(target, "wb") as dst:
                dst.write(src.read())
            written += 1
            total_bytes += os.path.getsize(target)

    updated = {eid: rewrite_entry(eid, entry, downloaded) for eid, entry in mapping.items()}
    with open(args.map, "w", encoding="utf-8") as fh:
        json.dump(updated, fh, indent=1)
        fh.write("\n")

    cache_dir = os.path.join(args.root, PHOTO_DIR, "_cache")
    if os.path.isdir(cache_dir):
        for name in os.listdir(cache_dir):
            os.remove(os.path.join(cache_dir, name))
        os.rmdir(cache_dir)

    print("wrote %d photo(s), %.1f MB, into %s" % (written, total_bytes / 1024 / 1024, PHOTO_DIR))
    print("relinked %d/%d remote photo(s) in %s" % (len(downloaded), len(urls), args.map))
    return 0 if len(downloaded) == len(urls) else 1


if __name__ == "__main__":
    sys.exit(main())
