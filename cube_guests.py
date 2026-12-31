# -*- coding: utf-8 -*-
"""Cube visits (stage 1, a local demo): a friend's Cube pops up with a flash message, and yours takes one to them.

Three parts, kept apart so a network connection can later take the place of the pretend friend:
  - the source (FakeFriend): where visits and replies come from, and where answers go;
  - the logic (Visits): who is waiting, and when each message disappears. No windows, time is passed in;
  - the screen (Guests): the visiting Cube, the envelope and the message window.

Only people the user added to the friends list get through. The list (names and looks) is saved; messages are not.

Messages live in memory only. They are never written to a file or a log, never treated as a command,
and always drawn as plain text.
"""
import os, re, sys, json, math, random, secrets, time, unicodedata
import cairo, gi
gi.require_version("Gtk", "3.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
gi.require_version("Rsvg", "2.0")
from gi.repository import Gtk, Gdk, GLib, Pango, PangoCairo, Rsvg
import cube_ui as ui
import cube_art as art
import cube_games2 as games2
import cube_domino as domino
import cube_chess as chess

MAX_TEXT = 80                   # letters in a message or an answer
MAX_NAME = 20
GREET_SECONDS = 30              # not opened: the visitor leaves after this
LIFE_SECONDS = 30 * 60          # not opened: gone this long after it was sent
ASK_SECONDS = 3 * 60            # an invitation to play that nobody answered
READ_SECONDS = 5 * 60           # opened, not answered: gone after this much reading time
TYPING_PAUSE = 8                # the countdown stands still this long after a key
SHORT_ANSWERS = ("يلا بينا", "اديني ١٠ دقايق", "خلينا بعدين")
MAX_FRIENDS = 30
STATUS = dict(online=("متاح", "#4ade80"), busy=("مشغول", "#fbbf24"), offline=("مش متصل", "#9ca3af"))     # label, colour

def clean(text, limit=MAX_TEXT):
    """One line of ordinary characters: no control or direction-override characters, no longer than `limit`."""
    text = "".join(c for c in str(text) if c == "\u200d" or unicodedata.category(c) not in ("Cc", "Cf", "Cs", "Co", "Cn"))
    return " ".join(text.split())[:limit]

def safe_style(style):
    """Only settings Cube already knows, with values from his own menu. Anything else (pictures, drawings) is dropped."""
    out = {}
    if isinstance(style, dict):
        for key, (_title, options) in ui.OPTIONS.items():
            value = style.get(key)
            if isinstance(value, str) and value in {v for v, _label in options}: out[key] = value
    return out

class Message:
    def __init__(self, name, text, sent, style=None):
        self.name = clean(name, MAX_NAME) or "صاحبك"; self.text = clean(text); self.sent = sent; self.style = safe_style(style)
    def wipe(self): self.text = None

def friend_look():
    """A look of his own for a friend's Cube, from the choices in Cube's menu."""
    out = {}
    for key in ("color", "shape", "glasses", "hat"):
        if key in ui.OPTIONS: out[key] = random.choice(ui.OPTIONS[key][1])[0]
    return out

CODE_LETTERS = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"        # no 0/O or 1/I/L, so a code can be read out loud
CODE_LENGTH = 8

def normal_code(text):
    """What the user typed or pasted, as 8 letters; None when it cannot be a code."""
    text = "".join(c for c in str(text).upper() if c.isalnum())
    text = "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in text)       # Arabic digits too
    return text if len(text) == CODE_LENGTH and all(c in CODE_LETTERS for c in text) else None

def pretty_code(code): return code[:4] + "-" + code[4:]

class Codes:
    """Invite codes. Every code made or used here is remembered, so none is handed out or accepted twice.
    Only a server can promise that across computers: the relay will have to check it too."""
    def __init__(self, path):
        self.path = path; self.issued, self.used = [], []
        try:
            with open(path, encoding="utf-8") as f: data = json.load(f)
            self.issued = [c for c in data["issued"] if isinstance(c, str)]; self.used = [c for c in data["used"] if isinstance(c, str)]
        except (OSError, ValueError, KeyError, TypeError): pass
    def new(self, pick=secrets.choice):
        while True:
            code = "".join(pick(CODE_LETTERS) for _ in range(CODE_LENGTH))
            if code not in self.issued and code not in self.used: break
        self.issued.append(code); self.save(); return code
    def check(self, text):
        """(code, None) when it can be used, else (None, why)."""
        code = normal_code(text)
        if not code: return None, "bad"
        if code in self.issued: return None, "own"
        if code in self.used: return None, "used"
        return code, None
    def spend(self, code): self.used.append(code); self.save()
    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path + ".new", "w", encoding="utf-8") as f: json.dump(dict(issued=self.issued, used=self.used), f)
            os.replace(self.path + ".new", self.path)
        except OSError as e: self.error = e

CODE_ERRORS = dict(bad="الكود ده مش مظبوط. ٨ حروف وأرقام.", own="ده الكود بتاعك إنت! ابعته لصاحبك.", used="الكود ده اتستخدم قبل كده.", full="القايمة مليانة.", noname="اختار اسم مستخدم الأول.")

USERNAME = re.compile(r"(?!.*__)[a-z][a-z0-9_]{1,18}[a-z0-9]")       # the same as in relay/worker.js

def username(text):
    """The username as it will be saved (small letters), or None when it breaks the rules. Spaces are refused, not removed."""
    text = str(text).lower()
    return text if USERNAME.fullmatch(text) else None

NAME_RULES = "من ٣ لـ ٢٠: حروف إنجليزي وأرقام و _ ، يبدأ بحرف، من غير مسافات."
NAME_ERRORS = dict(format="الاسم ده مش مظبوط. " + NAME_RULES, taken="الاسم ده مأخود، جرّب غيره.", slow="غيّرت كتير. استنى شوية.")

ADD_ERRORS = dict(nobody="مفيش حد بالاسم ده.", self="ده اسمك إنت!", friend="إنتو أصحاب أصلاً.", full="القايمة مليانة.",
                  slow="محاولات كتير. استنى شوية.", noname="اختار اسمك إنت الأول.")

MY_STATUS = (("auto", "تلقائي"), ("online", "متاح"), ("busy", "مشغول"), ("offline", "مش متصل"))

def full_look(style):
    """A friend's whole look: Cube's plain one with the friend's choices on top, never the user's own clothes."""
    return dict({k: ui.DEFAULTS["style_" + k] for k in ui.OPTIONS}, **safe_style(style))

def portrait(style, width=76, height=92):
    """A small picture of a friend's Cube."""
    saved = dict(art.STYLE), art.HEAD["w"]
    art.STYLE.update(full_look(style)); art.HEAD["w"] = art.COLORS.get(art.STYLE["color"], art.COLORS["white"])
    try: svg = art.svg("w", "happy", 0, "wave")
    finally: art.STYLE.update(saved[0]); art.HEAD["w"] = saved[1]
    handle = Rsvg.Handle.new_from_data(svg.encode())
    r = Rsvg.Rectangle(); r.x = r.y = 0; r.width = art.VBW; r.height = art.VBH
    # the drawing has wide empty margins: find the robot in it, so he fills the picture
    w, h = int(art.VBW), int(art.VBH); probe = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h); handle.render_document(cairo.Context(probe), r); probe.flush()
    data = bytes(probe.get_data()); stride = probe.get_stride(); alpha = 3 if sys.byteorder == "little" else 0
    rows = [y for y in range(h) if any(data[y * stride + alpha:y * stride + w * 4:4])]
    cols = [x for x in range(w) if any(data[x * 4 + alpha::stride])]
    x0, y0, x1, y1 = (cols[0], rows[0], cols[-1] + 1, rows[-1] + 1) if rows else (0, 0, w, h)
    def draw(_w, cr):
        k = min(width / (x1 - x0), height / (y1 - y0))
        cr.push_group()
        cr.translate((width - (x1 - x0) * k) / 2 - x0 * k, height - y1 * k); cr.scale(k, k); handle.render_document(cr, r)
        cr.pop_group_to_source(); cr.paint_with_alpha(1 if _w.get_sensitive() else .3)
    area = Gtk.DrawingArea(); area.set_size_request(width, height); area.connect("draw", draw); area.look = full_look(style)
    return area

# --------------------------------------------------------------------------- the friends list
class Friends:
    """Who may visit. Only their names and looks are saved, never anything they wrote."""
    def __init__(self, path=None):
        self.path = path or os.path.join(os.path.dirname(ui.PATH), "friends.json"); self.items = []
        try:
            with open(self.path, encoding="utf-8") as f: data = json.load(f)
            for d in data[:MAX_FRIENDS]:
                name = clean(d.get("name", ""), MAX_NAME)
                if name and not self.has(name): self.items.append(dict(name=name, style=safe_style(d.get("style"))))
        except (OSError, ValueError, AttributeError, TypeError): pass
    def names(self): return [f["name"] for f in self.items]
    def has(self, name): return name in self.names()
    def style(self, name): return next((dict(f["style"]) for f in self.items if f["name"] == name), {})
    def add(self, name):
        """Returns the name as saved, or None when it is empty, already there or the list is full."""
        name = clean(name, MAX_NAME)
        if not name or self.has(name) or len(self.items) >= MAX_FRIENDS: return None
        self.items.append(dict(name=name, style=friend_look())); self.save(); return name
    def remove(self, name):
        self.items = [f for f in self.items if f["name"] != name]; self.save()
    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path + ".new", "w", encoding="utf-8") as f: json.dump(self.items, f, ensure_ascii=False)
            os.replace(self.path + ".new", self.path)
        except OSError as e: self.error = e

