# -*- coding: utf-8 -*-
"""Break-time games for Cube. Memory cards first: the cards are Cube's own faces."""
import os, json, math, time, random
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); gi.require_version("Rsvg", "2.0")
gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, Rsvg, Pango, PangoCairo
import cairo
import cube_art as art
import cube_ui as ui
import cube_icons as icons

SCORES = os.path.join(os.path.expanduser("~"), ".config", "cube-companion", "games.json")
def load_scores():
    try: return json.load(open(SCORES, encoding="utf-8"))
    except Exception: return {}
def save_scores(d):
    try:
        os.makedirs(os.path.dirname(SCORES), exist_ok=True); json.dump(d, open(SCORES, "w", encoding="utf-8"), indent=1)
    except Exception as e: print("could not save scores:", e)

CSS = b"""
.game-win { background: #121a33; }
.g-title { font-size: 22px; font-weight: 900; color: #ffffff; }
.g-pill { background: rgba(255,255,255,.09); border-radius: 14px; padding: 6px 16px; color: #e9eefc; font-weight: 800; font-size: 14px; border: 1px solid rgba(255,255,255,.12); }
.g-best { color: #ffe08a; }
button.g-btn { border-radius: 14px; padding: 8px 20px; background-image: linear-gradient(to right, #ffc933, #ff9f43); border: none; color: #3b2a00; font-weight: 900; box-shadow: 0 3px 8px rgba(0,0,0,.4); }
button.g-ghost { border-radius: 14px; padding: 8px 20px; background: rgba(255,255,255,.08); background-image: none; border: 1px solid rgba(255,255,255,.2); color: #d6def5; font-weight: 800; box-shadow: none; }
button.g-ghost:hover { background: rgba(255,255,255,.16); }
button.game-tile { border-radius: 22px; padding: 16px; border: none; background-image: none; box-shadow: 0 6px 14px rgba(0,0,0,.30); min-height: 120px; min-width: 190px; }
button.game-tile label { color: #fff; font-weight: 800; font-size: 15px; }
button.game-tile .gglyph { font-size: 34px; font-weight: 900; }
button.game-tile:hover { box-shadow: 0 8px 20px rgba(255,255,255,.22); }
button.game-tile:disabled { opacity: .45; }
button.gt-pink { background-image: linear-gradient(135deg, #ff7aa0, #e5483a); }
button.gt-blue { background-image: linear-gradient(135deg, #4b8bff, #7a5cff); }
button.gt-green { background-image: linear-gradient(135deg, #4fd67f, #1fa65c); }
"""
_ok = False
def css():
    global _ok
    ui.install_css()
    if _ok: return
    p = Gtk.CssProvider(); p.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 2); _ok = True

RECT = Rsvg.Rectangle(); RECT.x = RECT.y = 0; RECT.width = art.VBW; RECT.height = art.VBH
# eight different Cube faces: they are the cards
FACES = [("w", "happy", "idle"), ("y", "nag", "hips"), ("g", "joy", "up"), ("w", "oh", "out"),
         ("y", "scared", "up"), ("g", "relax", "wave"), ("w", "sleepy", "idle"), ("y", "dizzy", "out")]
AVATARS = {"happy": ("w", "happy", "wave"), "think": ("w", "think", "idle"), "joy": ("g", "joy", "up"), "sad": ("y", "sad", "idle")}
BORDER = {"w": (.35, .75, .9), "y": (1, .7, .15), "g": (.25, .8, .45)}

