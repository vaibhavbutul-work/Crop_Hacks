"""Backtest: run the frost engine on real past nights and compare with what was reported.

Frost nights: sub-zero minimums or frost on crops reported by news media or an agricultural research
station (sources listed per event). Control nights: places and seasons where frost does not occur
(peninsular India in January, north India in early March / mid November), to count false alarms.

The engine sees only ERA5 reanalysis weather (via Open-Meteo), never the reported temperature.
No village correction is applied: this is the raw model a brand-new village gets.

Usage:  python tools/backtest.py            writes docs/backtest.md and docs/backtest.json
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from paala import frost, learning, weather  # noqa: E402

TRIBUNE_HISAR = "https://www.tribuneindia.com/news/haryana/hisar-records-coldest-december-day-since-1973-crop-yields-expected-to-take-hit-191929"
BI_FATEHPUR = "https://www.businessinsider.in/india/news/severe-cold-wave-grips-north-india-mercury-dips-to-4-7-degree-celsius-in-several-parts-of-rajasthan/articleshow/97003837.cms"
SCROLL_CHURU = "https://scroll.in/latest/1040699/rajasthans-churu-shivers-at-0-5-degree-celsius-as-cold-wave-continues-in-north-india"
DTE_POTATO = "https://www.downtoearth.org.in/agriculture/ground-frost-causes-damage-to-potato-vegetable-crops-in-north-india-87298"

# night_of = the evening the night starts; reports are for the next morning.
FROST = [
    ("Fatehpur (Sikar), Rajasthan", 27.99, 74.95, date(2023, 1, 13), "-3.5 °C, Agricultural Research Station Fatehpur", BI_FATEHPUR),
    ("Fatehpur (Sikar), Rajasthan", 27.99, 74.95, date(2023, 1, 14), "-4.7 °C, frost on crops", BI_FATEHPUR),
    ("Churu, Rajasthan", 28.30, 74.95, date(2022, 12, 26), "-0.5 °C", SCROLL_CHURU),
    ("Hisar, Haryana", 29.15, 75.72, date(2020, 12, 30), "-1.2 °C, frost damage to guava flowers", TRIBUNE_HISAR),
    ("Narnaul, Haryana", 28.05, 76.11, date(2020, 12, 30), "-0.5 °C", TRIBUNE_HISAR),
    ("Bathinda, Punjab", 30.21, 74.95, date(2020, 12, 30), "0 °C", TRIBUNE_HISAR),
    ("Jalandhar, Punjab", 31.33, 75.58, date(2023, 1, 17), "ground frost on potato, 16-21 Jan", DTE_POTATO),
    ("Jalandhar, Punjab", 31.33, 75.58, date(2023, 1, 19), "ground frost on potato, 16-21 Jan", DTE_POTATO),
]

CONTROL = [
    ("Pune, Maharashtra", 18.52, 73.86, date(2023, 1, 14)),
    ("Nagpur, Maharashtra", 21.15, 79.09, date(2023, 1, 14)),
    ("Hyderabad, Telangana", 17.39, 78.49, date(2023, 1, 14)),
    ("Bhubaneswar, Odisha", 20.30, 85.82, date(2023, 1, 14)),
    ("Coimbatore, Tamil Nadu", 11.02, 76.96, date(2023, 1, 14)),
    ("Ahmedabad, Gujarat", 23.03, 72.58, date(2023, 1, 14)),
    ("Fatehpur (Sikar), Rajasthan", 27.99, 74.95, date(2023, 3, 5)),
    ("Fatehpur (Sikar), Rajasthan", 27.99, 74.95, date(2022, 11, 15)),
    ("Jalandhar, Punjab", 31.33, 75.58, date(2023, 3, 5)),
    ("Hisar, Haryana", 29.15, 75.72, date(2022, 11, 15)),
]

RED, YELLOW = 0.5, 0.2


NIGHTS: dict = {}


def run_one(lat: float, lon: float, night_of: date) -> dict:
    night = weather.fetch_archive_night(lat, lon, night_of)
    NIGHTS[(lat, lon, night_of.isoformat())] = night
    a = frost.assess(night, critical_c=0.0)
    return {"lat": lat, "lon": lon, "probability": a.probability, "risk": frost.risk_level(a.probability), "min_air_c": a.min_air_c,
            "min_leaf_c": a.min_leaf_c, "clear_and_calm": a.clear_and_calm}


def north_west(r: dict) -> bool:
    return r["lat"] >= 26.0


def leave_one_out(rows: list[dict]) -> None:
    """Correct each north-west India night with what the OTHER nights there would have taught (never itself)."""
    for r in rows:
        if not north_west(r):
            r["loo_correction_c"], r["loo_probability"], r["loo_risk"] = 0.0, r["probability"], r["risk"]
            continue
        others = [(o["min_leaf_c"], o["kind"] == "frost") for o in rows
                  if o is not r and north_west(o) and not (o["place"] == r["place"] and o["night_of"] == r["night_of"])]
        c = learning.fit_correction(others)
        a = frost.assess(NIGHTS[(r["lat"], r["lon"], r["night_of"])], critical_c=0.0, correction_c=c)
        r["loo_correction_c"], r["loo_probability"], r["loo_risk"] = c, a.probability, frost.risk_level(a.probability)


def main() -> None:
    rows = []
    for place, lat, lon, d, reported, src in FROST:
        rows.append({"kind": "frost", "place": place, "night_of": d.isoformat(), "reported": reported, "source": src, **run_one(lat, lon, d)})
        print(rows[-1]["place"], rows[-1]["night_of"], rows[-1]["risk"], rows[-1]["min_leaf_c"])
    for place, lat, lon, d in CONTROL:
        rows.append({"kind": "control", "place": place, "night_of": d.isoformat(), "reported": "no frost (frost-free place/season)",
                     "source": "", **run_one(lat, lon, d)})
        print(rows[-1]["place"], rows[-1]["night_of"], rows[-1]["risk"], rows[-1]["min_leaf_c"])

    leave_one_out(rows)
    frost_rows = [r for r in rows if r["kind"] == "frost"]
    ctrl_rows = [r for r in rows if r["kind"] == "control"]
    hit_red = sum(r["risk"] == "red" for r in frost_rows)
    hit_any = sum(r["risk"] in ("red", "yellow") for r in frost_rows)
    fa_red = sum(r["risk"] == "red" for r in ctrl_rows)
    fa_any = sum(r["risk"] in ("red", "yellow") for r in ctrl_rows)
    summary = {
        "frost_nights": len(frost_rows), "control_nights": len(ctrl_rows),
        "caught_red": hit_red, "caught_red_or_yellow": hit_any, "missed": len(frost_rows) - hit_any,
        "false_alarm_red": fa_red, "false_alarm_red_or_yellow": fa_any,
        "corrected_caught_red": sum(r["loo_risk"] == "red" for r in frost_rows),
        "corrected_caught_red_or_yellow": sum(r["loo_risk"] in ("red", "yellow") for r in frost_rows),
        "corrected_false_alarm_red_or_yellow": sum(r["loo_risk"] in ("red", "yellow") for r in ctrl_rows),
    }
    out = ROOT / "docs"
    out.mkdir(exist_ok=True)
    (out / "backtest.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Backtest on real nights",
        "",
        "Generated by `python tools/backtest.py`. The engine sees only ERA5 reanalysis weather for each night",
        "(via Open-Meteo), never the reported temperature, and no village correction (what a brand-new village gets).",
        "Frost = leaf temperature at or below 0 °C. Red = probability ≥ 50 %, yellow ≥ 20 %.",
        "",
        "## Result",
        "",
        f"- Reported frost nights: **{len(frost_rows)}**. Caught as red: **{hit_red}**; as red or yellow: **{hit_any}**; missed: **{len(frost_rows) - hit_any}**.",
        f"- Frost-free control nights: **{len(ctrl_rows)}**. False alarms, red: **{fa_red}**; red or yellow: **{fa_any}**.",
        "",
        "**With a learned regional correction (leave-one-out).** Each north-west India night is re-run with the correction",
        "that the *other* north-west nights' yes/no answers produce (`paala/learning.py`, the same code the app uses), so a",
        "night never learns from itself:",
        "",
        f"- Frost nights caught as red: **{summary['corrected_caught_red']}**; as red or yellow: **{summary['corrected_caught_red_or_yellow']}** of {len(frost_rows)}.",
        f"- False alarms on control nights (red or yellow): **{summary['corrected_false_alarm_red_or_yellow']}** of {len(ctrl_rows)}.",
        "",
        "## Every night",
        "",
        "| Kind | Place | Night of | Reported | Model air min | Model leaf min | Risk (raw) | Correction | Risk (corrected) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        rep = f"[{r['reported']}]({r['source']})" if r["source"] else r["reported"]
        lines.append(f"| {r['kind']} | {r['place']} | {r['night_of']} | {rep} | {r['min_air_c']} °C | {r['min_leaf_c']} °C | {r['risk']} ({round(r['probability'] * 10)}/10) | {r['loo_correction_c']:+.1f} °C | {r['loo_risk']} ({round(r['loo_probability'] * 10)}/10) |")
    lines += [
        "",
        "## Limits (read before quoting these numbers)",
        "",
        "- Small sample: 8 frost nights, all from north-west India (Rajasthan, Haryana, Punjab), because those are the",
        "  ones with a dated, published report we could cite. Frost in Madhya Pradesh, Uttar Pradesh, Gujarat and the hills",
        "  is reported too, but we did not find exact dates and places for it.",
        "- Reported temperatures come from news reports quoting IMD or a research station, not from the station data itself.",
        "- ERA5 is a ~25 km reanalysis: it smooths out the cold pockets where frost first forms. That is exactly the gap the",
        "  village correction (learned from farmers' morning answers) is there to close.",
        "- Control nights are chosen in frost-free places and seasons, so they test false alarms only in easy cases.",
        "  The hard case, a cold but frost-free winter night in north-west India, is not covered: we found no",
        "  reports that say \"no frost\" for a specific night and place.",
        "- The Jalandhar report gives a range (16-21 Jan 2023), not exact nights; 17 and 19 Jan are our picks inside it.",
        "- **The corrected result is optimistic.** Almost every answer in this sample is \"yes, frost\", so the learned",
        "  correction runs into its +4 °C limit. A real village also answers \"no\" on cold nights without frost,",
        "  which pulls the correction down and would cut some of these catches. Treat 7/8 as an upper bound.",
        "- The leave-one-out correction is learned across one region from 8 reports, which is coarser than the per-village",
        "  (~11 km) correction the app learns from many mornings of farmer answers.",
        "",
    ]
    (out / "backtest.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
