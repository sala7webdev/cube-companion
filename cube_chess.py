# -*- coding: utf-8 -*-
"""Chess with a friend: the rules, a match whose moves travel as numbers, unfinished games kept on this computer, and the board."""
import os, json, math, secrets
import cairo
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
from gi.repository import Gtk, Gdk
import cube_games2 as games2
import cube_zoom as zoom

# ------------------------------------------------------------------ the rules (no GTK here)
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq -"
KNIGHT = ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))
STRAIGHT, SLANTED = ((1, 0), (-1, 0), (0, 1), (0, -1)), ((1, 1), (1, -1), (-1, 1), (-1, -1))
CORNERS = {0: "q", 7: "k", 56: "Q", 63: "K"}              # a rook leaving or taken here ends castling on that side
PROMOTE = "QRBN"
def white(piece): return piece.isupper()

class Board:
    """Squares 0 to 63, from a8 to h1. White's pieces are capital letters. A move is (from, to, "" or one of QRBN)."""
    def __init__(self, fen=START):
        rows, turn, castle, ep = fen.split()[:4]; self.sq = []
        for ch in rows.replace("/", ""): self.sq += [""] * int(ch) if ch.isdigit() else [ch]
        self.white = turn == "w"; self.castle = set(castle) - {"-"}; self.ep = None if ep == "-" else (8 - int(ep[1])) * 8 + "abcdefgh".index(ep[0])
        self.quiet = 0; self.seen = {}; self.last = None; self.count = 0; self.note()
    def key(self):
        # taking in passing only makes a position different when somebody can really do it
        ep = self.ep if self.ep is not None and any(t == self.ep and self.sq[f] in "Pp" for f, t, _p in self.legal()) else None
        return "".join(p or "." for p in self.sq), self.white, tuple(sorted(self.castle)), ep
    def note(self): k = self.key(); self.seen[k] = self.seen.get(k, 0) + 1; self.now = self.seen[k]
    def attacked(self, s, by_white):
        """Could a piece of that side take on square s?"""
        y, x = divmod(s, 8); own = (lambda c: c.upper()) if by_white else (lambda c: c.lower())
        def at(dy, dx): return self.sq[(y + dy) * 8 + x + dx] if 0 <= y + dy < 8 and 0 <= x + dx < 8 else None
        d = 1 if by_white else -1
        if own("p") in (at(d, 1), at(d, -1)): return True
        if any(at(*k) == own("n") for k in KNIGHT) or any(at(*k) == own("k") for k in STRAIGHT + SLANTED): return True
        for ways, movers in ((STRAIGHT, own("r") + own("q")), (SLANTED, own("b") + own("q"))):
            for dy, dx in ways:
                n = 1
                while True:
                    p = at(dy * n, dx * n)
                    if p is None: break
                    if p:
                        if p in movers: return True
                        break
                    n += 1
        return False
    def king(self, is_white): return self.sq.index("K" if is_white else "k")
    def check(self): return self.attacked(self.king(self.white), not self.white)
    def reach(self):
        """Every move the pieces can make, before asking whether the king is left in check."""
        w = self.white
        for s, p in enumerate(self.sq):
            if not p or white(p) != w: continue
            y, x = divmod(s, 8); kind = p.lower()
            if kind == "p":
                d = -1 if w else 1; ahead = s + 8 * d; goals = []
                if not self.sq[ahead]:
                    goals.append(ahead)
                    if y == (6 if w else 1) and not self.sq[ahead + 8 * d]: goals.append(ahead + 8 * d)
                for dx in (-1, 1):
                    if 0 <= x + dx < 8:
                        t = ahead + dx
                        if (self.sq[t] and white(self.sq[t]) != w) or t == self.ep: goals.append(t)
                for t in goals:
                    if t // 8 in (0, 7): yield from ((s, t, q) for q in PROMOTE)
                    else: yield s, t, ""
                continue
            ways = KNIGHT if kind == "n" else STRAIGHT if kind == "r" else SLANTED if kind == "b" else STRAIGHT + SLANTED
            for dy, dx in ways:
                ny, nx = y + dy, x + dx
                while 0 <= ny < 8 and 0 <= nx < 8:
                    q = self.sq[ny * 8 + nx]
                    if not q or white(q) != w: yield s, ny * 8 + nx, ""
                    if q or kind in "nk": break
                    ny += dy; nx += dx
            if kind == "k" and s == (60 if w else 4) and not self.attacked(s, not w):
                for side, between, path in (("K", (1, 2), (1, 2)), ("Q", (-1, -2, -3), (-1, -2))):
                    if (side if w else side.lower()) in self.castle and not any(self.sq[s + b] for b in between) and not any(self.attacked(s + b, not w) for b in path):
                        yield s, s + path[-1], ""
    def legal(self, start=None):
        """The moves allowed now (from one square, when given)."""
        out = []; w = self.white
        for m in list(self.reach()):                    # listed first: trying a move changes the board
            if start is not None and m[0] != start: continue
            saved = self.sq[:]; self.shift(m); safe = not self.attacked(self.king(w), not w); self.sq = saved
            if safe: out.append(m)
        return out
    def shift(self, m):
        """Only the pieces: taking in passing, castling and promotion included."""
        s, t, promo = m; p = self.sq[s]; kind = p.lower()
        if kind == "p" and t == self.ep and not self.sq[t]: self.sq[t + (8 if white(p) else -8)] = ""
        if kind == "k" and abs(t - s) == 2:
            corner, beside = (s + 3, s + 1) if t > s else (s - 4, s - 1); self.sq[beside] = self.sq[corner]; self.sq[corner] = ""
        self.sq[t] = (promo if white(p) else promo.lower()) if promo else p; self.sq[s] = ""
    def push(self, m):
        """Play a legal move."""
        s, t, _promo = m; p = self.sq[s]; kind = p.lower()
        self.quiet = 0 if kind == "p" or self.sq[t] else self.quiet + 1
        self.shift(m); self.ep = (s + t) // 2 if kind == "p" and abs(s - t) == 16 else None
        if kind == "k": self.castle -= set("KQ" if white(p) else "kq")
        self.castle -= {CORNERS.get(s), CORNERS.get(t)}
        if kind == "p" or self.quiet == 0: self.seen = {}               # no earlier position can come back
        self.white = not self.white; self.last = (s, t); self.count += 1; self.note()
    def end(self):
        """None while the game goes on, else (True for white, False for black or None for a draw, why)."""
        if not self.legal(): return (not self.white, "mate") if self.check() else (None, "stalemate")
        left = [(p.lower(), sum(divmod(i, 8)) % 2) for i, p in enumerate(self.sq) if p and p.lower() != "k"]
        if not left or (len(left) == 1 and left[0][0] in "bn") or (all(k == "b" for k, _c in left) and len({c for _k, c in left}) == 1): return None, "pieces"
        if self.now >= 3: return None, "repeat"
        if self.quiet >= 100: return None, "fifty"
        return None

