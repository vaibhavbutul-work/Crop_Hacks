"""Turn weather + crop + the farmer's situation into one decision for tonight.

Not "frost possible" but: protect tonight or not, how, and exactly when, fitted to the
hours the farmer has electricity, and weighed against what protection costs.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta

from . import crops, frost, power
from .weather import NightWeather

PUMP_COST_INR_PER_HOUR = {"electric": 40, "diesel": 300, "solar": 0, "canal": 0, "none": 0}
IRRIGATION_HOURS_PER_ACRE = 1.5
MAX_IRRIGATION_HOURS = 6.0
SMOKE_LEAD = timedelta(minutes=90)   # start smoke this long before the coldest hour
WAKE_LEAD = timedelta(minutes=15)


@dataclass
class FieldRequest:
    lat: float
    lon: float
    crop: str
    sowing_date: date | None = None
    area_acres: float = 1.0
    pump: str = "electric"                  # electric | diesel | solar | canal | none (rain-fed)
    power_slots: list[dict] | None = None   # [{"start": "22:00", "end": "04:00"}]
    correction_c: float = 0.0               # learned village bias (see learning.py)
    terrain: dict | None = None             # low-lying field (see terrain.py)
    value_inr_per_acre: float | None = None


@dataclass
class Action:
    type: str                 # irrigate | smoke | cover
    start: str | None = None  # ISO datetime
    end: str | None = None
    at: str | None = None


@dataclass
class Advisory:
    night_of: str
    risk: str                 # red | yellow | green | none_region
    protect: bool
    probability: float
    min_air_c: float
    min_leaf_c: float
    coldest_at: str
    onset_at: str | None
    wake_at: str | None
    actions: list[Action]
    reasons: list[str]
    crop_id: str
    crop_icon: str
    stage: str
    critical_c: float
    estimated_crop: bool
    expected_loss_inr: int
    action_cost_inr: int
    data_source: str
    ensemble_members: int
    cell: str
    hourly: list[dict] = field(default_factory=list)  # for the app's night chart
    terrain: dict | None = None                        # low-lying field info, shown to the farmer

    def to_dict(self) -> dict:
        return asdict(self)


def _resolve_stage(req: FieldRequest, night_of: date) -> tuple[dict | None, crops.Stage]:
    crop = crops.find(req.crop)
    if crop:
        return crop, crops.stage_for(crop, req.sowing_date, night_of)
    sensitivity = crops.classify_unknown(req.crop)
    return None, crops.generic_stage(sensitivity, label=req.crop)


def advise(req: FieldRequest, night: NightWeather) -> Advisory:
    from .weather import cell_key

    night_of = night.night_of
    crop, stage = _resolve_stage(req, night_of)
    pooling_c = float((req.terrain or {}).get("pooling_c") or 0.0)
    a = frost.assess(night, stage.critical_c, req.correction_c, pooling_c)
    risk = frost.risk_level(a.probability)

    # Places where frost is practically impossible (warm southern plains) get a clear "no risk" message.
    if a.min_air_c > 12 and a.probability < 0.02 and req.lat < 21 and (night.elevation or 0) < 900:
        risk = "none_region"

    value = req.value_inr_per_acre or (crop or {}).get("value_inr_per_acre", 60000)
    expected_loss = a.probability * stage.loss * value * req.area_acres

    hours_needed = min(MAX_IRRIGATION_HOURS, max(1.0, IRRIGATION_HOURS_PER_ACRE * req.area_acres))
    can_irrigate = req.pump != "none"
    cost = hours_needed * PUMP_COST_INR_PER_HOUR.get(req.pump, 40) if can_irrigate else 0

    protect = risk == "red" or (risk == "yellow" and expected_loss >= cost and a.probability >= 0.15)

    actions: list[Action] = []
    wake_at: datetime | None = None
    if protect:
        evening = datetime.combine(night_of, time(16, 0))
        deadline = (a.onset_at - timedelta(hours=1)) if a.onset_at else (a.coldest_at - timedelta(hours=3))
        irrigation = None
        if can_irrigate:
            windows = power.slots_for_night(req.power_slots, night_of)
            irrigation = power.fit_irrigation(windows, evening, deadline, hours_needed)
            if irrigation:
                actions.append(Action("irrigate", start=irrigation.start.isoformat(), end=irrigation.end.isoformat()))

        if risk == "red" or irrigation is None:
            smoke_at = a.coldest_at - SMOKE_LEAD
            if a.onset_at and smoke_at < a.onset_at - timedelta(minutes=30):
                smoke_at = a.onset_at - timedelta(minutes=30)
            actions.append(Action("smoke", at=smoke_at.isoformat()))
            wake_at = smoke_at - WAKE_LEAD

        sensitive_young = stage.critical_c >= 0 or stage.key in ("seedling", "nursery_seedling", "emergence")
        if crop and crop.get("category") in ("vegetable", "fruit") and sensitive_young:
            actions.append(Action("cover", at=datetime.combine(night_of, time(17, 0)).isoformat()))

    reasons = ["clear_calm"] if a.clear_and_calm and risk in ("red", "yellow") else []

    hourly = [
        {"t": t.isoformat(), "air": round(temp, 1), "cloud": round(c), "wind": round(w, 1)}
        for t, temp, c, w in zip(night.times, night.temp, night.cloud, night.wind)
    ]

    return Advisory(
        night_of=night_of.isoformat(),
        risk=risk,
        protect=protect,
        probability=a.probability,
        min_air_c=a.min_air_c,
        min_leaf_c=a.min_leaf_c,
        coldest_at=a.coldest_at.isoformat(),
        onset_at=a.onset_at.isoformat() if a.onset_at else None,
        wake_at=wake_at.isoformat() if wake_at else None,
        actions=actions,
        reasons=reasons,
        crop_id=crop["id"] if crop else req.crop,
        crop_icon=crop["icon"] if crop else "🌱",
        stage=stage.key,
        critical_c=stage.critical_c,
        estimated_crop=stage.estimated,
        expected_loss_inr=int(round(expected_loss, -1)),
        action_cost_inr=int(round(cost, -1)),
        data_source=night.source,
        ensemble_members=a.members,
        cell=cell_key(req.lat, req.lon),
        hourly=hourly,
        terrain=req.terrain if pooling_c > 0 else None,
    )
