"""Render an advisory as short, spoken-style sentences in the farmer's language.

Every message is built from fixed, reviewed templates (data/languages.json) rather than
free-form AI text, so a farmer never hears a hallucinated instruction. Each sentence is
kept separate so the voice layer can play pre-recorded / pre-generated clips per sentence.
"""
from __future__ import annotations

import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from . import crops

DATA = Path(__file__).parent / "data" / "languages.json"
DEFAULT_LANG = "hi"


@lru_cache(maxsize=1)
def load() -> dict:
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)["languages"]


def languages() -> list[dict]:
    return [
        {"code": code, "native": l["native"], "english": l["english"], "rtl": l["rtl"],
         "voice": bool(l.get("polly_voice")), "speech_input": bool(l.get("transcribe")), "ui": l["ui"]}
        for code, l in load().items()
    ]


def lang_pack(lang: str) -> dict:
    return load().get(lang) or load()[DEFAULT_LANG]


def format_time(dt: datetime | str, lang: str) -> str:
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt)
    pack = lang_pack(lang)
    h = dt.hour
    period = "morning" if 4 <= h < 11 else "night" if (h >= 20 or h < 4) else "evening"
    h12 = h % 12 or 12
    return pack["time_format"].format(period=pack["periods"][period], h=h12, mm=f"{dt.minute:02d}")


def render(advisory: dict, lang: str, farmer_name: str | None = None) -> dict:
    pack = lang_pack(lang)
    msg = pack["msg"]
    crop = crops.find(advisory["crop_id"])
    crop_name = crops.name(crop, lang) if crop else advisory["crop_id"]

    sentences: list[dict] = []

    def add(key: str, **kw):
        sentences.append({"key": key, "text": msg[key].format(**kw)})

    if farmer_name:
        add("greeting", name=farmer_name)

    risk = advisory["risk"]
    if risk == "none_region":
        add("no_frost_region")
    else:
        add(f"risk_{risk}", crop=crop_name)
        if "clear_calm" in advisory.get("reasons", []):
            add("reason_clear_calm")
        if risk in ("red", "yellow"):
            add("coldest_at", time=format_time(advisory["coldest_at"], lang))
        for action in advisory.get("actions", []):
            if action["type"] == "irrigate":
                add("act_irrigate", start=format_time(action["start"], lang), end=format_time(action["end"], lang))
            elif action["type"] == "smoke":
                add("act_smoke", time=format_time(action["at"], lang))
            elif action["type"] == "cover":
                add("act_cover")

    return {
        "lang": lang if lang in load() else DEFAULT_LANG,
        "rtl": pack["rtl"],
        "text": " ".join(s["text"] for s in sentences),
        "sentences": sentences,
        "wake_text": msg["wake"] if advisory.get("wake_at") else None,
        "feedback_text": msg["feedback_q"],
    }
