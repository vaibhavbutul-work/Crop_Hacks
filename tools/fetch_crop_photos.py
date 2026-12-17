"""Download one openly licensed photo per crop from Wikimedia Commons, with credits.

Usage:  python tools/fetch_crop_photos.py
Writes app/assets/crops/<id>.jpg, app/assets/crops/credits.json and CREDITS.md.

Each crop maps to a Commons file chosen by the team (or, if none is set, the lead image of
its English Wikipedia article). Only free licences (CC0 / public domain / CC BY / CC BY-SA)
are accepted; anything else is skipped and reported.
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app" / "assets" / "crops"
UA = {"User-Agent": "paala-pehredaar/0.1 (hackathon prototype; crop photo credits script)"}
ALLOWED = re.compile(r"^(cc0|public domain|pd|cc by(-sa)?( \d\.\d)?|cc-by(-sa)?-\d\.\d)", re.I)

# crop id -> English Wikipedia article (lead image) or "File:..." on Commons
SOURCES = {
    "wheat": "Wheat", "barley": "Barley", "mustard": "File:Mustard field near Chandigarh.jpg", "chickpea": "File:CSIRO ScienceImage 3223 Chickpeas in glasshouse.jpg",
    "lentil": "Lentil", "peas": "Pea", "potato": "Potato", "tomato": "Tomato", "brinjal": "Eggplant",
    "chilli": "Chili pepper", "okra": "Okra", "cabbage": "File:2025-11-01 Cabbage field near Ferrel.jpg", "cauliflower": "Cauliflower",
    "onion": "Onion", "garlic": "search:garlic bulbs harvest", "carrot": "Carrot", "radish": "Radish", "spinach": "Spinach",
    "coriander": "search:coriander plants field", "cumin": "File:Cumin plant, Rajasthan (1).png", "fenugreek": "File:Aesthetic bunch of fenugreek greens.jpg", "linseed": "File:Field of flax (nick-od) 1.jpg",
    "sunflower": "File:A sunny day (2674785260).jpg", "safflower": "File:Carthamus tinctorius - 2024 May 7.jpeg", "maize": "File:A winter crop of maize near Sei dam in Kotra tehsil, Udaipur district, Rajasthan, in May 2019.jpg", "rice_boro": "Rice",
    "sugarcane": "File:Canass.JPG", "cotton": "Cotton", "strawberry": "Garden strawberry", "mango": "Mango",
    "banana": "Banana", "papaya": "File:0121Fc. Carica papaya.jpg", "guava": "Guava", "citrus": "Kinnow", "grapes": "Grape",
    "pomegranate": "File:Cracked pomegranate on a tree.jpg", "apple": "File:Apple Blossom @ Manali.jpg", "tea": "File:Darjeeling, India, Tea plantations on hills.jpg", "coffee": "Coffea arabica",
    "saffron": "Saffron",
}


def fetch(url: str) -> bytes:
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 4:
                raise
            time.sleep(5 * (attempt + 1))  # polite back-off when Wikimedia rate-limits us
    raise RuntimeError("unreachable")


def get(url: str, params: dict) -> dict:
    for attempt in range(5):
        data = json.loads(fetch(f"{url}?{urllib.parse.urlencode(params)}").decode("utf-8"))
        if "query" in data:
            return data
        time.sleep(5 * (attempt + 1))  # API-level rate limit / maxlag error: wait and retry
    raise RuntimeError(f"Wikimedia API error: {data.get('error')}")


def search_files(query: str) -> list[str]:
    data = get("https://commons.wikimedia.org/w/api.php", {
        "action": "query", "list": "search", "srsearch": f"{query} filetype:bitmap", "srnamespace": 6,
        "srlimit": 10, "format": "json",
    })
    return [hit["title"] for hit in data["query"]["search"]]


def lead_file(article: str) -> str | None:
    data = get("https://en.wikipedia.org/w/api.php", {
        "action": "query", "prop": "pageimages", "piprop": "original|name", "titles": article,
        "redirects": 1, "format": "json",
    })
    for page in data["query"]["pages"].values():
        if page.get("pageimage"):
            return "File:" + page["pageimage"]
    return None


def strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def file_info(title: str) -> dict | None:
    data = get("https://commons.wikimedia.org/w/api.php", {
        "action": "query", "prop": "imageinfo", "titles": title, "iiprop": "url|extmetadata|mime",
        "iiurlwidth": 480, "format": "json",
    })
    for page in data["query"]["pages"].values():
        if "imageinfo" not in page:
            return None
        ii = page["imageinfo"][0]
        meta = ii.get("extmetadata", {})
        return {
            "file": title,
            "thumb": ii.get("thumburl") or ii["url"],
            "mime": ii.get("mime"),
            "page": ii.get("descriptionurl"),
            "license": strip_html(meta.get("LicenseShortName", {}).get("value", "")),
            "license_url": meta.get("LicenseUrl", {}).get("value"),
            "artist": strip_html(meta.get("Artist", {}).get("value", "")) or "Unknown",
        }
    return None


def main(only: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    credits_path = OUT / "credits.json"
    credits = json.loads(credits_path.read_text(encoding="utf-8")) if credits_path.exists() else {}
    for crop_id, source in SOURCES.items():
        if only and crop_id not in only:
            continue
        if source.startswith("File:"):
            candidates = [source]
        elif source.startswith("search:"):
            candidates = search_files(source.removeprefix("search:"))
        else:
            candidates = [t for t in [lead_file(source)] if t]
        info = None
        for title in candidates:
            cand = file_info(title)
            if cand and ALLOWED.match(cand["license"]) and cand["mime"] in ("image/jpeg", "image/png", "image/webp"):
                info = cand
                break
            print(f"     {crop_id}: rejected {title} ({cand and cand['license']!r}, {cand and cand['mime']})")
        if not info:
            print(f"SKIP {crop_id}: no freely licensed image for {source}")
            continue
        (OUT / f"{crop_id}.jpg").write_bytes(fetch(info["thumb"]))
        credits[crop_id] = {k: info[k] for k in ("file", "page", "license", "license_url", "artist")}
        print(f"OK   {crop_id}: {info['file']} ({info['license']}, {info['artist'][:40]})")
        time.sleep(1.5)

    credits_path.write_text(json.dumps(credits, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = ["# Crop photo credits", "", "All photos are from Wikimedia Commons under free licences. "
             "Thumbnails are used unmodified apart from resizing by Wikimedia (and, for cumin, conversion from PNG to JPEG).", "",
             "| Crop | File | Author | Licence |", "|---|---|---|---|"]
    for crop_id in sorted(credits):
        c = credits[crop_id]
        lic = f"[{c['license']}]({c['license_url']})" if c.get("license_url") else c["license"]
        lines.append(f"| {crop_id} | [{c['file']}]({c['page']}) | {c['artist'].replace('|', '/')} | {lic} |")
    (OUT / "CREDITS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
