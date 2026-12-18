"""Binary files (damage photos): a local folder in development, Amazon S3 when BUCKET_NAME is set."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol

from .events import touch


class Blobs(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> tuple[bytes, str] | None: ...


class LocalBlobs:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root.resolve() not in p.parents:
            raise ValueError("bad key")
        return p

    def put(self, key: str, data: bytes, content_type: str) -> None:
        touch("s3", "put")
        p = self._path(key)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        p.with_suffix(p.suffix + ".type").write_text(content_type, encoding="utf-8")

    def get(self, key: str) -> tuple[bytes, str] | None:
        touch("s3", "get")
        p = self._path(key)
        if not p.exists():
            return None
        t = p.with_suffix(p.suffix + ".type")
        return p.read_bytes(), (t.read_text(encoding="utf-8") if t.exists() else "application/octet-stream")


class S3Blobs:
    def __init__(self, bucket: str):
        import boto3

        self.s3 = boto3.client("s3")
        self.bucket = bucket

    def put(self, key: str, data: bytes, content_type: str) -> None:
        touch("s3", "put")
        self.s3.put_object(Bucket=self.bucket, Key=key, Body=data, ContentType=content_type, ServerSideEncryption="AES256")

    def get(self, key: str) -> tuple[bytes, str] | None:
        touch("s3", "get")
        try:
            obj = self.s3.get_object(Bucket=self.bucket, Key=key)
        except self.s3.exceptions.NoSuchKey:
            return None
        return obj["Body"].read(), obj.get("ContentType", "application/octet-stream")


_blobs: Blobs | None = None


def get_blobs() -> Blobs:
    global _blobs
    if _blobs is None:
        bucket = os.environ.get("BUCKET_NAME")
        _blobs = S3Blobs(bucket) if bucket else LocalBlobs(Path(__file__).resolve().parents[2] / ".localdata" / "blobs")
    return _blobs


def set_blobs(b: Blobs | None) -> None:
    global _blobs
    _blobs = b
