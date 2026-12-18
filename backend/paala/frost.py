"""Frost physics: estimate leaf temperature and the probability of frost injury.

Radiation frost (the common kind in Indian winters) happens on clear, calm, dry nights.
The crop canopy loses heat to the open sky and ends up colder than the 2 m air
temperature that weather models forecast. We estimate that gap per hour, apply it to
every ensemble member, and count how many members cross the crop's critical temperature.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime

from .weather import NightWeather
from .events import touch

# On clear calm nights the crop/grass minimum is typically 2-5 C below the 2 m air minimum
# (this is why IMD reports a separate "grass minimum" temperature).
MAX_RADIATIVE_OFFSET_C = 4.0
CALM_WIND_KMH = 5.0           # 10 m wind at or below this: the canopy is effectively still
WINDY_KMH = 25.0              # at or above this, mixing removes most of the radiative cooling
ONSET_MARGIN_C = 1.5          # "frost is coming" once the leaf is within this of the critical temp
DETERMINISTIC_SPREAD_C = 1.5  # uncertainty used when no ensemble is available (e.g. reanalysis replay)


def radiative_offset(cloud_pct: float, wind_kmh: float, temp_c: float, dew_c: float) -> float:
    """How many degrees colder the leaf is than the 2 m air, for one hour."""
    if any(math.isnan(x) for x in (cloud_pct, wind_kmh, temp_c, dew_c)):
        return MAX_RADIATIVE_OFFSET_C * 0.5
    clear = 1.0 - 0.85 * min(max(cloud_pct, 0.0), 100.0) / 100.0      # clouds act as a blanket
    excess_wind = min(max(wind_kmh - CALM_WIND_KMH, 0.0), WINDY_KMH - CALM_WIND_KMH)
    calm = 1.0 - 0.7 * excess_wind / (WINDY_KMH - CALM_WIND_KMH)       # wind mixes in warmer air
    depression = max(temp_c - dew_c, 0.0)                               # dry air cools faster
    dry = 0.55 + 0.45 * min(depression / 8.0, 1.0)
    return MAX_RADIATIVE_OFFSET_C * clear * calm * dry


@dataclass
class FrostAssessment:
    probability: float          # chance that leaf temp drops to the critical temp tonight (0..1)
    min_air_c: float            # forecast minimum 2 m air temperature
    min_leaf_c: float           # estimated minimum leaf temperature (deterministic run)
    coldest_at: datetime        # hour of the minimum leaf temperature
    onset_at: datetime | None   # first hour the leaf gets within ONSET_MARGIN_C of critical
    clear_and_calm: bool        # the classic radiation-frost setup was present
    used_ensemble: bool
    members: int


def assess(night: NightWeather, critical_c: float, correction_c: float = 0.0, pooling_c: float = 0.0) -> FrostAssessment:
    """Assess frost risk for one night.

    correction_c: learned per-village bias in deg C. Positive means the village runs colder
    than the forecast says (e.g. a low-lying valley), so we subtract it from leaf temps.
    pooling_c: extra cooling for a field lower than its surroundings (terrain.py). It is scaled by each hour's
    radiative cooling, so it only counts on clear, calm hours when cold air drains downhill.
    """
    touch("frost", "leaf temperature + ensemble")
    if pooling_c > 0:
        touch("frost", "cold-air pooling")
    if correction_c:
        touch("frost", "village correction")
    offsets = [radiative_offset(c, w, t, d) for c, w, t, d in zip(night.cloud, night.wind, night.temp, night.dew)]
    pool = [pooling_c * o / MAX_RADIATIVE_OFFSET_C for o in offsets]
    leaf = [t - o - p - correction_c for t, o, p in zip(night.temp, offsets, pool)]

    valid = [(v, i) for i, v in enumerate(leaf) if not math.isnan(v)]
    if not valid:
        raise ValueError("No usable temperatures for this night")
    min_leaf, min_i = min(valid)
    air_valid = [t for t in night.temp if not math.isnan(t)]
    min_air = min(air_valid)

    onset_at = None
    for i, v in enumerate(leaf):
        if not math.isnan(v) and v <= critical_c + ONSET_MARGIN_C:
            onset_at = night.times[i]
            break

    if night.members:
        hits = 0
        for member in night.members:
            member_min = min(m - o - p - correction_c for m, o, p in zip(member, offsets, pool))
            if member_min <= critical_c:
                hits += 1
        probability = hits / len(night.members)
        used_ensemble = True
    else:
        # Logistic curve around the critical temperature when only one forecast is available.
        probability = 1.0 / (1.0 + math.exp((min_leaf - critical_c) / (DETERMINISTIC_SPREAD_C / 1.7)))
        used_ensemble = False

    # Was the classic clear + calm setup present around the coldest hours?
    window = range(max(0, min_i - 3), min(len(leaf), min_i + 1))
    clear_and_calm = all(
        (night.cloud[i] <= 30 and night.wind[i] <= 12) for i in window if not math.isnan(night.cloud[i])
    )

    return FrostAssessment(
        probability=round(probability, 3),
        min_air_c=round(min_air, 1),
        min_leaf_c=round(min_leaf, 1),
        coldest_at=night.times[min_i],
        onset_at=onset_at,
        clear_and_calm=clear_and_calm,
        used_ensemble=used_ensemble,
        members=len(night.members),
    )


def risk_level(probability: float) -> str:
    if probability >= 0.5:
        return "red"
    if probability >= 0.2:
        return "yellow"
    return "green"
