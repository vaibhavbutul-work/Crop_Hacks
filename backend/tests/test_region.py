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


def test_hills_put_orchards_and_plantations_first():
    assert region.suggested_crops("IN-TN", 2200)[0] == "tea"
    assert region.suggested_crops("IN-HP", 1900)[0] == "apple"


def test_official_district_ranking_drives_plains():
    s = region.suggested("IN-RJ", "Rajasthan", "Sikar", 438, month=12)
    assert s["scope"] == "district" and s["matched_district"] == "Sikar" and s["season"] == "rabi"
    top = [c["id"] for c in s["crops"][:3]]
    assert set(top) == {"wheat", "mustard", "chickpea"}
    assert all(c["source"] == "official" and c["ha"] > 10000 for c in s["crops"][:3])
    assert "cumin" in [c["id"] for c in s["crops"]]  # curated supplement for crops DES does not track


def test_district_spelling_fallback_and_state_fallback():
    assert region.suggested("IN-WB", "West Bengal", "Hugli", 13, 1)["matched_district"] == "Hooghly"
    s = region.suggested("IN-PB", "Punjab", "Nowhere-pur", 250, 1)
    assert s["scope"] == "state" and s["crops"][0]["id"] == "wheat"


def test_seasons():
    assert region.season_for(12) == "rabi" and region.season_for(2) == "rabi" and region.season_for(8) == "kharif"
    assert "cotton" not in region.suggested_crops("IN-MH", 500, month=1)


def test_official_data_has_source_and_recent_years():
    src = region.official()["_source"]
    assert "Directorate of Economics" in src["publisher"] and "Attribution" in src["license"]
    assert region.official()["states"]["punjab"]["years"][1] >= "2021-2022"


def test_describe_falls_back_when_osm_is_down(monkeypatch):
    def boom(*a, **k):
        raise OSError("network down")

    monkeypatch.setattr(region, "_get_json", boom)
    region._reverse.cache_clear()
    region.elevation.cache_clear()
    d = region.describe(27.61, 75.14, month=12)
    assert d["state_code"] == "IN-RJ" and d["source"] == "nearest" and d["elevation"] is None
    assert d["crop_data"]["scope"] == "state" and d["suggested_crops"][0] == "mustard"  # state-level official ranking


def test_ip_guess_outside_india_is_ignored(monkeypatch):
    monkeypatch.setattr(region, "_get_json", lambda *a, **k: {"country_code": "US", "latitude": 1, "longitude": 2})
    assert region.approximate_from_ip("8.8.8.8") is None
    monkeypatch.setattr(region, "_get_json", lambda *a, **k: {"country_code": "IN", "latitude": 28.6, "longitude": 77.2, "city": "Delhi"})
    assert region.approximate_from_ip("127.0.0.1")["approximate"] is True


def test_region_api_validates_and_answers(monkeypatch):
    monkeypatch.setattr(region, "describe", lambda lat, lon: {"state_code": "IN-RJ", "suggested_crops": ["mustard"]})
    ev = lambda q: {"requestContext": {"http": {"method": "GET"}}, "rawPath": "/region", "queryStringParameters": q}  # noqa: E731
    assert api.lambda_handler(ev({"lat": "51.5", "lon": "0"}))["statusCode"] == 400
    r = api.lambda_handler(ev({"lat": "27.6", "lon": "75.1"}))
    assert r["statusCode"] == 200 and json.loads(r["body"])["state_code"] == "IN-RJ"
