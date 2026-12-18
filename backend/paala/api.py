"""HTTP API, written as an AWS Lambda handler (API Gateway HTTP API, payload v2).

The same handler runs locally through local_server.py, so the app can be built before
the AWS account is active.

Routes
  GET  /health
  GET  /languages
  GET  /crops?lang=hi
  GET  /places?q=fatehpur        village / town search inside India
  GET  /region?lat=..&lon=..     state, elevation and the crops usually grown there (official DES data)
  GET  /locate                   approximate location from the caller's IP (offered to confirm, never auto-applied)
  POST /advisory   {lat, lon, crop, sowing_date?, area_acres?, pump?, power_slots?, lang?, name?}
  POST /replay     same body + {"date": "2023-01-16"}   (real past night, ERA5 reanalysis)
  POST /feedback   {lat, lon, frost: yes|no, night_of?, device?, farmer_id?, crop?}  morning answer -> learned correction
  GET  /correction?lat=..&lon=..   the correction learned for that ~11 km cell
  GET|POST /speak  {text, lang}   MP3 from Amazon Polly (hi, en), cached in S3; 404 when no voice
  POST /card       {advisory, message, crop_name, place, farmer?}  -> picture card SVG

  Paala Mitra (village volunteer)
  POST   /groups                     {village, volunteer, lat, lon, lang}
  GET    /groups/{code}
  POST   /groups/{code}/farmers      {name, crop, sown_days?, pump?, area_acres?, lang?, phone?}
  POST   /groups/{code}/farmers/{id}   edit (only the fields sent)
  DELETE /groups/{code}/farmers/{id}
  POST   /groups/{code}/check        {date?, correction_c?}   one weather fetch, advice for every farmer
  POST   /groups/{code}/notify       same + {only_at_risk?}   send SMS / WhatsApp (or outbox + tap-to-send links)

  Saanjha Dhuaan (shared smoke night)
  POST /smoke                {village, organiser, lat, lon, night_of?, start_time?, group_code?}
  GET  /smoke/{code}
  POST /smoke/{code}/join    {name, field?}
  POST /smoke/{code}/time    {start_time}

  Nuksaan ka Saboot (damage record)
  POST /damage               {name, village, lat, lon, crop, area_acres, damage_pct, night_of, sown_days?, notes?, lang}
  GET  /damage/{id}
  POST /damage/{id}/photos        {image: base64 JPEG/PNG/WebP, taken_at?, lat?, lon?}
  GET  /damage/{id}/photos/{pid}  the photo itself
"""
from __future__ import annotations

import base64
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import advisor, agent, card, crops, events, learning, messages, notify, region, speech, terrain, village, weather
from .store import get_store

IST = timezone(timedelta(hours=5, minutes=30))
CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "content-type,authorization",
    "Access-Control-Allow-Methods": "GET,POST,DELETE,OPTIONS",
}


def _resp(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8", **CORS},
        "body": json.dumps(body, ensure_ascii=False),
    }


class BadRequest(Exception):
    pass


def _tonight() -> date:
    now = datetime.now(IST)
    # Before 9 AM we are still inside last night.
    return (now - timedelta(days=1)).date() if now.hour < 9 else now.date()


def _field_request(body: dict) -> advisor.FieldRequest:
    try:
        lat, lon = float(body["lat"]), float(body["lon"])
        crop = str(body["crop"]).strip()
    except (KeyError, TypeError, ValueError) as e:
        raise BadRequest("lat, lon and crop are required") from e
    if not (6.0 <= lat <= 37.5 and 68.0 <= lon <= 97.5):
        raise BadRequest("location must be inside India")
    if not crop:
        raise BadRequest("crop is required")
    sowing = body.get("sowing_date")
    try:
        sowing_date = date.fromisoformat(sowing) if sowing else None
    except ValueError as e:
        raise BadRequest("sowing_date must be YYYY-MM-DD") from e
    return advisor.FieldRequest(
        lat=lat,
        lon=lon,
        crop=crop,
        sowing_date=sowing_date,
        area_acres=float(body.get("area_acres") or 1.0),
        pump=body.get("pump") or "electric",
        power_slots=body.get("power_slots") or None,
        correction_c=_correction(body, lat, lon),
        terrain=terrain.terrain_for(lat, lon),
    )