# --------------------------------------------------------------------------- where visits come from
class FakeFriend:
    """Pretends to be whoever is on the list. A network source would offer the same calls: status, poll, send, reply_to,
    invite, redeem and poll_friends."""
    NAMES = ("ماجد", "منى", "علي", "سارة", "كريم", "نور")
    TEXTS = ("هنشرب شاي الساعة ٤؟ ☕", "خلّصت الشغل ولا لسه يا باشا؟", "ماتش النهاردة عندي، ماتتأخرش!", "وحشتني يا عم.. طمّني عليك")
    REPLIES = ("تمام، مستنيك ☕", "ماشي يا كبير 👍", "هخلّص اللي في إيدي وأكلمك", "إشطة، اتفقنا 😂")
    def __init__(self, friends): self.friends = friends; self.queue = []; self.n = 0; self.states = {}; self.coming = []; self.game = []
    def game_invite(self, name, now, code=None, delay=2): self.game = [(now + delay, "start", name, None)]
    def game_turn(self, name, board, now, delay=1.2):
        """It is the friend's go. The pretend one plays well most of the time and slips now and then."""
        if isinstance(board, chess.ChessMatch):
            self.game = [(now + delay, "move", name, board.seen * board.STRIDE + chess.pack(random.choice(board.board.legal())))]; return
        if isinstance(board, DominoMatch):
            g = board.game; code = DominoMatch.number(*g.choose(1, 0)) if g.legal(1) else DominoMatch.DRAW if g.can_draw(1) else DominoMatch.PASS
            self.game = [(now + delay, "move", name, board.seen * 64 + code)]; return
        free = [i for i, v in enumerate(board) if not v]
        if not free: return
        cell = games2.minimax(list(board), "O", "O")[1]
        if random.random() < .35 or cell is None: cell = random.choice(free)
        self.game = [(now + delay, "move", name, cell)]
    def game_end(self, name): self.game = []
    def poll_game(self, now):
        due = [g for g in self.game if g[0] <= now]; self.game = [g for g in self.game if g[0] > now]
        return [(kind, name, value) for _at, kind, name, value in due]
    def someone(self):
        taken = set(self.friends.names()) | {name for _at, _kind, name in self.coming}
        free = [n for n in self.NAMES if n not in taken]
        return free[0] if free else "صاحب %d" % (len(taken) + 1)
    def invite(self, code, now, delay=8):
        """A new code: the old one stops working. Pretend someone types this one in a little later."""
        self.coming = [c for c in self.coming if c[1] != "request"]
        self.coming.append((now + delay, "request", self.someone()))
    def redeem(self, code, now, delay=3):
        """The user typed a friend's code. Pretend its owner says yes a little later."""
        self.coming.append((now + delay, "added", self.someone()))
    def poll_friends(self, now):
        """("request", name): they used our code and wait for a yes. ("added", name): they accepted us."""
        due = [c for c in self.coming if c[0] <= now]; self.coming = [c for c in self.coming if c[0] > now]
        return [(kind, name) for _at, kind, name in due]
    def status(self, name):
        """"online", "busy" or "offline". Pretend: the first friend is there, the second busy, the third away, and so on."""
        names = self.friends.names()
        if name not in names: return "offline"
        return self.states.setdefault(name, ("online", "busy", "offline")[names.index(name) % 3])
    def visit(self, now, delay=0, name=None):
        names = [n for n in self.friends.names() if self.status(n) == "online"]
        if not names or (name and name not in names): return False
        self.queue.append((now + delay, "visit", name or names[self.n % len(names)], self.TEXTS[self.n % len(self.TEXTS)])); self.n += 1; return True
    def send(self, text, now, name, delay=12):
        """The user's own message goes out; the friend writes back a little later. Nothing is kept of what was sent."""
        self.queue.append((now + delay, "reply", name, self.REPLIES[self.n % len(self.REPLIES)])); self.n += 1
    real = False; mode = "auto"
    @property
    def folder(self): return os.path.dirname(self.friends.path)
    def key(self, name): return name
    def reply_to(self, text, now, name=None, to_reply=False): """The user's answer to a visit. The pretend friend has nothing to add."""
    def answer(self, name, yes): pass
    def remove(self, name): pass
    def game_accept(self, name, code=None): pass
    def goes_first(self, name): return True
    def game_move(self, name, cell): pass
    def game_again(self, name): pass
    def poll(self, now):
        due = [q for q in self.queue if q[0] <= now]; self.queue = [q for q in self.queue if q[0] > now]
        return [(kind, Message(name, text, at, self.friends.style(name))) for at, kind, name, text in due]

# --------------------------------------------------------------------------- the rules
class Visits:
    """One visit at a time. state: None, "waiting" (not shown yet), "greeting" (he is on the screen),
    "envelope" (not opened), "open" (being read) or "closed" (opened, then shut)."""
    def __init__(self, source):
        self.source = source; self.msg = None; self.state = None; self.queue = []; self.events = []
        self.reply = None; self.reply_state = None          # "waiting" or "open"
        self.sent_away = False; self.sent_to = None         # our message is out and no answer yet
        self.left = READ_SECONDS; self.opened = False; self.greet_left = 0; self.typed_at = -1e9; self.last = None; self.held = False
    # -- the visit
    def tick(self, now, held=False):
        dt = 0 if self.last is None else max(0, now - self.last); self.last = now
        starting = held and not self.held; self.held = held     # only the start of it shuts what is open: a click during it may open again
        for kind, m in self.source.poll(now):
            if not self.source.friends.has(m.name): m.wipe(); continue          # not on the list: it never arrives
            answer = kind == "reply" and self.sent_away and m.name == self.sent_to
            if answer: self.sent_away = False
            if self.join(m): continue
            if answer and self.reply is None: self.reply = m; self.reply_state = "waiting"; self.events.append("reply")
            else: self.queue.append(m)                    # a visit, or an answer that arrives as one
        for m in [m for m in self.queue if now - m.sent >= LIFE_SECONDS]: m.wipe(); self.queue.remove(m)
        if self.msg is None and self.queue:
            self.msg = self.queue.pop(0); self.state = "waiting"; self.opened = False; self.left = READ_SECONDS
        m = self.msg
        if m is None: return
        if not self.opened and now - m.sent >= LIFE_SECONDS: return self.drop("expired")
        if self.opened:
            if now - self.typed_at >= TYPING_PAUSE: self.left -= dt
            if self.left <= 0: return self.drop("expired")
        if held:
            if self.state == "greeting": self.state = "envelope"; self.events.append("leave")
            elif self.state == "open" and starting: self.state = "closed"; self.events.append("shut")
            return
        if self.state == "waiting" and self.source.real: self.source.log("showing the message from %s" % m.name)
        if self.state == "waiting": self.state = "greeting"; self.greet_left = GREET_SECONDS; self.events.append("arrive")
        elif self.state == "greeting":
            self.greet_left -= dt
            if self.greet_left <= 0: self.state = "envelope"; self.events.append("leave")
    def join(self, m):
        """More words from a friend whose words are already here go under them, at once. Waiting for the first to be
        answered would show them minutes late, and the answers would then seem to come before the messages."""
        old = self.msg if self.msg and self.msg.name == m.name else self.reply if self.reply and self.reply.name == m.name else None
        if old is None or old.text is None: return False
        old.text += "\n" + m.text; old.sent = m.sent; m.wipe()
        if old is self.reply:
            if self.reply_state == "open": self.events.append("more")
            else: self.reply_state = "waiting"               # announced again
            return True
        self.left = READ_SECONDS
        if self.state == "envelope" and not self.opened: self.state = "waiting"       # he comes back with both
        elif self.state == "greeting": self.greet_left = GREET_SECONDS
        self.events.append("more"); return True
    def drop(self, why):
        if self.msg: self.msg.wipe()
        self.msg = None; self.state = None; self.opened = False; self.events.append(why)
    def open(self, now):
        """The click that shows the words. Returns them, or None."""
        if not self.has_envelope and self.state != "greeting": return None
        self.state = "open"; self.opened = True; return self.msg.text
    def close(self):
        if self.state == "open": self.state = "closed"; self.typed_at = -1e9; self.events.append("leave")
    def done_reading(self):
        """The user shut the box: they have seen the words, so the message and its envelope go."""
        if self.msg: self.drop("answered")
    def typing(self, now): self.typed_at = now
    def answer(self, text, now):
        """Send an answer and forget the original at once."""
        text = clean(text)
        if self.state != "open" or not text: return False
        self.source.reply_to(text, now, self.msg.name); self.drop("answered"); return True
    @property
    def has_envelope(self):
        """While busy or hidden nobody walks on, but the envelope is there to click: a message is never invisible."""
        return self.msg is not None and (self.state in ("envelope", "closed") or (self.held and self.state == "waiting"))
    def take_events(self):
        out, self.events = self.events, []
        return out
    # -- our own message to the friend, and what comes back
    def send(self, text, now, name):
        text = clean(text)
        if not text or not self.source.friends.has(name) or self.source.status(name) != "online": return False
        self.sent_away = True; self.sent_to = name; self.source.send(text, now, name); return True
    def forget(self, name):
        """A friend taken off the list: whatever is waiting from him goes too."""
        for m in [m for m in self.queue if m.name == name]: m.wipe(); self.queue.remove(m)
        if self.msg and self.msg.name == name:
            self.drop("answered")
        if self.reply and self.reply.name == name: self.end_reply()
        if self.sent_away and self.sent_to == name: self.sent_away = False
    def open_reply(self):
        if self.reply is None: return None
        self.reply_state = "open"; return self.reply.text
    def end_reply(self, answer=None, now=0):
        """Closed or answered: either way it is gone."""
        if self.reply is None: return
        answer = clean(answer or "")
        if answer: self.source.reply_to(answer, now, self.reply.name, to_reply=True)
        self.reply.wipe(); self.reply = None; self.reply_state = None

# --------------------------------------------------------------------------- X-O with a friend
GAMES = dict(xo="إكس أو", domino="دومينو", chess="شطرنج")
def invitation(code):
    """What a friend asks us to play: X-O carries no number; dominoes carry the number the tiles are shuffled with, chess who is
    white and which unfinished game. The friend's yes says the game the same way (an older Cube says a plain yes, meaning X-O)."""
    return {1: "domino", 2: "chess"}.get(code % 4, "xo") if isinstance(code, int) else "xo"
