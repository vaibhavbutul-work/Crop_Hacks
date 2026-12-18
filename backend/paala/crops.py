"""Crop table: frost sensitivity by crop and growth stage, for any crop a farmer grows."""
from __future__ import annotations

import json
import unicodedata
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data" / "crops.json"


@dataclass
class Stage:
    crop_id: str
    key: str
    critical_c: float
    loss: float
    estimated: bool = False  # True when the crop was not in our table


NAMES = Path(__file__).parent / "data" / "crop_names.json"
DEVANAGARI_LANGS = {"mr"}  # fall back to the Hindi name when we have no local name


@lru_cache(maxsize=1)
def load() -> dict:
    with open(DATA, encoding="utf-8") as f:
        table = json.load(f)
    with open(NAMES, encoding="utf-8") as f:
        extra = json.load(f)
    by_id = {c["id"]: c for c in table["crops"]}
    for lang, names in extra["names"].items():
        for crop_id, local in zip(extra["order"], names):
            by_id[crop_id]["names"].setdefault(lang, local)
    for crop_id, aliases in extra["aliases"].items():
        by_id[crop_id].setdefault("aliases", []).extend(aliases)
    return table


def all_crops() -> list[dict]:
    return load()["crops"]


def _norm(s: str) -> str:
    return unicodedata.normalize("NFC", s).strip().casefold()


def find(query: str) -> dict | None:
    """Find a crop by id or by its name in any language we store ('sarson' style transliterations included)."""
    q = _norm(query)
    for crop in all_crops():
        if q == crop["id"] or any(q == _norm(n) for n in crop["names"].values()):
            return crop
        if any(q == _norm(a) for a in crop.get("aliases", [])):
            return crop
    for crop in all_crops():  # loose match: "chickpea" matches "Chickpea (Gram)"
        if any(q and q in _norm(n) for n in crop["names"].values()):
            return crop
    return None


def name(crop: dict, lang: str) -> str:
    names = crop["names"]
    if lang in names:
        return names[lang]
    if lang in DEVANAGARI_LANGS and "hi" in names:
        return names["hi"]
    return names.get("en") or crop["id"]


def stage_for(crop: dict, sowing: date | None, on: date) -> Stage:
    """Growth stage on a given date. Annuals use days since sowing, perennials use the month."""
    if crop["type"] == "perennial":
        for s in crop["seasons"]:
            if on.month in s["months"]:
                return Stage(crop["id"], s["key"], s["critical_c"], s["loss"])
        s = crop["seasons"][0]
        return Stage(crop["id"], s["key"], s["critical_c"], s["loss"])

    if sowing is None:
        # Unknown sowing date: assume the most sensitive stage so we never under-warn.
        s = max(crop["stages"], key=lambda st: st["critical_c"])
        return Stage(crop["id"], s["key"], s["critical_c"], s["loss"])

    days = (on - sowing).days
    for s in crop["stages"]:
        if days <= s["until_day"]:
            return Stage(crop["id"], s["key"], s["critical_c"], s["loss"])
    return Stage(crop["id"], "harvested", -99.0, 0.0)


def generic_stage(sensitivity: str, label: str = "unknown") -> Stage:
    g = load()["generic"].get(sensitivity) or load()["generic"]["moderate"]
    return Stage(label, sensitivity, g["critical_c"], g["loss"], estimated=True)


def classify_unknown(crop_name: str) -> str:
    """Sort a crop we don't have into very_sensitive / moderate / tolerant.

    Uses the Strands agent (Amazon Bedrock, or a local Ollama model) when one is configured; otherwise
    falls back to 'moderate' so the farmer still gets a useful, clearly-labelled estimate.
    """
    from . import agent  # local import: Bedrock is optional for local development

    return agent.classify_crop_sensitivity(crop_name) or "moderate"
