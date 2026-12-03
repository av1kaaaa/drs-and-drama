"""One-off: fetch driver portraits from Wikipedia and store them locally.

Run once, from the project root:

    venv/Scripts/python.exe scripts/fetch_driver_photos.py

Writes f1/static/f1/img/drivers/<driverId>.jpg and data/driver_photos.json
(id -> file, title, source). Anything it cannot resolve falls back to a
monogram in the template, so the run is safe to repeat and safe to abort.
Only freely licensed page images are requested (Wikipedia's default).
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "f1" / "static" / "f1" / "img" / "drivers"
MANIFEST = DATA_DIR / "driver_photos.json"

API = "https://en.wikipedia.org/w/api.php"
UA = "DRS-and-DRAMA/1.0 (local F1 analytics project; contact: project owner)"
BATCH = 10
SIZE = 480


def load_drivers() -> list[dict]:
    import csv

    with open(DATA_DIR / "drivers.csv", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def api(params: dict, attempts: int = 6) -> dict:
    query = urllib.parse.urlencode({**params, "format": "json", "formatversion": "2", "maxlag": "5"})
    delay = 15
    for attempt in range(1, attempts + 1):
        request = urllib.request.Request(f"{API}?{query}", headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == attempts:
                raise
            print(f"  429, backing off {delay}s")
            time.sleep(delay)
            delay *= 2
    return {}


def page_images(titles: list[str]) -> dict[str, dict]:
    """Return {final_title: page} for a batch of requested titles."""
    data = api({
        "action": "query",
        "prop": "pageimages",
        "piprop": "thumbnail",
        "pithumbsize": str(SIZE),
        "redirects": "1",
        "titles": "|".join(titles),
    })
    query = data.get("query") or {}
    pages = {page.get("title", ""): page for page in query.get("pages", []) if page.get("title")}
    alias = {}
    for key in ("normalized", "redirects"):
        for entry in query.get(key, []):
            alias[entry["from"]] = entry["to"]

    resolved = {}
    for title in titles:
        current, hops = title, 0
        while current in alias and hops < 4:
            current = alias[current]
            hops += 1
        page = pages.get(current) or pages.get(title)
        if page:
            resolved[title] = page
    return resolved


def download(url: str, target: Path) -> bool:
    try:
        request = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(request, timeout=45) as response:
            payload = response.read()
        if len(payload) < 1024:
            return False
        target.write_bytes(payload)
        return True
    except Exception:
        return False


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    drivers = load_drivers()
    existing = {}
    if MANIFEST.exists():
        try:
            existing = json.loads(MANIFEST.read_text(encoding="utf-8"))
        except ValueError:
            existing = {}

    wanted = []
    for row in drivers:
        driver_id = (row.get("driverId") or "").strip()
        forename = (row.get("forename") or "").strip()
        surname = (row.get("surname") or "").strip()
        name = f"{forename} {surname}".strip()
        if driver_id and name and driver_id not in existing:
            wanted.append((driver_id, name))

    print(f"{len(wanted)} drivers, {len(existing)} already mapped")

    matches: dict[str, dict] = {}
    batches = [wanted[i:i + BATCH] for i in range(0, len(wanted), BATCH)]
    if not wanted:
        print("nothing new to fetch")
        return 0
    for index, batch in enumerate(batches, start=1):
        titles = [name for _, name in batch]
        try:
            found = page_images(titles)
        except Exception as error:  # network hiccup: skip the batch
            print(f"  batch {index} failed: {error}")
            continue
        for driver_id, name in batch:
            page = found.get(name)
            thumb = (page or {}).get("thumbnail") or {}
            if thumb.get("source"):
                matches[driver_id] = {
                    "title": page.get("title", name),
                    "url": thumb["source"],
                }
        if index % 5 == 0 or index == len(batches):
            print(f"  resolved {len(matches)} / {index * BATCH} checked")
        time.sleep(2.5)

    print(f"downloading {len(matches)} portraits…")

    def fetch(item):
        driver_id, meta = item
        target = OUT_DIR / f"{driver_id}.jpg"
        if target.exists() and target.stat().st_size > 1024:
            return driver_id, meta, True
        return driver_id, meta, download(meta["url"], target)

    # Keep every entry already recorded, so re-runs only add to the manifest.
    manifest = {
        key: value
        for key, value in existing.items()
        if (OUT_DIR / f"{key}.jpg").exists()
    }
    done = 0
    with ThreadPoolExecutor(max_workers=6) as pool:
        for driver_id, meta, ok in pool.map(fetch, matches.items()):
            if not ok:
                continue
            done += 1
            manifest[driver_id] = {
                "file": f"f1/img/drivers/{driver_id}.jpg",
                "title": meta["title"],
                "source": "https://en.wikipedia.org/wiki/" + meta["title"].replace(" ", "_"),
            }
            if done % 50 == 0:
                print(f"  {done} downloaded")

    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"done: {len(manifest)} portraits, manifest at {MANIFEST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
