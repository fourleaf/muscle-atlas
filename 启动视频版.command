#!/usr/bin/env python3
"""Serve the two atlas documents on this computer so YouTube receives a browser origin."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen
import sys
import webbrowser

ROOT = Path(__file__).resolve().parent
PORT = 19428
BASE = f"http://127.0.0.1:{PORT}"
PAGES = {"/": "index.html", "/index.html": "index.html", "/youtube-player.html": "youtube-player.html"}

class AtlasHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{PORT}":
            self.send_error(403)
            return
        route = urlsplit(self.path).path
        if route == "/atlas-health":
            body, mime = b"muscle-atlas-video-v1", "text/plain"
        elif route in PAGES:
            try:
                body = (ROOT / PAGES[route]).read_bytes()
            except OSError:
                self.send_error(404)
                return
            mime = "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (ConnectionResetError, BrokenPipeError):
            pass

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    interactive = "--serve-only" not in sys.argv
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), AtlasHandler)
    except OSError:
        try:
            with urlopen(BASE + "/atlas-health", timeout=2) as response:
                ours = response.read(25) == b"muscle-atlas-video-v1"
        except OSError:
            ours = False
        if not ours:
            sys.exit("本地视频服务端口已被占用。请释放 19428 端口后重试。")
        if interactive:
            webbrowser.open(BASE)
        sys.exit(0)
    if interactive:
        print("视频版图谱已打开。使用期间请保留此窗口，按 Control+C 可结束。", flush=True)
        webbrowser.open(BASE)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
