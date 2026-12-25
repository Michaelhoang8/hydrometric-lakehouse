"""Read-only review of a verified immutable report bundle, loopback only."""

import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from urllib.parse import urlsplit

from .source import ROOT


def load_bundle():
    pointer = json.loads((ROOT / "reports/current.json").read_bytes())
    if not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z-[a-f0-9]{6}", pointer["bundle"]):
        raise ValueError("Invalid report bundle name")
    folder = ROOT / "reports/bundles" / pointer["bundle"]
    inventory = (folder / "inventory.json").read_bytes()
    if hashlib.sha256(inventory).hexdigest() != pointer["inventory_sha256"]:
        raise ValueError("Report inventory integrity failure")
    content = {}
    entries = json.loads(inventory)
    if not {"run.json", "monthly.json", "stations.json"}.issubset(entries):
        raise ValueError("Incomplete report inventory")
    for name, digest in entries.items():
        if not re.fullmatch(
            r"(?:series/[0-9]{2}[A-Z]{2}[0-9]{3}|run|monthly|stations)\.json", name
        ):
            raise ValueError("Unexpected report path")
        data = (folder / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Report content integrity failure: {name}")
        content["/api/" + name] = data
    return content


def server(port):
    content = load_bundle()
    for name in ["index.html", "app.js", "style.css"]:
        content["/" if name == "index.html" else "/" + name] = (ROOT / "ui" / name).read_bytes()
    for font in (ROOT / "gaps/fonts").glob("*.woff2"):
        content["/fonts/" + font.name] = font.read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlsplit(self.path).path
            data = content.get(path)
            if data is None:
                self.send_error(404)
                return
            self.send_response(200)
            kind = (
                "application/json"
                if path.startswith("/api/")
                else "text/javascript"
                if path.endswith(".js")
                else "text/css"
                if path.endswith(".css")
                else "font/woff2"
                if path.endswith(".woff2")
                else "text/html"
            )
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'",
            )
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8851)
    args = parser.parse_args()
    http = server(args.port)
    print(f"River records: http://127.0.0.1:{args.port}", flush=True)
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        http.server_close()
