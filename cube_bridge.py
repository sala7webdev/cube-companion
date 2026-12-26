"""Tiny local bridge: the Cube browser extension posts the text of Google's top result here.
Listens on 127.0.0.1 only and accepts only ids that Cube itself created for a search it just opened."""
import os, time, json, secrets, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
PORT = 47653
_pending = {}            # id -> callback(dict)
_lock = threading.Lock()
serve_started = False

def expect(callback):
    """Register a search; returns the id to put in the Google URL (&cube=<id>)."""
    i = secrets.token_hex(6)
    with _lock: _pending[i] = callback
    return i
def forget(i):
    with _lock: _pending.pop(i, None)

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _send(self, code, body=b"{}"):
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        self._send(200, b'{"cube":true}') if self.path == "/ping" else self._send(404)
    def do_POST(self):
        if self.path != "/overview": return self._send(404)
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n <= 0 or n > 200_000: return self._send(400)             # only text
            d = json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception: return self._send(400)
        with _lock: cb = _pending.pop(str(d.get("id", "")), None)
        if not cb: return self._send(403)                       # unknown id: not a search Cube started
        try:                                                    # page structure (no page text beyond a few words) kept locally, to fix the reader when Google changes its layout
            p = os.path.join(os.path.expanduser("~"), ".cache", "cube-companion", "last_search_debug.json"); os.makedirs(os.path.dirname(p), exist_ok=True)
            json.dump(dict(time=time.time(), debug=d.get("debug"), kind=d.get("kind"), found=bool(d.get("found"))), open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        except Exception: pass
        text = str(d.get("text") or "").strip()[:5000] if d.get("found") else ""
        kind = "card" if d.get("kind") == "card" else "overview"
        try: cb(dict(found=bool(text), text=text, kind=kind))
        finally: self._send(200)

def serve():
    global serve_started
    try: srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    except OSError: return False                                 # port busy (another Cube already running)
    threading.Thread(target=srv.serve_forever, daemon=True).start(); serve_started = True; return True
