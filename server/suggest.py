#!/usr/bin/env python3
"""Receives the suggestions sent from Cube's website and keeps them in SQLite. Standard library only.

    python3 suggest.py            serve on 127.0.0.1:8790 (put Caddy or Nginx with HTTPS in front)
    python3 suggest.py --list     print the stored suggestions, newest first
"""
import json, os, sqlite3, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

PORT = int(os.environ.get("CUBE_PORT", "8790"))
DB = os.environ.get("CUBE_DB", "suggestions.db")
ORIGIN = os.environ.get("CUBE_ORIGIN", "https://sala7webdev.github.io")
MAX_BODY, PER_HOUR, PER_DAY_ALL = 16000, 5, 200
recent = {}                                            # visitor address -> send times (memory only, never stored)


def db():
    c = sqlite3.connect(DB, timeout=10)
    c.execute("CREATE TABLE IF NOT EXISTS s (id INTEGER PRIMARY KEY, at TEXT, message TEXT, name TEXT, email TEXT)")
    return c


class Handler(BaseHTTPRequestHandler):
    timeout = 20

    def reply(self, code, body):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", ORIGIN)
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path != "/suggest": return self.reply(404, {"error": "not found"})
        if self.headers.get("Origin") != ORIGIN: return self.reply(403, {"error": "origin"})
        try: size = int(self.headers.get("Content-Length", ""))
        except ValueError: return self.reply(411, {"error": "length"})
        if not 0 < size <= MAX_BODY: return self.reply(413, {"error": "size"})
        form = parse_qs(self.rfile.read(size).decode("utf-8", "replace"))
        field = lambda k, n: "".join(ch for ch in form.get(k, [""])[0] if ch in "\n\t" or ch.isprintable()).strip()[:n]
        if field("_gotcha", 10): return self.reply(200, {"ok": True})          # a bot filled the hidden field: drop it
        message = field("message", 1000)
        if len(message) < 3: return self.reply(400, {"error": "empty"})
        who = self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[-1].strip()
        now = time.time()
        sent = [t for t in recent.get(who, []) if now - t < 3600]
        if len(sent) >= PER_HOUR: return self.reply(429, {"error": "slow down"})
        with db() as c:
            day = time.strftime("%Y-%m-%d")
            if c.execute("SELECT COUNT(*) FROM s WHERE at LIKE ?", (day + "%",)).fetchone()[0] >= PER_DAY_ALL:
                return self.reply(429, {"error": "full for today"})
            c.execute("INSERT INTO s (at, message, name, email) VALUES (?,?,?,?)",
                      (time.strftime("%Y-%m-%d %H:%M"), message, field("name", 60), field("email", 120)))
        recent[who] = sent + [now]
        self.reply(200, {"ok": True})


if __name__ == "__main__":
    if "--list" in sys.argv:
        with db() as c:
            for i, at, m, n, e in c.execute("SELECT * FROM s ORDER BY id DESC"):
                safe = "".join(ch if ch == "\n" or ch.isprintable() else "?" for ch in m)
                print(f"#{i}  {at}  {n or '-'}  {e or '-'}\n    " + safe.replace("\n", "\n    "))
    else:
        db().close()
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
