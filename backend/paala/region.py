"""Where is the field? Place search, state detection and the crops usually grown there.

* Place search: Open-Meteo geocoding (GeoNames data, free, no key), limited to India.
* Coordinates -> state: OpenStreetMap Nominatim reverse geocoding, with an offline
  nearest-state fallback so the app keeps working if that service is slow or down.
* Elevation: Open-Meteo elevation API. Above ~1200 m we suggest hill crops instead.
"""
from __future__ import annotations

import difflib
import json
import math
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

from . import crops
from .weather import _get_json

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"
REVERSE_URL = "https://nominatim.openstreetmap.org/reverse"
DATA = Path(__file__).parent / "data" / "regions.json"


@lru_cache(maxsize=1)
def load() -> dict:
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).casefold().replace("&", "and").strip()


def state_code_for_name(name: str | None) -> str | None:
    if not name:
        return None
    n = _norm(name)
    for code, st in load()["states"].items():
        if _norm(st["name"]) == n:
            return code
    for code, st in load()["states"].items():  # e.g. "Jammu & Kashmir", "NCT of Delhi"
        if _norm(st["name"]) in n or n in _norm(st["name"]):
            return code
    return None


def nearest_state(lat: float, lon: float) -> str:
    best, best_d = "IN-DL", float("inf")
    for code, st in load()["states"].items():
        clat, clon = st["centroid"]
        d = math.hypot(lat - clat, (lon - clon) * math.cos(math.radians(lat)))
        if d < best_d:
            best, best_d = code, d
    return best


def search_places(query: str, lang: str = "en", limit: int = 8) -> list[dict]:
    query = query.strip()
    if len(query) < 2:
        return []
    params = {"name": query, "count": limit, "countryCode": "IN", "language": lang if lang in ("en", "hi") else "en", "format": "json"}
    results = _get_json(GEOCODE_URL, params, timeout=8).get("results") or []
    return [
        {
            "name": r["name"],
            "district": r.get("admin2"),
            "state": r.get("admin1"),
            "state_code": state_code_for_name(r.get("admin1")),
            "lat": round(r["latitude"], 4),
            "lon": round(r["longitude"], 4),
            "elevation": r.get("elevation"),
        }
        for r in results
    ]


@lru_cache(maxsize=2048)
def _reverse(lat: float, lon: float) -> dict:
    try:
        req_params = {"lat": lat, "lon": lon, "format": "jsonv2", "zoom": 10, "accept-language": "en"}
        data = _get_json(REVERSE_URL, req_params, timeout=4)
        addr = data.get("address") or {}
        code = addr.get("ISO3166-2-lvl4") or state_code_for_name(addr.get("state"))
        if code and code in load()["states"]:
            place = addr.get("village") or addr.get("town") or addr.get("city") or addr.get("county")
            return {"state_code": code, "district": addr.get("state_district"), "place": place, "source": "osm"}
    except Exception:  # noqa: BLE001 - fall back to the offline estimate
        pass
    return {"state_code": nearest_state(lat, lon), "district": None, "place": None, "source": "nearest"}


@lru_cache(maxsize=2048)
def elevation(lat: float, lon: float) -> float | None:
    try:
        return float(_get_json(ELEVATION_URL, {"latitude": lat, "longitude": lon}, timeout=4)["elevation"][0])
    except Exception:  # noqa: BLE001
        return None


IP_LOCATE_URL = "https://ipapi.co/{ip}json/"


def approximate_from_ip(ip: str | None) -> dict | None:
    """City-level guess from the caller's internet connection. Often wrong in India (it can point at the
    provider's gateway hundreds of km away), so the app only offers it for the farmer to confirm."""
    private = not ip or ip.startswith(("127.", "10.", "192.168.", "172.", "::1", "fe80", "fc", "fd"))
    try:
        data = _get_json(IP_LOCATE_URL.format(ip="" if private else f"{ip}/"), {}, timeout=5)
    except Exception:  # noqa: BLE001
        return None
    if data.get("country_code") != "IN" or data.get("latitude") is None:
        return None
    return {
        "lat": round(float(data["latitude"]), 3),
        "lon": round(float(data["longitude"]), 3),
        "city": data.get("city"),
        "state": data.get("region"),
        "approximate": True,
    }


OFFICIAL = Path(__file__).parent / "data" / "region_crops.json"
MAX_SUGGESTED = 12


