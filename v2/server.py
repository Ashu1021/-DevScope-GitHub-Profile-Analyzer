"""DevScope desktop launcher. One local frontend and a read-only GitHub client."""
import argparse
import hashlib
import json
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen
from github_data import HANDLE, PublicError, load

HOST = "127.0.0.1"
PORT = 27441
LIMIT = threading.BoundedSemaphore(3)
ROOT = Path(__file__).resolve().parent


class DevScopeServer(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR can bind over a live listener and show an old UI.
    allow_reuse_address = sys.platform != "win32"


class Handler(BaseHTTPRequestHandler):
    server_version = "DevScope/2"
    def log_message(self, *args):
        pass

    def send(self, status, data, mime="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", mime+"; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-DevScope-UI", self.server.ui_id)
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        origin = f"http://{HOST}:{self.server.server_port}"
        if (self.headers.get("Host") != origin[7:] or self.headers.get("Origin", origin) != origin
                or self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none")):
            self.send(403, b'{}')
            return
        self.server.last = time.monotonic()
        if self.path == "/":
            self.send(200, self.server.page, "text/html")
        elif self.path == "/alive":
            self.send(200, b'{"app":"DevScope-2"}')
        elif self.path.startswith("/api/profile/"):
            login = self.path[len("/api/profile/"):]
            if not HANDLE.fullmatch(login) or "--" in login:
                self.send(400, b'{"error":"Invalid GitHub username."}')
                return
            if not LIMIT.acquire(blocking=False):
                self.send(429, b'{"error":"Too many simultaneous lookups. Please retry in a moment."}')
                return
            try:
                self.send(200, json.dumps(load(login)).encode())
            except PublicError as exc:
                self.send(502, json.dumps({"error":str(exc)}).encode())
            except Exception:
                self.send(502, b'{"error":"Unexpected GitHub response. Please retry."}')
            finally:
                LIMIT.release()
        else:
            self.send(404, b'{}')


def open_server(port, page, launch):
    """Reuse only a matching dashboard. Leave older running sessions alone."""
    ui_id = hashlib.sha256(page).hexdigest()
    candidates = [port]
    if port == PORT and launch:
        candidates.append(PORT + 1)
    for candidate in candidates:
        try:
            httpd = DevScopeServer((HOST, candidate), Handler)
            break
        except OSError:
            if not launch:
                continue
            base = f"http://{HOST}:{candidate}/"
            try:
                with urlopen(base + "alive", timeout=1) as response:
                    if (response.headers.get("X-DevScope-UI") == ui_id
                            and response.read(90) == b'{"app":"DevScope-2"}'):
                        webbrowser.open(base)
                        return None
            except OSError:
                pass
    else:
        httpd = DevScopeServer((HOST, 0), Handler)
    httpd.page = page
    httpd.ui_id = ui_id
    return httpd


def main():
    parser = argparse.ArgumentParser(description="DevScope local GitHub analyzer")
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--port",type=int,default=PORT)
    args=parser.parse_args()
    if getattr(sys, "frozen", False):
        page = (ROOT/"DevScope.html").read_bytes()
    else:
        from build import build
        page = build()
    httpd = open_server(args.port, page, not args.no_browser)
    if httpd is None:
        return
    with httpd:
        address = f"http://{HOST}:{httpd.server_port}/"
        httpd.last=time.monotonic()
        if args.no_browser:
            print(address, flush=True)
            try:
                httpd.serve_forever()
            except KeyboardInterrupt:
                pass
        else:
            webbrowser.open(address)
            httpd.timeout=3
            while time.monotonic()-httpd.last<180:
                httpd.handle_request()


if __name__ == "__main__":
    main()
