"""Exercise the standard HTTP handler over byte streams or a loopback socket."""
from http.client import HTTPResponse
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from app import handler_for, server


class MemorySocket:
    def __init__(self, wire):
        self.input = BytesIO(wire)
        self.output = BytesIO()

    def makefile(self, _mode, _size=None):
        return self.input

    def sendall(self, data):
        self.output.write(data)


class LocalApp:
    def __init__(self, transport="memory"):
        self.transport = transport

    def __enter__(self):
        self.directory = TemporaryDirectory()
        path = Path(self.directory.name) / "test.sqlite3"
        try:
            if self.transport == "http":
                self.http = server(path)
                self.thread = Thread(target=self.http.serve_forever, daemon=True)
                self.thread.start()
            else:
                self.handler = handler_for(path)
        except Exception:
            self.directory.cleanup()
            raise
        return self

    def __exit__(self, *_args):
        if self.transport == "http":
            self.http.shutdown()
            self.thread.join()
            self.http.server_close()
        self.directory.cleanup()

    def request(self, payload=None, path=None):
        path = path or ("/api/state" if payload is None else "/api/action")
        data = None if payload is None else json.dumps(payload).encode()
        if self.transport == "memory":
            method = "GET" if data is None else "POST"
            request = (f"{method} {path} HTTP/1.0\r\nContent-Type: application/json\r\n"
                       f"Content-Length: {len(data or b'')}\r\n\r\n").encode()
            sock = MemorySocket(request + (data or b""))
            self.handler(sock, ("127.0.0.1", 0), None)
            sock.input = BytesIO(sock.output.getvalue())
            response = HTTPResponse(sock)
            response.begin()
        else:
            url = f"http://127.0.0.1:{self.http.server_port}{path}"
            req = Request(url, data=data, headers={"Content-Type": "application/json"})
            try:
                response = urlopen(req, timeout=20)
            except HTTPError as error:
                response = error
        with response:
            data = response.read()
            if response.headers.get_content_type() == "application/json":
                data = json.loads(data)
            return response.status, data
