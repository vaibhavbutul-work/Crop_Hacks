"""Build backend/paala/data/region_crops.json from official crop statistics.

Source: "Crop-wise Area, Production & Yield" (district level), Directorate of Economics &
Statistics, Ministry of Agriculture & Farmers Welfare, Government of India, as published on
the India Data Portal (https://indiadataportal.com) under the Open Data Commons Attribution License.

Usage:
    python tools/build_region_crops.py path/to/crop-wise-area-production-yield.csv

For every state and district we rank our crops by the average area sown (hectares) over the
most recent five crop years, separately for the winter (rabi) and monsoon (kharif) seasons.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "backend" / "paala" / "data" / "region_crops.json"
RECENT_YEARS = 5
TOP_N = 12

# DES crop name -> our crop id
CROP_MAP = {
    "Wheat": "wheat", "Barley": "barley", "Rapeseed &Mustard": "mustard", "Gram": "chickpea", "Masoor": "lentil",
    "Peas & Beans (Pulses)": "peas", "Peas (Vegetable)": "peas", "Potato": "potato", "Tomato": "tomato",
    "Brinjal": "brinjal", "Dry Chillies": "chilli", "Bhindi": "okra", "Cabbage": "cabbage", "Cauliflower": "cauliflower",
    "Onion": "onion", "Garlic": "garlic", "Carrot": "carrot", "Redish": "radish", "Coriander": "coriander",
    "Linseed": "linseed", "Sunflower": "sunflower", "Safflower": "safflower", "Maize": "maize", "Rice": "rice_boro",
    "Sugarcane": "sugarcane", "Cotton(Lint)": "cotton", "Mango": "mango", "Banana": "banana", "Papaya": "papaya",
    "Grapes": "grapes", "Pome Granet": "pomegranate", "Apple": "apple", "Tea": "tea", "Coffee": "coffee",
    "Citrus Fruit": "citrus", "Orange": "citrus", "Lemon": "citrus", "Other Citrus Fruit": "citrus",
}

# Which DES seasons count for each of our seasons. "Total" rows are skipped (they double count).
SEASONS = {
    "rabi": {"Rabi", "Winter", "Whole Year"},
    "kharif": {"Kharif", "Autumn", "Whole Year"},
}
# Rice is only a frost-season crop as rabi / boro rice; cotton only as the kharif crop.
CROP_SEASON_LIMIT = {
    "rice_boro": {"rabi": {"Rabi", "Winter", "Summer"}, "kharif": {"Kharif", "Autumn"}},
    "cotton": {"rabi": set(), "kharif": {"Kharif", "Autumn", "Whole Year"}},
}


def norm(name: str) -> str:
    s = name.lower().replace("&", "and")
    s = re.sub(r"\b(district|dist|the)\b", "", s)
    return re.sub(r"[^a-z]", "", s)


def main(csv_path: str) -> None:
    # area[season][state][district][crop][year] = hectares
    area: dict = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(float)))))
    years_by_state: dict[str, set[str]] = defaultdict(set)
    state_names: dict[str, str] = {}
    district_names: dict[tuple[str, str], str] = {}

    with open(csv_path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            crop = CROP_MAP.get(r["crop_name"])
            if not crop or r["season"] == "Total" or not r["area"]:
                continue
            try:
                ha = float(r["area"])
            except ValueError:
                continue
            st, dist, year = norm(r["state_name"]), norm(r["district_name"]), r["year"]
            state_names[st] = r["state_name"]
            district_names[(st, dist)] = r["district_name"]
            years_by_state[st].add(year)
            for season, allowed in SEASONS.items():
                allowed = CROP_SEASON_LIMIT.get(crop, {}).get(season, allowed)
                if r["season"] in allowed:
                    area[season][st][dist][crop][year] += ha

    def rank(per_crop: dict, years: list[str]) -> list[dict]:
        rows = []
        for crop, by_year in per_crop.items():
            avg = sum(by_year.get(y, 0.0) for y in years) / len(years)
            if avg >= 1:
                rows.append({"id": crop, "ha": round(avg)})
        rows.sort(key=lambda x: -x["ha"])
        return rows[:TOP_N]

    out = {
        "_source": {
            "dataset": "Crop-wise Area, Production & Yield (district level)",
            "publisher": "Directorate of Economics & Statistics, Ministry of Agriculture & Farmers Welfare, Government of India",
            "via": "India Data Portal, https://indiadataportal.com/ (dataset: area-production-yield-apy)",
            "license": "Open Data Commons Attribution License",
            "method": f"Average area sown (hectares) over the latest {RECENT_YEARS} crop years per state; rabi = Rabi + Winter + Whole Year seasons.",
        },
        "states": {},
    }
    for st in sorted(state_names):
        years = sorted(years_by_state[st])[-RECENT_YEARS:]
        entry = {"name": state_names[st], "years": [years[0], years[-1]], "seasons": {}, "districts": {}}
        for season in SEASONS:
            state_total: dict = defaultdict(lambda: defaultdict(float))
            for dist, per_crop in area[season][st].items():
                for crop, by_year in per_crop.items():
                    for y, ha in by_year.items():
                        state_total[crop][y] += ha
                ranked = rank(per_crop, years)
                if ranked:
                    d = entry["districts"].setdefault(dist, {"name": district_names[(st, dist)]})
                    d[season] = ranked
            entry["seasons"][season] = rank(state_total, years)
        out["states"][st] = entry

    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n_dist = sum(len(s["districts"]) for s in out["states"].values())
    print(f"wrote {OUT.relative_to(ROOT)}: {len(out['states'])} states, {n_dist} districts, {OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main(sys.argv[1])