class Board(Gtk.DrawingArea):
    COLS, ROWS = 4, 4
    def __init__(self, on_state, vs=True):
        super().__init__(); self.set_size_request(520, 560); self.on_state = on_state; self.vs = vs
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.avatars = {k: Rsvg.Handle.new_from_data(art.svg(m, f, 0, p).encode()) for k, (m, f, p) in AVATARS.items()}
        self.connect("draw", lambda w, cr: self.draw(cr)); self.connect("button-press-event", self.click); self.connect("motion-notify-event", self.hover); self.connect("leave-notify-event", lambda *_: setattr(self, "hov", -1))
        self.hov = -1; self.t = 0.0; GLib.timeout_add(16, self.tick); self.last = time.monotonic()
        self.new_game()
    def new_game(self):
        self.names = random.sample(list(icons.ICONS), 8)        # 8 of the 12 pictures, different each game
        ids = list(range(8)) * 2; random.shuffle(ids)
        self.cards = [dict(id=i, f=0.0, up=False, matched=False, glow=0.0) for i in ids]
        self.first = None; self.pending = None; self.moves = 0; self.pairs = 0
        self.turn = "you"; self.score = dict(you=0, cube=0); self.known = {}; self.cube_wait = 0.0
        self.avatar = "happy"; self.result = None
        self.start = None; self.done = False; self.parts = []; self.win_t = 0.0
        self.on_state("new", self)
    def rects(self):
        W, H = self.get_allocated_width(), self.get_allocated_height(); g = 14
        cw = (W - g * (self.COLS + 1)) / self.COLS; ch = (H - g * (self.ROWS + 1)) / self.ROWS
        return [(g + (i % self.COLS) * (cw + g), g + (i // self.COLS) * (ch + g), cw, ch) for i in range(16)]
    def which(self, x, y):
        for i, (rx, ry, rw, rh) in enumerate(self.rects()):
            if rx <= x <= rx + rw and ry <= y <= ry + rh: return i
        return -1
    def hover(self, w, e): self.hov = self.which(e.x, e.y)
    def click(self, w, e):
        if self.done or self.pending or (self.vs and self.turn != "you"): return
        i = self.which(e.x, e.y)
        if i >= 0: self.flip(i)
    # ----- rules (used by both the player and Cube)
    def flip(self, i):
        c = self.cards[i]
        if c["up"] or c["matched"] or self.pending: return
        if self.start is None: self.start = time.monotonic()
        c["up"] = True
        if random.random() < .62: self.known[i] = c["id"]          # Cube only remembers what he noticed
        if self.first is None: self.first = i
        else:
            self.moves += 1; j, self.first = self.first, None
            self.pending = ("match" if self.cards[j]["id"] == c["id"] else "miss", j, i, .6 if self.cards[j]["id"] == c["id"] else .95)
            self.on_state("move", self)
    def resolve(self, kind, a, b):
        who = self.turn
        if kind == "match":
            for k in (a, b): self.cards[k]["matched"] = True; self.cards[k]["up"] = True; self.known.pop(k, None); self.burst(k)
            self.pairs += 1; self.score[who] += 1
            self.avatar = "joy" if who == "cube" else "sad"
            if self.pairs == 8: self.finish(); return
        else:
            for k in (a, b): self.cards[k]["up"] = False
            if self.vs:
                self.turn = "cube" if who == "you" else "you"
                self.avatar = "think" if self.turn == "cube" else ("sad" if who == "cube" else "happy")
        if self.vs and self.turn == "cube": self.cube_wait = 1.0
    def cube_move(self):
        un = [i for i, c in enumerate(self.cards) if not c["up"] and not c["matched"]]
        if not un: return
        if self.first is None:
            byid = {}
            for i, v in self.known.items():
                if i in un: byid.setdefault(v, []).append(i)
            pairs = [v for v in byid.values() if len(v) >= 2]
            if pairs and random.random() > .12: pick = random.choice(pairs)[0]
            else:
                fresh = [i for i in un if i not in self.known] or un; pick = random.choice(fresh)
            self.flip(pick); self.cube_wait = 1.0
        else:
            first = self.first; fid = self.cards[first]["id"]
            twin = [i for i, v in self.known.items() if v == fid and i != first and i in un]
            if twin and random.random() > .08: pick = twin[0]
            else:
                rest = [i for i in un if i != first]; fresh = [i for i in rest if i not in self.known] or rest; pick = random.choice(fresh)
            self.flip(pick)
    def tick(self):
        now = time.monotonic(); dt = min(.05, now - self.last); self.last = now; self.t += dt
        for c in self.cards:
            tgt = 1.0 if (c["up"] or c["matched"]) else 0.0
            c["f"] += max(-dt * 4.5, min(dt * 4.5, tgt - c["f"])); c["f"] = max(0.0, min(1.0, c["f"]))
            if c["matched"]: c["glow"] = min(1.0, c["glow"] + dt * 3)
        if self.pending:
            kind, a, b, t = self.pending; t -= dt
            if t > 0: self.pending = (kind, a, b, t)
            else: self.pending = None; self.resolve(kind, a, b); self.on_state("settled", self)
        elif self.vs and self.turn == "cube" and not self.done:
            self.cube_wait -= dt
            if self.cube_wait <= 0: self.cube_move()
        for p in self.parts:
            p["x"] += p["vx"] * dt; p["y"] += p["vy"] * dt; p["vy"] += 420 * dt; p["age"] += dt
        self.parts = [p for p in self.parts if p["age"] < p["life"]]
        if self.done: self.win_t += dt
        self.queue_draw(); return True
    def burst(self, k, n=14):
        x, y, w, h = self.rects()[k]
        for _ in range(n):
            a = random.uniform(0, math.tau); s = random.uniform(60, 220)
            self.parts.append(dict(x=x + w / 2, y=y + h / 2, vx=math.cos(a) * s, vy=math.sin(a) * s - 120, age=0, life=random.uniform(.6, 1.2), c=random.choice(((1, .82, .25), (.3, .85, .5), (.4, .8, 1), (1, .5, .6)))))
    def finish(self):
        self.done = True; self.elapsed = time.monotonic() - (self.start or time.monotonic())
        if self.vs:
            y, c = self.score["you"], self.score["cube"]
            self.result = "you" if y > c else "cube" if c > y else "draw"
            self.avatar = {"you": "sad", "cube": "joy", "draw": "happy"}[self.result]
        else: self.result = "solo"
        for k in range(16): self.burst(k, 5)
        self.on_state("win", self)
    def seconds(self): return 0 if self.start is None else int((self.elapsed if self.done else time.monotonic() - self.start))
    def draw(self, cr):
        W, H = self.get_allocated_width(), self.get_allocated_height()
        for i, (x, y, w, h) in enumerate(self.rects()):
            c = self.cards[i]; f = c["f"]; sx = abs(math.cos(math.pi * f)); face = f > .5
            lift = (-4 if i == self.hov and not c["up"] and not c["matched"] else 0) + (math.sin(self.t * 5 + i) * 1.5 if c["matched"] else 0)
            cr.save(); cr.translate(x + w / 2, y + h / 2 + lift); cr.scale(max(.02, sx), 1); cr.translate(-w / 2, -h / 2)
            def rr(r=18):
                cr.new_sub_path(); cr.arc(w - r, r, r, -math.pi / 2, 0); cr.arc(w - r, h - r, r, 0, math.pi / 2); cr.arc(r, h - r, r, math.pi / 2, math.pi); cr.arc(r, r, r, math.pi, 1.5 * math.pi); cr.close_path()
            cr.save(); cr.translate(3, 5); rr(); cr.set_source_rgba(0, 0, 0, .35); cr.fill(); cr.restore()
            nm = self.names[c["id"]]
            if face:
                rr(); g = cairo.LinearGradient(0, 0, 0, h)
                if c["matched"]: g.add_color_stop_rgb(0, .86, 1, .9); g.add_color_stop_rgb(1, .65, .95, .78)
                else: g.add_color_stop_rgb(0, 1, 1, 1); g.add_color_stop_rgb(1, .88, .93, .98)
                cr.set_source(g); cr.fill_preserve(); cr.set_source_rgb(*(BORDER["g"] if c["matched"] else icons.RIM[nm])); cr.set_line_width(4 + 2 * c["glow"]); cr.stroke()
                s = min(w, h) * .62 / 100.0; cr.save(); cr.translate(w / 2, h * .46); cr.scale(s, s); cr.translate(-50, -50); icons.ICONS[nm](cr); cr.restore()
                lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold %d" % max(9, int(h * .10)))); lay.set_text(nm, -1)
                tw, th = lay.get_pixel_size(); cr.set_source_rgba(.2, .24, .33, .85); cr.move_to((w - tw) / 2, h - th - 5); PangoCairo.show_layout(cr, lay)
            else:
                rr(); g = cairo.LinearGradient(0, 0, w, h); g.add_color_stop_rgb(0, .1, .76, .85); g.add_color_stop_rgb(1, .3, .35, .95)
                cr.set_source(g); cr.fill_preserve(); cr.set_source_rgba(1, 1, 1, .35 if i == self.hov else .18); cr.set_line_width(3); cr.stroke()
                cr.save(); rr(); cr.clip()
                for k in range(-4, 8):   # soft diagonal stripes
                    cr.set_source_rgba(1, 1, 1, .06); cr.move_to(k * 34, 0); cr.line_to(k * 34 + 22, 0); cr.line_to(k * 34 + 22 - h * .5, h); cr.line_to(k * 34 - h * .5, h); cr.close_path(); cr.fill()
                cr.restore()
                lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold %d" % int(h * .38))); lay.set_text("؟", -1)
                tw, th = lay.get_pixel_size(); cr.set_source_rgba(1, 1, 1, .9); cr.move_to((w - tw) / 2, (h - th) / 2); PangoCairo.show_layout(cr, lay)
            cr.restore()
        for p in self.parts:
            a = 1 - p["age"] / p["life"]; cr.set_source_rgba(*p["c"], a); cr.arc(p["x"], p["y"], 5 * a + 2, 0, math.tau); cr.fill()
        if self.done:
            u = min(1, self.win_t / .4); k = u * (1 + .08 * math.sin(self.win_t * 6))
            cr.save(); cr.set_source_rgba(.07, .1, .22, .72 * u); cr.rectangle(0, 0, W, H); cr.fill()
            lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold 42")); lay.set_text({"you": "كسبتني! برافو", "cube": "أنا كسبت!", "draw": "تعادل!"}.get(self.result, "برافو يا بطل!"), -1)
            tw, th = lay.get_pixel_size(); cr.translate(W / 2, H / 2 - 10); cr.scale(k, k); cr.set_source_rgb(1, .85, .3); cr.move_to(-tw / 2, -th / 2); PangoCairo.show_layout(cr, lay)
            l2 = PangoCairo.create_layout(cr); l2.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold 17"))
            l2.set_text(("إنت %s .. أنا %s" % (ui.ar(self.score["you"]), ui.ar(self.score["cube"]))) if self.vs else ("خلّصتها في %s حركة و%s ثانية" % (ui.ar(self.moves), ui.ar(self.seconds()))), -1); w2, h2 = l2.get_pixel_size()
            cr.set_source_rgb(1, 1, 1); cr.move_to(-w2 / 2, th / 2 + 8); PangoCairo.show_layout(cr, l2); cr.restore()

class MemoryGame(Gtk.Window):
    def __init__(self, on_event):
        css(); super().__init__(title="كروت الذاكرة"); self.on_event = on_event; self.scores = load_scores()
        self.get_style_context().add_class("game-win"); self.set_keep_above(True); self.set_position(Gtk.WindowPosition.CENTER); self.set_resizable(False)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); outer.set_border_width(18); self.add(outer)
        top = Gtk.Box(spacing=14); outer.pack_start(top, False, False, 0)
        self.av = Gtk.DrawingArea(); self.av.set_size_request(74, 84); self.av.connect("draw", self.draw_avatar); top.pack_start(self.av, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); top.pack_start(col, True, True, 0)
        t = Gtk.Label(label="كروت الذاكرة"); t.set_xalign(0); t.get_style_context().add_class("g-title"); col.pack_start(t, False, False, 0)
        pills = Gtk.Box(spacing=8); col.pack_start(pills, False, False, 0)
        self.p_you, self.p_cube, self.p_turn, self.p_time = Gtk.Label(), Gtk.Label(), Gtk.Label(), Gtk.Label()
        for p in (self.p_turn, self.p_you, self.p_cube, self.p_time): p.get_style_context().add_class("g-pill"); pills.pack_start(p, False, False, 0)
        self.p_total = Gtk.Label(); self.p_total.get_style_context().add_class("g-pill"); self.p_total.get_style_context().add_class("g-best"); col.pack_start(self.p_total, False, False, 0); self.p_total.set_halign(Gtk.Align.START)
        self.board = Board(self.state, vs=True); outer.pack_start(self.board, False, False, 0)
        bar = Gtk.Box(spacing=10); outer.pack_start(bar, False, False, 0)
        nb = Gtk.Button(label="لعبة جديدة"); nb.get_style_context().add_class("g-btn"); nb.connect("clicked", lambda *_: self.restart())
        self.mode_b = Gtk.Button(); self.mode_b.get_style_context().add_class("g-ghost"); self.mode_b.connect("clicked", self.toggle_mode)
        cb = Gtk.Button(label="كفاية كده"); cb.get_style_context().add_class("g-ghost"); cb.connect("clicked", lambda *_: self.close())
        for x in (nb, self.mode_b, cb): bar.pack_start(x, False, False, 0)
        GLib.timeout_add(150, self.refresh); self.refresh(); self.show_all(); self.on_event("game_start", None)
    def restart(self): self.board.new_game(); self.on_event("game_start", None)
    def toggle_mode(self, *_): self.board.vs = not self.board.vs; self.restart()
    def state(self, kind, b):
        if kind == "win":
            if b.vs:
                key = {"you": "vs_you", "cube": "vs_cube"}.get(b.result)
                if key: self.scores[key] = self.scores.get(key, 0) + 1; save_scores(self.scores)
                self.on_event("game_win", dict(result=b.result))
            else:
                best = self.scores.get("memory_best"); rec = best is None or b.moves < best
                if rec: self.scores["memory_best"] = b.moves; save_scores(self.scores)
                self.on_event("game_win", dict(result="solo", record=rec))
        self.refresh()
    def draw_avatar(self, w, cr):
        h = self.board.avatars.get(self.board.avatar) if hasattr(self, "board") else None
        if not h: return
        bob = math.sin(time.monotonic() * 3) * 2
        s = .22; cr.translate(37, 80 + bob); cr.scale(s, s); cr.translate(-art.AX, -art.AY); h.render_document(cr, RECT)
    def refresh(self):
        if not hasattr(self, "board"): return True
        b = self.board
        self.p_time.set_text("الوقت: " + ui.ar(b.seconds()) + " ث")
        if b.vs:
            self.p_you.show(); self.p_cube.show(); self.p_you.set_text("إنت: " + ui.ar(b.score["you"])); self.p_cube.set_text((ui.CUBE + ": ") + ui.ar(b.score["cube"]))
            self.p_turn.set_text("دورك" if b.turn == "you" and not b.done else (ui.CUBE + " بيفكّر..") if not b.done else "خلصت")
            y, c = self.scores.get("vs_you", 0), self.scores.get("vs_cube", 0)
            self.p_total.set_text("الحساب الكلي  —  إنت %s : كيوب %s" % (ui.ar(y), ui.ar(c)))
            self.mode_b.set_label("العب لوحدي")
        else:
            self.p_you.set_text("الحركات: " + ui.ar(b.moves)); self.p_cube.set_text("الأزواج: " + ui.ar(b.pairs) + " من ٨")
            self.p_turn.set_text("لوحدك"); best = self.scores.get("memory_best")
            self.p_total.set_text("أحسن نتيجة: " + (ui.ar(best) + " حركة" if best else "—")); self.mode_b.set_label("العب مع كيوب")
        self.av.queue_draw(); return self.get_visible()

class GamesHub(Gtk.Window):
    def __init__(self, games):
        """games: list of (glyph, color, title, callback or None for 'coming soon')."""
        css(); super().__init__(title="الألعاب"); self.get_style_context().add_class("game-win")
        self.set_keep_above(True); self.set_position(Gtk.WindowPosition.CENTER); self.set_resizable(False)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14); outer.set_border_width(22); self.add(outer)
        t = Gtk.Label(label="يلا نلعب شوية!"); t.set_xalign(0); t.get_style_context().add_class("g-title"); outer.pack_start(t, False, False, 0)
        s = Gtk.Label(label="استراحة دقيقتين مفيدة للمخ."); s.set_xalign(0); s.get_style_context().add_class("home-sub"); outer.pack_start(s, False, False, 0)
        g = Gtk.Grid(column_spacing=14, row_spacing=14); outer.pack_start(g, False, False, 0)
        for i, (glyph, color, title, fn) in enumerate(games):
            b = Gtk.Button(); b.get_style_context().add_class("game-tile"); b.get_style_context().add_class("gt-" + color)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            gl = Gtk.Label(label=glyph); gl.get_style_context().add_class("gglyph")
            tl = Gtk.Label(label=title if fn else title + "\nقريب.."); tl.set_justify(Gtk.Justification.CENTER)
            v.pack_start(gl, False, False, 0); v.pack_start(tl, False, False, 0); b.add(v)
            if fn: b.connect("clicked", lambda _w, f=fn: (self.close(), GLib.idle_add(lambda: (f(), False)[1])))
            else: b.set_sensitive(False)
            g.attach(b, i % 3, i // 3, 1, 1)
        self.show_all()


# =====================================================================================  ROCKS BREAKER
class RocksBoard(Gtk.DrawingArea):
    W, H = 560, 640
    PW0, PH, PY = 96, 14, 584
    def __init__(self, on_state):
        super().__init__(); self.set_size_request(self.W, self.H); self.on_state = on_state
        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("draw", lambda w, cr: self.paint(cr)); self.connect("motion-notify-event", self.motion); self.connect("button-press-event", self.press)
        self.avatars = {k: Rsvg.Handle.new_from_data(art.svg(m, f, 0, p).encode()) for k, (m, f, p) in AVATARS.items()}
        self.keys = set(); self.last = time.monotonic(); self.t = 0.0
        self.stars = [(random.uniform(0, self.W), random.uniform(0, self.H), random.uniform(.4, 1.6)) for _ in range(46)]
        GLib.timeout_add(16, self.tick); self.new_game()
    # ----- setup
    def new_game(self):
        self.level = 1; self.score = 0; self.lives = 3; self.state = "ready"; self.over_sent = False
        self.avatar = "happy"; self.build_level(); self.on_state("new", self)
    def build_level(self):
        cols = 8; rows = min(5 + (self.level - 1), 8); m, gap = 24, 6
        bw = (self.W - 2 * m - gap * (cols - 1)) / cols; bh = 25; self.bricks = []
        for r in range(rows):
            for c in range(cols):
                if self.level >= 3 and (r + c) % 7 == 3 and r > 0: continue            # gaps in later levels
                hp = 2 if (r < min(self.level, 3) or (self.level >= 2 and (r * 3 + c) % 9 == 4)) else 1
                gold = (r * 5 + c * 3 + self.level) % 13 == 0
                jit = [(random.uniform(-3, 3), random.uniform(-3, 3)) for _ in range(8)]
                self.bricks.append(dict(x=m + c * (bw + gap), y=60 + r * (bh + gap), w=bw, h=bh, hp=hp, max=hp, gold=gold, tone=random.uniform(-.06, .06), jit=jit, flash=0.0))
        self.pw = self.PW0; self.px = self.tx = self.W / 2; self.pw_timer = 0; self.slow_timer = 0
        self.speed = min(330 + 24 * (self.level - 1), 560); self.drops = []; self.parts = []; self.combo = 0
        self.reset_ball(); self.state = "ready"; self.banner_t = 1.6
    def reset_ball(self):
        self.bx, self.by, self.bvx, self.bvy, self.trail = self.px, self.PY - 10, 0.0, 0.0, []; self.combo = 0
    # ----- input
    def motion(self, w, e): self.tx = e.x
    def press(self, w, e):
        self.tx = e.x
        if e.button == 1: self.action()
    def action(self):
        if self.state == "ready":
            a = random.uniform(-.35, .35); self.bvx, self.bvy = self.speed * math.sin(a), -self.speed * math.cos(a); self.state = "play"
        elif self.state == "paused": self.state = "play"
        elif self.state == "over": self.new_game()
    def toggle_pause(self):
        if self.state == "play": self.state = "paused"
        elif self.state == "paused": self.state = "play"
    # ----- simulation
    def tick(self):
        now = time.monotonic(); dt = min(.05, now - self.last); self.last = now; self.t += dt
        if not self.get_mapped(): return True
        if self.banner_t > 0: self.banner_t -= dt
        d = (1 if ({"Right", "d", "D"} & self.keys) else 0) - (1 if ({"Left", "a", "A"} & self.keys) else 0)
        self.tx = max(self.pw / 2, min(self.W - self.pw / 2, self.tx))
        if d: self.tx = self.px = max(self.pw / 2, min(self.W - self.pw / 2, self.px + d * 400 * dt))     # keyboard: a calm 400 px/s
        else: self.px += max(-1500 * dt, min(1500 * dt, self.tx - self.px))                            # mouse: follows quickly
        if self.state == "ready": self.bx = self.px
        if self.state == "play":
            n = max(1, int(dt / (1 / 140)) + 1)
            for _ in range(n):
                if self.state == "play": self.step(dt / n)
            self.trail.append((self.bx, self.by)); self.trail = self.trail[-9:]
            if self.pw_timer > 0:
                self.pw_timer -= dt
                if self.pw_timer <= 0: self.pw = self.PW0
            if self.slow_timer > 0: self.slow_timer -= dt
        for b in self.bricks: b["flash"] = max(0, b["flash"] - dt * 4)
        for p in self.parts:
            p["x"] += p["vx"] * dt; p["y"] += p["vy"] * dt; p["vy"] += 700 * dt; p["age"] += dt
        self.parts = [p for p in self.parts if p["age"] < p["life"]]
        for dr in self.drops: dr["y"] += 150 * dt
        self.catch_drops()
        if self.avatar != "happy" and self.state == "play" and random.random() < .004: self.avatar = "happy"
        self.queue_draw(); return True
    def step(self, dt):
        r = 8; k = .6 if self.slow_timer > 0 else 1.0
        self.bx += self.bvx * dt * k; self.by += self.bvy * dt * k
        if self.bx < r: self.bx = r; self.bvx = abs(self.bvx)
        if self.bx > self.W - r: self.bx = self.W - r; self.bvx = -abs(self.bvx)
        if self.by < r: self.by = r; self.bvy = abs(self.bvy)
        # paddle
        top = self.PY
        if self.bvy > 0 and top - r <= self.by <= top + self.PH and self.px - self.pw / 2 - r <= self.bx <= self.px + self.pw / 2 + r:
            off = max(-1, min(1, (self.bx - self.px) / (self.pw / 2))); a = off * math.radians(62); sp = math.hypot(self.bvx, self.bvy)
            self.bvx, self.bvy = sp * math.sin(a), -sp * math.cos(a); self.by = top - r; self.combo = 0
        # bricks (one per step)
        for b in self.bricks:
            cx = max(b["x"], min(self.bx, b["x"] + b["w"])); cy = max(b["y"], min(self.by, b["y"] + b["h"])); dx, dy = self.bx - cx, self.by - cy
            if dx * dx + dy * dy < r * r:
                if abs(dx) > abs(dy): self.bvx = abs(self.bvx) * (1 if dx > 0 else -1)
                else: self.bvy = abs(self.bvy) * (1 if dy > 0 else -1)
                if dx == 0 and dy == 0: self.bvy = -self.bvy
                self.hit(b); break
        # lost the ball
        if self.by > self.H + 20: self.lose_life()
    def hit(self, b):
        b["hp"] -= 1; b["flash"] = 1.0; self.combo += 1
        sp = math.hypot(self.bvx, self.bvy)
        if sp < 760: f = 1.004; self.bvx *= f; self.bvy *= f
        if b["hp"] <= 0:
            self.bricks.remove(b); self.score += (30 if b["gold"] else 10) * (1 + self.combo // 4); self.debris(b, 12)
            if b["gold"] or random.random() < .12: self.drops.append(dict(x=b["x"] + b["w"] / 2, y=b["y"] + b["h"] / 2, kind=random.choice(("wide", "slow", "life", "wide", "slow"))))
            if self.combo >= 3: self.avatar = "joy"
            if not self.bricks: self.level_clear()
        else: self.debris(b, 4); self.score += 2
        self.on_state("score", self)
    def debris(self, b, n):
        for _ in range(n):
            a = random.uniform(0, math.tau); s = random.uniform(40, 200)
            self.parts.append(dict(x=b["x"] + b["w"] / 2, y=b["y"] + b["h"] / 2, vx=math.cos(a) * s, vy=math.sin(a) * s - 120, age=0, life=random.uniform(.5, 1.0), sz=random.uniform(2, 5.5),
                                   c=(1, .85, .3) if b["gold"] else random.choice(((.55, .5, .46), (.42, .38, .36), (.68, .62, .55)))))
    def level_clear(self):
        self.score += 100 * self.level; self.level += 1; self.avatar = "joy"; self.on_state("level", self); self.build_level()
    def lose_life(self):
        self.lives -= 1; self.avatar = "sad"
        if self.lives <= 0:
            self.state = "over"
            if not self.over_sent: self.over_sent = True; self.on_state("over", self)
        else: self.reset_ball(); self.state = "ready"; self.on_state("life", self)
    def catch_drops(self):
        keep = []
        for dr in self.drops:
            if self.PY - 6 <= dr["y"] <= self.PY + self.PH + 6 and abs(dr["x"] - self.px) < self.pw / 2 + 10:
                if dr["kind"] == "wide": self.pw = self.PW0 * 1.55; self.pw_timer = 12
                elif dr["kind"] == "slow": self.slow_timer = 8
                else: self.lives = min(5, self.lives + 1)
                self.score += 15; self.avatar = "joy"; self.on_state("score", self)
            elif dr["y"] < self.H + 20: keep.append(dr)
        self.drops = keep
    # ----- drawing
    def paint(self, cr):
        W, H = self.W, self.H
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, .07, .09, .2); g.add_color_stop_rgb(1, .14, .1, .2)
        cr.set_source(g); cr.paint()
        for x, y, r in self.stars:
            cr.set_source_rgba(1, 1, 1, .25 + .2 * math.sin(self.t * 2 + x)); cr.arc(x, y, r * .8, 0, math.tau); cr.fill()
        for b in self.bricks: self.draw_brick(cr, b)
        for dr in self.drops:
            col = {"wide": (.3, .85, .5), "slow": (.35, .65, 1), "life": (1, .45, .6)}[dr["kind"]]
            cr.set_source_rgba(*col, .35); cr.arc(dr["x"], dr["y"], 17, 0, math.tau); cr.fill()
            cr.set_source_rgb(*col); cr.arc(dr["x"], dr["y"], 11, 0, math.tau); cr.fill_preserve(); cr.set_source_rgb(1, 1, 1); cr.set_line_width(2); cr.stroke()
            lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("DejaVu Sans Bold 11")); lay.set_text({"wide": "↔", "slow": "◔", "life": "♥"}[dr["kind"]], -1)
            tw, th = lay.get_pixel_size(); cr.set_source_rgb(1, 1, 1); cr.move_to(dr["x"] - tw / 2, dr["y"] - th / 2); PangoCairo.show_layout(cr, lay)
        # paddle
        x0 = self.px - self.pw / 2; y0 = self.PY
        cr.set_source_rgba(.1, .76, .85, .25); self.rrect(cr, x0 - 4, y0 - 4, self.pw + 8, self.PH + 8, 11); cr.fill()
        g = cairo.LinearGradient(0, y0, 0, y0 + self.PH); g.add_color_stop_rgb(0, .5, .95, 1); g.add_color_stop_rgb(1, .1, .55, .9)
        self.rrect(cr, x0, y0, self.pw, self.PH, 7); cr.set_source(g); cr.fill_preserve(); cr.set_source_rgb(1, 1, 1); cr.set_line_width(1.6); cr.stroke()
        for cx in (x0 + 12, x0 + self.pw - 12): cr.set_source_rgb(1, .82, .25); cr.arc(cx, y0 + self.PH / 2, 3, 0, math.tau); cr.fill()
        # ball + trail
        for i, (tx, ty) in enumerate(self.trail if self.state == "play" else []):
            cr.set_source_rgba(1, 1, 1, .05 + i * .02); cr.arc(tx, ty, 7 * (i + 3) / 12, 0, math.tau); cr.fill()
        if self.slow_timer > 0: cr.set_source_rgba(.35, .65, 1, .35); cr.arc(self.bx, self.by, 14, 0, math.tau); cr.fill()
        rg = cairo.RadialGradient(self.bx - 2, self.by - 2, 1, self.bx, self.by, 9); rg.add_color_stop_rgb(0, 1, 1, 1); rg.add_color_stop_rgb(1, .75, .88, 1)
        cr.set_source(rg); cr.arc(self.bx, self.by, 8, 0, math.tau); cr.fill()
        for p in self.parts:
            a = 1 - p["age"] / p["life"]; cr.set_source_rgba(*p["c"], a); cr.rectangle(p["x"], p["y"], p["sz"], p["sz"]); cr.fill()
        # overlays
        def big(txt, size, y, col=(1, 1, 1)):
            lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold %d" % size)); lay.set_text(txt, -1)
            tw, th = lay.get_pixel_size(); cr.set_source_rgb(*col); cr.move_to((W - tw) / 2, y); PangoCairo.show_layout(cr, lay)
        if self.state in ("ready", "paused", "over") or self.banner_t > 0:
            if self.state == "over": cr.set_source_rgba(.05, .06, .15, .78); cr.paint()
            if self.state == "ready":
                big("المرحلة " + ui.ar(self.level), 26, 350, (1, .85, .3)); big("دوس أو Space عشان تطلق الكورة", 14, 392, (.85, .92, 1))
            elif self.state == "paused": cr.set_source_rgba(.05, .06, .15, .6); cr.paint(); big("واقف شوية", 34, 270, (1, .85, .3)); big("دوس أو Space عشان تكمّل", 15, 320)
            elif self.state == "over":
                big("خلصت الأرواح!", 38, 220, (1, .55, .45)); big("النقاط: " + ui.ar(self.score) + "   —   المرحلة " + ui.ar(self.level), 18, 285); big("دوس عشان تلعب من الأول", 14, 330, (.85, .92, 1))
    @staticmethod
    def rrect(cr, x, y, w, h, r):
        cr.new_sub_path(); cr.arc(x + w - r, y + r, r, -math.pi / 2, 0); cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2); cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi); cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); cr.close_path()
    def draw_brick(self, cr, b):
        x, y, w, h, j = b["x"], b["y"], b["w"], b["h"], b["jit"]
        pts = [(x + 2 + j[0][0], y + 1 + j[0][1] * .4), (x + w / 2 + j[1][0], y - 1 + j[1][1] * .3), (x + w - 2 + j[2][0], y + 1 + j[2][1] * .4), (x + w + 1 + j[3][0] * .3, y + h / 2 + j[3][1]),
               (x + w - 2 + j[4][0], y + h - 1 + j[4][1] * .4), (x + w / 2 + j[5][0], y + h + 1 + j[5][1] * .3), (x + 2 + j[6][0], y + h - 1 + j[6][1] * .4), (x - 1 + j[7][0] * .3, y + h / 2 + j[7][1])]
        base = (.80, .62, .15) if b["gold"] else ((.36, .33, .35) if b["max"] == 2 else (.62, .56, .5))
        t = b["tone"]; col = tuple(max(0, min(1, c + t)) for c in base)
        cr.save(); cr.translate(2, 3); cr.move_to(*pts[0]); [cr.line_to(*p) for p in pts[1:]]; cr.close_path(); cr.set_source_rgba(0, 0, 0, .35); cr.fill(); cr.restore()
        cr.move_to(*pts[0]); [cr.line_to(*p) for p in pts[1:]]; cr.close_path()
        g = cairo.LinearGradient(x, y, x, y + h); g.add_color_stop_rgb(0, *[min(1, c + .14) for c in col]); g.add_color_stop_rgb(1, *[max(0, c - .12) for c in col])
        cr.set_source(g); cr.fill_preserve(); cr.set_source_rgb(.15, .13, .14); cr.set_line_width(2); cr.stroke()
        # speckles
        for i, (sx, sy) in enumerate(((.2, .35), (.55, .65), (.8, .3), (.4, .25))):
            cr.set_source_rgba(0, 0, 0, .18); cr.arc(x + w * sx, y + h * sy, 1.6, 0, math.tau); cr.fill()
        if b["gold"]:
            for sx, sy in ((.3, .5), (.62, .4), (.5, .7)): cr.set_source_rgb(1, .95, .55); cr.arc(x + w * sx, y + h * sy, 2.2, 0, math.tau); cr.fill()
        if b["max"] == 2 and b["hp"] == 1:      # cracks after the first hit
            cr.set_source_rgb(.08, .07, .08); cr.set_line_width(1.8); cr.move_to(x + w * .45, y + 1); cr.line_to(x + w * .38, y + h * .4); cr.line_to(x + w * .55, y + h * .6); cr.line_to(x + w * .48, y + h - 1); cr.stroke()
        if b["flash"] > 0: cr.move_to(*pts[0]); [cr.line_to(*p) for p in pts[1:]]; cr.close_path(); cr.set_source_rgba(1, 1, 1, .6 * b["flash"]); cr.fill()

