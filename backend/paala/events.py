"""What the system is doing right now, for the live system drawing (GET /viz).

Every API request and every step of the nightly pipeline is one *event*. While it runs, the code it passes
through calls `touch(part)` (DynamoDB, S3, Open-Meteo, the frost model, Polly, SNS ...). The event stores the
parts in the order they were first used, so the drawing can send a packet along the real path.

Events go into the same store as everything else (partition EVENTS), so the API process and the Lambda
functions of the nightly run (separate processes, or separate Lambdas on AWS) all show up in one place.
Only part names, counts and short labels are kept: never names, phone numbers or message text.
Switch off with PAALA_EVENTS=0.
"""
from __future__ import annotations

import os
import random
import time
from contextlib import contextmanager
from contextvars import ContextVar

PK = "EVENTS"
KEEP = 400  # newest events kept
_current: ContextVar[dict | None] = ContextVar("paala_event", default=None)
_writing: ContextVar[bool] = ContextVar("paala_event_writing", default=False)


def enabled() -> bool:
    return os.environ.get("PAALA_EVENTS", "1") != "0"


def touch(part: str, op: str | None = None) -> None:
    """Note that the current request or step used `part` (no-op outside one)."""
    ev = _current.get()
    if ev is None or _writing.get():
        return
    parts = ev["parts"]
    for p in parts:
        if p["part"] == part:
            p["n"] += 1
            if op and op not in p["ops"]:
                p["ops"].append(op)
            return
    parts.append({"part": part, "n": 1, "ops": [op] if op else []})


@contextmanager
def span(source: str, name: str, **info):
    """Collect one event around a request or a pipeline step; saved when it ends."""
    if not enabled() or _current.get() is not None:
        yield None
        return
    ev = {"source": source, "name": name, "parts": [], "info": {k: v for k, v in info.items() if v is not None}}
    token = _current.set(ev)
    start = time.perf_counter()
    try:
        yield ev
    except Exception:
        ev["info"]["failed"] = True
        raise
    finally:
        _current.reset(token)
        ev["ms"] = round((time.perf_counter() - start) * 1000)
        _save(ev)


def _save(ev: dict) -> None:
    from .store import get_store

    tok = _writing.set(True)
    try:
        now = time.time()
        sk = f"{int(now * 1000):013d}#{random.randrange(16**4):04x}"
        get_store().put({"pk": PK, "sk": sk, "kind": "event", "at": now, "ttl": int(now) + 86400, **ev})
        if random.random() < 0.05:
            _prune()
    except Exception as e:  # noqa: BLE001 - the drawing must never break the app
        print(f"event not saved: {e!r}")
    finally:
        _writing.reset(tok)


def _prune() -> None:
    from .store import get_store

    store = get_store()
    items = store.query(PK)
    for it in items[:-KEEP]:
        store.delete(PK, it["sk"])


def since(after: str | None, limit: int = 200) -> dict:
    """Events newer than `after` (an event id), oldest first. Without `after`: the latest few."""
    from .store import get_store

    tok = _writing.set(True)
    try:
        items = get_store().query(PK)
    finally:
        _writing.reset(tok)
    if after:
        items = [i for i in items if i["sk"] > after]
    else:
        items = items[-40:]
    items = items[:limit]
    return {"events": [{"id": i["sk"], **{k: v for k, v in i.items() if k not in ("pk", "sk", "kind", "ttl")}}
                       for i in items],
            "now": time.time()}


def store_kind() -> str:
    """Which store is behind the API: 'dynamodb' (AWS or DynamoDB Local) or 'file' (local JSON)."""
    return "dynamodb" if os.environ.get("TABLE_NAME") else "file"
