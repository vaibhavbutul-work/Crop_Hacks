"""Village features that work through one person or one shared record.

  * Paala Mitra (village volunteer): one person with a smartphone registers 10-20 farmers who
    have none, checks tonight for all of them in one go and reads out / prints their cards.
  * Saanjha Dhuaan (shared smoke night): smoke from one field drifts away; smoke from the whole
    village at the same hour holds a warm blanket over everyone's fields. One person sets the
    start time, others confirm, everyone sees the board.
  * Nuksaan ka Saboot (damage record): a dated record of frost damage with the weather of that
    night attached, in the farmer's language, to show during the crop-loss survey (girdawari).

All data goes through store.get_store(), so DynamoDB replaces the JSON file without code changes.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

from . import advisor, crops, frost, messages, weather
from .blobs import get_blobs
from .store import get_store, new_code

IST = timezone(timedelta(hours=5, minutes=30))
PUMPS = {"electric", "diesel", "solar", "canal", "none"}
MAX_FARMERS = 50
SMOKE_LEAD = timedelta(minutes=90)
RISK_ORDER = {"red": 0, "yellow": 1, "green": 2, "none_region": 3}


class Invalid(ValueError):
    """Bad input from the client (becomes HTTP 400)."""


class NotFound(LookupError):
    """Unknown code or id (becomes HTTP 404)."""


def now_ist() -> datetime:
    return datetime.now(IST)


def tonight() -> date:
    n = now_ist()
    return (n - timedelta(days=1)).date() if n.hour < 9 else n.date()


def _text(body: dict, key: str, max_len: int = 60, required: bool = True) -> str:
    v = str(body.get(key) or "").strip()
    v = re.sub(r"\s+", " ", v)[:max_len]
    if required and not v:
        raise Invalid(f"{key} is required")
    return v


def _latlon(body: dict) -> tuple[float, float]:
    try:
        lat, lon = float(body["lat"]), float(body["lon"])
    except (KeyError, TypeError, ValueError) as e:
        raise Invalid("lat and lon are required") from e
    if not (6.0 <= lat <= 37.5 and 68.0 <= lon <= 97.5):
        raise Invalid("location must be inside India")
    return round(lat, 4), round(lon, 4)


def _lang(body: dict) -> str:
    lang = str(body.get("lang") or messages.DEFAULT_LANG)
    return lang if lang in messages.load() else messages.DEFAULT_LANG


def _crop_id(body: dict) -> str:
    c = crops.find(_text(body, "crop"))
    if not c:
        raise Invalid("unknown crop")
    return c["id"]


def _night_for(lat: float, lon: float, night_of: date, with_ensemble: bool = True) -> weather.NightWeather:
    """Archive (ERA5) for nights at least 5 days old, otherwise the forecast API (which also covers recent days)."""
    if night_of <= tonight() - timedelta(days=5):
        return weather.fetch_archive_night(lat, lon, night_of)
    return weather.fetch_forecast_night(lat, lon, night_of, with_ensemble=with_ensemble)


# ---------------------------------------------------------------- Paala Mitra: village groups

def create_group(body: dict) -> dict:
    lat, lon = _latlon(body)
    store = get_store()
    for _ in range(5):
        code = new_code()
        if not store.get(f"GROUP#{code}", "META"):
            break
    item = {
        "pk": f"GROUP#{code}", "sk": "META", "kind": "group", "code": code,
        "village": _text(body, "village"), "volunteer": _text(body, "volunteer"),
        "lat": lat, "lon": lon, "lang": _lang(body), "created_at": now_ist().isoformat(timespec="seconds"),
    }
    store.put(item)
    store.put({"pk": "GROUPS", "sk": f"GROUP#{code}", "kind": "group_index", "code": code})  # for the nightly job
    return {**_public(item), "farmers": []}


def _public(item: dict) -> dict:
    return {k: v for k, v in item.items() if k not in ("pk", "sk")}


def get_group(code: str) -> dict:
    code = code.upper()
    store = get_store()
    meta = store.get(f"GROUP#{code}", "META")
    if not meta:
        raise NotFound("no village group with this code")
    farmers = [_public(f) for f in store.query(f"GROUP#{code}", "FARMER#")]
    farmers.sort(key=lambda f: f["created_at"])
    return {**_public(meta), "farmers": farmers, "protected": protected_summary(code)}


def _season_start(today: date) -> date:
    """Frost season runs October to March."""
    return date(today.year if today.month >= 7 else today.year - 1, 10, 1)


def protected_summary(code: str, today: date | None = None) -> dict:
    """Estimated crop value protected this season: for every farmer-night the group was told to protect,
    the expected loss avoided minus the cost of protecting. An estimate: it assumes the advice was followed."""
    since = _season_start(today or now_ist().date()).isoformat()
    items = [i for i in get_store().query(f"GROUP#{code.upper()}", "SAVED#") if i.get("night_of", "") >= since]
    return {
        "inr": int(round(sum(i["saved_inr"] for i in items), -2)),
        "farmer_nights": len(items),
        "nights": len({i["night_of"] for i in items}),
        "since": since,
        "estimate": True,
    }


def _record_protected(code: str, night_of: date, results: list[dict]) -> None:
    store = get_store()
    for r in results:
        adv = r["advisory"]
        if not adv["protect"]:
            continue
        saved = max(0, adv["expected_loss_inr"] - adv["action_cost_inr"])
        # Same key for the same farmer and night: checking twice does not count twice.
        store.put({"pk": f"GROUP#{code}", "sk": f"SAVED#{night_of.isoformat()}#{r['farmer']['id']}", "kind": "saved",
                   "night_of": night_of.isoformat(), "farmer_id": r["farmer"]["id"], "saved_inr": saved,
                   "expected_loss_inr": adv["expected_loss_inr"], "action_cost_inr": adv["action_cost_inr"]})


def normalise_phone(value) -> str | None:
    """Indian mobile number as +91XXXXXXXXXX, or None when empty. Accepts spaces, dashes, 0 / 91 / +91 prefixes."""
    digits = re.sub(r"\D", "", str(value or ""))
    if not digits:
        return None
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) != 10 or digits[0] not in "6789":
        raise Invalid("phone must be a 10-digit Indian mobile number")
    return f"+91{digits}"


def _farmer_fields(body: dict, group: dict, current: dict | None = None) -> dict:
    """Validated farmer fields. With `current`, only keys present in `body` change (edit)."""
    cur = current or {}
    has = (lambda k: k in body) if current else (lambda k: True)
    out = {}
    if has("name"):
        out["name"] = _text(body, "name")
    if has("crop"):
        out["crop"] = _crop_id(body)
    if has("sown_days"):
        sown = body.get("sown_days")
        try:
            out["sown_days"] = None if sown in (None, "") else max(0, min(400, int(sown)))
        except (TypeError, ValueError) as e:
            raise Invalid("sown_days must be a number") from e
        # Editing the stage resets the reference date, so "60 days" means 60 days as of today.
        out["registered_on"] = now_ist().date().isoformat()
    if has("pump"):
        pump = body.get("pump") or cur.get("pump") or "electric"
        if pump not in PUMPS:
            raise Invalid("unknown pump type")
        out["pump"] = pump
    if has("area_acres"):
        try:
            out["area_acres"] = max(0.1, min(100.0, float(body.get("area_acres") or 1.0)))
        except (TypeError, ValueError) as e:
            raise Invalid("area_acres must be a number") from e
    if has("lang"):
        out["lang"] = _lang({"lang": body.get("lang") or group["lang"]})
    if has("phone"):
        out["phone"] = normalise_phone(body.get("phone"))
    return out


def add_farmer(code: str, body: dict) -> dict:
    group = get_group(code)
    if len(group["farmers"]) >= MAX_FARMERS:
        raise Invalid(f"a group can have at most {MAX_FARMERS} farmers")
    fid = new_code(5)
    item = {
        "pk": f"GROUP#{group['code']}", "sk": f"FARMER#{fid}", "kind": "farmer", "id": fid,
        **_farmer_fields(body, group),
        "created_at": now_ist().isoformat(timespec="seconds"),
    }
    get_store().put(item)
    return _public(item)


def update_farmer(code: str, fid: str, body: dict) -> dict:
    group = get_group(code)
    store = get_store()
    item = store.get(f"GROUP#{group['code']}", f"FARMER#{fid}")
    if not item:
        raise NotFound("no farmer with this id in the group")
    item.update(_farmer_fields(body, group, current=item))
    item["updated_at"] = now_ist().isoformat(timespec="seconds")
    store.put(item)
    return _public(item)


def remove_farmer(code: str, fid: str) -> None:
    get_group(code)
    get_store().delete(f"GROUP#{code.upper()}", f"FARMER#{fid}")


def _sowing_date(farmer: dict, night_of: date) -> date | None:
    if farmer.get("sown_days") is None:
        return None
    registered = date.fromisoformat(farmer["registered_on"])
    if night_of >= registered:  # live: the crop keeps growing after registration
        return registered - timedelta(days=farmer["sown_days"])
    return night_of - timedelta(days=farmer["sown_days"])  # replay of a past night: same stage as today


def check_group(code: str, night_of: date | None = None, correction_c: float | None = None) -> dict:
    """Tonight's advisory for every farmer in the group, from one weather fetch for the village.

    correction_c None: use the correction learned from this village's morning answers.
    """
    from . import learning

    group = get_group(code)
    learned = learning.correction_for(group["lat"], group["lon"], now_ist().date())
    if correction_c is None:
        correction_c = learned["correction_c"]
    night_of = night_of or tonight()
    night = _night_for(group["lat"], group["lon"], night_of)
    from .terrain import terrain_for

    land = terrain_for(group["lat"], group["lon"])
    results = []
    for f in group["farmers"]:
        req = advisor.FieldRequest(
            lat=group["lat"], lon=group["lon"], crop=f["crop"], sowing_date=_sowing_date(f, night_of),
            area_acres=f["area_acres"], pump=f["pump"], correction_c=correction_c, terrain=land,
        )
        adv = advisor.advise(req, night).to_dict()
        adv.pop("hourly", None)
        crop = crops.find(f["crop"])
        results.append({
            "farmer": f,
            "crop_name": crops.name(crop, f["lang"]) if crop else f["crop"],
            "advisory": adv,
            "message": messages.render(adv, f["lang"], f["name"]),
        })
    results.sort(key=lambda r: (RISK_ORDER.get(r["advisory"]["risk"], 9), r["farmer"]["name"]))
    if night_of >= tonight():  # live checks only: replays of past nights never count
        _record_protected(group["code"], night_of, results)
    counts = {k: sum(1 for r in results if r["advisory"]["risk"] == k) for k in RISK_ORDER}
    coldest = min((r["advisory"]["coldest_at"] for r in results), default=None)
    return {
        "group": {k: group[k] for k in ("code", "village", "volunteer", "lat", "lon", "lang")},
        "night_of": night_of.isoformat(),
        "source": night.source,
        "counts": counts,
        "protect": sum(1 for r in results if r["advisory"]["protect"]),
        "coldest_at": coldest,
        "correction": {**learned, "used_c": correction_c},
        "protected": protected_summary(group["code"]),
        "results": results,
    }


# ---------------------------------------------------------------- Saanjha Dhuaan: shared smoke night

def _hhmm(value: str) -> str:
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(value or "").strip())
    if not m:
        raise Invalid("start_time must be HH:MM")
    return f"{int(m.group(1)):02d}:{m.group(2)}"


def suggest_smoke_time(lat: float, lon: float, night_of: date) -> dict | None:
    """Start smoke 90 minutes before the coldest hour of the night."""
    try:
        night = _night_for(lat, lon, night_of, with_ensemble=False)
    except Exception:  # noqa: BLE001 - the board still works without a suggestion
        return None
    i = min(range(len(night.temp)), key=lambda k: night.temp[k])
    coldest = night.times[i]
    start = coldest - SMOKE_LEAD
    return {"coldest_at": coldest.isoformat(), "min_air_c": round(night.temp[i], 1), "start_time": start.strftime("%H:%M")}


def create_smoke(body: dict) -> dict:
    lat, lon = _latlon(body)
    try:
        night_of = date.fromisoformat(body["night_of"]) if body.get("night_of") else tonight()
    except ValueError as e:
        raise Invalid("night_of must be YYYY-MM-DD") from e
    suggestion = suggest_smoke_time(lat, lon, night_of)
    start = _hhmm(body["start_time"]) if body.get("start_time") else (suggestion or {}).get("start_time", "04:30")
    store = get_store()
    code = new_code()
    item = {
        "pk": f"SMOKE#{code}", "sk": "META", "kind": "smoke", "code": code,
        "village": _text(body, "village"), "organiser": _text(body, "organiser"),
        "lat": lat, "lon": lon, "night_of": night_of.isoformat(), "start_time": start,
        "group_code": (str(body.get("group_code") or "").upper() or None),
        "suggestion": suggestion, "lang": _lang(body), "created_at": now_ist().isoformat(timespec="seconds"),
    }
    store.put(item)
    join_smoke(code, {"name": item["organiser"]})
    return get_smoke(code)


def get_smoke(code: str) -> dict:
    code = code.upper()
    store = get_store()
    meta = store.get(f"SMOKE#{code}", "META")
    if not meta:
        raise NotFound("no smoke night with this code")
    joins = sorted((_public(j) for j in store.query(f"SMOKE#{code}", "JOIN#")), key=lambda j: j["joined_at"])
    out = {**_public(meta), "joined": joins}
    if meta.get("group_code"):  # show which registered farmers have not confirmed yet
        group = store.query(f"GROUP#{meta['group_code']}", "FARMER#")
        joined_names = {j["name"].casefold() for j in joins}
        out["waiting"] = [f["name"] for f in group if f["name"].casefold() not in joined_names]
    return out


def join_smoke(code: str, body: dict) -> dict:
    code = code.upper()
    store = get_store()
    if not store.get(f"SMOKE#{code}", "META"):
        raise NotFound("no smoke night with this code")
    name = _text(body, "name")
    key = re.sub(r"[^\w]", "", name.casefold())[:40] or new_code(4)
    item = {
        "pk": f"SMOKE#{code}", "sk": f"JOIN#{key}", "kind": "smoke_join", "name": name,
        "field": _text(body, "field", 60, required=False) or None,
        "joined_at": now_ist().isoformat(timespec="seconds"),
    }
    existing = store.get(item["pk"], item["sk"])
    if existing:
        return _public(existing)  # confirming twice keeps the first time
    store.put(item)
    return _public(item)


def set_smoke_time(code: str, body: dict) -> dict:
    code = code.upper()
    store = get_store()
    meta = store.get(f"SMOKE#{code}", "META")
    if not meta:
        raise NotFound("no smoke night with this code")
    meta["start_time"] = _hhmm(body.get("start_time"))
    store.put(meta)
    return get_smoke(code)


# ---------------------------------------------------------------- Nuksaan ka Saboot: damage record

def night_evidence(lat: float, lon: float, night_of: date, crop_id: str, sowing: date | None) -> dict:
    night = _night_for(lat, lon, night_of, with_ensemble=False)
    crop = crops.find(crop_id)
    stage = crops.stage_for(crop, sowing, night_of) if crop else crops.generic_stage("moderate")
    fa = frost.assess(night, stage.critical_c)
    temps = [t for t in night.temp if t == t]
    return {
        "source": night.source,
        "min_air_c": round(min(temps), 1),
        "min_leaf_c": round(fa.min_leaf_c, 1),
        "coldest_at": fa.coldest_at.isoformat(),
        "hours_below_2c": sum(1 for t in temps if t <= 2.0),
        "hours_below_0c": sum(1 for t in temps if t <= 0.0),
        "clear_and_calm": fa.clear_and_calm,
        "stage": stage.key,
        "critical_c": stage.critical_c,
        "cell": weather.cell_key(lat, lon),
    }


def create_damage(body: dict) -> dict:
    lat, lon = _latlon(body)
    try:
        night_of = date.fromisoformat(body["night_of"])
    except (KeyError, TypeError, ValueError) as e:
        raise Invalid("night_of (YYYY-MM-DD) is required") from e
    if night_of > tonight():
        raise Invalid("the frost night cannot be in the future")
    if night_of < tonight() - timedelta(days=365 * 5):  # ERA5 goes back decades; claims rarely older than a season
        raise Invalid("records older than five years are not accepted")
    try:
        damage_pct = int(body.get("damage_pct"))
        area = float(body.get("area_acres") or 1.0)
    except (TypeError, ValueError) as e:
        raise Invalid("damage_pct and area_acres must be numbers") from e
    if not (1 <= damage_pct <= 100) or not (0.1 <= area <= 100):
        raise Invalid("damage_pct must be 1-100 and area_acres 0.1-100")
    crop_id = _crop_id(body)
    sown = body.get("sown_days")
    sowing = night_of - timedelta(days=int(sown)) if sown not in (None, "") else None
    evidence = night_evidence(lat, lon, night_of, crop_id, sowing)
    crop = crops.find(crop_id)
    value = (crop or {}).get("value_inr_per_acre", 40000)
    today = now_ist()
    rid = f"PP-{today:%Y%m%d}-{new_code(4)}"
    item = {
        "pk": f"DAMAGE#{rid}", "sk": "META", "kind": "damage", "id": rid,
        "name": _text(body, "name"), "village": _text(body, "village"), "lat": lat, "lon": lon,
        "crop": crop_id, "area_acres": round(area, 2), "damage_pct": damage_pct, "night_of": night_of.isoformat(),
        "notes": _text(body, "notes", 300, required=False) or None, "lang": _lang(body),
        "estimated_loss_inr": int(round(value * area * damage_pct / 100, -2)),
        "evidence": evidence, "recorded_at": today.isoformat(timespec="seconds"),
    }
    get_store().put(item)
    return get_damage(rid)


def get_damage(rid: str) -> dict:
    item = get_store().get(f"DAMAGE#{rid}", "META")
    if not item:
        raise NotFound("no damage record with this number")
    out = _public(item)
    crop = crops.find(item["crop"])
    pack = messages.lang_pack(item["lang"])
    out["crop_name"] = crops.name(crop, item["lang"]) if crop else item["crop"]
    out["crop_name_en"] = crops.name(crop, "en") if crop else item["crop"]
    out["labels"] = {k: pack["ui"].get(k) for k in REPORT_KEYS}
    out["labels_en"] = {k: messages.lang_pack("en")["ui"].get(k) for k in REPORT_KEYS}
    out["rtl"] = pack["rtl"]
    out["photos"] = [{**ph, "url": f"/damage/{rid}/photos/{ph['id']}"} for ph in item.get("photos", [])]
    return out


MAX_PHOTOS = 6
MAX_PHOTO_BYTES = 3 * 1024 * 1024
IMAGE_TYPES = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG": "image/png", b"RIFF": "image/webp"}


def add_damage_photo(rid: str, body: dict) -> dict:
    """Attach a photo of the damaged crop. The farmer's own picture is the strongest proof."""
    import base64
    import binascii

    store = get_store()
    item = store.get(f"DAMAGE#{rid}", "META")
    if not item:
        raise NotFound("no damage record with this number")
    photos = item.setdefault("photos", [])
    if len(photos) >= MAX_PHOTOS:
        raise Invalid(f"at most {MAX_PHOTOS} photos per record")
    raw = str(body.get("image") or "")
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[-1]
    try:
        data = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as e:
        raise Invalid("image must be base64") from e
    if not data:
        raise Invalid("image is required")
    if len(data) > MAX_PHOTO_BYTES:
        raise Invalid("photo is too large (max 3 MB)")
    ctype = next((t for magic, t in IMAGE_TYPES.items() if data.startswith(magic)), None)
    if not ctype or (ctype == "image/webp" and data[8:12] != b"WEBP"):
        raise Invalid("photo must be JPEG, PNG or WebP")
    pid = new_code(6)
    get_blobs().put(f"damage/{rid}/{pid}", data, ctype)

    def num(key, lo, hi):
        try:
            v = float(body[key])
            return round(v, 5) if lo <= v <= hi else None
        except (KeyError, TypeError, ValueError):
            return None

    taken = str(body.get("taken_at") or "")[:25] or None
    photos.append({
        "id": pid, "content_type": ctype, "bytes": len(data),
        "uploaded_at": now_ist().isoformat(timespec="seconds"), "taken_at": taken,
        "lat": num("lat", 6, 37.5), "lon": num("lon", 68, 97.5),
    })
    store.put(item)
    return get_damage(rid)


def damage_photo(rid: str, pid: str) -> tuple[bytes, str]:
    item = get_store().get(f"DAMAGE#{rid}", "META")
    if not item or not any(p["id"] == pid for p in item.get("photos", [])):
        raise NotFound("no such photo")
    got = get_blobs().get(f"damage/{rid}/{pid}")
    if not got:
        raise NotFound("no such photo")
    return got


REPORT_KEYS = ("report_title", "name", "village", "crop", "area_acres", "damage", "night", "min_temp", "hours_below",
               "est_loss", "recorded_on", "record_id", "report_note", "weather_source", "frost_hours")
