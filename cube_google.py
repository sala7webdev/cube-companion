"""Saves meeting tasks into Google Calendar by itself, after the user signs in to Google once.

Cube asks only for calendar.app.created: it makes its own «كيوب» calendar and can touch nothing else.
Needs google_client.json (a "Desktop app" OAuth client from Google Cloud). Without it, nothing here is used
and Cube opens the filled-in event page instead. Sign-in uses the browser, a one-off local address and PKCE.
"""
import os, json, time, base64, hashlib, secrets, threading, datetime, urllib.parse, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, HTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(os.path.expanduser("~"), ".config", "cube-companion")
TOKEN_PATH = os.path.join(CONFIG, "google_token.json")          # this user's sign-in: stays on this computer
CLIENT_PATHS = [os.path.join(CONFIG, "google_client.json"), os.path.join(HERE, "google_client.json")]
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/calendar/v3"
SCOPE = "https://www.googleapis.com/auth/calendar.app.created"
CALENDAR_NAME = "كيوب"
SIGN_IN_SECONDS = 180
_lock = threading.Lock()             # one sign-in at a time; a second meeting waits for it

def client():
    for p in CLIENT_PATHS:
        try:
            d = json.load(open(p, encoding="utf-8")); d = d.get("installed", d)
            if d.get("client_id"): return d
        except Exception: pass
    return None

def configured(): return client() is not None

def _load():
    try: return json.load(open(TOKEN_PATH, encoding="utf-8"))
    except Exception: return {}

def _store(data):
    os.makedirs(os.path.dirname(TOKEN_PATH), exist_ok=True)
    tmp = TOKEN_PATH + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)      # readable by this user only
    with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(data, f)
    os.replace(tmp, TOKEN_PATH)

def _http(url, data=None, headers=None):
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers or {}), timeout=20) as r:
        return json.load(r)

def _token_call(fields):
    c = client()
    fields = dict(fields, client_id=c["client_id"])
    if c.get("client_secret"): fields["client_secret"] = c["client_secret"]
    return _http(TOKEN_URL, urllib.parse.urlencode(fields).encode(), {"Content-Type": "application/x-www-form-urlencoded"})

def sign_in(open_url):
    """Opens Google's page and waits for the answer on 127.0.0.1. Raises if refused or not finished in time."""
    verifier = secrets.token_urlsafe(64); state = secrets.token_urlsafe(24); got = {}
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    class Back(BaseHTTPRequestHandler):
        def do_GET(self):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query))
            if q.get("state") != state: self.send_response(404); self.end_headers(); return    # not the answer we asked for
            got.update(q)
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
            msg = "تمام! كيوب اتوصّل بتقويمك. اقفل الصفحة دي." if q.get("code") else "ما اتوصّلش. ممكن تقفل الصفحة."
            self.wfile.write(("<meta charset=utf-8><body dir=rtl style='font:20px sans-serif;text-align:center;margin-top:20vh'>" + msg).encode())
        def log_message(self, *a): pass
    server = HTTPServer(("127.0.0.1", 0), Back); server.timeout = 1
    try:
        redirect = "http://127.0.0.1:%d" % server.server_port
        open_url(AUTH_URL + "?" + urllib.parse.urlencode(dict(client_id=client()["client_id"], redirect_uri=redirect,
                 response_type="code", scope=SCOPE, state=state, code_challenge=challenge, code_challenge_method="S256")))
        end = time.time() + SIGN_IN_SECONDS
        while not got and time.time() < end: server.handle_request()
    finally: server.server_close()
    if not got.get("code"): raise RuntimeError("sign-in not finished: " + got.get("error", "timed out"))
    r = _token_call(dict(grant_type="authorization_code", code=got["code"], code_verifier=verifier, redirect_uri=redirect))
    data = dict(refresh=r["refresh_token"], access=r["access_token"], until=time.time() + r.get("expires_in", 3600) - 60)
    _store(data); return data

def _access(open_url):
    data = _load()
    if data.get("refresh"):
        if time.time() < data.get("until", 0): return data
        try:
            r = _token_call(dict(grant_type="refresh_token", refresh_token=data["refresh"]))
            data.update(access=r["access_token"], until=time.time() + r.get("expires_in", 3600) - 60); _store(data); return data
        except urllib.error.HTTPError as e:
            if e.code not in (400, 401): raise          # 400/401: access was taken back or expired, so sign in again
    return sign_in(open_url)

def _call(data, path, body=None):
    head = {"Authorization": "Bearer " + data["access"], "Content-Type": "application/json"}
    return _http(API + path, None if body is None else json.dumps(body).encode(), head)

def zone_name():
    """The computer's time zone, e.g. Africa/Cairo. None where it can't be read (Windows)."""
    path = os.path.realpath("/etc/localtime")
    return path.split("zoneinfo/", 1)[1] if "zoneinfo/" in path else None

def event_body(item, holidays=None, zone=None):
    """holidays is given for a daily routine task: the event then repeats on the working days."""
    body = dict(summary=item["text"])
    if item.get("due"):
        start = datetime.datetime.fromtimestamp(item["due"]).astimezone()
        end = datetime.datetime.fromtimestamp(item["due"] + 3600).astimezone()
        body.update(start=dict(dateTime=start.isoformat(timespec="seconds")), end=dict(dateTime=end.isoformat(timespec="seconds")))
        if zone: body["start"]["timeZone"] = body["end"]["timeZone"] = zone
    else:
        day = datetime.date.fromisoformat(item.get("date") or item.get("day") or datetime.date.today().isoformat())
        body.update(start=dict(date=day.isoformat()), end=dict(date=(day + datetime.timedelta(days=1)).isoformat()))
    if holidays is not None:
        days = [n for i, n in enumerate(("MO", "TU", "WE", "TH", "FR", "SA", "SU")) if i not in holidays]
        if days: body["recurrence"] = ["RRULE:FREQ=WEEKLY;BYDAY=" + ",".join(days)]
    return body

def _calendar(data, zone):
    if not data.get("calendar"):
        made = _call(data, "/calendars", dict(summary=CALENDAR_NAME, **({"timeZone": zone} if zone else {})))
        data.update(calendar=made["id"], zone=made.get("timeZone") or zone); _store(data)
    return "/calendars/" + urllib.parse.quote(data["calendar"], safe="") + "/events"

def save(item, holidays, open_url):
    """Adds the event. Blocks (possibly for the whole sign-in), so call it from a worker thread."""
    with _lock:
        data = _access(open_url); zone = zone_name()
        for again in (True, False):
            path = _calendar(data, zone)
            try: return _call(data, path, event_body(item, holidays, zone or data.get("zone") or "UTC"))
            except urllib.error.HTTPError as e:
                if not (again and e.code in (404, 410)): raise
                data.pop("calendar"); _store(data)          # the user deleted Cube's calendar: make it again