def _correction(body: dict, lat: float, lon: float) -> float:
    """An explicit correction wins (demo replays); otherwise the one learned from this village's answers."""
    if body.get("correction_c") not in (None, ""):
        try:
            return max(-learning.LIMIT_C, min(learning.LIMIT_C, float(body["correction_c"])))
        except (TypeError, ValueError) as e:
            raise BadRequest("correction_c must be a number") from e
    return learning.correction_for(lat, lon, _tonight())["correction_c"]


def _advisory_response(req: advisor.FieldRequest, night: weather.NightWeather, body: dict) -> dict:
    adv = advisor.advise(req, night).to_dict()
    lang = body.get("lang") or messages.DEFAULT_LANG
    learned = learning.correction_for(req.lat, req.lon, _tonight())
    return {"advisory": adv, "message": messages.render(adv, lang, body.get("name")),
            "correction": {**learned, "used_c": req.correction_c}}


def handle_advisory(body: dict) -> dict:
    req = _field_request(body)
    night = weather.fetch_forecast_night(req.lat, req.lon, _tonight())
    return _advisory_response(req, night, body)


def handle_replay(body: dict) -> dict:
    req = _field_request(body)
    try:
        night_of = date.fromisoformat(body["date"])
    except (KeyError, TypeError, ValueError) as e:
        raise BadRequest("date (YYYY-MM-DD) is required for replay") from e
    if night_of >= _tonight() - timedelta(days=5):
        raise BadRequest("replay needs a night at least 5 days in the past")
    night = weather.fetch_archive_night(req.lat, req.lon, night_of)
    return _advisory_response(req, night, body)


def handle_crops(lang: str) -> dict:
    return {
        "crops": [
            {"id": c["id"], "icon": c["icon"], "name": crops.name(c, lang), "category": c["category"], "type": c["type"]}
            for c in crops.all_crops()
        ]
    }


_QUIET = ("/events", "/viz", "/health")


def lambda_handler(event: dict, context=None) -> dict:  # noqa: ARG001
    """API Gateway entry point. Each request (except the drawing's own polling) becomes one live event."""
    method = event.get("requestContext", {}).get("http", {}).get("method", event.get("httpMethod", "GET"))
    path = event.get("rawPath") or event.get("path") or "/"
    if method == "OPTIONS" or path.startswith(_QUIET) or path in ("/", "/favicon.ico"):
        return _viz_routes(method, path, event) or _handle(event)
    with events.span("api", f"{method} {_route_label(path)}") as ev:
        events.touch("apigw")
        events.touch("lambda", "ApiFunction")
        res = _handle(event)
        if ev is not None:
            ev["info"]["status"] = res["statusCode"]
        return res


def _route_label(path: str) -> str:
    """/groups/AB12CD/farmers/XY9Z -> /groups/{code}/farmers/{id}: no personal data in events."""
    path = re.sub(r"PP-\d{8}-[A-Z0-9]{4}", "{record}", path)
    parts = path.strip("/").split("/")
    out = []
    for i, part in enumerate(parts):
        prev = parts[i - 1] if i else ""
        out.append("{code}" if prev in ("groups", "smoke") else "{id}" if prev in ("farmers", "photos") else part)
    return "/" + "/".join(out)


VIZ_HTML = Path(__file__).with_name("viz") / "index.html"


def _viz_routes(method: str, path: str, event: dict) -> dict | None:
    query = event.get("queryStringParameters") or {}
    if method == "GET" and path == "/events":
        return _resp(200, {**events.since(query.get("after")), "store": events.store_kind()})
    if method == "GET" and path == "/viz/state":
        return _resp(200, _viz_state())
    if method == "GET" and path in ("/viz", "/viz/"):
        return {"statusCode": 200, "body": VIZ_HTML.read_text(encoding="utf-8"),
                "headers": {"content-type": "text/html; charset=utf-8", "cache-control": "no-store", **CORS}}
    return None


