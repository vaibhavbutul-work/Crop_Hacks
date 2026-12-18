"""Low-lying fields (cold-air pooling).

On clear, calm nights the coldest air slides downhill and collects in hollows and valley floors, so a field
lying lower than the land around it can be several degrees colder than a ~10 km forecast cell suggests.
We compare the field's elevation with a ring of 8 points about 3 km away (Open-Meteo elevation API, 90 m
Copernicus DEM) and add extra cooling for fields that sit lower:

    pooling = min(MAX_POOLING_C, depth_m * C_PER_100M / 100)       (only when depth >= MIN_DEPTH_M)

frost.assess applies it in proportion to each hour's radiative cooling, so it counts only on clear, calm hours.
The rate is a conservative estimate from valley cold-pool studies (night-time inversions of a few °C over
50-200 m of relief; e.g. Whiteman, "Mountain Meteorology", 2000). Fields above their surroundings get no bonus:
we never make a field look safer than the forecast.
"""
from __future__ import annotations

import json
import math
import urllib.parse
import urllib.request
from functools import lru_cache

from .events import touch

ELEVATION_URL = "https://api.open-meteo.com/v1/elevation"
RING_KM = 3.0
C_PER_100M = 2.0
MAX_POOLING_C = 2.0
MIN_DEPTH_M = 10.0


def _ring(lat: float, lon: float) -> list[tuple[float, float]]:
    dlat = RING_KM / 111.0
    dlon = RING_KM / (111.0 * max(0.2, math.cos(math.radians(lat))))
    return [(lat + dlat * math.sin(a), lon + dlon * math.cos(a)) for a in (i * math.pi / 4 for i in range(8))]


def _elevations(points: list[tuple[float, float]]) -> list[float]:
    q = urllib.parse.urlencode({"latitude": ",".join(f"{p[0]:.4f}" for p in points),
                                "longitude": ",".join(f"{p[1]:.4f}" for p in points)})
    touch("open-meteo", "elevation")
    req = urllib.request.Request(f"{ELEVATION_URL}?{q}", headers={"User-Agent": "paala-pehredaar/1.0"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return [float(x) for x in json.load(r)["elevation"]]


def pooling_from(field_m: float, ring_m: list[float]) -> dict:
    depth = sum(ring_m) / len(ring_m) - field_m
    pooling = min(MAX_POOLING_C, depth * C_PER_100M / 100.0) if depth >= MIN_DEPTH_M else 0.0
    return {"field_m": round(field_m), "surroundings_m": round(sum(ring_m) / len(ring_m)),
            "lower_by_m": round(depth), "pooling_c": round(pooling, 1)}


@lru_cache(maxsize=4096)
def _lookup(lat3: float, lon3: float) -> dict | None:
    try:
        elev = _elevations([(lat3, lon3), *_ring(lat3, lon3)])
    except Exception:  # noqa: BLE001 - terrain is a refinement; without it we use the plain forecast
        return None
    return pooling_from(elev[0], elev[1:])


def terrain_for(lat: float, lon: float) -> dict:
    """{field_m, surroundings_m, lower_by_m, pooling_c}; pooling_c 0 when unknown or not low-lying."""
    got = _lookup(round(lat, 3), round(lon, 3))
    return got or {"field_m": None, "surroundings_m": None, "lower_by_m": None, "pooling_c": 0.0}