def asks_for(name, code):
    return "%s عايز %s!" % (name, "يكمّل الشطرنج" if invitation(code) == "chess" and chess.ChessMatch.goes_on(code) else "يلعب " + GAMES[invitation(code)])

def game_picture(cr, kind):
    """150 x 96: what the button of a game shows."""
    if kind == "chess": chess.picture(cr); return
    if kind == "domino":
        domino.draw_tile(cr, 14, 30, 72, 36, 6, 4); domino.draw_tile(cr, 90, 12, 36, 72, 4, 4); return
    cr.translate(35, 8); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_line_width(3); cr.set_source_rgba(1, 1, 1, .4)
    for k in (27, 53): cr.move_to(k, 2); cr.line_to(k, 78); cr.move_to(2, k); cr.line_to(78, k)
    cr.stroke(); cr.set_line_width(5)
    for x, y in ((13, 13), (40, 40), (67, 67)): cr.set_source_rgb(1, .8, .2); cr.move_to(x - 7, y - 7); cr.line_to(x + 7, y + 7); cr.move_to(x + 7, y - 7); cr.line_to(x - 7, y + 7); cr.stroke()
    for x, y in ((67, 13), (13, 67)): cr.set_source_rgb(.3, .85, .95); cr.arc(x, y, 8, 0, math.tau); cr.stroke()

class Match:
    """The board and whose turn it is. The user is X, the friend is O; they take turns to start."""
    def __init__(self, name, mine="X", first="you"):
        self.asked_at = None; self.name = name; self.mine = mine; self.theirs = "O" if mine == "X" else "X"; self.playing = False; self.first = first; self.score = dict(you=0, them=0, draw=0); self.new_round()
    def new_round(self):
        self.board = [""] * 9; self.turn = self.first; self.first = "them" if self.first == "you" else "you"; self.result = None; self.line = None
    def play(self, who, cell):
        """False for a move that is not allowed (whoever sent it)."""
        if not self.playing or self.result or who != self.turn or not isinstance(cell, int) or not 0 <= cell < 9 or self.board[cell]: return False
        self.board[cell] = self.mine if who == "you" else self.theirs
        mark, line = games2.winner(self.board)
        if mark: self.result = "you" if mark == self.mine else "them"; self.line = line
        elif all(self.board): self.result = "draw"
        else: self.turn = "them" if who == "you" else "you"
        if self.result: self.score[self.result] += 1
        return True

    kind = "xo"; code = None
    def yes(self): return None
    def begin(self, theirs): self.playing = True; return []
    @property
    def fresh(self): return not any(self.board) and not any(self.score.values())

class FriendTiles(domino.Game):
    """Two players. Both Cubes shuffle with the same number, so both know the same table; seat 0 is always this user."""
    def __init__(self, seed, mirrored): self.mirrored = mirrored; super().__init__(2, 101, random.Random(seed))
    def new_round(self):
        deal = self.rng.shuffle
        if not self.mirrored: super().new_round(); return
        def swapped(tiles): deal(tiles); tiles[:14] = tiles[7:14] + tiles[:7]
        self.rng.shuffle = swapped
        try: super().new_round()
        finally: del self.rng.shuffle

