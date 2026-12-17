import re
from datetime import date, datetime

import pytest

from paala import crops, messages


def test_every_crop_has_valid_stages():
    for crop in crops.all_crops():
        assert crop["names"]["en"] and crop["names"]["hi"], crop["id"]
        stages = crop["stages"] if crop["type"] == "annual" else crop["seasons"]
        assert stages, crop["id"]
        for s in stages:
            assert -25 <= s["critical_c"] <= 5 and 0 <= s["loss"] <= 1, (crop["id"], s)
        if crop["type"] == "annual":
            days = [s["until_day"] for s in stages]
            assert days == sorted(days), crop["id"]
        else:
            months = sorted(m for s in stages for m in s["months"])
            assert months == list(range(1, 13)), crop["id"]


@pytest.mark.parametrize("query", ["mustard", "Mustard", "सरसों", "sarson", "ਸਰ੍ਹੋਂ", "கடுகு"])
def test_find_crop_in_any_language(query):
    assert crops.find(query)["id"] == "mustard"


def test_unknown_crop_returns_none():
    assert crops.find("dragonfruit-xyz") is None


def test_stage_from_sowing_date():
    mustard = crops.find("mustard")
    assert crops.stage_for(mustard, date(2022, 11, 1), date(2022, 11, 20)).key == "vegetative"
    assert crops.stage_for(mustard, date(2022, 11, 1), date(2023, 1, 5)).key == "flowering"
    assert crops.stage_for(mustard, date(2022, 11, 1), date(2023, 6, 1)).key == "harvested"


def test_unknown_sowing_assumes_most_sensitive_stage():
    stage = crops.stage_for(crops.find("wheat"), None, date(2023, 1, 5))
    assert stage.key == "heading_flowering"


def test_perennial_stage_by_month():
    assert crops.stage_for(crops.find("mango"), None, date(2023, 1, 10)).key == "flowering"
    assert crops.stage_for(crops.find("apple"), None, date(2023, 1, 10)).key == "dormant"


def test_generic_stage_is_marked_estimated():
    s = crops.generic_stage("very_sensitive", "kiwi")
    assert s.estimated and s.critical_c == 0.0


def test_local_crop_names():
    mustard = crops.find("mustard")
    assert crops.name(mustard, "pa") == "ਸਰ੍ਹੋਂ"
    assert crops.name(mustard, "ta") == "கடுகு"
    assert crops.name(crops.find("saffron"), "mr") == "केसर"  # Devanagari fallback to Hindi


EXPECTED_LANGS = {"hi", "en", "bn", "mr", "te", "ta", "gu", "ur", "kn", "or", "ml", "pa", "as"}


def test_thirteen_languages_with_complete_templates():
    packs = messages.load()
    assert set(packs) == EXPECTED_LANGS
    en = packs["en"]
    for code, pack in packs.items():
        assert set(pack["msg"]) == set(en["msg"]), code
        assert set(pack["ui"]) == set(en["ui"]), code
        assert set(pack["periods"]) == {"evening", "night", "morning"}, code
        for key, text in pack["msg"].items():
            assert set(re.findall(r"{(\w+)}", text)) == set(re.findall(r"{(\w+)}", en["msg"][key])), (code, key)


def test_time_formatting():
    assert messages.format_time(datetime(2023, 1, 16, 4, 30), "hi") == "सुबह 4:30"
    assert messages.format_time(datetime(2023, 1, 15, 23, 0), "en") == "11:00 at night"
    assert messages.format_time(datetime(2023, 1, 15, 18, 5), "ta") == "மாலை 6:05"


def _advisory(**kw):
    base = {
        "risk": "red", "crop_id": "mustard", "reasons": ["clear_calm"], "coldest_at": "2023-01-16T06:00:00",
        "wake_at": "2023-01-16T04:15:00",
        "actions": [
            {"type": "irrigate", "start": "2023-01-15T22:00:00", "end": "2023-01-16T00:00:00", "at": None},
            {"type": "smoke", "start": None, "end": None, "at": "2023-01-16T04:30:00"},
        ],
    }
    base.update(kw)
    return base


@pytest.mark.parametrize("lang", sorted(EXPECTED_LANGS))
def test_render_every_language(lang):
    out = messages.render(_advisory(), lang, "Suresh")
    assert [s["key"] for s in out["sentences"]] == [
        "greeting", "risk_red", "reason_clear_calm", "coldest_at", "act_irrigate", "act_smoke"
    ]
    assert "{" not in out["text"] and "Suresh" in out["text"]
    assert out["wake_text"]


def test_render_hindi_content():
    out = messages.render(_advisory(), "hi")
    assert "सरसों" in out["text"] and "रात 10:00" in out["text"] and "सुबह 4:30" in out["text"]


def test_no_frost_region_message():
    out = messages.render(_advisory(risk="none_region", actions=[], wake_at=None), "ml")
    assert [s["key"] for s in out["sentences"]] == ["no_frost_region"]
    assert out["wake_text"] is None
