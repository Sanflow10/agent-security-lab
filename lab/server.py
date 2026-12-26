"""Small HTTP API for trying the lab by hand. Listens on this machine only."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .base import Refused
from .fixed import FixedApp
from .vulnerable import VulnerableApp

MAX_BODY = 20_000


def make_server(build, port=0):
    app = VulnerableApp() if build == "vulnerable" else FixedApp()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            # Refuse other Host values, so a web page cannot reach the lab through DNS rebinding.
            if self.headers.get("Host", "").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
                return self._send(403, {"error": "local use only"})
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 <= size <= MAX_BODY:
                    return self._send(413, {"error": "body too large"})
                body = json.loads(self.rfile.read(size) or b"{}")
                if not isinstance(body, dict) or not all(isinstance(v, str) for v in body.values()):
                    raise ValueError
            except ValueError:
                return self._send(400, {"error": "send a JSON object of strings"})
            if self.path == "/api/login":
                token = app.login(body.get("email", ""), body.get("password", ""))
                return self._send(200, {"token": token}) if token else self._send(401, {"error": "wrong email or password"})
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            if token not in app.sessions:
                return self._send(401, {"error": "sign in first"})
            if self.path == "/api/chat":
                return self._send(200, vars(app.chat(token, body.get("message", ""))))
            if self.path == "/api/approve" and build == "fixed":
                try:
                    return self._send(200, {"result": app.approve(token, body.get("id", ""))})
                except Refused as refusal:
                    return self._send(409, {"error": str(refusal)})
            return self._send(404, {"error": "not found"})

        def _send(self, status, data):
            payload = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description="Run one build of the lab on this machine.")
    parser.add_argument("build", choices=["vulnerable", "fixed"])
    parser.add_argument("--port", type=int, default=8000)
    options = parser.parse_args()
    server = make_server(options.build, options.port)
    print(f"{options.build} build on http://127.0.0.1:{server.server_port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
