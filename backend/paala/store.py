"""Storage for villages, farmers, smoke nights and damage records.

Single-table design (partition key `pk`, sort key `sk`) so the same code runs on:
  * LocalStore  - a JSON file, for development before the AWS account is active
  * DynamoStore - Amazon DynamoDB, used automatically when TABLE_NAME is set (Lambda)

Keys
  GROUP#<code>   META            village group (Paala Mitra)
  GROUP#<code>   FARMER#<id>     farmer registered by the volunteer
  SMOKE#<code>   META            shared smoke night (Saanjha Dhuaan)
  SMOKE#<code>   JOIN#<id>       a farmer who confirmed
  DAMAGE#<id>    META            damage record (Nuksaan ka Saboot)
"""
from __future__ import annotations

import json
import os
import secrets
import threading
from decimal import Decimal
from pathlib import Path
from typing import Protocol

from .events import touch

CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O, 1/I/L: easy to read out over the phone


def new_code(n: int = 6) -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(n))


class Store(Protocol):
    def put(self, item: dict) -> dict: ...
    def get(self, pk: str, sk: str) -> dict | None: ...
    def query(self, pk: str, sk_prefix: str = "") -> list[dict]: ...
    def delete(self, pk: str, sk: str) -> None: ...


class LocalStore:
    """JSON file on disk. Thread-safe within one process (local_server is threaded)."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.Lock()

    def _load(self) -> dict:
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text(encoding="utf-8") or "{}")

    def _save(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def put(self, item: dict) -> dict:
        touch("dynamodb", "write")
        with self._lock:
            data = self._load()
            data.setdefault(item["pk"], {})[item["sk"]] = item
            self._save(data)
        return item

    def get(self, pk: str, sk: str) -> dict | None:
        touch("dynamodb", "read")
        with self._lock:
            return self._load().get(pk, {}).get(sk)

    def query(self, pk: str, sk_prefix: str = "") -> list[dict]:
        touch("dynamodb", "query")
        with self._lock:
            items = self._load().get(pk, {})
        return [items[k] for k in sorted(items) if k.startswith(sk_prefix)]

    def delete(self, pk: str, sk: str) -> None:
        with self._lock:
            data = self._load()
            data.get(pk, {}).pop(sk, None)
            self._save(data)


def _to_dynamo(item: dict) -> dict:
    return json.loads(json.dumps(item), parse_float=Decimal)


def _from_dynamo(item: dict) -> dict:
    def conv(v):
        if isinstance(v, Decimal):
            return int(v) if v == v.to_integral_value() else float(v)
        if isinstance(v, list):
            return [conv(x) for x in v]
        if isinstance(v, dict):
            return {k: conv(x) for k, x in v.items()}
        return v

    return conv(item)


class DynamoStore:
    """Amazon DynamoDB table with string keys `pk` and `sk` (see infra/template.yaml)."""

    def __init__(self, table_name: str):
        import boto3  # available in the Lambda runtime; not needed locally

        self.table = boto3.resource("dynamodb").Table(table_name)

    def put(self, item: dict) -> dict:
        touch("dynamodb", "write")
        self.table.put_item(Item=_to_dynamo(item))
        return item

    def get(self, pk: str, sk: str) -> dict | None:
        touch("dynamodb", "read")
        res = self.table.get_item(Key={"pk": pk, "sk": sk})
        return _from_dynamo(res["Item"]) if "Item" in res else None

    def query(self, pk: str, sk_prefix: str = "") -> list[dict]:
        from boto3.dynamodb.conditions import Key

        touch("dynamodb", "query")

        cond = Key("pk").eq(pk) & Key("sk").begins_with(sk_prefix) if sk_prefix else Key("pk").eq(pk)
        items, kwargs = [], {"KeyConditionExpression": cond}
        while True:
            res = self.table.query(**kwargs)
            items += [_from_dynamo(i) for i in res.get("Items", [])]
            if "LastEvaluatedKey" not in res:
                return items
            kwargs["ExclusiveStartKey"] = res["LastEvaluatedKey"]

    def delete(self, pk: str, sk: str) -> None:
        self.table.delete_item(Key={"pk": pk, "sk": sk})


_store: Store | None = None


def get_store() -> Store:
    global _store
    if _store is None:
        table = os.environ.get("TABLE_NAME")
        if table:
            _store = DynamoStore(table)
        else:
            default = Path(__file__).resolve().parents[2] / ".localdata" / "paala.json"  # outside backend/, so never packaged for Lambda
            _store = LocalStore(os.environ.get("PAALA_DATA_FILE", default))
    return _store


def set_store(store: Store | None) -> None:
    """Swap the store (tests)."""
    global _store
    _store = store