class RocksGame(Gtk.Window):
    def __init__(self, on_event):
        css(); super().__init__(title="كسّر الصخور"); self.on_event = on_event; self.scores = load_scores()
        self.get_style_context().add_class("game-win"); self.set_keep_above(True); self.set_position(Gtk.WindowPosition.CENTER); self.set_resizable(False)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); outer.set_border_width(18); self.add(outer)
        top = Gtk.Box(spacing=14); outer.pack_start(top, False, False, 0)
        self.av = Gtk.DrawingArea(); self.av.set_size_request(74, 84); self.av.connect("draw", self.draw_avatar); top.pack_start(self.av, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); top.pack_start(col, True, True, 0)
        t = Gtk.Label(label="كسّر الصخور"); t.set_xalign(0); t.get_style_context().add_class("g-title"); col.pack_start(t, False, False, 0)
        pills = Gtk.Box(spacing=8); col.pack_start(pills, False, False, 0)
        self.p_score, self.p_level, self.p_lives, self.p_best = Gtk.Label(), Gtk.Label(), Gtk.Label(), Gtk.Label()
        for p in (self.p_score, self.p_level, self.p_lives, self.p_best): p.get_style_context().add_class("g-pill"); pills.pack_start(p, False, False, 0)
        self.p_best.get_style_context().add_class("g-best")
        self.board = RocksBoard(self.state); outer.pack_start(self.board, False, False, 0)
        hint = Gtk.Label(label="الماوس أو الأسهم لتحريك العارضة  •  Space للإطلاق والإيقاف  •  الجواهر بتدّيك قوة"); hint.get_style_context().add_class("home-sub"); outer.pack_start(hint, False, False, 0)
        bar = Gtk.Box(spacing=10); outer.pack_start(bar, False, False, 0)
        nb = Gtk.Button(label="من الأول"); nb.get_style_context().add_class("g-btn"); nb.set_can_focus(False); nb.connect("clicked", lambda *_: (self.board.new_game(), self.on_event("game_start", None)))
        cb = Gtk.Button(label="كفاية كده"); cb.get_style_context().add_class("g-ghost"); cb.set_can_focus(False); cb.connect("clicked", lambda *_: self.close())
        bar.pack_start(nb, False, False, 0); bar.pack_start(cb, False, False, 0)
        self.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.KEY_RELEASE_MASK)
        self.connect("key-press-event", self.key_down); self.connect("key-release-event", self.key_up); self.connect("focus-out-event", lambda *_: (self.board.state == "play") and self.board.toggle_pause())
        GLib.timeout_add(120, self.refresh); self.refresh(); self.show_all(); self.on_event("game_start", None)
    def key_down(self, w, e):
        n = Gdk.keyval_name(e.keyval)
        if n in ("space", "Up"):
            (self.board.toggle_pause() if self.board.state in ("play",) else self.board.action())
        elif n in ("p", "P", "Escape"): self.board.toggle_pause()
        else: self.board.keys.add(n)
        return True
    def key_up(self, w, e): self.board.keys.discard(Gdk.keyval_name(e.keyval)); return True
    def state(self, kind, b):
        if kind == "over":
            best = self.scores.get("rocks_best", 0); rec = b.score > best
            if rec: self.scores["rocks_best"] = b.score; save_scores(self.scores)
            self.on_event("game_end", dict(game="rocks", score=b.score, level=b.level, record=rec))
        self.refresh()
    def draw_avatar(self, w, cr):
        h = self.board.avatars.get(self.board.avatar) if hasattr(self, "board") else None
        if not h: return
        s = .22; cr.translate(37, 80 + math.sin(time.monotonic() * 3) * 2); cr.scale(s, s); cr.translate(-art.AX, -art.AY); h.render_document(cr, RECT)
    def refresh(self):
        if not hasattr(self, "board"): return True
        b = self.board
        self.p_score.set_text("النقاط: " + ui.ar(b.score)); self.p_level.set_text("المرحلة: " + ui.ar(b.level))
        self.p_lives.set_text("الأرواح: " + "♥" * b.lives); self.p_best.set_text("أحسن نتيجة: " + ui.ar(max(self.scores.get("rocks_best", 0), 0)))
        self.av.queue_draw(); return self.get_visible()


