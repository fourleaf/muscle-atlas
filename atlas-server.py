#!/usr/bin/env python3
"""Serve the two atlas documents on this computer so YouTube receives a browser origin."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import re
import json
import threading
import os
from urllib.parse import urlsplit, unquote
from urllib.request import urlopen
import sys
import webbrowser

ROOT = Path(__file__).resolve().parent
PORT = 19428
BASE = f"http://127.0.0.1:{PORT}"
PAGES = {"/": "index.html", "/index.html": "index.html", "/youtube-player.html": "youtube-player.html", "/local-videos.js": "local-videos.js"}

FAVORITES = ROOT / 'favorites.json'
FAVORITES_LOCK = threading.Lock()

def read_favorites():
    data = json.loads(FAVORITES.read_text()) if FAVORITES.exists() else []
    if not isinstance(data, list) or any(not isinstance(x, str) or not re.fullmatch(r'[\w-]{11}', x) for x in data):
        raise ValueError('Invalid favorites file')
    return set(data)

class AtlasHandler(BaseHTTPRequestHandler):
    def favorites_allowed(self):
        return self.headers.get('Host') == f'127.0.0.1:{PORT}' and self.headers.get('Origin') in (None, BASE, 'null')

    def favorites_response(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        origin = self.headers.get('Origin')
        if origin in (BASE, 'null'):
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Vary', 'Origin')
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        if self.path != '/api/favorites' or not self.favorites_allowed():
            self.send_error(403)
            return
        self.send_response(204)
        self.send_header('Access-Control-Allow-Origin', self.headers.get('Origin', BASE))
        self.send_header('Access-Control-Allow-Methods', 'GET, POST')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, X-Atlas-Request')
        self.end_headers()

    def do_POST(self):
        if self.path != '/api/favorites' or not self.favorites_allowed() or self.headers.get('X-Atlas-Request') != 'favorites':
            self.send_error(403)
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 65536:
                raise ValueError('Invalid size')
            request = json.loads(self.rfile.read(size))
            ids = request.get('ids')
            if not isinstance(ids, list) or any(not isinstance(x, str) or not re.fullmatch(r'[\w-]{11}', x) for x in ids):
                raise ValueError('Invalid IDs')
            if request.get('saved') not in (True, False):
                raise ValueError('Invalid state')
            with FAVORITES_LOCK:
                favorites = read_favorites()
                if request['saved']:
                    favorites.update(ids)
                else:
                    favorites.difference_update(ids)
                temporary = FAVORITES.with_suffix('.json.tmp')
                temporary.write_text(json.dumps(sorted(favorites), indent=2) + '\n')
                os.replace(temporary, FAVORITES)
            self.favorites_response(200, sorted(favorites))
        except (ValueError, TypeError, AttributeError):
            self.favorites_response(400, {'error': '收藏数据或文件格式有误，未覆盖原文件。'})
        except OSError:
            self.favorites_response(500, {'error': '无法写入收藏文件。'})

    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{PORT}":
            self.send_error(403)
            return
        route = unquote(urlsplit(self.path).path)
        if route == '/api/favorites':
            if not self.favorites_allowed():
                self.send_error(403)
                return
            try:
                with FAVORITES_LOCK:
                    data = sorted(read_favorites())
                self.favorites_response(200, data)
            except (OSError, ValueError):
                self.favorites_response(500, {'error': '无法读取收藏文件。'})
            return
        if route == "/atlas-health":
            body, mime = b"muscle-atlas-video-v1", "text/plain"
        elif route.startswith('/videos/'):
            video_path = (ROOT / route.lstrip('/')).resolve()
            if video_path.parent != (ROOT / 'videos').resolve() or video_path.suffix != '.mp4':
                self.send_error(404)
                return
            try:
                body = video_path.read_bytes()
            except OSError:
                self.send_error(404)
                return
            mime = 'video/mp4'
        elif route in PAGES:
            try:
                body = (ROOT / PAGES[route]).read_bytes()
            except OSError:
                self.send_error(404)
                return
            mime = "text/javascript; charset=utf-8" if route.endswith(".js") else "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        status = 200
        content_range = None
        if mime == 'video/mp4' and self.headers.get('Range'):
            total = len(body)
            match = re.fullmatch(r'bytes=(\d*)-(\d*)', self.headers['Range'])
            try:
                if not match or not any(match.groups()):
                    raise ValueError
                first, last = match.groups()
                start = int(first) if first else max(0, total - int(last))
                end = min(int(last), total - 1) if first and last else total - 1
                if start > end or start >= total:
                    raise ValueError
            except ValueError:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{total}')
                self.end_headers()
                return
            body = body[start:end + 1]
            content_range = f'bytes {start}-{end}/{total}'
            status = 206
        self.send_response(status)
        if mime == 'video/mp4':
            self.send_header('Accept-Ranges', 'bytes')
        if content_range:
            self.send_header('Content-Range', content_range)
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
        print("视频版图谱已打开。使用期间请保留此窗口，按 Ctrl+C 或直接关闭窗口可结束。", flush=True)
        webbrowser.open(BASE)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
