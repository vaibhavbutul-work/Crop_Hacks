import json
from datetime import date, timedelta

import pytest
from conftest import COLD_NIGHT, MILD_NIGHT, make_night

from paala import api, card, store, village


@pytest.fixture(autouse=True)
def local_store(tmp_path, monkeypatch):
    store.set_store(store.LocalStore(tmp_path / "db.json"))
    # No network in tests: every night is the cold night unless a test says otherwise.
    monkeypatch.setattr(village, "_night_for", lambda lat, lon, night_of, with_ensemble=True: make_night(COLD_NIGHT, night_of=night_of))
    yield
    store.set_store(None)


def call(method, path, body=None):
    res = api.lambda_handler({"rawPath": path, "requestContext": {"http": {"method": method}},
                              "body": json.dumps(body) if body is not None else None})
    return res["statusCode"], json.loads(res["body"])


SIKAR = {"lat": 27.61, "lon": 75.14}


def test_local_store_roundtrip(tmp_path):
    s = store.LocalStore(tmp_path / "x.json")
    s.put({"pk": "A", "sk": "META", "v": 1})
    s.put({"pk": "A", "sk": "FARMER#2", "v": 2})
    s.put({"pk": "A", "sk": "FARMER#1", "v": 3})
    assert s.get("A", "META")["v"] == 1
    assert [i["sk"] for i in s.query("A", "FARMER#")] == ["FARMER#1", "FARMER#2"]
    s.delete("A", "FARMER#1")
    assert len(s.query("A")) == 2 and s.get("B", "META") is None


def test_dynamo_number_conversion():
    item = {"lat": 27.61, "n": 3, "nested": [{"x": 1.5}]}
    assert store._from_dynamo(store._to_dynamo(item)) == item


def test_codes_avoid_confusing_characters():
    code = store.new_code(200)
    assert not set(code) & set("01OIL")


def test_volunteer_registers_farmers_and_checks_everyone():
    code, g = call("POST", "/groups", {"village": "Palsana", "volunteer": "Sunita", **SIKAR, "lang": "hi"})
    assert code == 201 and len(g["code"]) == 6 and g["farmers"] == []
    for name, crop, days in [("Ramesh", "sarson", 60), ("Geeta", "potato", 20), ("Mohan", "wheat", 45)]:
        c, f = call("POST", f"/groups/{g['code']}/farmers", {"name": name, "crop": crop, "sown_days": days})
        assert c == 201 and f["lang"] == "hi"
    c, f = call("POST", f"/groups/{g['code'].lower()}/farmers", {"name": "Asha", "crop": "chana", "lang": "pa", "pump": "diesel"})
    assert c == 201 and f["crop"] == "chickpea" and f["lang"] == "pa"

    c, check = call("POST", f"/groups/{g['code']}/check", {})
    assert c == 200 and len(check["results"]) == 4
    assert check["counts"]["red"] + check["counts"]["yellow"] >= 1
    risks = [r["advisory"]["risk"] for r in check["results"]]
    assert risks == sorted(risks, key=village.RISK_ORDER.get)  # most urgent first
    asha = next(r for r in check["results"] if r["farmer"]["name"] == "Asha")
    assert asha["message"]["lang"] == "pa" and "Asha" in asha["message"]["text"]

    c, _ = call("DELETE", f"/groups/{g['code']}/farmers/{f['id']}")
    assert c == 200 and len(call("GET", f"/groups/{g['code']}")[1]["farmers"]) == 3


def test_group_validation():
    assert call("POST", "/groups", {"village": "X", "volunteer": "Y", "lat": 51.5, "lon": 0})[0] == 400
    assert call("GET", "/groups/ZZZZZZ")[0] == 404
    _, g = call("POST", "/groups", {"village": "Palsana", "volunteer": "Sunita", **SIKAR})
    assert call("POST", f"/groups/{g['code']}/farmers", {"name": "", "crop": "wheat"})[0] == 400
    assert call("POST", f"/groups/{g['code']}/farmers", {"name": "A", "crop": "wheat", "pump": "rocket"})[0] == 400


