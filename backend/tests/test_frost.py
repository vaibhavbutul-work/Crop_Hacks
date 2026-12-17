from datetime import datetime

from conftest import COLD_NIGHT, make_night

from paala import frost


def test_offset_largest_on_clear_calm_dry_night():
    clear_calm = frost.radiative_offset(cloud_pct=0, wind_kmh=0, temp_c=2, dew_c=-8)
    cloudy = frost.radiative_offset(cloud_pct=100, wind_kmh=0, temp_c=2, dew_c=-8)
    windy = frost.radiative_offset(cloud_pct=0, wind_kmh=30, temp_c=2, dew_c=-8)
    humid = frost.radiative_offset(cloud_pct=0, wind_kmh=0, temp_c=2, dew_c=2)
    assert clear_calm == frost.MAX_RADIATIVE_OFFSET_C
    assert cloudy < clear_calm * 0.25
    assert windy < clear_calm * 0.35
    assert humid < clear_calm


def test_offset_handles_missing_values():
    assert frost.radiative_offset(float("nan"), 2, 2, 0) > 0


def test_clear_calm_cold_night_is_red(cold_night):
    a = frost.assess(cold_night, critical_c=-1.5)
    assert a.min_air_c == 1.5
    assert a.min_leaf_c < -1.5
    assert frost.risk_level(a.probability) == "red"
    assert a.coldest_at == datetime(2023, 1, 16, 6, 0)
    assert a.onset_at is not None and a.onset_at < a.coldest_at
    assert a.clear_and_calm


def test_cloudy_windy_night_is_safe():
    night = make_night(COLD_NIGHT, cloud=95, wind=20)
    a = frost.assess(night, critical_c=-1.5)
    assert frost.risk_level(a.probability) == "green"
    assert not a.clear_and_calm


def test_mild_night_has_no_risk(mild_night):
    a = frost.assess(mild_night, critical_c=0.0)
    assert a.probability < 0.01
    assert a.onset_at is None


def test_ensemble_probability_is_share_of_members():
    warm = [t + 6 for t in COLD_NIGHT]
    cold = list(COLD_NIGHT)
    night = make_night(COLD_NIGHT, members=[cold] * 3 + [warm] * 7)
    a = frost.assess(night, critical_c=-1.5)
    assert a.used_ensemble and a.members == 10
    assert a.probability == 0.3
    assert frost.risk_level(a.probability) == "yellow"


def test_village_correction_makes_cold_villages_riskier():
    night = make_night([t + 2.5 for t in COLD_NIGHT])
    plain = frost.assess(night, critical_c=-1.5, correction_c=0.0)
    valley = frost.assess(night, critical_c=-1.5, correction_c=1.5)
    assert valley.probability > plain.probability
    assert valley.min_leaf_c == round(plain.min_leaf_c - 1.5, 1)


def test_risk_levels():
    assert frost.risk_level(0.8) == "red"
    assert frost.risk_level(0.5) == "red"
    assert frost.risk_level(0.3) == "yellow"
    assert frost.risk_level(0.1) == "green"
