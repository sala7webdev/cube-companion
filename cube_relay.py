# -*- coding: utf-8 -*-
"""Real friends through the relay (relay/worker.js). Offers the same calls as cube_guests.FakeFriend.

One background thread talks to the relay; what comes back is handed to the screen's thread through a queue,
so nothing here ever makes Cube wait. Messages are only held in memory. The account file keeps the relay's
address, this Cube's sign-in and the name friends see.
"""
import os, json, queue, threading, time, urllib.parse, urllib.request, urllib.error
import cube_guests as G
import cube_ui as ui

URL = "https://cube-friends.mohamed-salah-webdev.workers.dev"
IDLE_SECONDS = 15       # how often the relay is asked for news (it calls a Cube offline after 40)
ALONE_SECONDS = 30      # with no friends yet there is little to hear
BUSY_SECONDS = 1.5      # while a game or an answer is being waited for
TALK_SECONDS = 120      # after a message or a move either way, the next one is probably coming
CONFIG = os.path.dirname(ui.PATH)

def allowed_url(url):
    """Messages only travel encrypted; plain http is for a relay on this computer (testing)."""
    u = urllib.parse.urlparse(str(url))
    return u.scheme == "https" and bool(u.hostname) or u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost")

class Account:
    def __init__(self, path=None):
        self.path = path or os.path.join(CONFIG, "relay.json")
        try:
            with open(self.path, encoding="utf-8") as f: self.data = dict(json.load(f))
        except (OSError, ValueError, TypeError): self.data = {}
    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            fd = os.open(self.path + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)        # this user only
            with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(self.data, f, ensure_ascii=False)
            os.replace(self.path + ".new", self.path)
        except OSError as e: self.error = e

class RelayFriends(G.Friends):
    """The list as the relay has it. Nothing to save: the relay is where friendships live."""
    def __init__(self, path): self.path = path; self.items = []
    def save(self): pass

