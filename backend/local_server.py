"""Run the Lambda API locally:  python local_server.py  ->  http://localhost:8787"""
from __future__ import annotations

import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlparse

from paala import envfile

_loaded = envfile.load()  # .env at the repository root (keys stay out of git)

from paala.api import lambda_handler  # noqa: E402

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8787


class Handler(BaseHTTPRequestHandler):
    def _run(self, method: str) -> None:
        url = urlparse(self.path)
        length = int(self.headers.get("content-length") or 0)
        event = {
            "rawPath": url.path,
            "queryStringParameters": dict(parse_qsl(url.query)),
            "requestContext": {"http": {"method": method, "sourceIp": self.client_address[0]}},
            "body": self.rfile.read(length).decode("utf-8") if length else None,
        }
        result = lambda_handler(event)
        if result.get("isBase64Encoded"):
            import base64

            body = base64.b64decode(result["body"])
        else:
            body = result["body"].encode("utf-8")
        self.send_response(result["statusCode"])
        for k, v in result["headers"].items():
            self.send_header(k, v)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        self._run("GET")

    def do_POST(self):  # noqa: N802
        self._run("POST")

    def do_OPTIONS(self):  # noqa: N802
        self._run("OPTIONS")


if __name__ == "__main__":
    print(f"Paala Pehredaar API on http://localhost:{PORT}")
    if _loaded:
        print("Settings from .env: " + ", ".join(_loaded))
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