class DominoMatch(chess.Numbered):
    kind = "domino"; DRAW, PASS, NEXT, AGAIN = 56, 57, 58, 59; BOTH = (NEXT, AGAIN)
    def __init__(self, name, code=None, host=True):
        self.asked_at = None; self.name = name; self.mine = "X" if host else "O"; self.playing = False
        self.code = code if code is not None else secrets.randbelow(1 << 24) * 4 + 1
        self.game = FriendTiles(self.code // 4, not host)
    def yes(self): return 1
    def begin(self, theirs): self.playing = True; return []
    @property
    def fresh(self): return not self.sent and not self.seen
    @property
    def turn(self): return "you" if self.game.turn == 0 else "them"
    @property
    def result(self): return self.game.over
    @staticmethod
    def number(tile, side): return domino.SET.index(tuple(sorted(tile))) * 2 + (side == "R")
    def do(self, who, code):
        """Carry out a move; False when the rules do not allow it."""
        g = self.game; p = 0 if who == "you" else 1
        if not self.playing: return False
        if code in (self.NEXT, self.AGAIN):
            if not g.over or (code == self.AGAIN) != (g.champion() is not None): return False
            if code == self.AGAIN: g.scores = [0, 0]; g.starter = None; g.round = 0
            g.new_round(); return True
        if g.over or g.turn != p: return False
        if code == self.DRAW:
            if not g.can_draw(p): return False
            g.draw(p); return True
        if code == self.PASS:
            if not g.can_pass(p): return False
            g.pass_turn(p); return True
        if not 0 <= code < 56: return False
        move = (domino.SET[code // 2], "R" if code % 2 else "L")
        if move not in g.legal(p): return False
        g.play(p, *move); return True

class FriendDomino(domino.DominoWindow):
    """Cube's own domino table, with a friend across it."""
    def __init__(self, match, style, user_name, on_move, on_closed):
        self.match, self.on_move = match, on_move; games2.css()
        self.friend = dict(key="friend", name=match.name, picture=lambda: portrait(style), level=0, asleep=False)
        super().__init__([self.friend], user_name)
        self.set_title("دومينو مع " + match.name); self.connect("destroy", lambda *_: on_closed(self))
    def setup(self):
        if self.game: self.on_move(DominoMatch.AGAIN); return             # the button for another match
        self.players = self.seats; self.game = self.match.game; self.speech = ["", ""]; self.table(); self.advance()
    def advance(self): self.stop_timer(); self.refresh()                  # nobody here plays for the friend
    def show_match(self, code=None):
        self.selected = None
        if code is not None: self.speech[1] = {DominoMatch.DRAW: "سحب حجر", DominoMatch.PASS: "عدّى"}.get(code, "")
        self.refresh()
    def user_play(self, tile, side): self.on_move(DominoMatch.number(tile, side))
    def user_draw(self): self.on_move(DominoMatch.DRAW)
    def user_pass(self): self.on_move(DominoMatch.PASS)
    def next_round(self): self.on_move(DominoMatch.NEXT)

class FriendXO(games2.XO):
    """Cube's own X-O board, with a friend on the other side."""
    def __init__(self, match, style, on_move, on_again, on_closed):
        self.match, self.on_move, self.on_again = match, on_move, on_again
        games2.Shell.__init__(self, "إكس أو مع " + match.name, lambda *a: None, ("you", "them", "draw"), "جولة جديدة")
        top = self.av.get_parent(); top.remove(self.av); face = portrait(style); top.pack_start(face, False, False, 0); top.reorder_child(face, 0)
        self.da = Gtk.DrawingArea(); games2.zoom.canvas(self.da, self.S, self.S, self.draw, click=self.click)
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); self.area.pack_start(self.da, False, False, 0)
        self.connect("destroy", lambda *_: on_closed(self)); self.show_match(); self.begin()
    def restart(self):
        if self.on_again() is False: self.hint.set_text("نخلّص الجولة دي الأول.")
    def click(self, w, e):
        x, y = int(e.x // (self.S / 3)), int(e.y // (self.S / 3))
        if 0 <= x < 3 and 0 <= y < 3: self.on_move(y * 3 + x)
    def show_match(self):
        m = self.match; self.b = m.board; self.line = m.line
        self.pill("you", "إنت: " + ui.ar(m.score["you"])); self.pill("them", m.name + ": " + ui.ar(m.score["them"])); self.pill("draw", "تعادل: " + ui.ar(m.score["draw"]))
        if m.result: self.hint.set_text(dict(you="كسبت! برافو عليك.", them=m.name + " كسب! جولة تانية؟", draw="تعادل.. حبايب.")[m.result])
        else: self.hint.set_text("دورك.. إنت %s." % m.mine if m.turn == "you" else "دور %s.." % m.name)
        self.da.queue_draw()

# --------------------------------------------------------------------------- the message window
class MessageWindow(ui.PopWindow):
    """Words from a friend (plain text), a short answer box and ready answers under it."""
    def __init__(self, center, title, message, on_answer, on_typing, on_closed, countdown=True, sub=None, above=None, on_touch=None):
        super().__init__(center, title, sub, close_on_blur=False)
        self.on_closed = on_closed; self.quietly = False
        self.text = Gtk.Label(label=message); self.text.set_line_wrap(True); self.text.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.text.set_max_width_chars(30); self.text.set_width_chars(30); self.text.get_style_context().add_class("home-title"); self.box.pack_start(self.text, False, False, 6)
        self.left = Gtk.Label(label=""); self.left.get_style_context().add_class("home-sub")
        if countdown: self.box.pack_start(self.left, False, False, 0)
        line = Gtk.Box(spacing=8); e = self.entry = Gtk.Entry(); e.set_max_length(MAX_TEXT); e.set_placeholder_text("اكتب ردّك.."); e.get_style_context().add_class("cmd-entry")
        go = self.go = Gtk.Button(label="ابعت"); go.get_style_context().add_class("cmd-go")
        def send(*_):
            if clean(e.get_text()): on_answer(e.get_text())
        e.connect("changed", lambda *_: on_typing()); e.connect("key-press-event", lambda *_: (on_typing(), False)[1]); e.connect("activate", send); go.connect("clicked", send)
        line.pack_start(e, True, True, 0); line.pack_start(go, False, False, 0); self.box.pack_start(line, False, False, 0)
        quick = Gtk.Box(spacing=8); quick.set_homogeneous(True); self.quick = []
        for a in SHORT_ANSWERS:
            b = Gtk.Button(label=a); b.get_style_context().add_class("cmd-go"); b.connect("clicked", lambda _w, a=a: on_answer(a)); quick.pack_start(b, True, True, 0); self.quick.append(b)
        self.box.pack_start(quick, False, False, 0)
        self.connect("destroy", self.gone)
        if above is None: self.finish(); return
        # it came up by itself: shown over the visitor, without taking the keyboard from whatever the user is typing
        self.left.set_text("اكتب ردّك أو دوس على رد جاهز")
        for w in (self, e): w.connect("button-press-event", lambda *_: (on_touch and on_touch(), False)[1])
        self.above = above; self.set_focus_on_map(False); self.show_all(); self.put_above(*above)
    above = None
    def show_text(self, text):
        """The friend wrote again while this is open. What is being typed stays."""
        self.text.set_text(text)
        if self.above: self.put_above(*self.above)
    def put_above(self, x, bottom, left, top, right):
        """Centred on x, ending at bottom, kept inside the work area."""
        w = self.get_preferred_size()[1]
        self.move(int(max(left, min(x - w.width / 2, right - w.width))), int(max(top, bottom - w.height)))
    def set_left(self, seconds):
        s = max(0, int(math.ceil(seconds))); self.left.set_text("هتتمسح بعد " + ui.ar("%d:%02d" % (s // 60, s % 60)))
    def gone(self, *_):
        self.text.set_text("")
        if not self.quietly: self.quietly = True; self.on_closed()
    def shut(self):
        """Closed by the program: not the user's doing."""
        self.quietly = True; self.destroy()

# --------------------------------------------------------------------------- on the screen
class Guests:
    """Draws the visitor and the envelope, and turns clicks into what the rules understand."""
    def __init__(self, app, source, make_cube, clock=time.time):
        """make_cube(style) gives a new Cube dressed that way (it is not one of the brothers)."""
        self.app, self.source, self.make_cube, self.clock = app, source, make_cube, clock
        self.visits = Visits(source); self.cube = None; self.window = None; self.kind = None; self.env_rect = None
        self.trip = False; self.hello_at = None; self.ask_win = self.games_win = None; self.shelf = chess.Shelf(os.path.join(source.folder, "chess.json"))
        self.codes = Codes(os.path.join(os.path.dirname(source.friends.path), "codes.json")); self.requests = []; self.news = []
        self.friends_win = self.invite_win = self.code_win = None
        self.match = self.game_win = None; self.challenge = self.challenge_code = None; self.sent_at = 0.0
    @property
    def main(self): return self.app.world.cube
    @property
    def lines(self): return self.app.world.lines
    def say(self, cube, text, secs=5, **kw): cube.say(self.lines.render(text), secs, mood="w", **kw)
    def held(self):
        """Nobody walks on now. Someone who set their status to online wants visitors, whatever Cube notices by himself
        (a microphone in use, asleep, hidden); a meeting, focus time and a shared or filled screen still count."""
        b = self.app.world.brain; c = self.main
        if b.in_meeting() or b.in_focus() or b.screen: return True
        return self.source.mode != "online" and bool(b.call or c.mode == "sleep" or (c.away and not self.trip))
    def busy_why(self):
        b = self.app.world.brain; c = self.main
        found = dict(meeting=b.in_meeting(), focus=b.in_focus(), call=b.call, screen=b.screen, sleep=c.mode == "sleep", hidden=c.away and not self.trip)
        return ", ".join(k for k, on in found.items() if on)
    def can_interrupt(self):
        """The main Cube is free to say something without covering a reminder."""
        c = self.main
        return c.mode == "roam" and not c.away and not self.app.world.brain.active and not (c.bubble and c.bubble.get("buttons"))
    def msg_open(self): return self.visits.msg is not None
    # -- per frame
    def update(self, dt):
        now = self.clock(); v = self.visits; held = self.held(); starting = held and not v.held
        v.tick(now, held)
        waiting = v.reply if v.reply is not None and v.reply_state == "waiting" else v.msg if v.state == "waiting" else None
        if held and waiting is not None and self.source.real and not getattr(waiting, "noted", False):
            waiting.noted = True; self.source.log("from %s, envelope only: this Cube is %s" % (waiting.name, self.busy_why()))
        for event in v.take_events(): self.on_event(event)
        g = self.cube
        if g:
            if g.mode == "roam": g.action, g.action_t, g.ride, g.ride_cool = "idle", 5.0, None, float("inf")
            g.update(dt)
            if g.mode == "out": self.cube = None
        if self.hello_at and now >= self.hello_at:
            self.hello_at = None
            if self.cube and self.can_interrupt(): self.say(self.main, "أهلاً يا %s! نوّرت الشاشة." % v.msg.name if v.msg else "أهلاً!", 4)
        if self.cube and self.main.mode == "roam" and not self.app.world.brain.active and v.state in ("greeting", "open"):
            self.main.action, self.main.action_t = "idle", max(self.main.action_t, .5)      # he stands still for his guest
        if self.window:
            if starting: self.close_window()
            elif self.kind == "visit" and v.opened: self.window.set_left(v.left)
        self.update_friends(now, held)
        self.update_game(now, held)
        if self.source.real: self.source.fast = bool(self.match or v.sent_away or self.invite_win or self.code_win or self.msg_open())
        if self.cube or v.reply is not None or (v.sent_away and not self.source.real) or self.requests or self.news or (self.match and not self.match.playing): self.hush()
        self.update_trip(held)
    def hush(self):
        """No rides or idle jokes while a visit is going on: they would talk over it."""
        c = self.main
        c.ride_cool = max(getattr(c, "ride_cool", 0), c.clock + 5); c.next_chat = max(c.next_chat, c.clock + 20)
        if c.ride and c.mode == "roam": c.ride = None; c.lift = 0.0; c.props = None; c.anchor = c.home_anchor; c.action_t = 0.5
    def on_event(self, event):
        if event == "arrive": self.arrive()
        elif event == "more":                                  # under the words already on the screen
            v = self.visits; m = v.reply if self.kind == "reply" else v.msg
            if self.window and m and m.text: self.window.show_text(m.text)
            elif self.cube and self.cube.bubble and self.cube.bubble.get("buttons") and v.state == "greeting": self.show_message()
        elif event in ("leave", "shut", "expired", "answered"):
            if event in ("shut", "expired", "leave") and self.kind == "visit": self.close_window()
            self.leave()
            if event == "expired" and self.can_interrupt(): self.say(self.main, "رسالة صاحبك وقتها خلص واتمسحت.", 4)
    # -- the visitor
    def arrive(self):
        m = self.visits.msg; c = self.main
        g = self.cube = self.make_cube(m.style); g.name = m.name; g.set_chat(0)
        side = -1 if c.px > self.app.W / 2 else 1
        g.t = max(200, min(self.app.W - 200, c.px + side * 380)); g.px = g.t
        body = g.bubble_box
        def with_name():
            x0, y0, x1, y1 = body(); return x0, y0 - 34, x1, y1          # the bubble keeps clear of the name
        g.bubble_box = with_name
        g.on_popped = self.show_message
        self.hello_at = self.clock() + 4
    def leave(self):
        g = self.cube
        if g and not (g.mode == "pop" and g.pop_dir < 0):
            if g.mode == "out": self.cube = None; return
            g.mode = "pop"; g.pop_dir = -1; g.pop_t = 0.0; g.say("سلام!", 1.0, mood="w")
    # -- the windows
    def center(self): wa = self.app.wa; return (wa.x + wa.width / 2, wa.y + wa.height / 2)
    def show_message(self):
        """He has arrived: the words and the answer box come up without a click. The 5 minutes start once the user uses it."""
        v, g = self.visits, self.cube; m = v.msg
        if not g or v.state != "greeting" or not m.text: return
        composer = getattr(self, "composer", None)
        if self.window or (composer and composer.get_visible()):      # never shut what the user is busy with
            g.say(m.text, GREET_SECONDS, mood="w", buttons=(("guest:open", "رد"),)); return
        wa = self.app.wa; head = g.bbox()[1]
        self.message_window(m, m.text, above=(wa.x + g.px, wa.y + head - 54, wa.x, wa.y, wa.x + wa.width), on_touch=self.touch)
    def touch(self):
        """First use of the box: from now on it counts as opened."""
        if self.visits.state == "greeting": self.visits.open(self.clock())
    def message_window(self, m, text, **where):
        self.kind = "visit"
        def answer(a):
            self.touch()
            if self.visits.answer(a, self.clock()):
                self.close_window()
                if self.can_interrupt(): self.say(self.main, "اتبعت ردّك ✓", 3)
                for event in self.visits.take_events(): self.on_event(event)
        def typing(): self.touch(); self.visits.typing(self.clock())
        def closed():
            self.window = None; self.visits.done_reading()
            for event in self.visits.take_events(): self.on_event(event)
        self.window = MessageWindow(self.center(), "رسالة من " + m.name, text, answer, typing, closed, **where)
    def open_message(self):
        """A click on the visitor or the envelope."""
        if not self.visits.has_envelope and self.visits.state != "greeting": return
        self.close_window()
        text = self.visits.open(self.clock())
        if text is None: return
        if self.cube: self.cube.bubble = None
        self.message_window(self.visits.msg, text); self.window.set_left(self.visits.left)
    def open_reply(self):
        text = self.visits.open_reply()
        if text is None: return
        self.main.bubble = None; self.close_window(); self.kind = "reply"
        def done(answer=None):
            self.visits.end_reply(answer, self.clock()); self.close_window()
            if answer and self.can_interrupt(): self.say(self.main, "اتبعت ردّك ✓", 3)
        def closed():
            self.window = None; self.visits.end_reply()
        self.window = MessageWindow(self.center(), "رد " + self.visits.reply.name, text, done, lambda: None, closed, countdown=False,
                                    sub="هيتمسح أول ما تقفله.")
    def close_window(self):
        """Shut it ourselves (a meeting, a shared screen). The user did not close it, so it can be opened again."""
        w, self.window = self.window, None
        if w:
            w.shut()
            if self.kind == "reply" and self.visits.reply_state == "open": self.visits.reply_state = "told"      # back to the envelope
            elif self.kind == "visit": self.visits.close()
    def compose(self, to=None):
        """The user's own message to one of the friends."""
        online = [n for n in self.source.friends.names() if self.source.status(n) == "online"]
        if not online or (to and to not in online): return self.open_friends()
        win = ui.PopWindow(self.center(), "رسالة لصاحبك", "٨٠ حرف بالكتير. %s هيوديها ويرجعلك بالرد." % ui.CUBE, close_on_blur=False)
        who = Gtk.ComboBoxText(); who.connect("scroll-event", ui.pass_scroll)
        for name in online: who.append(name, name)
        if not (to and who.set_active_id(to)): who.set_active(0)
        win.box.pack_start(who, False, False, 0)
        row = Gtk.Box(spacing=8); e = Gtk.Entry(); e.set_max_length(MAX_TEXT); e.set_size_request(340, -1); e.get_style_context().add_class("cmd-entry")
        go = Gtk.Button(label="ابعت"); go.get_style_context().add_class("cmd-go")
        def send(*_):
            text, name = e.get_text(), who.get_active_id(); win.destroy()
            sent = self.visits.send(text, self.clock(), name)
            if self.source.real: self.source.log("you pressed send to %s: %s" % (name, "handed to the relay" if sent else "NOT sent (%s, waiting reply: %s)" % (self.source.status(name), self.visits.reply is not None)))
            if sent: self.after_send()
            elif clean(text) and self.can_interrupt(): self.say(self.main, "%s مش متاح دلوقتي، الرسالة ماتبعتتش." % name, 6, mood="w")
        go.connect("clicked", send); e.connect("activate", send)
        row.pack_start(e, True, True, 0); row.pack_start(go, False, False, 0); win.box.pack_start(row, False, False, 0); win.finish(); e.grab_focus()
        self.composer = win; win.who, win.entry, win.go = who, e, go
    # -- the friends list
    def add_friend(self, name):
        first = not self.source.friends.names(); added = self.source.friends.add(name)
        if added and first: self.source.visit(self.clock(), 8, added)          # demo: the first friend drops by
        return added
    def remove_friend(self, name):
        key = self.source.key(name)
        if self.match and self.match.name == name: self.end_game()
        self.source.remove(name); self.source.friends.remove(name); self.visits.forget(name); self.shelf.drop(key)
        if self.window: self.close_window()
    def open_friends(self):
        if getattr(self, "friends_win", None): self.friends_win.destroy()
        win = self.friends_win = ui.PopWindow(self.center(), "قايمة الأصحاب", "اللي في القايمة دي بس يقدروا يزوروك ويبعتولك." + ("" if self.source.real else " دي تجربة: ردودهم متألّفة."), close_on_blur=False)
        win.box.set_spacing(8)
        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); scroll = Gtk.ScrolledWindow(); scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_height(True); scroll.set_max_content_height(max(200, self.app.H - 440)); scroll.set_overlay_scrolling(False); scroll.set_min_content_height(min(500, max(200, self.app.H - 440))); scroll.get_style_context().add_class("friends"); scroll.add(rows); win.box.pack_start(scroll, False, False, 0)
        def button(label, fn):
            b = Gtk.Button(label=label); b.get_style_context().add_class("cmd-go"); b.connect("clicked", lambda *_: fn()); return b
        if self.source.real and not self.source.on:           # nothing leaves this computer before a yes
            text = Gtk.Label(label="الأصحاب محتاجين نت: اسمك وشكل الكيوبي وقايمة أصحابك بيتحفظوا على سيرفر صغير. الرسايل بتعدّي عليه ومش بتتحفظ."); text.set_xalign(0)
            text.set_line_wrap(True); text.set_max_width_chars(40); text.get_style_context().add_class("home-sub"); rows.pack_start(text, False, False, 0)
            def enable(): self.source.switch_on(); self.open_friends()
            self.enable_button = Gtk.Button(label="فعّل الأصحاب"); self.enable_button.get_style_context().add_class("cmd-go"); self.enable_button.connect("clicked", lambda *_: enable())
            win.box.pack_start(self.enable_button, False, False, 0)
            win.connect("destroy", lambda *_: setattr(self, "friends_win", None) if self.friends_win is win else None)
            rows.show_all(); win.finish(); return
        def divider():
            d = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL); d.get_style_context().add_class("cmd-sep"); win.box.pack_start(d, False, False, 0)
        def mini(b): b.get_style_context().add_class("cmd-mini"); return b
        shown = [None]; win.rows = rows
        off = None
        if self.source.real:
            divider()
            named = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4); win.box.pack_start(named, False, False, 0); win.named = named
            def icon(glyph, tip, fn):
                b = Gtk.Button(label=glyph); b.set_tooltip_text(tip); b.get_style_context().add_class("home-x"); b.set_valign(Gtk.Align.CENTER); b.connect("clicked", lambda *_: fn()); return b
            def show_name(editing=False):
                """A saved username is a label with copy and edit; without one, or while editing, it is a box to type in."""
                for child in named.get_children(): child.destroy()
                mine = username(self.source.account.data.get("name", "")) or ""
                win.name_entry = win.name_label = win.name_copy = win.name_edit = win.name_note = None
                line = Gtk.Box(spacing=8); named.pack_start(line, False, False, 0)
                if mine and not editing:
                    l = win.name_label = Gtk.Label(label="\u200e@" + mine); l.set_xalign(0); l.get_style_context().add_class("home-title"); line.pack_start(l, True, True, 0)
                    def copy(): self.copy(mine); win.name_copy.set_label("✓")
                    win.name_copy, win.name_edit = icon("⧉", "انسخ الاسم", copy), icon("✎", "غيّر الاسم", lambda: show_name(True))
                    line.pack_start(win.name_copy, False, False, 0); line.pack_start(win.name_edit, False, False, 0)
                else:
                    e = win.name_entry = Gtk.Entry(); e.set_max_length(MAX_NAME); e.set_text(mine); e.set_direction(Gtk.TextDirection.LTR)
                    e.get_style_context().add_class("cmd-entry"); e.set_placeholder_text("username")
                    note = win.name_note = Gtk.Label(label=NAME_RULES); note.set_xalign(0); note.set_line_wrap(True); note.set_max_width_chars(40); note.get_style_context().add_class("home-sub")
                    def keep(*_):
                        name = username(e.get_text())
                        if not name: note.set_text(NAME_ERRORS["format"]); return
                        note.set_text("بشوف الاسم متاح ولا لأ.."); self.source.set_name(name)
                    e.connect("activate", keep); line.pack_start(e, True, True, 0); line.pack_start(button("احفظ", keep), False, False, 0)
                    named.pack_start(note, False, False, 0)
                    if editing: e.grab_focus()
                named.show_all()
            show_name(); win.show_name = show_name
            divider()
            mine = Gtk.Box(spacing=6); l = Gtk.Label(label="حالتي:"); l.get_style_context().add_class("home-sub"); mine.pack_start(l, False, False, 0)
            win.status_buttons = {}
            def paint():
                for key, b in win.status_buttons.items():
                    ctx = b.get_style_context(); chosen = key == self.source.mode
                    ctx.remove_class("home-x" if chosen else "cmd-go"); ctx.add_class("cmd-go" if chosen else "home-x")
            for key, label in MY_STATUS:
                b = win.status_buttons[key] = Gtk.Button(label=label); mine.pack_start(b, True, True, 0)
                b.connect("clicked", lambda _b, k=key: (self.source.set_mode(k), paint()))
            paint(); win.box.pack_start(mine, False, False, 0)
            off = win.off = Gtk.Label(label="مش واصل للسيرفر دلوقتي.. بحاول."); off.get_style_context().add_class("home-sub"); win.box.pack_start(off, False, False, 0)
            off.set_no_show_all(True); off.set_visible(not self.source.connected)
            divider(); win.box.reorder_child(scroll, -1)          # my name and status sit above the list
        def fill():
            for child in rows.get_children(): child.destroy()
            names = self.source.friends.names()
            if not names and not self.requests:
                l = Gtk.Label(label="لسه مفيش حد. ضيفه باسمه، أو ابعتله كود دعوة."); l.get_style_context().add_class("home-sub"); rows.pack_start(l, False, False, 0)
            for name in list(self.requests):                # nobody gets in without a yes
                line = Gtk.Box(spacing=10)
                l = Gtk.Label(label=name + " عايز يضيفك"); l.set_xalign(0); l.get_style_context().add_class("home-title"); line.pack_start(l, True, True, 0)
                yes = button("وافق", lambda n=name: (self.approve(n), fill())); no = button("ارفض", lambda n=name: (self.decline(n), fill()))
                line.pack_start(yes, False, False, 0); line.pack_start(no, False, False, 0); line.request, line.yes, line.no = name, yes, no
                rows.pack_start(line, False, False, 0)
            for name in names:
                state = self.source.status(name); here = state == "online"; label, colour = STATUS[state]
                line = Gtk.Box(spacing=10)
                face = portrait(self.source.friends.style(name), 36, 44); face.set_sensitive(here); line.pack_start(face, False, False, 0)
                who = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0); who.set_valign(Gtk.Align.CENTER)
                l = Gtk.Label(label=name); l.set_xalign(0); l.get_style_context().add_class("friend-name"); who.pack_start(l, False, False, 0)
                st = Gtk.Label(); st.set_xalign(0); st.get_style_context().add_class("friend-state"); st.set_markup('<span foreground="%s">● %s</span>' % (colour, label)); who.pack_start(st, False, False, 0)
                line.pack_start(who, True, True, 0)
                send = button("ابعت", lambda n=name: (win.destroy(), self.compose(n)))
                gone = button("شيله", lambda n=name: (self.remove_friend(n), fill()))
                play = button("يلا نلعب", lambda n=name: (win.destroy(), self.choose_game(n)))
                for b in (send, play, gone): mini(b).set_valign(Gtk.Align.CENTER); line.pack_start(b, False, False, 0)
                if not here:
                    for b in (send, play): b.set_sensitive(False); b.set_opacity(.35)
                line.name, line.face, line.send, line.play = name, face, send, play
                rows.pack_start(line, False, False, 0)
            shown[0] = [self.source.status(n) for n in names]
            rows.show_all()
        if self.source.real:                                   # add someone by their username
            divider()
            line = Gtk.Box(spacing=8); e = win.add_entry = Gtk.Entry(); e.set_max_length(MAX_NAME + 1); e.set_direction(Gtk.TextDirection.LTR)
            e.get_style_context().add_class("cmd-entry"); e.set_placeholder_text("@username")
            note = win.add_note = Gtk.Label(label="اكتب اسم صاحبك عشان تضيفه."); note.set_xalign(0); note.set_line_wrap(True); note.set_max_width_chars(40); note.get_style_context().add_class("home-sub")
            def ask(*_): note.set_text(self.add_by_name(e.get_text()))
            e.connect("activate", ask); win.add_button = button("ضيف", ask)
            line.pack_start(e, True, True, 0); line.pack_start(win.add_button, False, False, 0)
            win.box.pack_start(line, False, False, 0); win.box.pack_start(note, False, False, 0)
        divider()
        row = Gtk.Box(spacing=8); row.set_homogeneous(True)
        self.invite_button, self.code_button = button("ادعي صاحب", self.open_invite), button("عندي كود", self.open_code)
        row.pack_start(self.invite_button, True, True, 0); row.pack_start(self.code_button, True, True, 0)
        win.fill = fill
        def follow():                                  # a friend comes or goes while the list is open
            if self.friends_win is not win or not win.get_visible(): return False
            if off: off.set_visible(not self.source.connected)          # the line goes as soon as we are through
            if [self.source.status(n) for n in self.source.friends.names()] != shown[0]: fill()
            return True
        win.connect("destroy", lambda *_: setattr(self, "friends_win", None) if self.friends_win is win else None)
        win.box.pack_start(row, False, False, 0); fill(); win.finish()
        win.follow = follow; GLib.timeout_add_seconds(2, follow)
    # -- becoming friends
    def open_invite(self):
        """A new one-time code to send to a friend."""
        if self.needs_name(): return
        self.take_over()
        code = None if self.source.real else self.codes.new()
        self.source.invite(code, self.clock())
        win = self.invite_win = ui.PopWindow(self.center(), "ادعي صاحب", "ابعت الكود ده لصاحبك. بيتستخدم مرة واحدة، ومحدش يتضاف غير لما توافق.", close_on_blur=False)
        show = Gtk.Label(label="بجيب الكود.."); show.set_selectable(True)
        show.get_style_context().add_class("home-title"); win.box.pack_start(show, False, False, 8); win.label = show
        copy = Gtk.Button(label="انسخ الكود"); copy.get_style_context().add_class("cmd-go")
        def copied(*_):
            if win.code: self.copy(pretty_code(win.code)); copy.set_label("اتنسخ ✓")
        copy.connect("clicked", copied); win.box.pack_start(copy, False, False, 0); win.copy_button = copy
        win.connect("destroy", lambda *_: self.back_to_list("invite_win", win))
        self.show_code(win, code); win.finish(); show.select_region(0, 0)
    def show_code(self, win, code):
        win.code = code
        if code: win.label.set_markup('<span size="xx-large" font_family="monospace" weight="bold">\u200e%s</span>' % pretty_code(code))
    def take_over(self):
        """One friends screen at a time: they are all centred, so two would cover each other."""
        for name in ("friends_win", "invite_win", "code_win"):
            win = getattr(self, name); setattr(self, name, None)          # cleared first: this is not the user going back
            if win: win.destroy()
    def back_to_list(self, attr, win):
        """The invite or code screen was shut: the list returns, unless a meeting or screen share says not now."""
        if getattr(self, attr) is not win: return
        setattr(self, attr, None)
        if not self.held(): self.open_friends()
    def needs_name(self):
        """Real friends see a username, so one is chosen first."""
        if not self.source.real or username(self.source.account.data.get("name", "")): return False
        win = self.friends_win
        if win and getattr(win, "name_note", None): win.name_note.set_text(CODE_ERRORS["noname"] + " " + NAME_RULES); win.name_entry.grab_focus()
        return True
    def add_by_name(self, text):
        """Ask for a friend by username. Returns what to say under the box."""
        if self.needs_name(): return ADD_ERRORS["noname"]
        name = username(text.strip().lstrip("@"))                      # a pasted name may carry @ or a space around it
        if not name: return "الاسم ده مش مظبوط."
        if name == self.source.account.data.get("name"): return ADD_ERRORS["self"]
        self.source.add(name); return "ببعت الطلب.."
    def copy(self, text):
        clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD); clip.set_text(text, -1); clip.store()
    def open_code(self):
        """Type or paste the code a friend sent."""
        if self.needs_name(): return
        self.take_over()
        win = self.code_win = ui.PopWindow(self.center(), "عندي كود", "اكتب أو الزق الكود اللي صاحبك بعتهولك.", close_on_blur=False)
        row = Gtk.Box(spacing=8); e = Gtk.Entry(); e.set_max_length(16); e.set_size_request(280, -1); e.set_placeholder_text("XXXX-XXXX"); e.set_direction(Gtk.TextDirection.LTR)
        e.get_style_context().add_class("cmd-entry"); go = Gtk.Button(label="ضيف"); go.get_style_context().add_class("cmd-go")
        note = Gtk.Label(label=""); note.get_style_context().add_class("home-sub")
        def send(*_):
            why = self.redeem(e.get_text())
            if why: note.set_text(CODE_ERRORS[why]); return
            note.set_text("تمام! مستنيين صاحبك يوافق.."); e.set_text(""); e.set_sensitive(False); go.set_sensitive(False)
        e.connect("activate", send); go.connect("clicked", send)
        row.pack_start(e, True, True, 0); row.pack_start(go, False, False, 0); win.box.pack_start(row, False, False, 0); win.box.pack_start(note, False, False, 0)
        win.entry, win.go, win.note = e, go, note
        win.connect("destroy", lambda *_: self.back_to_list("code_win", win))
        win.finish(); e.grab_focus()
    def redeem(self, text):
        """None when the request went out, else why not."""
        if len(self.source.friends.names()) >= MAX_FRIENDS: return "full"
        if self.source.real:                                  # the relay knows which codes are good
            code = normal_code(text)
            if not code: return "bad"
        else:
            code, why = self.codes.check(text)
            if why: return why
            self.codes.spend(code)
        self.source.redeem(code, self.clock())
    def approve(self, name):
        if name not in self.requests: return
        self.requests.remove(name)
        if self.source.real: self.source.answer(name, True)          # they appear on the list with the next news
        else: self.add_friend(name)
        self.answered_request()
    def decline(self, name):
        if name in self.requests: self.requests.remove(name); self.source.answer(name, False); self.answered_request()
    def answered_request(self):
        b = self.main.bubble
        if not self.requests and b and any(x[0] == "guest:requests" for x in b.get("buttons") or ()): self.main.bubble = None
    def refresh_list(self):
        if self.friends_win: self.friends_win.fill()
    def friend_news(self, kind, name):
        if kind == "named":                                     # "name" is why the username was refused, or None
            win = self.friends_win
            if win and getattr(win, "show_name", None):
                if name is None: win.show_name()
                elif win.name_note: win.name_note.set_text(NAME_ERRORS.get(name, "مقدرتش أوصل للسيرفر. جرّب تاني."))
            return
        if kind == "code":
            if self.invite_win:
                if name: self.show_code(self.invite_win, name)
                else: self.invite_win.label.set_text("مقدرتش أجيب كود. جرّب تاني.")
            return
        if kind == "asked":                                     # "name" is why it failed, or None
            win = self.friends_win
            if win and getattr(win, "add_note", None):
                win.add_note.set_text(ADD_ERRORS.get(name, "مقدرتش أوصل للسيرفر. جرّب تاني.") if name else "بعتّ الطلب.. مستني صاحبك يوافق.")
                if not name: win.add_entry.set_text("")
            return
        if kind == "redeemed":                                  # "name" is why it failed, or None
            if self.code_win:
                if name:
                    self.code_win.note.set_text(CODE_ERRORS.get(name, "مقدرتش أوصل للسيرفر. جرّب تاني."))
                    self.code_win.entry.set_sensitive(True); self.code_win.go.set_sensitive(True)
            return
        name = clean(name, MAX_NAME)
        if not name: return
        if kind == "request":
            if name not in self.requests: self.requests.append(name); self.news.append("%s عايز يضيفك!" % name)
            if self.invite_win: self.invite_win.destroy()
        elif kind == "request_gone":
            if name in self.requests: self.requests.remove(name); self.answered_request()
        elif kind == "added":
            if self.source.real or self.add_friend(name):
                self.news.append("%s وافق.. بقيتوا أصحاب!" % name)
                if self.code_win: self.code_win.destroy()
        elif kind == "removed":
            self.visits.forget(name)
            if self.match and self.match.name == name: self.end_game(tell=False)
        elif kind in ("got", "got_held"):                      # the friend's Cube really has the message
            text = "وصلت لـ %s ✓" % name + (" بس الكيوب عنده مشغول، هيشوفها لما يفضى." if kind == "got_held" else "")
            if self.trip: self.come_home(lambda: self.say(self.main, text, 6))
            else: self.news.append(text)
        elif kind == "failed": self.news.append("الرسالة لـ %s ماوصلتش." % name)
        self.refresh_list()
    def update_friends(self, now, held):
        for kind, name in self.source.poll_friends(now): self.friend_news(kind, name)
        if self.news and not held and self.can_interrupt():
            text = self.news.pop(0)
            if self.requests: self.main.say(text, 3600, mood="w", buttons=(("guest:requests", "شوف الطلب"),))
            else: self.main.say(text, 6, mood="w")
    # -- X-O with a friend
    def choose_game(self, name):
        """Which game to play with this friend."""
        if self.challenge == name or (self.match and self.match.name == name and self.match.playing): return self.play_with(name)      # they asked already, or it is on
        if self.games_win: self.games_win.destroy()
        games2.css()
        win = self.games_win = ui.PopWindow(self.center(), "نلعب إيه مع %s؟" % name, "هنبعتله دعوة، وأول ما يوافق اللعبة تفتح عندكم انتوا الاتنين.", close_on_blur=False)
        row = Gtk.Box(spacing=14); row.set_homogeneous(True); win.box.pack_start(row, False, False, 4); win.games = {}
        old = self.shelf.get(self.source.key(name)); win.anew = None
        if old:                                                # an unfinished game goes on, unless they would rather start again
            win.anew = Gtk.Button(label="ابدأ شطرنج من الأول"); win.anew.get_style_context().add_class("home-x"); win.anew.set_halign(Gtk.Align.CENTER)
            win.anew.connect("clicked", lambda *_: (win.destroy(), self.play_with(name, "chess", go_on=False))); win.box.pack_start(win.anew, False, False, 0)
        for kind, sub in (("xo", "تلاتة في صف واحد"), ("domino", "٧ حجارة، لحد ١٠١"), ("chess", "كمّلوا من نقلة %s" % ui.ar(len(old["moves"])) if old else "كل القواعد الأصلية")):
            b = win.games[kind] = Gtk.Button(); b.get_style_context().add_class("g-ghost"); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6); v.set_border_width(8)
            pic = Gtk.DrawingArea(); pic.set_size_request(150, 96); pic.set_halign(Gtk.Align.CENTER); pic.connect("draw", lambda _w, cr, k=kind: game_picture(cr, k)); v.pack_start(pic, False, False, 0)
            for text, cls in ((GAMES[kind], "home-title"), (sub, "home-sub")): l = Gtk.Label(label=text); l.get_style_context().add_class(cls); v.pack_start(l, False, False, 0)
            b.add(v); b.connect("clicked", lambda _b, k=kind: (win.destroy(), self.play_with(name, k))); row.pack_start(b, True, True, 0)
        win.connect("destroy", lambda *_: setattr(self, "games_win", None) if self.games_win is win else None)
        win.finish()
    def host_match(self, name, kind, go_on=True):
        if kind == "chess": return chess.ChessMatch(name, shelf=self.shelf, key=self.source.key(name), go_on=go_on)
        return DominoMatch(name) if kind == "domino" else Match(name)
    def guest_match(self, name, code):
        kind = invitation(code)
        if kind == "chess": return chess.ChessMatch(name, code, host=False, shelf=self.shelf, key=self.source.key(name))
        return DominoMatch(name, code, host=False) if kind == "domino" else Match(name, mine="O", first="them")
    def play_with(self, name, kind="xo", go_on=True):
        """Ask a friend for a game; with one already on, bring its board back."""
        if self.challenge == name: return self.accept_game()             # they had asked first: that is a yes
        if self.match and self.match.name == name and self.match.playing:
            if self.game_win: self.game_win.present()
            return
        if self.source.status(name) != "online": return self.tell("%s مش متاح دلوقتي." % name)
        if self.no_games(): return self.tell("إنت في ميتنج أو تركيز.. نلعب لما تخلص.")
        if not (self.match and self.match.name == name and self.match.kind == kind and go_on):
            self.end_game(tell=bool(self.match and self.match.name != name)); self.match = self.host_match(name, kind, go_on)
        self.match.asked_at = self.clock(); self.source.game_invite(name, self.clock(), self.match.code)      # asked again: sent again
        self.tell("بعتّ لـ %s.. مستنيين يقبل." % name)
    def tell(self, text):
        """An answer to something the user pressed: never silence, even when Cube is hidden or has something else to say."""
        if self.can_interrupt(): self.say(self.main, text, 4)
        else: self.news.append(text)
        if self.held():
            win = ui.PopWindow(self.center(), "لعب مع الأصحاب", text, close_on_blur=False); win.finish()
            GLib.timeout_add(4000, lambda: (win.destroy(), False)[1])
            if text in self.news: self.news.remove(text)
    def no_games(self):
        """Times when nothing may come up by itself. A microphone in use is not one: friends talk while they play."""
        b = self.app.world.brain; return bool(b.screen or b.in_meeting() or b.in_focus() or (self.main.mode == "sleep" and self.source.mode != "online"))
    def asking(self): return bool(self.main.bubble and any(x[0] == "guest:play" for x in self.main.bubble.get("buttons") or ()))
    def ask_to_play(self):
        """Cube asks when he can; hidden or busy with something else, a small window does."""
        if self.no_games(): self.close_ask(); return
        if self.asking() or self.ask_win: return
        if self.can_interrupt() and not self.held():
            self.main.say(asks_for(self.challenge, self.challenge_code), 3600, mood="w", buttons=(("guest:play", "يلا"), ("guest:noplay", "مش دلوقتي"))); return
        win = self.ask_win = ui.PopWindow(self.center(), GAMES[invitation(self.challenge_code)], asks_for(self.challenge, self.challenge_code), close_on_blur=False)
        row = Gtk.Box(spacing=8); row.set_homogeneous(True)
        for key, label, press in (("yes", "يلا", "guest:play"), ("no", "مش دلوقتي", "guest:noplay")):
            b = Gtk.Button(label=label); b.get_style_context().add_class("cmd-go"); b.connect("clicked", lambda _b, p=press: self.press(p)); row.pack_start(b, True, True, 0); setattr(win, key, b)
        win.box.pack_start(row, False, False, 0)
        def closed(*_):                                       # shut with the x: a no
            if self.ask_win is win: self.ask_win = None; self.press("guest:noplay")
        win.connect("destroy", closed); win.finish()
    def close_ask(self):
        w, self.ask_win = self.ask_win, None
        if w: w.destroy()
        if self.asking(): self.main.bubble = None
    def accept_game(self):
        name, self.challenge = self.challenge, None; self.close_ask()
        if not name or not self.source.friends.has(name): return
        self.end_game(); self.say_yes(name, self.challenge_code)
    def say_yes(self, name, code):
        m = self.match = self.guest_match(name, code); m.said = m.yes(); self.source.game_accept(name, m.said); self.start(m, getattr(m, "theirs", 0))
    def start(self, m, theirs):
        for value in m.begin(theirs): self.source.game_move(m.name, value)       # moves of an unfinished game the friend had missed
    def update_game(self, now, held):
        for kind, name, value in self.source.poll_game(now):
            m = self.match
            if kind == "invite":                                  # the friend asks us
                if m and m.name == name and not m.playing:        # we asked each other: a yes from both, and both sides pick the same X
                    first = self.source.goes_first(name); kind = m.kind if first else invitation(value)      # asked for two different games: the first one's
                    if kind != "chess":
                        if not first: self.match = m = self.guest_match(name, value)
                        m.playing = True
                    elif not first: self.say_yes(name, value)     # in chess the first one waits to hear how far the other's saved game goes
                elif m and m.name == name and m.mine == "O" and m.fresh and invitation(value) == m.kind and m.code == (None if m.kind == "xo" else value):
                    self.source.game_accept(name, getattr(m, "said", m.yes()))      # asked twice: our yes was still on its way
                elif m and m.playing and m.name != name: self.source.game_end(name)       # in the middle of a game with someone else
                else:
                    if m: self.end_game(tell=m.name != name)      # they started afresh: the old board is dead
                    if self.challenge: self.close_ask()           # asked for another game, or someone else asks now
                    self.challenge = name; self.challenge_code = value
                continue
            if kind == "end" and self.challenge == name: self.challenge = None; self.close_ask()
            if not m or name != m.name:
                if kind == "accept" and value is None and not (m and m.playing) and self.source.friends.has(name):      # a late yes is still a yes
                    self.end_game(); self.match = Match(name); self.match.playing = True
                elif kind in ("accept", "move", "again"): self.source.game_end(name)      # there is no such game here any more
                continue
            if kind in ("start", "accept"):
                if m.playing and m.kind != "xo": continue            # heard already
                if kind == "accept" and invitation(value) != m.kind:      # the friend's Cube does not know this game
                    self.end_game(); self.news.append("%s لازم يحدّث الكيوب عنده عشان تلعبوا %s." % (name, GAMES[m.kind])); continue
                if m.kind == "xo" and m.fresh and m.mine != "X": self.match = m = Match(name)     # whoever is told yes is X
                self.start(m, value // 4 if m.kind == "chess" and kind == "accept" else len(m.moves) if m.kind == "chess" else 0); self.their_go()
            elif kind == "move" and m.kind != "xo":
                came = m.theirs_in(value) if m.playing else "broken"
                if came == "broken": self.end_game(); self.shelf.drop(self.source.key(name) if m.kind == "chess" else None); self.news.append("اللعبة مع %s اتلخبطت.. ابدأوا من جديد." % name)
                elif came == "done":
                    if self.game_win: self.game_win.show_match(value % m.STRIDE)
                    self.their_go()
            elif kind == "move" and m.play("them", value) and self.game_win: self.game_win.show_match()
            elif kind == "again" and m.kind == "xo" and m.playing and m.result:      # both may press it: once is enough
                m.new_round()
                if self.game_win: self.game_win.show_match()
            elif kind == "end":
                self.end_game(tell=False); self.news.append(("%s قفل الشطرنج.. اللعبة محفوظة وتقدروا تكمّلوها." if self.kept(m) else "%s قفل اللعبة." if m.playing else "%s مش هيلعب دلوقتي.") % name)
        if self.challenge: self.ask_to_play()
        m = self.match
        if m and not m.playing and m.asked_at and now - m.asked_at > ASK_SECONDS:
            self.end_game(); self.news.append("%s ماردّش على اللعبة." % m.name); return
        if not m or not m.playing: return
        if not self.game_win:                                      # an open board stays: the two are playing, and only they close it
            if self.no_games(): return                             # a meeting or a shared screen: it opens afterwards
            style = self.source.friends.style(m.name)
            if m.kind == "domino": self.game_win = FriendDomino(m, style, self.app.cfg["name"] or "إنت", self.numbered_move, self.game_closed)
            elif m.kind == "chess": self.game_win = chess.FriendChess(m, portrait(style, 56, 68), self.numbered_move, self.game_closed)
            else: self.game_win = FriendXO(m, style, self.move, self.again, self.game_closed)
        elif not self.game_win.get_visible(): self.game_win.show(); self.game_win.show_match()
    def their_go(self):
        m = self.match
        if m and m.turn == "them" and not m.result: self.source.game_turn(m.name, m.board if m.kind == "xo" else m, self.clock())
    def numbered_move(self, code):
        m = self.match; value = m.mine_out(code) if m else None
        if value is None: return
        self.source.game_move(m.name, value); self.game_win.show_match(); self.their_go()
    def move(self, cell):
        if self.match and self.match.play("you", cell):
            self.source.game_move(self.match.name, cell); self.game_win.show_match(); self.their_go()
    def again(self):
        if not self.match or (self.source.real and not self.match.result): return False        # not in the middle of a round
        self.source.game_end(self.match.name) if not self.source.real else self.source.game_again(self.match.name)
        self.match.new_round(); self.game_win.show_match(); self.their_go()
    def game_closed(self, win):
        if self.game_win is not win: return
        if self.kept(self.match): self.news.append("الشطرنج محفوظ.. كمّلوه وقت ما تحبوا من «يلا نلعب».")
        self.game_win = None; self.end_game()
    @staticmethod
    def kept(m): return bool(m and m.playing and m.kind == "chess" and m.moves and not m.over)
    def end_game(self, tell=True):
        m, self.match = self.match, None; win, self.game_win = self.game_win, None
        if m and tell: self.source.game_end(m.name)
        if win: win.destroy()
    # -- our Cube goes and comes back
    def start_trip(self):
        w = self.app.world; c = self.main
        if w.family.match and any(p.key == "main" for p in w.family.match.p): w.family.stop()
        self.trip = True; self.sent_at = self.clock(); c.trip = True; c.ride = None; c.lift = 0.0; c.props = None; c.override = None
        c.t = max(160, min(self.app.W - 160, c.px)); c.mode = "pop"; c.pop_dir = -1; c.pop_t = 0.0
        self.say(c, "رايح أوصّلها وراجع!", 1.6)
    def after_send(self):
        """Sending is never refused: he walks the message over when he is free, and otherwise it just goes."""
        if self.trip: self.sent_at = self.clock()
        elif not self.held() and self.can_interrupt(): self.start_trip()
    def reminder_due(self):
        b = self.app.world.brain
        return bool(b.active) or any(b.now() >= t for t in b.due.values())
    def come_home(self, then):
        c = self.main; self.trip = False; c.trip = False; c.ride = None; c.lift = 0.0; c.props = None
        if c.mode == "out" or (c.mode == "pop" and c.pop_dir < 0):
            c.t = max(160, min(self.app.W - 160, c.t)); c.mode = "pop"; c.pop_dir = 1; c.pop_t = 0.0; c.scale = 0.0; c.on_popped = then
        else: then()
    def update_trip(self, held):
        v = self.visits
        if self.trip and self.reminder_due() and not held:
            self.come_home(lambda: None)                       # a reminder matters more than the errand
        if self.trip and self.source.real and not v.sent_away and v.reply is None: self.come_home(lambda: None)      # the answer is already on the screen
        if self.trip and self.source.real and (v.reply is None or v.reply_state != "waiting") and self.clock() - self.sent_at > 25:     # no standing outside for half an hour
            text = "لسه ماوصلتش لـ %s.. هقولك أول ما توصل." % v.sent_to if self.source.receipts else "بعتّها! لما يرد هقولك."
            self.come_home(lambda: self.say(self.main, text, 6))
        if v.reply is None or v.reply_state != "waiting" or held: return
        def tell():
            if v.reply: self.say(self.main, "رجعتلك برد من %s!" % v.reply.name, 3600, buttons=(("guest:reply", "افتح الرد"),))
        if self.trip: v.reply_state = "told"; self.come_home(tell)
        elif self.can_interrupt(): v.reply_state = "told"; tell()
    # -- input and drawing
    def press(self, button):
        if button == "guest:open": self.open_message()
        elif button == "guest:reply": self.open_reply()
        elif button == "guest:requests": self.main.bubble = None; self.open_friends()
        elif button == "guest:play": self.accept_game()
        elif button == "guest:noplay":
            if self.challenge: self.source.game_end(self.challenge)
            self.challenge = None; self.close_ask()
    def click(self, x, y):
        """True when the click was for the visitor or the envelope."""
        g = self.cube
        if g and g.bubble:
            for bid, x0, y0, x1, y1 in g.btn_rects:
                if x0 <= x <= x1 and y0 <= y <= y1: self.press(bid); return True
        if self.env_rect:
            x0, y0, x1, y1 = self.env_rect
            if x0 <= x <= x1 and y0 <= y <= y1:
                if self.visits.has_envelope: self.open_message()
                else: self.open_reply()
                return True
        if g and g.scale > .5:
            x0, y0, x1, y1 = g.bbox()
            if x0 <= x <= x1 and y0 <= y <= y1: self.open_message(); return True
        return False
    def envelope(self):
        """Where the envelope sits and what is written under it, or None."""
        v = self.visits; now = self.clock()
        if self.app.world.brain.screen: return None          # shared or filled screen: Cube is off it altogether
        if v.has_envelope: seconds = v.left if v.opened else LIFE_SECONDS - (now - v.msg.sent)
        elif v.reply is not None and v.reply_state != "open": seconds = None
        else: return None
        c = self.main
        if c.mode in ("out", "pop") or c.scale < .5: x, y = self.app.W - 76, self.app.H - 70
        else:
            bx0, by0, bx1, by1 = c.bbox(); x, y = bx1 + 6, by1 - 70
            if x + 56 > self.app.W: x = bx0 - 62
        label = None if seconds is None else ui.ar("%d د" % max(1, int(math.ceil(seconds / 60))))
        return x, y, label
    def draw(self, cr):
        g = self.cube
        if g and g.scale > .01:
            g.draw(cr)
            if g.scale > .6:
                x0, y0, x1, y1 = g.bbox()
                lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold 12")); lay.set_text(g.name, -1)
                tw, th = lay.get_pixel_size(); w = tw + 24; x = (x0 + x1) / 2 - w / 2; y = y0 - th - 14
                cr.save()
                cr.new_sub_path(); cr.arc(x + w - 13, y + 13, 13, -math.pi / 2, math.pi / 2); cr.arc(x + 13, y + 13, 13, math.pi / 2, 1.5 * math.pi); cr.close_path()
                cr.set_source_rgb(.07, .1, .2); cr.fill_preserve(); cr.set_source_rgb(.45, .9, .65); cr.set_line_width(2); cr.stroke()
                cr.set_source_rgb(1, 1, 1); cr.move_to(x + 12, y + 13 - th / 2); PangoCairo.show_layout(cr, lay); cr.restore()
        env = self.envelope(); self.env_rect = None
        if not env: return
        x, y, label = env; y += math.sin(self.clock() * 3) * 3
        cr.save()
        cr.rectangle(x + 3, y + 4, 52, 36); cr.set_source_rgba(0, 0, 0, .25); cr.fill()
        cr.rectangle(x, y, 52, 36); cr.set_source_rgb(1, .97, .86); cr.fill_preserve(); cr.set_source_rgb(.62, .45, .12); cr.set_line_width(2.5); cr.stroke()
        cr.move_to(x, y); cr.line_to(x + 26, y + 21); cr.line_to(x + 52, y); cr.stroke()
        cr.arc(x + 26, y + 22, 5.5, 0, math.tau); cr.set_source_rgb(.9, .25, .3); cr.fill()
        if label:
            lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold 10")); lay.set_text(label, -1); tw, th = lay.get_pixel_size()
            cr.rectangle(x + 26 - tw / 2 - 6, y + 40, tw + 12, th + 2); cr.set_source_rgb(.07, .1, .2); cr.fill()
            cr.set_source_rgb(1, 1, 1); cr.move_to(x + 26 - tw / 2, y + 41); PangoCairo.show_layout(cr, lay)
        cr.restore()
        self.env_rect = (x, y, x + 52, y + 58)
    def rects(self):
        """Everything to repaint."""
        out = []; g = self.cube
        if g:
            x0, y0, x1, y1 = g.bbox(full=True); out.append((x0, y0 - 40, x1, y1))
            if g.bubble and getattr(g, "bubble_rect", None): out.append(g.bubble_rect)
            for p in g.particles: out.append((p["x"] - 8, p["y"] - 8, p["x"] + 8, p["y"] + 8))
        env = self.envelope()                  # worked out here, so it is painted even where no Cube is standing
        if env: x, y = env[0], env[1]; out.append((x - 8, y - 12, x + 68, y + 70))
        return out
    def input_rects(self):
        """(x, y, width, height) of what takes clicks."""
        out = []; g = self.cube
        boxes = []
        if g and g.scale > .5: boxes.append(g.bbox())
        if g and g.bubble: boxes += [r[1:] for r in g.btn_rects]
        if self.env_rect: boxes.append(self.env_rect)
        for x0, y0, x1, y1 in boxes: out.append((max(0, int(x0)), max(0, int(y0)), max(1, int(x1 - x0)), max(1, int(y1 - y0))))
        return out
    def cubes(self): return [self.cube] if self.cube else []
    def menu_items(self):
        return [("☺", "green", "قايمة الأصحاب", self.open_friends)]
