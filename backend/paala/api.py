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
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

from . import advisor, crops, messages, region, weather

IST = timezone(timedelta(hours=5, minutes=30))
CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "content-type,authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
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
        correction_c=float(body.get("correction_c") or 0.0),
    )


def _advisory_response(req: advisor.FieldRequest, night: weather.NightWeather, body: dict) -> dict:
    adv = advisor.advise(req, night).to_dict()
    lang = body.get("lang") or messages.DEFAULT_LANG
    return {"advisory": adv, "message": messages.render(adv, lang, body.get("name"))}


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


def lambda_handler(event: dict, context=None) -> dict:  # noqa: ARG001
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
        if method == "POST" and path in ("/advisory", "/replay"):
            body = json.loads(event.get("body") or "{}")
            return _resp(200, handle_advisory(body) if path == "/advisory" else handle_replay(body))
        return _resp(404, {"error": "not found"})
    except BadRequest as e:
        return _resp(400, {"error": str(e)})
    except json.JSONDecodeError:
        return _resp(400, {"error": "body must be JSON"})
    except Exception as e:  # noqa: BLE001
        print(f"ERROR {method} {path}: {e!r}")
        return _resp(502, {"error": "could not build the advisory right now"})
