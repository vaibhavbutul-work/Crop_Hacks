"""Weather data from Open-Meteo (free, no API key).

Three sources:
  * forecast  - deterministic hourly forecast (best-match blend of ECMWF / GFS / ICON)
  * ensemble  - 30-50 perturbed members, used to turn "maybe frost" into a probability
  * archive   - ERA5 reanalysis, used for Replay mode on real past frost nights

Only the Python standard library is used so the Lambda package stays tiny.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from .events import touch

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ENSEMBLE_URL = "https://ensemble-api.open-meteo.com/v1/ensemble"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

HOURLY_VARS = ["temperature_2m", "dew_point_2m", "cloud_cover", "wind_speed_10m"]
TIMEZONE = "Asia/Kolkata"  # the product is India-only, so one fixed zone
ENSEMBLE_MODELS = ("ecmwf_ifs025", "gfs_seamless")

NIGHT_START_HOUR = 17  # 5 PM on the evening of the night
NIGHT_END_HOUR = 9     # 9 AM the next morning


@dataclass
class NightWeather:
    """Hourly weather for one night (evening of `night_of` to next morning)."""

    lat: float
    lon: float
    night_of: date
    times: list[datetime]
    temp: list[float]
    dew: list[float]
    cloud: list[float]
    wind: list[float]
    members: list[list[float]] = field(default_factory=list)  # ensemble temperature per member, aligned to `times`
    source: str = "forecast"
    elevation: float | None = None


def grid_cell(lat: float, lon: float, step: float = 0.1) -> tuple[float, float]:
    """Snap a point to a ~11 km forecast cell so farmers in one cell share one API call."""
    return (round(round(lat / step) * step, 4), round(round(lon / step) * step, 4))


def cell_key(lat: float, lon: float) -> str:
    clat, clon = grid_cell(lat, lon)
    return f"{clat:.1f}_{clon:.1f}"


def _get_json(url: str, params: dict, timeout: float = 15.0) -> dict:
    query = urllib.parse.urlencode(params, safe=",")
    host = urllib.parse.urlparse(url).netloc
    if "open-meteo" in host:
        touch("open-meteo", "ensemble" if "ensemble" in host else "ERA5 archive" if "archive" in host
              else "geocoding" if "geocoding" in host else "forecast")
    else:
        touch("web", host)
    req = urllib.request.Request(f"{url}?{query}", headers={"User-Agent": "paala-pehredaar/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _night_window(night_of: date) -> tuple[datetime, datetime]:
    start = datetime.combine(night_of, datetime.min.time()).replace(hour=NIGHT_START_HOUR)
    end = datetime.combine(night_of + timedelta(days=1), datetime.min.time()).replace(hour=NIGHT_END_HOUR)
    return start, end


def _slice_night(hourly: dict, night_of: date) -> tuple[list[int], list[datetime]]:
    start, end = _night_window(night_of)
    idx, times = [], []
    for i, t in enumerate(hourly["time"]):
        dt = datetime.fromisoformat(t)
        if start <= dt <= end:
            idx.append(i)
            times.append(dt)
    return idx, times


def _pick(values: list, idx: list[int]) -> list[float]:
    out = []
    for i in idx:
        v = values[i]
        out.append(float(v) if v is not None else float("nan"))
    return out


def parse_hourly(payload: dict, night_of: date, source: str) -> NightWeather:
    hourly = payload["hourly"]
    idx, times = _slice_night(hourly, night_of)
    if not idx:
        raise ValueError(f"No hourly data for the night of {night_of}")
    return NightWeather(
        lat=payload["latitude"],
        lon=payload["longitude"],
        night_of=night_of,
        times=times,
        temp=_pick(hourly["temperature_2m"], idx),
        dew=_pick(hourly["dew_point_2m"], idx),
        cloud=_pick(hourly["cloud_cover"], idx),
        wind=_pick(hourly["wind_speed_10m"], idx),
        source=source,
        elevation=payload.get("elevation"),
    )


def parse_members(payload: dict, times: list[datetime]) -> list[list[float]]:
    """Return ensemble temperature members aligned to `times` (members with gaps are dropped)."""
    hourly = payload["hourly"]
    lookup = {datetime.fromisoformat(t): i for i, t in enumerate(hourly["time"])}
    members = []
    for key, values in hourly.items():
        if not key.startswith("temperature_2m"):
            continue
        series = []
        for t in times:
            i = lookup.get(t)
            v = values[i] if i is not None else None
            if v is None:
                break
            series.append(float(v))
        if len(series) == len(times):
            members.append(series)
    return members


def fetch_forecast_night(lat: float, lon: float, night_of: date, with_ensemble: bool = True) -> NightWeather:
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(HOURLY_VARS),
        "timezone": TIMEZONE,
        "start_date": night_of.isoformat(),
        "end_date": (night_of + timedelta(days=1)).isoformat(),
    }
    night = parse_hourly(_get_json(FORECAST_URL, params), night_of, "forecast")
    if with_ensemble:
        for model in ENSEMBLE_MODELS:
            try:
                ens = _get_json(ENSEMBLE_URL, {**params, "hourly": "temperature_2m", "models": model})
                members = parse_members(ens, night.times)
            except Exception:  # noqa: BLE001 - ensemble is a bonus; fall back to deterministic
                members = []
            if len(members) >= 10:
                night.members = members
                night.source = f"forecast+ensemble:{model}"
                break
    return night


def fetch_archive_night(lat: float, lon: float, night_of: date) -> NightWeather:
    """ERA5 reanalysis for a past night (Replay mode). No ensemble is available here."""
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": ",".join(HOURLY_VARS),
        "timezone": TIMEZONE,
        "start_date": night_of.isoformat(),
        "end_date": (night_of + timedelta(days=1)).isoformat(),
    }
    return parse_hourly(_get_json(ARCHIVE_URL, params), night_of, "archive:era5")
