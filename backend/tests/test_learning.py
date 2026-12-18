from datetime import date, timedelta

import pytest
from conftest import make_night

from paala import api, learning, village

TODAY = date(2027, 1, 20)


def test_no_answers_means_no_correction():
    assert learning.fit_correction([]) == 0.0


def test_frost_seen_on_warm_model_nights_makes_the_village_colder():
    # The model said leaves stayed at +1.5 °C, but farmers saw frost on 4 nights.
    c = learning.fit_correction([(1.5, True)] * 4)
    assert 1.0 < c < 4.0


def test_no_frost_on_cold_model_nights_makes_the_village_warmer():
    c = learning.fit_correction([(-1.5, False)] * 4)
    assert -4.0 < c < -1.0


def test_answers_that_agree_with_the_model_keep_it_near_zero():
    c = learning.fit_correction([(-3.0, True), (4.0, False), (-2.0, True), (5.0, False)])
    assert abs(c) < 0.5


def test_one_answer_cannot_swing_it_far():
    assert learning.fit_correction([(3.0, True)]) < 2.0


def test_correction_never_exceeds_the_limit():
    assert learning.fit_correction([(10.0, True)] * 50) <= learning.LIMIT_C


@pytest.fixture
def warm_model(monkeypatch):
    """The model says about +1.4 °C at the leaf on every night (clear, calm)."""
    night = make_night([t + 2 for t in [6, 5, 4, 3.5, 3, 3, 3, 3.2, 3.5, 4, 5, 6, 8, 10, 12, 14, 15]])
    monkeypatch.setattr(learning, "_night_for", lambda lat, lon, d: night)
    return night


def test_record_and_learn_per_cell(warm_model):
    for i in range(4):
        r = learning.record({"lat": 27.61, "lon": 75.14, "frost": "yes", "night_of": (TODAY - timedelta(days=i + 1)).isoformat(),
                             "device": "phone-1"}, TODAY)
    assert r["answers"] == 4 and r["frost_answers"] == 4 and not r["learning"]
    assert r["correction_c"] > 0.5
    assert r["recorded"]["model_min_leaf_c"] > 0  # the model said no frost: that is what the village corrects
    # Same night, same device: replaced, not counted twice.
    r2 = learning.record({"lat": 27.61, "lon": 75.14, "frost": "no", "night_of": (TODAY - timedelta(days=1)).isoformat(),
                          "device": "phone-1"}, TODAY)
    assert r2["answers"] == 4 and r2["frost_answers"] == 3
    # A village 50 km away learns nothing from these answers.
    assert learning.correction_for(27.2, 75.6, TODAY)["answers"] == 0


def test_record_validation(warm_model):
    with pytest.raises(learning.Invalid):
        learning.record({"lat": 27.6, "lon": 75.1, "frost": "maybe"}, TODAY)
    with pytest.raises(learning.Invalid):
        learning.record({"lat": 27.6, "lon": 75.1, "frost": "yes", "night_of": TODAY.isoformat()}, TODAY)
    with pytest.raises(learning.Invalid):
        learning.record({"lat": 51.5, "lon": 0.1, "frost": "yes"}, TODAY)


def test_feedback_route_and_correction_route(warm_model):
    ev = lambda m, p, b=None, q=None: api.lambda_handler({"rawPath": p, "requestContext": {"http": {"method": m}},  # noqa: E731
                                                          "body": None if b is None else __import__("json").dumps(b),
                                                          "queryStringParameters": q})
    res = ev("POST", "/feedback", {"lat": 27.61, "lon": 75.14, "frost": "yes", "device": "d1"})
    assert res["statusCode"] == 201
    res = ev("GET", "/correction", q={"lat": "27.61", "lon": "75.14"})
    assert res["statusCode"] == 200 and '"answers": 1' in res["body"]
    assert ev("POST", "/feedback", {"lat": 27.61, "lon": 75.14, "frost": "perhaps"})["statusCode"] == 400


def test_group_check_uses_the_learned_correction(warm_model, monkeypatch):
    monkeypatch.setattr(village, "_night_for", lambda lat, lon, d, with_ensemble=True: warm_model)
    g = village.create_group({"village": "P", "volunteer": "S", "lat": 27.61, "lon": 75.14, "lang": "hi"})
    village.add_farmer(g["code"], {"name": "R", "crop": "mustard", "sown_days": 60})
    before = village.check_group(g["code"])
    for i in range(5):
        learning.record({"lat": 27.61, "lon": 75.14, "frost": "yes", "night_of": (village.now_ist().date() - timedelta(days=i + 1)).isoformat(),
                         "device": f"d{i}"}, village.now_ist().date())
    after = village.check_group(g["code"])
    assert before["correction"]["used_c"] == 0.0
    assert after["correction"]["used_c"] > 0.5 and after["correction"]["answers"] == 5
    assert after["results"][0]["advisory"]["min_leaf_c"] < before["results"][0]["advisory"]["min_leaf_c"]
    # An explicit value (the demo replay) still wins.
    assert village.check_group(g["code"], correction_c=1.5)["correction"]["used_c"] == 1.5


def test_protected_counter_counts_live_nights_once(warm_model, monkeypatch):
    monkeypatch.setattr(village, "_night_for", lambda lat, lon, d, with_ensemble=True: warm_model)
    g = village.create_group({"village": "P", "volunteer": "S", "lat": 27.61, "lon": 75.14, "lang": "hi"})
    village.add_farmer(g["code"], {"name": "R", "crop": "tomato", "sown_days": 60, "area_acres": 2})
    live = village.check_group(g["code"], correction_c=3.0)       # cold enough to say "protect"
    assert live["results"][0]["advisory"]["protect"]
    first = live["protected"]
    assert first["farmer_nights"] == 1 and first["inr"] >= 0 and first["estimate"]
    again = village.check_group(g["code"], correction_c=3.0)["protected"]
    assert again["farmer_nights"] == 1                              # same night: not counted twice
    replay = village.check_group(g["code"], night_of=date(2023, 1, 15), correction_c=3.0)["protected"]
    assert replay["farmer_nights"] == 1                             # past nights never count
    assert village.get_group(g["code"])["protected"]["farmer_nights"] == 1


def test_season_start():
    assert village._season_start(date(2027, 1, 20)) == date(2026, 10, 1)
    assert village._season_start(date(2026, 11, 2)) == date(2026, 10, 1)
