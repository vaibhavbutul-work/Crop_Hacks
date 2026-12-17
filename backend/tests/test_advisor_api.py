import json
from datetime import date

from conftest import COLD_NIGHT, MILD_NIGHT, make_night

from paala import advisor, api, weather


def _req(**kw):
    base = dict(lat=27.6, lon=75.1, crop="mustard", sowing_date=date(2022, 11, 10))
    base.update(kw)
    return advisor.FieldRequest(**base)


def test_red_night_irrigates_inside_power_slot_and_adds_smoke(cold_night):
    adv = advisor.advise(_req(power_slots=[{"start": "22:00", "end": "04:00"}]), cold_night)
    assert adv.risk == "red" and adv.protect
    kinds = [a.type for a in adv.actions]
    assert kinds == ["irrigate", "smoke"]
    irrigate = adv.actions[0]
    assert irrigate.start.startswith("2023-01-15T22:00")
    assert adv.wake_at is not None and adv.wake_at < adv.actions[1].at
    assert adv.stage == "flowering" and adv.crop_icon == "🌼"


def test_power_after_frost_means_smoke_only(cold_night):
    adv = advisor.advise(_req(power_slots=[{"start": "08:00", "end": "12:00"}]), cold_night)
    assert [a.type for a in adv.actions] == ["smoke"]


def test_rain_fed_farm_gets_no_irrigation(cold_night):
    adv = advisor.advise(_req(pump="none"), cold_night)
    assert "irrigate" not in [a.type for a in adv.actions]
    assert adv.action_cost_inr == 0


def test_sensitive_vegetable_gets_cover_advice(cold_night):
    adv = advisor.advise(_req(crop="tomato", sowing_date=date(2022, 12, 1)), cold_night)
    assert "cover" in [a.type for a in adv.actions]


def test_mild_night_needs_nothing(mild_night):
    adv = advisor.advise(_req(), mild_night)
    assert adv.risk == "green" and not adv.protect and adv.actions == [] and adv.wake_at is None


def test_warm_south_is_no_frost_region():
    night = make_night([t + 6 for t in MILD_NIGHT])
    adv = advisor.advise(_req(lat=10.0, lon=76.3, crop="banana", sowing_date=None), night)
    assert adv.risk == "none_region"


def test_unknown_crop_uses_generic_estimate(cold_night):
    adv = advisor.advise(_req(crop="dragon fruit"), cold_night)
    assert adv.estimated_crop and adv.crop_id == "dragon fruit"


def test_grid_cell_groups_neighbours():
    assert weather.cell_key(27.61, 75.14) == weather.cell_key(27.63, 75.12) == "27.6_75.1"


def _event(method, path, body=None, query=None):
    return {"requestContext": {"http": {"method": method}}, "rawPath": path,
            "queryStringParameters": query, "body": json.dumps(body) if body is not None else None}


def test_api_health_languages_crops():
    assert api.lambda_handler(_event("GET", "/health"))["statusCode"] == 200
    langs = json.loads(api.lambda_handler(_event("GET", "/languages"))["body"])["languages"]
    assert len(langs) == 13
    crops_resp = json.loads(api.lambda_handler(_event("GET", "/crops", query={"lang": "pa"}))["body"])
    assert any(c["name"] == "ਕਣਕ" for c in crops_resp["crops"])


def test_api_validates_input():
    r = api.lambda_handler(_event("POST", "/advisory", {"lat": 51.5, "lon": -0.1, "crop": "wheat"}))
    assert r["statusCode"] == 400
    r = api.lambda_handler(_event("POST", "/advisory", {"crop": "wheat"}))
    assert r["statusCode"] == 400


def test_api_advisory_with_stubbed_weather(monkeypatch):
    monkeypatch.setattr(api.weather, "fetch_forecast_night", lambda lat, lon, d: make_night(COLD_NIGHT))
    body = {"lat": 27.6, "lon": 75.1, "crop": "सरसों", "sowing_date": "2022-11-10", "lang": "pa", "name": "Gurpreet",
            "power_slots": [{"start": "22:00", "end": "04:00"}]}
    r = api.lambda_handler(_event("POST", "/advisory", body))
    assert r["statusCode"] == 200
    out = json.loads(r["body"])
    assert out["advisory"]["risk"] == "red"
    assert "ਸਰ੍ਹੋਂ" in out["message"]["text"] and "Gurpreet" in out["message"]["text"]


def test_api_replay_rejects_recent_dates():
    r = api.lambda_handler(_event("POST", "/replay", {"lat": 27.6, "lon": 75.1, "crop": "wheat", "date": "2099-01-01"}))
    assert r["statusCode"] == 400