def test_replay_sowing_keeps_todays_stage():
    f = {"sown_days": 30, "registered_on": "2026-12-17"}
    assert village._sowing_date(f, date(2023, 1, 15)) == date(2022, 12, 16)
    assert village._sowing_date(f, date(2026, 12, 20)) == date(2026, 11, 17)


def test_smoke_night_board(monkeypatch):
    _, g = call("POST", "/groups", {"village": "Palsana", "volunteer": "Sunita", **SIKAR})
    for n in ("Ramesh", "Geeta"):
        call("POST", f"/groups/{g['code']}/farmers", {"name": n, "crop": "mustard"})
    c, board = call("POST", "/smoke", {"village": "Palsana", "organiser": "Sunita", **SIKAR, "group_code": g["code"]})
    assert c == 201
    # Coldest hour of COLD_NIGHT is 06:00, so smoke starts 04:30.
    assert board["suggestion"]["start_time"] == "04:30" and board["start_time"] == "04:30"
    assert [j["name"] for j in board["joined"]] == ["Sunita"] and set(board["waiting"]) == {"Ramesh", "Geeta"}

    _, board = call("POST", f"/smoke/{board['code']}/join", {"name": "ramesh "})
    _, board = call("POST", f"/smoke/{board['code']}/join", {"name": "Ramesh"})  # twice is fine
    assert len(board["joined"]) == 2 and board["waiting"] == ["Geeta"]

    _, board = call("POST", f"/smoke/{board['code']}/time", {"start_time": "4:15"})
    assert board["start_time"] == "04:15"
    assert call("POST", f"/smoke/{board['code']}/time", {"start_time": "25:00"})[0] == 400


def test_damage_record_with_weather_evidence():
    night = (village.tonight() - timedelta(days=10)).isoformat()
    body = {"name": "Ramesh", "village": "Palsana", **SIKAR, "crop": "mustard", "area_acres": 2,
            "damage_pct": 40, "night_of": night, "sown_days": 70, "lang": "hi"}
    c, rec = call("POST", "/damage", body)
    assert c == 201 and rec["id"].startswith("PP-")
    ev = rec["evidence"]
    assert ev["min_air_c"] == 1.5 and ev["hours_below_2c"] == 2 and ev["coldest_at"].endswith("06:00:00")
    assert rec["estimated_loss_inr"] > 0 and rec["labels"]["report_title"] and rec["labels_en"]["report_title"] == "Frost damage record"
    assert call("GET", f"/damage/{rec['id']}")[1]["crop_name"] == "सरसों"

    assert call("POST", "/damage", {**body, "night_of": (village.tonight() + timedelta(days=2)).isoformat()})[0] == 400
    assert call("POST", "/damage", {**body, "damage_pct": 0})[0] == 400
    assert call("GET", "/damage/PP-20260101-ABCD")[0] == 404


def test_picture_card_svg():
    from paala import advisor, messages

    adv = advisor.advise(advisor.FieldRequest(lat=27.6, lon=75.1, crop="mustard"), make_night(COLD_NIGHT)).to_dict()
    msg = messages.render(adv, "hi", "Ramesh")
    svg = card.render_svg(adv, msg, "सरसों", "Sikar", "Ramesh")
    assert svg.startswith("<svg") and svg.endswith("</svg>") and "सरसों" in svg and "#A3311F" in svg

    calm = advisor.advise(advisor.FieldRequest(lat=27.6, lon=75.1, crop="mustard"), make_night(MILD_NIGHT)).to_dict()
    c, out = call("POST", "/card", {"advisory": calm, "message": messages.render(calm, "ta"), "crop_name": "x", "place": "<b>"})
    assert c == 200 and "&lt;b&gt;" in out["svg"] and "#2F6B40" in out["svg"]
    assert call("POST", "/card", {"advisory": {}})[0] == 400
