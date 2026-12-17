import json

from paala import api, crops, region


def test_every_state_lists_known_crops():
    known = {c["id"] for c in crops.all_crops()}
    states = region.load()["states"]
    assert len(states) == 36  # 28 states + 8 union territories
    for code, st in states.items():
        assert st["crops"], code
        for cid in st["crops"] + st.get("hill_crops", []):
            assert cid in known, (code, cid)


def test_state_name_matching():
    assert region.state_code_for_name("Rajasthan") == "IN-RJ"
    assert region.state_code_for_name("Jammu & Kashmir") == "IN-JK"
    assert region.state_code_for_name("Tamil Nadu") == "IN-TN"
    assert region.state_code_for_name("Atlantis") is None


def test_offline_nearest_state():
    assert region.nearest_state(27.6, 75.1) == "IN-RJ"
    assert region.nearest_state(11.4, 78.5) == "IN-TN"
    assert region.nearest_state(26.2, 92.9) == "IN-AS"


def test_hills_get_hill_crops():
    assert region.suggested_crops("IN-TN", 2200)[0] == "tea"
    assert region.suggested_crops("IN-TN", 50)[0] == "banana"
    assert region.suggested_crops("IN-HP", 1900)[0] == "apple"
    assert region.suggested_crops("IN-RJ", None)[0] == "mustard"


def test_describe_falls_back_when_osm_is_down(monkeypatch):
    def boom(*a, **k):
        raise OSError("network down")

    monkeypatch.setattr(region, "_get_json", boom)
    region._reverse.cache_clear()
    region.elevation.cache_clear()
    d = region.describe(27.61, 75.14)
    assert d["state_code"] == "IN-RJ" and d["source"] == "nearest" and d["elevation"] is None
    assert d["suggested_crops"][0] == "mustard"


def test_region_api_validates_and_answers(monkeypatch):
    monkeypatch.setattr(region, "describe", lambda lat, lon: {"state_code": "IN-RJ", "suggested_crops": ["mustard"]})
    ev = lambda q: {"requestContext": {"http": {"method": "GET"}}, "rawPath": "/region", "queryStringParameters": q}  # noqa: E731
    assert api.lambda_handler(ev({"lat": "51.5", "lon": "0"}))["statusCode"] == 400
    r = api.lambda_handler(ev({"lat": "27.6", "lon": "75.1"}))
    assert r["statusCode"] == 200 and json.loads(r["body"])["state_code"] == "IN-RJ"
