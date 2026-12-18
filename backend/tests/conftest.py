import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from paala.weather import NightWeather  # noqa: E402


def make_night(temps, cloud=0.0, wind=2.0, dew_gap=6.0, night_of=date(2023, 1, 15), members=None):
    """Build a synthetic night starting 17:00 with one value per hour."""
    start = datetime.combine(night_of, datetime.min.time()).replace(hour=17)
    n = len(temps)
    as_list = lambda v: list(v) if isinstance(v, (list, tuple)) else [float(v)] * n  # noqa: E731
    return NightWeather(
        lat=27.6,
        lon=75.1,
        night_of=night_of,
        times=[start + timedelta(hours=i) for i in range(n)],
        temp=list(map(float, temps)),
        dew=[t - dew_gap for t in temps],
        cloud=as_list(cloud),
        wind=as_list(wind),
        members=members or [],
        source="test",
        elevation=300.0,
    )


# 17:00 -> 09:00: cools through the night, coldest at 06:00 (index 13)
COLD_NIGHT = [14, 12, 10, 9, 8, 7, 6, 5, 4.5, 4, 3, 2.5, 2, 1.5, 2.5, 5, 8]
MILD_NIGHT = [22, 21, 20, 19, 18, 17, 16.5, 16, 15.5, 15, 14.5, 14, 13.5, 13, 14, 16, 19]


@pytest.fixture
def cold_night():
    return make_night(COLD_NIGHT)


@pytest.fixture
def mild_night():
    return make_night(MILD_NIGHT)


@pytest.fixture(autouse=True)
def _isolated_store(tmp_path):
    """Every test gets an empty store, so learned corrections never leak in from the developer's data."""
    from paala import store

    store.set_store(store.LocalStore(tmp_path / "isolated.json"))
    yield
    store.set_store(None)


@pytest.fixture(autouse=True)
def _flat_terrain(monkeypatch):
    """No network in tests: every field is flat unless a test says otherwise."""
    from paala import terrain

    monkeypatch.setattr(terrain, "_lookup", lambda lat, lon: None)