class Relay:
    real = True

    def __init__(self, account, style=lambda: {}, busy=lambda: False, threaded=True):
        self.account = account; self.url = (account.data.get("url") or URL).rstrip("/"); self.style = style; self.busy = busy
        self.friends = RelayFriends(os.path.join(os.path.dirname(account.path), "friends_online.json"))
        self.ids = {}; self.states = {}; self.asking = {}; self.connected = False; self.synced = False
        self.jobs = queue.Queue(); self.results = queue.Queue(); self.fast = False; self.stopped = False; self.wake = threading.Event()
        self.visits = []; self.news = []; self.games = []; self.message_ids = {}; self.talked = -1e9
        if threaded: threading.Thread(target=self.run, daemon=True).start()

    # -- the background thread
    def request(self, path, body, auth=True):
        headers = {"content-type": "application/json", "user-agent": "Cube"}
        if auth: headers["authorization"] = "Bearer %s:%s" % (self.account.data["id"], self.account.data["token"])
        req = urllib.request.Request(self.url + path, json.dumps(body).encode(), headers)
        try:
            with urllib.request.urlopen(req, timeout=10) as r: return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            try: return e.code, json.load(e)
            except ValueError: return e.code, {}
        except (OSError, ValueError): return 0, {}

    @property
    def on(self): return bool(self.account.data.get("on") or self.account.data.get("token"))
    def switch_on(self):
        self.account.data["on"] = True; self.account.save(); self.wake.set()
    @property
    def mode(self):
        """The status the user chose; "auto" leaves it to what Cube notices (meeting, full screen, microphone..)."""
        m = self.account.data.get("status"); return m if m in ("online", "busy", "offline") else "auto"
    def set_mode(self, mode):
        self.account.data["status"] = mode; self.account.save(); self.wake.set()       # friends hear of it at once
    def me(self): return dict(style=G.safe_style(self.style()))

    def step(self):
        """One turn: send what is waiting, then ask for news. (The thread's loop; tests call it directly.)"""
        if not self.on or not allowed_url(self.url): return        # nothing is sent until friends are switched on
        if not self.account.data.get("token"):
            code, data = self.request("/register", self.me(), auth=False)
            if code != 200: self.results.put(("down", None, None)); return
            self.account.data.update(id=data["id"], token=data["token"]); self.account.save()
        try: job = self.jobs.get_nowait()
        except queue.Empty: job = None
        while job:
            path, body, done = job
            code, data = self.request(path, body)
            for wait in (1, 2):                                      # a lost move would leave two different boards; the same one twice does no harm
                if body.get("kind") != "game" or code not in (0, 500, 502, 503, 504): break
                time.sleep(wait); code, data = self.request(path, body)
            if path == "/send": self.log("send %s -> %s %s" % (" ".join(x for x in (body.get("kind"), body.get("op")) if x), code, data.get("error", "")))
            if done: self.results.put(("done", done, (code, data)))
            try: job = self.jobs.get_nowait()
            except queue.Empty: job = None
        code, data = self.request("/sync", dict(self.me(), busy=self.mode == "busy" or self.mode == "auto" and bool(self.busy_now), hidden=self.mode == "offline", held=bool(self.busy_now)))
        if code != 200: self.log("sync failed: %s %s" % (code, data.get("error", "")))
        self.results.put(("sync", None, data) if code == 200 else ("down", None, None))

    def log(self, line):
        """What happened to friends and messages, for finding faults: times and results, never what anyone wrote."""
        try:
            path = os.path.join(os.path.dirname(self.account.path), "friends.log")
            if os.path.exists(path) and os.path.getsize(path) > 200000: os.replace(path, path + ".old")
            with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a", encoding="utf-8") as f:
                f.write(time.strftime("%m-%d %H:%M:%S ") + line + "\n")
        except OSError: pass

    busy_now = False
    receipts = False        # the relay says when a message was picked up
    def run(self):
        while not self.stopped:                                         # the first news at once
            self.wake.clear(); self.step()
            wait = BUSY_SECONDS if self.fast or time.monotonic() - self.talked < TALK_SECONDS else IDLE_SECONDS if self.ids else ALONE_SECONDS
            time.sleep(.5); self.wake.wait(wait)                        # something to send wakes it

    def post(self, path, done=None, **body): self.jobs.put((path, body, done)); self.wake.set()

    # -- the screen's side
    def pump(self, now):
        self.busy_now = self.busy()
        while True:
            try: kind, done, data = self.results.get_nowait()
            except queue.Empty: return
            if kind == "down": self.connected = False
            elif kind == "done": done(*data)
            else: self.take(data, now)

    def take(self, data, now):
        self.connected = True; self.receipts = bool(data.get("receipts")); before = dict(self.ids); items = []; ids = {}; states = {}
        if "username" in data and data["username"] != self.account.data.get("name", ""):      # the relay has the true one
            self.account.data["name"] = data["username"]; self.account.save(); self.news.append(("named", None))
        for f in data.get("friends", []):
            name = self.unique(G.clean(f.get("name", ""), G.MAX_NAME) or "صاحب", ids, f["id"])
            ids[name] = f["id"]; states[name] = f.get("status", "offline"); items.append(dict(name=name, style=G.safe_style(f.get("style"))))
        if states != self.states or not self.synced:
            self.log("friends: " + (", ".join("%s=%s" % kv for kv in states.items()) or "none") + (" | relay receipts" if self.receipts else " | no receipts"))
        self.ids, self.states, self.friends.items = ids, states, items
        for name, i in before.items():
            if i not in ids.values(): self.news.append(("removed", name))
        if self.synced:
            for name, i in ids.items():
                if i not in before.values(): self.news.append(("added", name))
        self.synced = True
        asking = {}
        for f in data.get("requests", []):
            name = self.unique(G.clean(f.get("name", ""), G.MAX_NAME) or "صاحب", dict(ids, **asking), f["id"])
            asking[name] = f["id"]
            if f["id"] not in self.asking.values(): self.news.append(("request", name))
        for name, i in self.asking.items():
            if i not in asking.values(): self.news.append(("request_gone", name))
        self.asking = asking
        by_id = {i: n for n, i in ids.items()}
        for e in data.get("events", []):
            name = by_id.get(e.get("from"))
            if not name:
                self.log("dropped %s: sender is not on the list" % e.get("kind")); continue
            what = " ".join(str(x) for x in (e.get("kind"), e.get("op"), "(their Cube is busy)" if e.get("held") else None) if x)
            self.log("received %s about/from %s, %ss old" % (what, name, e.get("age", "-")))
            if e.get("kind") != "got": self.talked = time.monotonic()
            if e.get("kind") in ("visit", "reply"):
                self.visits.append((e["kind"], G.Message(name, e.get("text", ""), now - max(0, e.get("age", 0)), self.friends.style(name))))
            elif e.get("kind") == "got": self.news.append(("got_held" if e.get("held") else "got", name))
            elif e.get("kind") == "game": self.games.append((e.get("op"), name, e.get("cell")))

    @staticmethod
    def unique(name, taken, ident):
        """Two friends may have the same name: the second gets a number."""
        out, n = name, 1
        while out in taken and taken[out] != ident: n += 1; out = "%s %d" % (name[:G.MAX_NAME - 3], n)
        return out

    def status(self, name): return self.states.get(name, "offline") if self.connected else "offline"
    def poll(self, now):
        self.pump(now); out, self.visits = self.visits, []
        return out
    def poll_friends(self, now):
        self.pump(now); out, self.news = self.news, []
        return out
    def poll_game(self, now):
        self.pump(now); out, self.games = self.games, []
        return out

    def deliver(self, name, **body):
        ident = self.ids.get(name)
        if not ident: return
        self.talked = time.monotonic()
        def done(code, data):
            if code != 200: self.news.append(("failed", name))
        self.post("/send", done, id=ident, **body)
    def send(self, text, now, name): self.deliver(name, kind="visit", text=text)
    def reply_to(self, text, now, name, to_reply=False): self.deliver(name, kind="visit" if to_reply else "reply", text=text)
    def visit(self, now, delay=0, name=None): return False             # a real friend comes when they write

    def set_name(self, name):
        def done(code, data):
            if code == 200: self.account.data["name"] = data["username"]; self.account.save(); self.news.append(("named", None))
            else: self.news.append(("named", data.get("error", "net")))
        self.post("/username", done, username=name)
    def invite(self, code, now):
        def done(status, data):
            self.news.append(("code", data["code"]) if status == 200 else ("code", None))
        self.post("/invite", done)
    def add(self, name):
        def done(status, data):
            self.news.append(("asked", None if status == 200 else data.get("error", "net")))
        self.post("/add", done, username=name)
    def redeem(self, code, now):
        def done(status, data):
            self.news.append(("redeemed", None if status == 200 else data.get("error", "net")))
        self.post("/redeem", done, code=code)
    def answer(self, name, yes):
        ident = self.asking.get(name)
        if ident: self.post("/answer", id=ident, yes=bool(yes))
    def remove(self, name):
        ident = self.ids.pop(name, None); self.friends.items = [f for f in self.friends.items if f["name"] != name]
        if ident: self.post("/remove", id=ident)

    def game_invite(self, name, now, code=None): self.deliver(name, kind="game", op="invite", cell=code)
    @property
    def folder(self): return os.path.dirname(self.account.path)
    def key(self, name): return self.ids.get(name)              # a friend may change their name
    def goes_first(self, name):
        """When two ask each other at the same moment, both must agree on who is X."""
        return str(self.account.data.get("id")) < str(self.ids.get(name))
    def game_accept(self, name, code=None): self.deliver(name, kind="game", op="accept", cell=code)
    def game_move(self, name, cell): self.deliver(name, kind="game", op="move", cell=cell)
    def game_again(self, name): self.deliver(name, kind="game", op="again")
    def game_end(self, name): self.deliver(name, kind="game", op="end")
    def game_turn(self, name, board, now): pass                        # a real friend plays their own turn