def _viz_state() -> dict:
    """Counts for the drawing's title block (no personal data)."""
    store = get_store()
    groups = store.query("GROUPS", "GROUP#")
    farmers = sum(len(store.query(f"GROUP#{g['code']}", "FARMER#")) for g in groups)
    return {"store": events.store_kind(), "groups": len(groups), "farmers": farmers,
            "ai": agent.provider(), "messaging": [p.channel for p in notify.providers()]}


def _handle(event: dict) -> dict:
    method = event.get("requestContext", {}).get("http", {}).get("method", event.get("httpMethod", "GET"))
    path = event.get("rawPath") or event.get("path") or "/"
    query = event.get("queryStringParameters") or {}
    try:
        if method == "OPTIONS":
            return _resp(204, {})
        if method == "GET" and path == "/health":
            return _resp(200, {"ok": True})
        if method == "GET" and path == "/languages":
            return _resp(200, {"languages": messages.languages()})
        if method == "GET" and path == "/crops":
            return _resp(200, handle_crops(query.get("lang", "en")))
        if method == "GET" and path == "/places":
            return _resp(200, {"places": region.search_places(query.get("q", ""), query.get("lang", "en"))})
        if method == "GET" and path == "/locate":
            ip = event.get("requestContext", {}).get("http", {}).get("sourceIp")
            return _resp(200, {"approximate": region.approximate_from_ip(ip)})
        if method == "GET" and path == "/region":
            try:
                lat, lon = float(query["lat"]), float(query["lon"])
            except (KeyError, ValueError) as e:
                raise BadRequest("lat and lon are required") from e
            if not (6.0 <= lat <= 37.5 and 68.0 <= lon <= 97.5):
                raise BadRequest("location must be inside India")
            return _resp(200, region.describe(lat, lon))
        if method == "GET" and path == "/correction":
            try:
                lat, lon = float(query["lat"]), float(query["lon"])
            except (KeyError, ValueError) as e:
                raise BadRequest("lat and lon are required") from e
            return _resp(200, learning.correction_for(lat, lon, _tonight()))
        if path == "/speak" and method in ("GET", "POST"):
            body = json.loads(event.get("body") or "{}") if method == "POST" else query
            try:
                audio = speech.speak(body.get("text", ""), body.get("lang") or messages.DEFAULT_LANG)
            except speech.NoVoice as e:
                return _resp(404, {"error": str(e)})
            except ValueError as e:
                raise BadRequest(str(e)) from e
            except Exception as e:  # noqa: BLE001 - no AWS credentials locally, or Polly unavailable
                print(f"speak unavailable: {e!r}")
                return _resp(503, {"error": "voice service not available; use the phone's voice"})
            return {"statusCode": 200, "isBase64Encoded": True, "body": base64.b64encode(audio).decode("ascii"),
                    "headers": {"content-type": "audio/mpeg", "cache-control": "public, max-age=86400", **CORS}}
        if method == "POST" and path == "/feedback":
            return _resp(201, learning.record(json.loads(event.get("body") or "{}"), datetime.now(IST).date()))
        if method == "POST" and path in ("/advisory", "/replay"):
            body = json.loads(event.get("body") or "{}")
            return _resp(200, handle_advisory(body) if path == "/advisory" else handle_replay(body))
        routed = _village_routes(method, path, event)
        if routed is not None:
            return routed
        return _resp(404, {"error": "not found"})
    except (BadRequest, village.Invalid, learning.Invalid) as e:
        return _resp(400, {"error": str(e)})
    except village.NotFound as e:
        return _resp(404, {"error": str(e)})
    except json.JSONDecodeError:
        return _resp(400, {"error": "body must be JSON"})
    except Exception as e:  # noqa: BLE001
        print(f"ERROR {method} {path}: {e!r}")
        return _resp(502, {"error": "could not build the advisory right now"})


