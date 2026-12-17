"""Where is the field? Place search, state detection and the crops usually grown there.

* Place search: Open-Meteo geocoding (GeoNames data, free, no key), limited to India.
* Coordinates -> state: OpenStreetMap Nominatim reverse geocoding, with an offline
  nearest-state fallback so the app keeps working if that service is slow or down.
* Elevation: Open-Meteo elevation API. Above ~1200 m we suggest hill crops instead.
"""
from __future__ import annotations

import json
import math
import unicodedata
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


def suggested_crops(state_code: str, elev: float | None) -> list[str]:
    st = load()["states"].get(state_code) or {}
    hill = elev is not None and elev >= load()["_meta"]["hill_elevation_m"]
    ids = (st.get("hill_crops") if hill else None) or st.get("crops") or ["wheat", "mustard", "chickpea", "potato"]
    known = {c["id"] for c in crops.all_crops()}
    return [i for i in ids if i in known]


def describe(lat: float, lon: float) -> dict:
    lat, lon = round(lat, 3), round(lon, 3)  # ~100 m: better cache hits, no need for more precision
    info = _reverse(lat, lon)
    elev = elevation(lat, lon)
    st = load()["states"][info["state_code"]]
    return {
        **info,
        "state": st["name"],
        "elevation": elev,
        "hill": elev is not None and elev >= load()["_meta"]["hill_elevation_m"],
        "suggested_crops": suggested_crops(info["state_code"], elev),
    }