# =====================================================================================  RACING CAR
class RaceBoard(Gtk.DrawingArea):
    W, H = 480, 640
    RX0, RX1 = 60, 420
    PY = 500
    def __init__(self, on_state):
        super().__init__(); self.set_size_request(self.W, self.H); self.on_state = on_state
        self.add_events(Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON_PRESS_MASK)
        self.connect("draw", lambda w, cr: self.paint(cr)); self.connect("motion-notify-event", lambda w, e: setattr(self, "tx", e.x)); self.connect("button-press-event", self.press)
        self.avatars = {k: Rsvg.Handle.new_from_data(art.svg(m, f, 0, p).encode()) for k, (m, f, p) in AVATARS.items()}
        self.keys = set(); self.last = time.monotonic(); self.t = 0.0
        GLib.timeout_add(16, self.tick); self.new_game()
    def new_game(self):
        self.state = "ready"; self.px = self.tx = self.W / 2; self.speed = 280.0; self.dist = 0.0; self.coins = 0; self.lives = 3
        self.obs = []; self.items = []; self.parts = []; self.off = 0.0; self.spawn_t = 1.0; self.coin_t = 3.0; self.inv = 0.0; self.shake = 0.0
        self.side = [(side, y) for side in (0, 1) for y in range(-40, self.H + 160, 170)]
        self.side = [dict(side=s, y=y + (60 if s else 0), kind=random.choice(("palm", "palm", "bush"))) for s, y in self.side]
        self.avatar = "happy"; self.over_sent = False; self.on_state("new", self)
    def score(self): return int(self.dist) + self.coins * 25
    def press(self, w, e):
        self.tx = e.x
        if e.button == 1: self.action()
    def action(self):
        if self.state in ("ready", "paused"): self.state = "play"
        elif self.state == "over": self.new_game()
    def toggle_pause(self):
        if self.state == "play": self.state = "paused"
        elif self.state == "paused": self.state = "play"
    # ----- simulation
    def tick(self):
        now = time.monotonic(); dt = min(.05, now - self.last); self.last = now; self.t += dt
        if not self.get_mapped(): return True
        d = (1 if ({"Right", "d", "D"} & self.keys) else 0) - (1 if ({"Left", "a", "A"} & self.keys) else 0)
        lo, hi = self.RX0 + 28, self.RX1 - 28
        if self.state in ("ready", "play", "paused"):
            if d: self.px = self.tx = max(lo, min(hi, self.px + d * 380 * dt))                     # keyboard: calm 380 px/s
            else: self.px += max(-600 * dt, min(600 * dt, max(lo, min(hi, self.tx)) - self.px))     # mouse
        if self.state == "play": self.step(dt)
        else: self.off += 60 * dt if self.state == "ready" else 0
        for p in self.parts:
            p["x"] += p["vx"] * dt; p["y"] += p["vy"] * dt; p["vy"] += 500 * dt; p["age"] += dt
        self.parts = [p for p in self.parts if p["age"] < p["life"]]
        self.shake = max(0, self.shake - dt); self.inv = max(0, self.inv - dt)
        if self.avatar != "happy" and random.random() < .006: self.avatar = "happy"
        self.queue_draw(); return True
    def step(self, dt):
        self.speed = min(640, self.speed + 9 * dt); sp = self.speed
        self.off += sp * dt; self.dist += sp * dt / 40
        for s in self.side:
            s["y"] += sp * dt
            if s["y"] > self.H + 80: s["y"] -= self.H + 340; s["kind"] = random.choice(("palm", "palm", "bush"))
        # spawning
        self.spawn_t -= dt
        if self.spawn_t <= 0:
            self.spawn_t = max(.5, 1.25 - sp / 800) * random.uniform(.8, 1.25)
            kind = random.choices(("car", "rock", "cone"), (6, 2, 2))[0]
            w, h = {"car": (40, 70), "rock": (38, 30), "cone": (22, 26)}[kind]
            x = random.uniform(self.RX0 + 14 + w / 2, self.RX1 - 14 - w / 2)
            if not any(abs(o["x"] - x) < 70 and o["y"] < 60 for o in self.obs):
                self.obs.append(dict(kind=kind, x=x, y=-h, w=w, h=h, v=(random.uniform(.35, .6) if kind == "car" else 0), col=random.choice(((.25, .5, .9), (.2, .75, .45), (.85, .35, .75), (.95, .55, .15), (.9, .9, .95)))))
        self.coin_t -= dt
        if self.coin_t <= 0:
            self.coin_t = random.uniform(2.5, 5); x = random.uniform(self.RX0 + 40, self.RX1 - 40)
            for i in range(3): self.items.append(dict(x=x, y=-20 - i * 46))
        for o in self.obs: o["y"] += sp * (1 - o["v"]) * dt
        for it in self.items: it["y"] += sp * dt
        cars = [o for o in self.obs if o["kind"] == "car"]       # a rock never sits on top of a slower car
        self.obs = [o for o in self.obs if o["kind"] == "car" or not any(abs(o["x"] - c["x"]) < (o["w"] + c["w"]) / 2 and abs(o["y"] - c["y"]) < (o["h"] + c["h"]) / 2 for c in cars)]
        self.obs = [o for o in self.obs if o["y"] < self.H + 90]; self.items = [i for i in self.items if i["y"] < self.H + 30]
        # collisions
        pw, ph = 40, 70; py = self.PY
        for it in list(self.items):
            if abs(it["x"] - self.px) < pw / 2 + 10 and abs(it["y"] - py) < ph / 2 + 10:
                self.items.remove(it); self.coins += 1; self.avatar = "joy"; self.on_state("score", self)
                for _ in range(6): self.parts.append(dict(x=it["x"], y=it["y"], vx=random.uniform(-90, 90), vy=random.uniform(-160, -40), age=0, life=.6, c=(1, .85, .25), sz=4))
        if self.inv <= 0:
            for o in self.obs:
                if abs(o["x"] - self.px) < (pw + o["w"]) / 2 - 6 and abs(o["y"] - py) < (ph + o["h"]) / 2 - 6:
                    self.crash(o); break
        self.on_state("score", self)
    def crash(self, o):
        self.lives -= 1; self.inv = 1.8; self.shake = .35; self.speed = max(280, self.speed * .6); self.avatar = "sad"
        if o in self.obs: self.obs.remove(o)
        for _ in range(26): self.parts.append(dict(x=self.px, y=self.PY - 20, vx=random.uniform(-220, 220), vy=random.uniform(-260, 60), age=0, life=random.uniform(.5, 1.0), c=random.choice(((1, .6, .15), (1, .85, .3), (.6, .6, .65))), sz=random.uniform(3, 7)))
        if self.lives <= 0:
            self.state = "over"
            if not self.over_sent: self.over_sent = True; self.on_state("over", self)
    # ----- drawing
    @staticmethod
    def rr(cr, x, y, w, h, r):
        cr.new_sub_path(); cr.arc(x + w - r, y + r, r, -math.pi / 2, 0); cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2); cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi); cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); cr.close_path()
    def car(self, cr, x, y, w, h, col, player=False):
        cr.save(); cr.translate(x - w / 2, y - h / 2)
        for wx in (-4, w - 4):
            for wy in (8, h - 24): self.rr(cr, wx, wy, 8, 18, 3); cr.set_source_rgb(.1, .1, .12); cr.fill()
        cr.save(); cr.translate(2, 3); self.rr(cr, 0, 0, w, h, 11); cr.set_source_rgba(0, 0, 0, .3); cr.fill(); cr.restore()
        g = cairo.LinearGradient(0, 0, w, 0); g.add_color_stop_rgb(0, *[max(0, c - .12) for c in col]); g.add_color_stop_rgb(.5, *[min(1, c + .1) for c in col]); g.add_color_stop_rgb(1, *[max(0, c - .12) for c in col])
        self.rr(cr, 0, 0, w, h, 11); cr.set_source(g); cr.fill_preserve(); cr.set_source_rgb(.13, .13, .17); cr.set_line_width(2); cr.stroke()
        self.rr(cr, 5, h * .24, w - 10, h * .2, 5); cr.set_source_rgba(.55, .8, .95, .95); cr.fill()      # windshield
        self.rr(cr, 6, h * .62, w - 12, h * .13, 4); cr.set_source_rgba(.4, .65, .8, .9); cr.fill()        # rear window
        for hx in (5, w - 5): cr.set_source_rgb(1, .95, .6); cr.arc(hx, 5, 3, 0, math.tau); cr.fill()      # head lights
        if player:
            cr.set_source_rgb(1, 1, 1); self.rr(cr, w / 2 - 9, h * .44, 18, 16, 4); cr.fill_preserve(); cr.set_source_rgb(.13, .13, .17); cr.set_line_width(1.6); cr.stroke()
            cr.set_source_rgb(.09, .2, .25); self.rr(cr, w / 2 - 6.5, h * .44 + 3.5, 13, 8, 2.5); cr.fill()
            for ex in (w / 2 - 3, w / 2 + 3): cr.set_source_rgb(.37, .94, 1); cr.arc(ex, h * .44 + 7.5, 1.7, 0, math.tau); cr.fill()
            cr.set_source_rgb(.37, .37, .42); cr.move_to(w / 2, h * .44); cr.line_to(w / 2, h * .44 - 6); cr.set_line_width(1.5); cr.stroke(); cr.set_source_rgb(1, .4, .4); cr.arc(w / 2, h * .44 - 7, 2, 0, math.tau); cr.fill()
        cr.restore()
    def paint(self, cr):
        W, H = self.W, self.H
        cr.save()
        if self.shake > 0: cr.translate(random.uniform(-5, 5) * self.shake / .35, random.uniform(-4, 4) * self.shake / .35)
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, .22, .56, .3); g.add_color_stop_rgb(1, .27, .62, .33); cr.set_source(g); cr.paint()
        cr.set_source_rgb(.23, .25, .3); cr.rectangle(self.RX0, 0, self.RX1 - self.RX0, H); cr.fill()
        for k in range(-1, H // 40 + 2):          # curbs
            y = (k * 40 + self.off % 40); cr.set_source_rgb(*((.95, .95, .95) if k % 2 else (.85, .2, .2)))
            cr.rectangle(self.RX0 - 8, y, 8, 40); cr.rectangle(self.RX1, y, 8, 40); cr.fill()
        cr.set_source_rgba(1, 1, 1, .8)
        for lx in (self.RX0 + (self.RX1 - self.RX0) / 3, self.RX0 + 2 * (self.RX1 - self.RX0) / 3):
            for k in range(-1, H // 60 + 2): cr.rectangle(lx - 2, k * 60 + self.off % 60, 4, 30)
        cr.fill()
        for s in self.side:
            x = 28 if s["side"] == 0 else W - 28; y = s["y"]
            if s["kind"] == "palm":
                cr.set_source_rgb(.45, .3, .15); cr.move_to(x - 3, y + 18); cr.curve_to(x - 4, y + 4, x + 3, y - 4, x + 2, y - 14); cr.set_line_width(6); cr.stroke()
                for a in range(7):
                    ang = a * math.tau / 7 + .3; cr.set_source_rgb(.18, .6 + .05 * (a % 2), .25)
                    cr.move_to(x + 2, y - 14); cr.curve_to(x + 2 + math.cos(ang) * 12, y - 14 + math.sin(ang) * 12 - 8, x + 2 + math.cos(ang) * 22, y - 14 + math.sin(ang) * 14, x + 2 + math.cos(ang) * 28, y - 14 + math.sin(ang) * 20 + 4)
                    cr.set_line_width(5); cr.set_line_cap(1); cr.stroke()
            else:
                for dx, dy, r in ((-8, 4, 10), (6, 2, 11), (0, -6, 10)): cr.set_source_rgb(.16, .5, .24); cr.arc(x + dx, y + dy, r, 0, math.tau); cr.fill()
        for it in self.items:
            cr.set_source_rgba(1, .85, .2, .3); cr.arc(it["x"], it["y"], 17, 0, math.tau); cr.fill()
            cr.set_source_rgb(1, .8, .15); cr.arc(it["x"], it["y"], 11, 0, math.tau); cr.fill_preserve(); cr.set_source_rgb(.75, .5, .05); cr.set_line_width(2); cr.stroke()
            cr.set_source_rgb(1, .95, .6); cr.arc(it["x"] - 3, it["y"] - 3, 3, 0, math.tau); cr.fill()
        for o in self.obs:
            if o["kind"] == "car": self.car(cr, o["x"], o["y"], o["w"], o["h"], o["col"])
            elif o["kind"] == "rock":
                cr.move_to(o["x"] - 19, o["y"] + 10); cr.line_to(o["x"] - 13, o["y"] - 10); cr.line_to(o["x"] + 4, o["y"] - 15); cr.line_to(o["x"] + 19, o["y"] - 2); cr.line_to(o["x"] + 14, o["y"] + 13); cr.close_path()
                cr.set_source_rgb(.55, .5, .46); cr.fill_preserve(); cr.set_source_rgb(.13, .12, .13); cr.set_line_width(2); cr.stroke()
            else:
                cr.move_to(o["x"] - 11, o["y"] + 13); cr.line_to(o["x"] - 5, o["y"] - 13); cr.line_to(o["x"] + 5, o["y"] - 13); cr.line_to(o["x"] + 11, o["y"] + 13); cr.close_path()
                cr.set_source_rgb(1, .5, .1); cr.fill_preserve(); cr.set_source_rgb(.13, .12, .13); cr.set_line_width(2); cr.stroke(); cr.set_source_rgb(1, 1, 1); cr.rectangle(o["x"] - 7, o["y"] - 2, 14, 5); cr.fill()
        if not (self.inv > 0 and int(self.t * 14) % 2 == 0): self.car(cr, self.px, self.PY, 40, 70, (1, .8, .2), player=True)
        for p in self.parts:
            a = 1 - p["age"] / p["life"]; cr.set_source_rgba(*p["c"], a); cr.rectangle(p["x"], p["y"], p["sz"], p["sz"]); cr.fill()
        cr.restore()
        def big(txt, size, y, col=(1, 1, 1)):
            lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold %d" % size)); lay.set_text(txt, -1)
            tw, th = lay.get_pixel_size(); cr.set_source_rgba(0, 0, 0, .45); cr.move_to((W - tw) / 2 + 2, y + 2); PangoCairo.show_layout(cr, lay); cr.set_source_rgb(*col); cr.move_to((W - tw) / 2, y); PangoCairo.show_layout(cr, lay)
        if self.state == "ready": big("جاهز للسباق؟", 28, 200, (1, .85, .3)); big("دوس أو Space وابدأ", 15, 250); big("اتفادى العربيات والصخور وجمّع العملات", 13, 285, (.9, .95, 1))
        elif self.state == "paused": cr.set_source_rgba(.05, .06, .15, .55); cr.paint(); big("واقف شوية", 34, 250, (1, .85, .3)); big("دوس أو Space عشان تكمّل", 15, 300)
        elif self.state == "over":
            cr.set_source_rgba(.05, .06, .15, .75); cr.paint(); big("العربية باظت!", 36, 200, (1, .55, .45))
            big("النقاط: %s   —   المسافة: %s متر" % (ui.ar(self.score()), ui.ar(int(self.dist))), 16, 262); big("دوس عشان تسوق من الأول", 14, 306, (.85, .92, 1))

class RaceGame(Gtk.Window):
    def __init__(self, on_event):
        css(); super().__init__(title="عربية السباق"); self.on_event = on_event; self.scores = load_scores()
        self.get_style_context().add_class("game-win"); self.set_keep_above(True); self.set_position(Gtk.WindowPosition.CENTER); self.set_resizable(False)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); outer.set_border_width(18); self.add(outer)
        top = Gtk.Box(spacing=14); outer.pack_start(top, False, False, 0)
        self.av = Gtk.DrawingArea(); self.av.set_size_request(74, 84); self.av.connect("draw", self.draw_avatar); top.pack_start(self.av, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); top.pack_start(col, True, True, 0)
        t = Gtk.Label(label="عربية السباق"); t.set_xalign(0); t.get_style_context().add_class("g-title"); col.pack_start(t, False, False, 0)
        pills = Gtk.Box(spacing=8); col.pack_start(pills, False, False, 0)
        self.p_score, self.p_dist, self.p_lives, self.p_best = Gtk.Label(), Gtk.Label(), Gtk.Label(), Gtk.Label()
        for p in (self.p_score, self.p_dist, self.p_lives, self.p_best): p.get_style_context().add_class("g-pill"); pills.pack_start(p, False, False, 0)
        self.p_best.get_style_context().add_class("g-best")
        self.board = RaceBoard(self.state); outer.pack_start(self.board, False, False, 0)
        hint = Gtk.Label(label="الأسهم (أو الماوس) لليمين والشمال  •  Space للبداية والإيقاف"); hint.get_style_context().add_class("home-sub"); outer.pack_start(hint, False, False, 0)
        bar = Gtk.Box(spacing=10); outer.pack_start(bar, False, False, 0)
        nb = Gtk.Button(label="من الأول"); nb.get_style_context().add_class("g-btn"); nb.set_can_focus(False); nb.connect("clicked", lambda *_: (self.board.new_game(), self.on_event("game_start", None)))
        cb = Gtk.Button(label="كفاية كده"); cb.get_style_context().add_class("g-ghost"); cb.set_can_focus(False); cb.connect("clicked", lambda *_: self.close())
        bar.pack_start(nb, False, False, 0); bar.pack_start(cb, False, False, 0)
        self.add_events(Gdk.EventMask.KEY_PRESS_MASK | Gdk.EventMask.KEY_RELEASE_MASK)
        self.connect("key-press-event", self.key_down); self.connect("key-release-event", self.key_up)
        self.connect("focus-out-event", lambda *_: (self.board.state == "play") and self.board.toggle_pause())
        GLib.timeout_add(120, self.refresh); self.refresh(); self.show_all(); self.on_event("game_start", None)
    def key_down(self, w, e):
        n = Gdk.keyval_name(e.keyval)
        if n in ("space", "Up"): (self.board.toggle_pause() if self.board.state == "play" else self.board.action())
        elif n in ("p", "P", "Escape"): self.board.toggle_pause()
        else: self.board.keys.add(n)
        return True
    def key_up(self, w, e): self.board.keys.discard(Gdk.keyval_name(e.keyval)); return True
    def state(self, kind, b):
        if kind == "over":
            sc = b.score(); best = self.scores.get("race_best", 0); rec = sc > best
            if rec: self.scores["race_best"] = sc; save_scores(self.scores)
            self.on_event("game_end", dict(game="race", score=sc, level=1 + sc // 400, record=rec))
    draw_avatar = RocksGame.draw_avatar
    def refresh(self):
        if not hasattr(self, "board"): return True
        b = self.board
        self.p_score.set_text("النقاط: " + ui.ar(b.score())); self.p_dist.set_text("المسافة: " + ui.ar(int(b.dist)) + " م")
        self.p_lives.set_text("الأرواح: " + "♥" * max(b.lives, 0)); self.p_best.set_text("أحسن نتيجة: " + ui.ar(self.scores.get("race_best", 0)))
        self.av.queue_draw(); return self.get_visible()
