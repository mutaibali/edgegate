"""Local dashboard and JSON API."""
from contextlib import contextmanager
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from core import TITLE, setup, snapshot, change

ROOT = Path(__file__).resolve().parent


@contextmanager
def connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def handler_for(path):
    with connect(path) as db:
        setup(db)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def send(self, status, data, mime="application/json"):
            body = json.dumps(data).encode() if mime == "application/json" else data
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.send(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/state":
                with connect(path) as db:
                    db.execute("BEGIN")
                    result = snapshot(db)
                self.send(200, result)
            else:
                self.send(404, {"error": "Unknown route"})

        def do_POST(self):
            if self.path != "/api/action":
                self.send(404, {"error": "Unknown route"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 16384:
                    raise ValueError("Expected a JSON body of 1–16384 bytes")
                if self.headers.get_content_type() != "application/json":
                    raise ValueError("Expected application/json")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Expected a JSON object")
                with connect(path) as db:
                    db.execute("BEGIN IMMEDIATE")
                    status, result = change(db, data)
                self.send(status, result)
            except (ValueError, TypeError, OverflowError) as error:
                self.send(400, {"error": str(error)})
            except sqlite3.IntegrityError:
                self.send(409, {"error": "That record already exists or references an unknown resource"})

    return Handler


def server(path, port=0):
    return ThreadingHTTPServer(("127.0.0.1", port), handler_for(path))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--db", type=Path, default=ROOT / "demo.sqlite3")
    args = parser.parse_args()
    with server(args.db, args.port) as http:
        print(f"{TITLE} · http://127.0.0.1:{http.server_port}", flush=True)
        http.serve_forever()