@lru_cache(maxsize=1)
def official() -> dict:
    """Area sown per crop by state and district (DES, Govt. of India), built by tools/build_region_crops.py."""
    with open(OFFICIAL, encoding="utf-8") as f:
        return json.load(f)


def _key(name: str) -> str:
    s = _norm(name).replace("&", "and")
    s = re.sub(r"\b(district|dist|the)\b", "", s)
    return re.sub(r"[^a-z]", "", s)


def _sound(key: str) -> str:
    """Rough sound-alike key for Indian place-name transliterations."""
    s = key.replace("h", "").replace("oo", "u").replace("ee", "i").replace("y", "i").replace("w", "v").replace("aa", "a")
    return re.sub(r"(.)\1+", r"\1", s)


def season_for(month: int) -> str:
    """Rabi (winter) Oct-Apr, kharif (monsoon) May-Sep. Frost only matters in rabi."""
    return "rabi" if month >= 10 or month <= 4 else "kharif"


def _official_ranking(state_name: str, district: str | None, season: str) -> tuple[list[dict], str | None, dict | None]:
    st = official()["states"].get(_key(state_name))
    if not st:
        return [], None, None
    if district:
        dkey = _key(district)
        districts = st["districts"]
        match = districts.get(dkey)
        if not match:  # spelling differences, e.g. "Hugli" vs "Hooghly", "Barddhaman" vs "Burdwan"
            by_sound = {_sound(k): k for k in districts}
            hit = by_sound.get(_sound(dkey))
            if not hit:
                close = difflib.get_close_matches(_sound(dkey), list(by_sound), n=1, cutoff=0.8)
                hit = by_sound[close[0]] if close else None
            match = districts[hit] if hit else None
        if match and len(match.get(season, [])) >= 3:
            return match[season], match["name"], st
    return st["seasons"].get(season, []), None, st


def suggested(state_code: str, state_name: str, district: str | None, elev: float | None, month: int) -> dict:
    """Crops usually grown at this place this season, most widely sown first, each tagged with its source."""
    curated = load()["states"].get(state_code) or {}
    hill = elev is not None and elev >= load()["_meta"]["hill_elevation_m"]
    season = season_for(month)
    ranking, matched_district, st = _official_ranking(state_name, district, season)
    known = {c["id"] for c in crops.all_crops()}

    items: list[dict] = []
    seen: set[str] = set()

    def add(cid: str, source: str, ha: int | None = None):
        if cid in known and cid not in seen and len(items) < MAX_SUGGESTED:
            seen.add(cid)
            items.append({"id": cid, "source": source, "ha": ha})

    if hill:  # orchards and plantations dominate the hills but are missing from the recent official series
        for cid in curated.get("hill_crops", []):
            add(cid, "curated")
    top_ha = ranking[0]["ha"] if ranking else 0
    for row in ranking:
        if row["ha"] >= max(100, 0.01 * top_ha):  # skip token areas so locally important curated crops still fit
            add(row["id"], "official", row["ha"])
    for cid in curated.get("crops", []):  # crops the official series does not track (cumin, fenugreek, ...)
        add(cid, "curated")
    if not items:
        for cid in ("wheat", "mustard", "chickpea", "potato"):
            add(cid, "curated")

    src = official()["_source"]
    return {
        "season": season,
        "scope": "district" if matched_district else ("state" if ranking else "curated"),
        "matched_district": matched_district,
        "years": st["years"] if st and ranking else None,
        "source": f"{src['publisher']} ({src['dataset']})",
        "crops": items,
    }


def suggested_crops(state_code: str, elev: float | None, month: int = 12, district: str | None = None) -> list[str]:
    name = load()["states"].get(state_code, {}).get("name", "")
    return [c["id"] for c in suggested(state_code, name, district, elev, month)["crops"]]


def describe(lat: float, lon: float, month: int | None = None) -> dict:
    lat, lon = round(lat, 3), round(lon, 3)  # ~100 m: better cache hits, no need for more precision
    info = _reverse(lat, lon)
    elev = elevation(lat, lon)
    st = load()["states"][info["state_code"]]
    month = month or datetime.now(timezone(timedelta(hours=5, minutes=30))).month
    sugg = suggested(info["state_code"], st["name"], info.get("district"), elev, month)
    return {
        **info,
        "state": st["name"],
        "elevation": elev,
        "hill": elev is not None and elev >= load()["_meta"]["hill_elevation_m"],
        "suggested_crops": [c["id"] for c in sugg["crops"]],
        "crop_data": sugg,
    }
