"""Live events for the system drawing."""
import json

from paala import api, events, village


def _call(method, path, body=None):
    return api.lambda_handler({"rawPath": path, "requestContext": {"http": {"method": method}},
                               "body": json.dumps(body) if body is not None else None})


def test_request_becomes_one_event_with_parts_in_order():
    r = _call("POST", "/groups", {"village": "A", "volunteer": "S", "lat": 27.6, "lon": 75.1, "lang": "hi"})
    code = json.loads(r["body"])["code"]
    _call("POST", f"/groups/{code}/farmers", {"name": "Ramesh", "crop": "mustard", "phone": "+919000000001"})
    evs = events.since(None)["events"]
    assert [e["name"] for e in evs] == ["POST /groups", "POST /groups/{code}/farmers"]
    parts = [p["part"] for p in evs[1]["parts"]]
    assert parts[:2] == ["apigw", "lambda"] and "dynamodb" in parts
    text = json.dumps(evs)
    assert code not in text and "Ramesh" not in text and "9000000001" not in text  # nothing personal


def test_polling_is_quiet_and_since_returns_newer_only():
    _call("GET", "/languages")
    first = events.since(None)["events"]
    _call("GET", "/events")
    _call("GET", "/viz")
    assert events.since(None)["events"] == first
    _call("GET", "/languages")
    newer = events.since(first[-1]["id"])["events"]
    assert len(newer) == 1


def test_pipeline_steps_are_events():
    from paala import notify

    village.create_group({"village": "A", "volunteer": "S", "lat": 27.6, "lon": 75.1, "lang": "hi"})
    notify.list_groups()
    ev = events.since(None)["events"][-1]
    assert ev["source"] == "stepfunctions" and ev["name"] == "ListGroups"
    assert [p["part"] for p in ev["parts"]] == ["dynamodb"]


def test_switch_off(monkeypatch):
    monkeypatch.setenv("PAALA_EVENTS", "0")
    _call("GET", "/languages")
    assert events.since(None)["events"] == []


def test_viz_page_and_state():
    r = _call("GET", "/viz")
    assert r["statusCode"] == 200 and r["headers"]["content-type"].startswith("text/html")
    st = json.loads(_call("GET", "/viz/state")["body"])
    assert {"store", "groups", "farmers"} <= st.keys()