# ------------------------------------------------------------------ moves that travel as numbers
class Numbered:
    """A move is sent as one number: how many came before it (so a lost or repeated one is noticed) and what was done."""
    STRIDE = 64; BOTH = ()          # BOTH: what the two may press at the same moment
    sent = seen = 0
    def fits(self, code): return code in self.BOTH
    def mine_out(self, code):
        """Our own move: the number to send, or None when it is not allowed."""
        if not self.do("you", code): return None
        self.sent += 1; return (self.sent - 1) * self.STRIDE + code
    def theirs_in(self, value):
        """"done", "old" (came twice, or too late to matter) or "broken" (the two boards no longer match)."""
        if not isinstance(value, int) or value < 0: return "broken"
        n, code = divmod(value, self.STRIDE)
        if n < self.seen: return "old"
        if n > self.seen: return "broken"
        self.seen += 1
        if self.do("them", code): return "done"
        return "old" if self.fits(code) else "broken"

class Shelf:
    """Unfinished games, one for each friend: whose colour is whose and the moves, nothing else."""
    def __init__(self, path):
        self.path = path; self.games = {}
        try:
            with open(path, encoding="utf-8") as f: data = json.load(f)
            self.games = {k: v for k, v in data.items() if isinstance(v, dict) and isinstance(v.get("id"), int) and isinstance(v.get("moves"), list) and all(isinstance(m, int) for m in v["moves"])}
        except (OSError, ValueError, AttributeError): pass
    def get(self, key): return self.games.get(key)
    def put(self, key, game): self.games[key] = game; self.save()
    def drop(self, key):
        if self.games.pop(key, None): self.save()
    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            fd = os.open(self.path + ".new", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f: json.dump(self.games, f)
            os.replace(self.path + ".new", self.path)
        except OSError as e: print("chess:", e)

def pack(m): return (PROMOTE.index(m[2]) + 1 if m[2] else 0) * 4096 + m[0] * 64 + m[1]
def unpack(code): p = code // 4096; return code // 64 % 64, code % 64, PROMOTE[p - 1] if p else ""

class ChessMatch(Numbered):
    """The one who asks picks the colours. An unfinished game goes on from the longer of the two saved lists of moves."""
    kind = "chess"; STRIDE = 1 << 16
    RESIGN, OFFER, ACCEPT, DECLINE, AGAIN = range(20480, 20485); CATCH = 1 << 15; BEHIND = 20
    BOTH = (RESIGN, OFFER, ACCEPT, DECLINE, AGAIN)
    def __init__(self, name, code=None, host=True, shelf=None, key=None, go_on=True):
        self.asked_at = None; self.name = name; self.mine = "X" if host else "O"; self.playing = False; self.shelf, self.key_ = shelf, key
        self.score = dict(you=0, them=0, draw=0); self.touched = False; self.lag = 0
        old = shelf.get(key) if shelf else None
        if host:
            self.white = bool(old["white"]) if old and go_on else secrets.randbelow(2) == 0
            self.id = old["id"] if old and go_on else secrets.randbelow(4096); self.fresh_board(old["moves"] if old and go_on else ())
            self.code = 2 + 4 * (bool(self.moves) + 2 * self.white + 4 * self.id + (len(self.moves) << 14))
        else:
            v = code // 4; self.code = code; self.white = not v >> 1 & 1; self.id = v >> 2 & 4095; self.theirs = v >> 14
            self.fresh_board(old["moves"] if v & 1 and old and old["id"] == self.id else ())
    @staticmethod
    def goes_on(code): return bool(code // 4 & 1)
    def fresh_board(self, moves=()):
        self.board = Board(); self.moves = []; self.over = None; self.offer = None
        for c in moves[:2000]:
            m = unpack(c) if 0 <= c < 20480 else None
            if m not in self.board.legal() or self.board.end(): self.board = Board(); self.moves = []; break      # a damaged file: from the beginning
            self.board.push(m); self.moves.append(c)
    def yes(self): return 2 + 4 * len(self.moves)
    def begin(self, theirs):
        """Both said yes; the friend has this many moves. Returns the numbers to send, when they are behind."""
        self.playing = True; mine = len(self.moves)
        if abs(mine - theirs) > self.BEHIND: self.fresh_board(); return []          # one side lost the game: both start again
        self.lag = max(0, theirs - mine); out = []
        for c in self.moves[theirs:]: out.append(self.sent * self.STRIDE + self.CATCH + c); self.sent += 1
        return out
    @property
    def fresh(self): return not self.touched
    @property
    def turn(self): return "you" if self.board.white == self.white and not self.lag else "them"
    @property
    def result(self): return self.over
    def finish(self, winner, why):
        self.over = dict(winner=winner, why=why); self.offer = None; self.score[winner or "draw"] += 1
    def do(self, who, code):
        other = "them" if who == "you" else "you"
        if not self.playing: return False
        if code == self.AGAIN:
            if not self.over: return False
            self.white = not self.white; self.id = (self.id + 1) % 4096; self.fresh_board(); return True
        if self.over: return False
        if code >= self.CATCH:                                     # a move we had missed
            m = unpack(code - self.CATCH) if code - self.CATCH < 20480 else None
            if who != "them" or not self.lag or m not in self.board.legal(): return False
            self.lag -= 1; self.board.push(m); self.moves.append(code - self.CATCH); self.after(); return True
        self.touched = True
        if code == self.RESIGN: self.finish(other, "resign")
        elif code == self.OFFER:
            if self.offer == who: return False
            if self.offer == other: self.finish(None, "agreed")       # both offered
            else: self.offer = who
        elif code in (self.ACCEPT, self.DECLINE):
            if self.offer != other: return False
            if code == self.ACCEPT: self.finish(None, "agreed")
            else: self.offer = None
        else:
            m = unpack(code) if 0 <= code < 20480 else None
            if self.turn != who or m not in self.board.legal(): return False
            self.board.push(m); self.moves.append(code)
            if self.offer == other: self.offer = None                 # playing on is a no
            self.after(); return True
        self.keep(); return True
    def after(self):
        end = self.board.end()
        if end: self.finish(None if end[0] is None else "you" if end[0] == self.white else "them", end[1])
        self.keep()
    def keep(self):
        if not self.shelf: return
        if self.over: self.shelf.drop(self.key_)
        elif self.moves: self.shelf.put(self.key_, dict(id=self.id, white=self.white, moves=self.moves))
    def fits(self, code): return code in self.BOTH or bool(self.over)

# ------------------------------------------------------------------ the pieces: turned and polished, ivory white and jet black
GOLD = ((1, .95, .70), (.95, .74, .26), (.62, .40, .08))
WHITE = dict(side=((0, (.62, .64, .70)), (.07, (.86, .87, .91)), (.17, (.97, .97, .98)), (.20, (1, 1, 1)), (.33, (1, 1, 1)), (.37, (.95, .95, .97)), (.62, (.86, .87, .91)), (.84, (.58, .60, .67)), (.93, (.70, .72, .78)), (1, (.84, .86, .90))), edge=(.10, .11, .16), line=(.33, .35, .43), rim=None, bevel=(1, 1, 1, .95), low=(.40, .42, .50, .55))
BLACK = dict(side=((0, (.05, .05, .07)), (.08, (.17, .18, .21)), (.18, (.27, .28, .32)), (.21, (.74, .76, .83)), (.29, (.60, .62, .69)), (.33, (.20, .21, .24)), (.60, (.07, .07, .09)), (.86, (.01, .01, .02)), (.92, (.24, .25, .30)), (1, (.10, .10, .13))), edge=(0, 0, .01), line=(.62, .65, .73), rim=(.93, .95, 1, .62), bevel=(.80, .83, .92, .60), low=(0, 0, 0, .6))
def star(cr, x, y, r):
    for i in range(10): a = -math.pi / 2 + i * math.pi / 5; k = r if i % 2 == 0 else r * .46; cr.line_to(x + k * math.cos(a), y + k * math.sin(a))
    cr.close_path()
def piece(cr, kind, is_white, x, y, size):
    """Drawn around the middle of a square of this size: lit from the upper left, with a soft shadow under him."""
    look = WHITE if is_white else BLACK
    cr.save(); cr.translate(x, y + size * .022); cr.scale(size / 57, size / 57); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.set_line_cap(cairo.LINE_CAP_ROUND); cr.set_antialias(cairo.ANTIALIAS_BEST)
    parts = []                                                    # collected first: the light rim goes behind all of them, as one outline
    def oval(cx, cy, rx, ry): cr.save(); cr.translate(cx, cy); cr.scale(rx, ry); cr.new_sub_path(); cr.arc(0, 0, 1, 0, math.tau); cr.restore()
    def box(x0, y0, w, h, r):
        cr.new_sub_path(); cr.arc(x0 + w - r, y0 + r, r, -math.pi / 2, 0); cr.arc(x0 + w - r, y0 + h - r, r, 0, math.pi / 2); cr.arc(x0 + r, y0 + h - r, r, math.pi / 2, math.pi); cr.arc(x0 + r, y0 + r, r, math.pi, 1.5 * math.pi); cr.close_path()
    def add(fill="body"): parts.append((cr.copy_path(), fill)); cr.new_path()
    def both(points):
        """An outline given for the right side only, from the bottom up: (x, y) or a curve of six numbers. The left mirrors it."""
        cr.move_to(*points[0]); at = points[0]; back = []
        for q in points[1:]:
            if len(q) == 2: cr.line_to(*q); back.append((at,)); at = q
            else: cr.curve_to(*q); back.append(((q[2], q[3]), (q[0], q[1]), at)); at = q[4:]
        cr.line_to(-at[0], at[1])
        for q in reversed(back):
            if len(q) == 1: cr.line_to(-q[0][0], q[0][1])
            else: cr.curve_to(-q[0][0], q[0][1], -q[1][0], q[1][1], -q[2][0], q[2][1])
        cr.close_path()
    def stem(top, neck, wide=11.5): both([(wide, 14.5), (wide - 1.5, 8, neck + .4, 6, neck, top)]); add()
    def ring(y0, w, h=3.2): box(-w, y0 - h / 2, 2 * w, h, h / 2); add()
    def foot(w):
        both([(w - 2.6, 14.6), (w - 2, 12.2, w - 5, 11, w - 5.6, 10)]); add(); box(-w + 1.8, 13.6, 2 * w - 3.6, 4.6, 2.2); add(); box(-w, 17.6, 2 * w, 7, 2.8); add()
    g = cairo.RadialGradient(0, 0, .1, 0, 0, 1); g.add_color_stop_rgba(0, 0, 0, 0, .50); g.add_color_stop_rgba(1, 0, 0, 0, 0)
    cr.save(); cr.translate(2.4, 24); cr.scale(23, 5.2); cr.set_source(g); cr.arc(0, 0, 1, 0, math.tau); cr.fill(); cr.restore()
    marks = []
    if kind == "p":
        stem(-3, 3.6, 9.5); foot(14); ring(-3.4, 7.6); oval(0, -11.4, 8.4, 8.4); add("ball")
    elif kind == "r":
        stem(-8, 7.4, 12.5); foot(16.5); ring(-7.6, 10.6)
        both([(9.6, -9), (10, -13, 12.6, -13, 12.6, -16), (12.6, -24.5), (7.6, -24.5), (7.6, -20.6), (3.1, -20.6), (3.1, -24.5)]); add()
        marks.append(((-12, -16.6), (12, -16.6)))
    elif kind == "b":
        stem(-5, 3.8, 11); foot(15.5); ring(-4.6, 8.4); ring(-7.9, 6.2, 2.8)
        both([(4.4, -9), (12.4, -12, 8.6, -20.6, 0, -25.6)]); add("ball"); oval(0, -26.6, 2.5, 2.5); add(); marks.append(((1.8, -14.6), (5.4, -19.4)))
    elif kind == "n":
        foot(16)
        cr.move_to(12, 11.5); cr.curve_to(18, -1, 16.5, -17, 4.8, -22); cr.curve_to(4.6, -24.4, 3.4, -27, 1.4, -28.6); cr.curve_to(-.8, -26.8, -2.2, -24.6, -2.8, -22.2); cr.curve_to(-7.4, -20.6, -10.6, -16.8, -13, -12.4)
        cr.curve_to(-15, -9.2, -18.6, -7, -18.8, -3.4); cr.curve_to(-18.8, .6, -15.4, 2.6, -12.4, 1); cr.curve_to(-9.4, -.6, -6.6, -1, -2.4, -3); cr.curve_to(-2.6, 3, -10.6, 5.4, -11, 11.5); cr.close_path(); add("horse")
    elif kind == "q":
        stem(-8, 4.4, 12); foot(17); ring(-6.6, 9.4); ring(-10, 7, 2.8)
        both([(5.4, -11.2), (7, -15, 9.4, -19, 12.4, -23), (9.8, -21.4, 8.6, -20.4, 7.4, -19.4), (6.8, -21.6, 6.2, -23.4, 5.2, -25.2), (3.6, -23.2, 2.4, -21.6, 1.6, -19.8)]); add()
        for a, b in ((-12.8, -23.6), (-5.3, -26), (5.3, -26), (12.8, -23.6)): oval(a, b, 1.7, 1.7); add("gold")
        oval(0, -22.6, 2.9, 2.9); add("gold")
    else:
        stem(-8, 4.6, 12); foot(17); ring(-6.6, 9.6); ring(-10, 7.2, 2.8)
        both([(5.6, -11.2), (7, -14.6, 9.6, -16.6, 10.4, -20), (7, -22.6, 3, -23, 0, -23)]); add(); marks.append(((-9, -18.4), (9, -18.4))); star(cr, 0, -24.4, 5.7); add("gold")
    if look["rim"]:
        cr.set_source_rgba(*look["rim"]); cr.set_line_width(2.7)
        cr.push_group(); cr.set_source_rgb(*look["rim"][:3])
        for path, _ in parts: cr.append_path(path); cr.stroke()
        cr.pop_group_to_source(); cr.paint_with_alpha(look["rim"][3])
    for path, fill in parts:
        cr.append_path(path); x0, y0, x1, y1 = cr.path_extents(); w, h = x1 - x0, y1 - y0
        if fill == "gold":
            g = cairo.LinearGradient(x0, y0, x1, y1)
            for at, c in zip((0, .5, 1), GOLD): g.add_color_stop_rgb(at, *c)
            cr.set_source(g); cr.fill_preserve(); cr.set_source_rgb(.32, .19, .03); cr.set_line_width(.8); cr.stroke(); continue
        if fill == "ball":
            g = cairo.RadialGradient(x0 + w * .34, y0 + h * .30, .5, x0 + w * .46, y0 + h * .46, max(w, h) * .62); st = look["side"]
            for at, c in (((0, (1, 1, 1)), (.45, (.95, .96, .97)), (.80, (.74, .76, .81)), (1, (.62, .64, .70))) if is_white else ((0, (.62, .64, .70)), (.28, (.28, .29, .33)), (.72, (.06, .06, .08)), (1, (.14, .15, .18)))): g.add_color_stop_rgb(at, *c)
        elif fill == "horse":                                         # not turned but carved: the light falls across him
            g = cairo.LinearGradient(x0 + w * .15, y0, x1, y1 - h * .1)
            for at, c in (((0, (1, 1, 1)), (.45, (.97, .97, .98)), (.75, (.80, .81, .86)), (1, (.62, .64, .71))) if is_white else ((0, (.50, .52, .59)), (.30, (.26, .27, .31)), (.55, (.10, .10, .12)), (1, (.02, .02, .03)))): g.add_color_stop_rgb(at, *c)
        else:
            g = cairo.LinearGradient(x0, 0, x1, 0)
            for at, c in look["side"]: g.add_color_stop_rgb(at, *c)
        cr.set_source(g); cr.fill_preserve()
        g = cairo.LinearGradient(0, y0, 0, y1); g.add_color_stop_rgba(0, 1, 1, 1, .22 if is_white else .12); g.add_color_stop_rgba(.4, 1, 1, 1, 0); g.add_color_stop_rgba(1, 0, 0, 0, .16 if is_white else .35); cr.set_source(g); cr.fill_preserve()
        if fill == "body" and h < 8 and w > 9:                       # a turned ring: a crisp line of light on top, a dark one below
            for yy, c in ((y0 + 1.25, look["bevel"]), (y1 - 1.1, look["low"])): cr.save(); cr.clip_preserve(); keep = cr.copy_path(); cr.new_path(); cr.move_to(x0 + w * .10, yy); cr.line_to(x1 - w * (.30 if c is look["bevel"] else .06), yy); cr.set_source_rgba(*c); cr.set_line_width(.95); cr.stroke(); cr.append_path(keep); cr.restore()
        cr.new_path(); cr.append_path(path); cr.set_source_rgb(*look["edge"]); cr.set_line_width(1.3); cr.stroke()
    if kind in "pb":                                              # the light of a window on the polished head, and the glow back from below
        cx, cy = (-3.1, -14.8) if kind == "p" else (-3.2, -15.6)
        cr.save(); cr.translate(cx, cy); cr.rotate(-.65); cr.scale(2.9, 1.5); cr.arc(0, 0, 1, 0, math.tau); cr.restore(); cr.set_source_rgba(1, 1, 1, 1 if is_white else .88); cr.fill()
        if kind == "p": cr.new_sub_path(); cr.arc(0, -11.4, 6.7, .35, 1.25); cr.set_source_rgba(1, 1, 1, .75 if is_white else .28); cr.set_line_width(1); cr.stroke()
    cr.set_source_rgb(*(look["edge"] if is_white else look["line"])); cr.set_line_width(1.1 if kind != "b" else 1.7)
    for p0, p1 in marks: cr.move_to(*p0); cr.line_to(*p1); cr.stroke()
    if kind == "n":
        cr.set_source_rgb(*look["line"]); cr.set_line_width(1.1)
        for y0, x0, x1 in ((-17.4, 9.6, 4.6), (-11.6, 12.6, 6.8), (-5.4, 13.8, 7.6), (.8, 13.4, 7), (6.6, 12.2, 6)): cr.move_to(x0, y0); cr.curve_to(x0 - 2, y0 + .4, x1 + 1, y0 + 2, x1, y0 + 4.6); cr.stroke()       # the mane
        cr.move_to(-17.4, -.6); cr.curve_to(-15.2, -.4, -13.8, -1.2, -12.8, -2.6); cr.stroke(); cr.move_to(-2.4, -3); cr.curve_to(.6, -5, 1.6, -7.4, 1.4, -10); cr.stroke()       # the mouth and the jaw
        oval(-16.2, -5.4, .9, 1.1); cr.fill(); cr.set_source_rgb(*(look["edge"] if is_white else (.92, .94, 1))); oval(-6.6, -14.6, 1.7, 1.3); cr.fill()
        cr.set_source_rgb(*((1, 1, 1) if is_white else (0, 0, 0))); oval(-6.9, -14.8, .55, .55); cr.fill()
    cr.restore()

_drawn = {}
def stamp(cr, kind, is_white, x, y, size):
    """The same piece, painted once for each size and then reused. It lands exactly on the pixels of the screen, so its edges stay sharp."""
    d = cr.get_target().get_device_scale()[0]; k = (abs(cr.get_matrix().xx) or 1) * d; n = math.ceil(size * 1.2 * k); n += n % 2; key = kind, is_white, n, round(size * k, 2)
    if key not in _drawn:
        if len(_drawn) > 60: _drawn.clear()                          # another zoom: the old sizes are not needed
        f = cairo.ImageSurface(cairo.FORMAT_ARGB32, n, n); piece(cairo.Context(f), kind, is_white, n / 2, n / 2, size * k); f.set_device_scale(d, d); _drawn[key] = f
    px, py = cr.user_to_device(x, y)
    cr.save(); cr.identity_matrix(); cr.set_source_surface(_drawn[key], round(px * d - n / 2) / d, round(py * d - n / 2) / d); cr.paint(); cr.restore()

def picture(cr, w=150, h=96):
    """For the button that starts a game."""
    n = 34; x0, y0 = w / 2 - 2 * n, h / 2 - n
    for i in range(8): square(cr, x0 + i % 4 * n, y0 + i // 4 * n, n, (i % 4 + i // 4) % 2 == 0)
    piece(cr, "n", True, x0 + n * .9, h / 2, 62); piece(cr, "k", False, x0 + n * 3.05, h / 2, 62)

# ------------------------------------------------------------------ the board
def boards(cr, x, y, side):
    """All 64 squares, painted once for each size on the screen and then reused."""
    n = max(64, round(side * abs(cr.get_matrix().xx) * cr.get_target().get_device_scale()[0]))
    if ("board", n) not in _drawn:
        f = cairo.ImageSurface(cairo.FORMAT_RGB24, n, n); c = cairo.Context(f); c.scale(n / side, n / side); q = side / 8
        c.set_source_rgb(*DARK); c.paint()
        for i in range(64): square(c, i % 8 * q, i // 8 * q, q, sum(divmod(i, 8)) % 2 == 0)
        _drawn["board", n] = f
    cr.save(); cr.translate(x, y); cr.scale(side / n, side / n); cr.set_source_surface(_drawn["board", n], 0, 0); cr.paint(); cr.restore()
LIGHT, DARK = (.905, .925, .945), (.455, .545, .655)            # pale stone and slate blue
def square(cr, x, y, size, light):
    """One square of the board: a flat colour with the faintest light from above."""
    c = LIGHT if light else DARK; g = cairo.LinearGradient(x, y, x + size, y + size)
    g.add_color_stop_rgb(0, *(min(1, v + .025) for v in c)); g.add_color_stop_rgb(1, *(v - .025 for v in c)); cr.rectangle(x, y, size, size); cr.set_source(g); cr.fill()
CELL, EDGE = 52, 20
WHY = dict(mate="كش مات!", stalemate="مفيش نقلة قانونية", pieces="القطع اللي فاضلة ماتكفيش تكسب", repeat="نفس الوضع اتكرر ٣ مرات", fifty="٥٠ نقلة من غير أكل ولا عسكري", agreed="اتفقتوا على التعادل", resign="استسلام")
class FriendChess(games2.Shell):
    def __init__(self, match, picture_of, on_move, on_closed):
        self.match, self.on_move = match, on_move; self.selected = None; self.goals = {}; self.promoting = None; self.sure = False; self.asks = []
        super().__init__("شطرنج مع " + match.name, lambda *a: None, ("you", "them", "draw"), "جولة جديدة")
        top = self.av.get_parent(); top.remove(self.av); top.pack_start(picture_of, False, False, 0); top.reorder_child(picture_of, 0)
        side = CELL * 8 + EDGE * 2
        self.da = zoom.canvas(Gtk.DrawingArea(), side, side, self.draw, click=self.click); self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); self.area.pack_start(self.da, False, False, 0)
        self.acts = Gtk.Box(spacing=8); self.again_button.get_parent().pack_end(self.acts, False, False, 0)
        self.connect("destroy", lambda *_: on_closed(self)); self.show_match(); self.begin()
    def restart(self): self.on_move(ChessMatch.AGAIN)
    def button(self, label, fn, cls="g-ghost"):
        b = Gtk.Button(label=label); b.get_style_context().add_class(cls); b.set_can_focus(False); b.connect("clicked", lambda *_: fn()); self.acts.pack_start(b, False, False, 0); return b
    def show_match(self, code=None):
        m = self.match; self.selected = None; self.goals = {}; self.promoting = None; self.sure = False
        ar = lambda n: games2.ui.ar(n)
        self.pill("you", "إنت: " + ar(m.score["you"])); self.pill("them", m.name + ": " + ar(m.score["them"])); self.pill("draw", "تعادل: " + ar(m.score["draw"]))
        note = m.name + " رفض التعادل. " if code == ChessMatch.DECLINE else ""
        colour = "الأبيض" if m.white else "الأسود"
        if m.over:
            w, why = m.over["winner"], WHY[m.over["why"]]
            text = "تعادل: %s." % why if w is None else ("%s إنت كسبت! 🏆" if w == "you" else "%s " + m.name + " كسب.") % (why if m.over["why"] == "mate" else (m.name if w == "you" else "إنت") + " استسلم.")
        elif m.lag: text = "بجيب النقلات اللي فاتت.."
        elif m.offer == "them": text = m.name + " عارض عليك تعادل."
        elif m.turn == "you": text = note + ("كش! احمي الملك." if m.board.check() else "دورك.. إنت %s." % colour)
        else: text = note + ("كش لـ %s! مستنيين نقلته." if m.board.check() else "دور %s..") % m.name
        self.hint.set_text(text); self.again_button.set_visible(bool(m.over)); self.again_button.set_no_show_all(not m.over)
        self.actions(); self.da.queue_draw()
    def actions(self):
        for w in self.acts.get_children(): w.destroy()
        m = self.match
        if not m.over:
            if m.offer == "them": self.button("وافق", lambda: self.on_move(ChessMatch.ACCEPT), "g-btn"); self.button("لأ، نكمّل", lambda: self.on_move(ChessMatch.DECLINE))
            elif m.offer == "you": l = Gtk.Label(label="مستنيين رد التعادل"); l.get_style_context().add_class("home-sub"); self.acts.pack_start(l, False, False, 0)
            else: self.button("اعرض تعادل", lambda: self.on_move(ChessMatch.OFFER))
            self.button("متأكد؟" if self.sure else "استسلم", self.give_up)
        self.acts.show_all()
    def give_up(self):
        if self.sure: self.on_move(ChessMatch.RESIGN)
        else: self.sure = True; self.actions()
    # -- clicks
    def place(self, s):
        """Middle of a square on the screen: our own pieces are always at the bottom."""
        y, x = divmod(s if self.match.white else 63 - s, 8); return EDGE + (x + .5) * CELL, EDGE + (y + .5) * CELL
    def at(self, x, y):
        cx, cy = int((x - EDGE) // CELL), int((y - EDGE) // CELL)
        if not (0 <= cx < 8 and 0 <= cy < 8): return None
        s = cy * 8 + cx; return s if self.match.white else 63 - s
    def choices(self):
        """Where the four promotion pieces are shown, over the middle of the board."""
        mid = EDGE + CELL * 4; return [(k, mid + (i - 1.5) * (CELL + 14), mid) for i, k in enumerate(PROMOTE)]
    def click(self, w, e):
        m = self.match
        if m.over or m.turn != "you": return True
        if self.promoting:
            for k, x, y in self.choices():
                if abs(e.x - x) < 32 and abs(e.y - y) < 32: s, t = self.promoting; self.on_move(pack((s, t, k))); return True
            self.promoting = None; self.selected = None; self.goals = {}; self.da.queue_draw(); return True
        s = self.at(e.x, e.y)
        if s is None: return True
        if s in self.goals:
            if any(x[2] for x in self.goals[s]): self.promoting = (self.selected, s); self.hint.set_text("العسكري وصل! يبقى إيه؟"); self.da.queue_draw()
            else: self.on_move(pack(self.goals[s][0]))
            return True
        p = m.board.sq[s]; self.selected = None; self.goals = {}
        if p and white(p) == m.white:
            self.selected = s
            for x in m.board.legal(s): self.goals.setdefault(x[1], []).append(x)
            if not self.goals: self.hint.set_text("القطعة دي مالهاش نقلة دلوقتي." + (" الملك عليه كش!" if m.board.check() else ""))
        self.da.queue_draw(); return True
    # -- painting
    def draw(self, w, cr):
        m = self.match; b = m.board; side = CELL * 8
        cr.rectangle(EDGE - 3, EDGE - 3, side + 6, side + 6); cr.set_source_rgb(.09, .12, .20); cr.fill(); boards(cr, EDGE, EDGE, side)
        for s in range(64):
            x, y = self.place(s); cr.rectangle(x - CELL / 2, y - CELL / 2, CELL, CELL)
            if b.last and s in b.last: cr.set_source_rgba(.98, .80, .22, .55); cr.fill_preserve()
            if s == self.selected: cr.set_source_rgba(.15, .85, .95, .60); cr.fill_preserve()
            cr.new_path()
        if b.check():
            x, y = self.place(b.king(b.white)); g = cairo.RadialGradient(x, y, 4, x, y, CELL * .7); g.add_color_stop_rgba(0, 1, .15, .15, .95); g.add_color_stop_rgba(1, 1, .15, .15, .15); cr.rectangle(x - CELL / 2, y - CELL / 2, CELL, CELL); cr.set_source(g); cr.fill()
        for i in range(8):                                               # the names of the rows and columns
            n, c = (8 - i, "abcdefgh"[i]) if m.white else (i + 1, "hgfedcba"[i]); mid = EDGE + (i + .5) * CELL
            games2.text(cr, str(n), 0, mid - 10, 9, (1, 1, 1, .6), EDGE - 3); games2.text(cr, c, mid - 10, side + EDGE + 1, 9, (1, 1, 1, .6), 20)
        for s, p in enumerate(b.sq):
            if p: x, y = self.place(s); stamp(cr, p.lower(), white(p), x, y, CELL)
        for t in self.goals:
            x, y = self.place(t); cr.new_path()
            if b.sq[t]: cr.arc(x, y, CELL * .44, 0, math.tau); cr.set_source_rgba(.95, .25, .30, .9); cr.set_line_width(4); cr.stroke()
            else: cr.arc(x, y, CELL * .15, 0, math.tau); cr.set_source_rgb(.04, .62, .36); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .85); cr.set_line_width(1.6); cr.stroke()
        if self.promoting:
            cr.rectangle(EDGE, EDGE, side, side); cr.set_source_rgba(.04, .07, .18, .72); cr.fill()
            for k, x, y in self.choices():
                cr.arc(x, y, 31, 0, math.tau); cr.set_source_rgb(*LIGHT); cr.fill_preserve(); cr.set_source_rgb(1, .8, .2); cr.set_line_width(3); cr.stroke(); piece(cr, k.lower(), m.white, x, y, CELL)
