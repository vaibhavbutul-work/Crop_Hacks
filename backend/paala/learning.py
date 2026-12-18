"""Learn each village's frost correction from farmers' morning answers ("did frost fall last night?").

Coarse weather models run warm in low, sheltered fields on clear calm nights. Each morning answer is
compared with what the model (without any correction) said that night:

    model leaf minimum T, farmer saw frost  -> the true minimum was at or below ~0 °C
    model leaf minimum T, no frost          -> the true minimum stayed above ~0 °C

The correction c (°C, positive = the village is colder than the model) is the value that best explains
all answers in one ~11 km forecast cell:

    P(frost | T, c) = 1 / (1 + exp((T - c - FROST_AT_C) / SPREAD_C))

maximised together with a prior centred on 0 (so one or two answers cannot swing it far).
It is a one-parameter fit, solved by a fine grid search, so it is exact and easy to check.
"""
from __future__ import annotations

import math
from datetime import date, timedelta

from . import frost, weather
from .store import get_store, new_code
from .events import touch

FROST_AT_C = 0.0        # visible frost on leaves forms around 0 °C leaf temperature
SPREAD_C = 1.0          # how fuzzy a farmer's yes/no is around that temperature
PRIOR_SD_C = 1.5        # before any answers, the correction is 0 ± 1.5 °C
LIMIT_C = 4.0           # never correct by more than this
MIN_ANSWERS = 3         # below this the app says "still learning" (the value is still used, it is small)
WINDOW_DAYS = 730       # use answers from the last two winters


class Invalid(ValueError):
    pass


def _loglik(c: float, answers: list[tuple[float, bool]]) -> float:
    ll = -0.5 * (c / PRIOR_SD_C) ** 2
    for t, frost_seen in answers:
        z = (t - c - FROST_AT_C) / SPREAD_C
        # log sigmoid(-z) for frost, log sigmoid(z) for no frost, written stably
        ll += -math.log1p(math.exp(z)) if frost_seen else -math.log1p(math.exp(-z))
    return ll


def fit_correction(answers: list[tuple[float, bool]]) -> float:
    """MAP estimate of the village correction from (model leaf minimum, frost seen?) pairs."""
    if not answers:
        return 0.0
    steps = int(LIMIT_C * 2 / 0.05) + 1
    grid = [round(-LIMIT_C + i * 0.05, 2) for i in range(steps)]
    return max(grid, key=lambda c: _loglik(c, answers))


def _night_for(lat: float, lon: float, night_of: date) -> weather.NightWeather:
    from .village import _night_for as fetch  # same archive / forecast switch as the village features

    return fetch(lat, lon, night_of, with_ensemble=False)


def record(body: dict, today: date) -> dict:
    """Store one morning answer and return the updated correction for that place."""
    try:
        lat, lon = float(body["lat"]), float(body["lon"])
    except (KeyError, TypeError, ValueError) as e:
        raise Invalid("lat and lon are required") from e
    if not (6 <= lat <= 37.5 and 68 <= lon <= 97.5):
        raise Invalid("location must be inside India")
    answer = body.get("frost")
    if answer not in (True, False, "yes", "no"):
        raise Invalid("frost must be yes or no")
    frost_seen = answer in (True, "yes")
    try:
        night_of = date.fromisoformat(body.get("night_of") or (today - timedelta(days=1)).isoformat())
    except ValueError as e:
        raise Invalid("night_of must be YYYY-MM-DD") from e
    if not (today - timedelta(days=WINDOW_DAYS) <= night_of < today):
        raise Invalid("night_of must be a past night")

    # What the model said that night, with no correction: this is what the answer is compared with.
    night = _night_for(lat, lon, night_of)
    raw = frost.assess(night, critical_c=FROST_AT_C, correction_c=0.0)
    cell = weather.cell_key(lat, lon)
    store = get_store()
    # One answer per device / farmer per night: a repeat replaces the earlier one.
    who = str(body.get("farmer_id") or body.get("device") or new_code(8))[:40]
    store.put({
        "pk": f"CELL#{cell}", "sk": f"FB#{night_of.isoformat()}#{who}", "kind": "feedback",
        "night_of": night_of.isoformat(), "frost": frost_seen, "model_min_leaf_c": raw.min_leaf_c,
        "model_min_air_c": raw.min_air_c, "clear_and_calm": raw.clear_and_calm, "lat": round(lat, 4), "lon": round(lon, 4),
        "crop": body.get("crop"), "group_code": body.get("group_code"),
    })
    return {**correction_for(lat, lon, today), "recorded": {"night_of": night_of.isoformat(), "frost": frost_seen,
                                                           "model_min_leaf_c": raw.min_leaf_c}}


def correction_for(lat: float, lon: float, today: date | None = None) -> dict:
    """The learned correction for the forecast cell around (lat, lon)."""
    touch("learning", "correction")
    cell = weather.cell_key(lat, lon)
    since = ((today or date.today()) - timedelta(days=WINDOW_DAYS)).isoformat()
    items = [i for i in get_store().query(f"CELL#{cell}", "FB#") if i.get("night_of", "") >= since]
    answers = [(float(i["model_min_leaf_c"]), bool(i["frost"])) for i in items]
    c = fit_correction(answers)
    return {
        "cell": cell,
        "correction_c": c,
        "answers": len(answers),
        "frost_answers": sum(1 for _, f in answers if f),
        "learning": len(answers) < MIN_ANSWERS,
    }