CODE = r"([A-Za-z0-9]{4,8})"
ROUTES = [
    ("POST", r"/card", "card"),
    ("POST", r"/groups", "group_create"),
    ("GET", rf"/groups/{CODE}", "group_get"),
    ("POST", rf"/groups/{CODE}/farmers", "farmer_add"),
    ("DELETE", rf"/groups/{CODE}/farmers/{CODE}", "farmer_remove"),
    ("POST", rf"/groups/{CODE}/farmers/{CODE}", "farmer_update"),
    ("POST", rf"/groups/{CODE}/check", "group_check"),
    ("POST", rf"/groups/{CODE}/notify", "group_notify"),
    ("POST", r"/smoke", "smoke_create"),
    ("GET", rf"/smoke/{CODE}", "smoke_get"),
    ("POST", rf"/smoke/{CODE}/join", "smoke_join"),
    ("POST", rf"/smoke/{CODE}/time", "smoke_time"),
    ("POST", r"/damage", "damage_create"),
    ("GET", r"/damage/(PP-\d{8}-[A-Z0-9]{4})", "damage_get"),
    ("POST", r"/damage/(PP-\d{8}-[A-Z0-9]{4})/photos", "photo_add"),
    ("GET", rf"/damage/(PP-\d{{8}}-[A-Z0-9]{{4}})/photos/{CODE}", "photo_get"),
]


def _village_routes(method: str, path: str, event: dict) -> dict | None:
    for m, pattern, name in ROUTES:
        match = re.fullmatch(pattern, path.rstrip("/") or "/")
        if m != method or not match:
            continue
        args = match.groups()
        body = json.loads(event.get("body") or "{}") if method == "POST" else {}
        if name == "card":
            try:
                svg = card.render_svg(body["advisory"], body["message"], str(body.get("crop_name") or ""),
                                      str(body.get("place") or "")[:60], (body.get("farmer") or None))
            except (KeyError, TypeError, ValueError) as e:
                raise BadRequest("advisory and message (from /advisory) are required") from e
            return _resp(200, {"svg": svg})
        if name == "group_create":
            return _resp(201, village.create_group(body))
        if name == "group_get":
            return _resp(200, village.get_group(args[0]))
        if name == "farmer_add":
            return _resp(201, village.add_farmer(args[0], body))
        if name == "farmer_update":
            return _resp(200, village.update_farmer(*args, body))
        if name == "farmer_remove":
            village.remove_farmer(*args)
            return _resp(200, {"ok": True})
        if name in ("group_check", "group_notify"):
            night_of = None
            if body.get("date"):
                try:
                    night_of = date.fromisoformat(body["date"])
                except ValueError as e:
                    raise BadRequest("date must be YYYY-MM-DD") from e
            corr = None if body.get("correction_c") in (None, "") else float(body["correction_c"])
            if name == "group_notify":
                return _resp(200, notify.notify_group(args[0], night_of, corr, bool(body.get("only_at_risk", True))))
            return _resp(200, village.check_group(args[0], night_of, corr))
        if name == "smoke_create":
            return _resp(201, village.create_smoke(body))
        if name == "smoke_get":
            return _resp(200, village.get_smoke(args[0]))
        if name == "smoke_join":
            village.join_smoke(args[0], body)
            return _resp(200, village.get_smoke(args[0]))
        if name == "smoke_time":
            return _resp(200, village.set_smoke_time(args[0], body))
        if name == "damage_create":
            return _resp(201, village.create_damage(body))
        if name == "damage_get":
            return _resp(200, village.get_damage(args[0]))
        if name == "photo_add":
            return _resp(201, village.add_damage_photo(args[0], body))
        if name == "photo_get":
            data, ctype = village.damage_photo(*args)
            return {
                "statusCode": 200, "isBase64Encoded": True, "body": base64.b64encode(data).decode("ascii"),
                "headers": {"content-type": ctype, "cache-control": "private, max-age=86400", **CORS},
            }
    return None
