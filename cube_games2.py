# -*- coding: utf-8 -*-
"""More games: X-O against Cube, rock-paper-scissors, guess the number, snake, whack-a-Cube."""
import math, time, random
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Rsvg", "2.0")
from gi.repository import Gtk, Gdk, GLib, Rsvg, Pango, PangoCairo
import cairo
import cube_art as art
import cube_ui as ui
from cube_games import css, load_scores, save_scores, RECT

_FACES = {"happy": ("w", "happy", "wave"), "think": ("w", "think", "idle"), "joy": ("g", "joy", "up"), "sad": ("y", "sad", "idle"), "oh": ("w", "oh", "out")}
def text(cr, s, x, y, size, rgba=(1, 1, 1, 1), width=None):
    """Arabic-safe text (cairo's toy text API has no Arabic shaping). x,y = top-left, or the top of a centred box if width is given."""
    lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold %d" % size)); lay.set_text(s, -1)
    w = lay.get_pixel_size()[0]; cr.set_source_rgba(*rgba); cr.move_to(x + ((width - w) / 2 if width else 0), y); PangoCairo.show_layout(cr, lay)
_cache = {}
def face(name):
    if name not in _cache: m, k, p = _FACES[name]; _cache[name] = Rsvg.Handle.new_from_data(art.svg(m, k, 0, p).encode())
    return _cache[name]

class Shell(Gtk.Window):
    """Common frame: Cube's face + title + score pills on top, the game in the middle, buttons at the bottom."""
    def __init__(self, title, on_event, pills=(), restart="من الأول"):
        css(); super().__init__(title=title); self.on_event = on_event; self.scores = load_scores(); self.mood = "happy"
        self.get_style_context().add_class("game-win"); self.set_keep_above(True); self.set_position(Gtk.WindowPosition.CENTER); self.set_resizable(False)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12); outer.set_border_width(18); self.add(outer)
        top = Gtk.Box(spacing=14); outer.pack_start(top, False, False, 0)
        self.av = Gtk.DrawingArea(); self.av.set_size_request(74, 84); self.av.connect("draw", self.draw_avatar); top.pack_start(self.av, False, False, 0)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8); top.pack_start(col, True, True, 0)
        t = Gtk.Label(label=title); t.set_xalign(0); t.get_style_context().add_class("g-title"); col.pack_start(t, False, False, 0)
        pb = Gtk.Box(spacing=8); col.pack_start(pb, False, False, 0); self.pills = {}
        for k in pills:
            p = Gtk.Label(); p.get_style_context().add_class("g-pill"); pb.pack_start(p, False, False, 0); self.pills[k] = p
        self.area = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); outer.pack_start(self.area, False, False, 0)
        self.hint = Gtk.Label(); self.hint.get_style_context().add_class("home-sub"); self.hint.set_line_wrap(True); outer.pack_start(self.hint, False, False, 0)
        bar = Gtk.Box(spacing=10); outer.pack_start(bar, False, False, 0)
        nb = Gtk.Button(label=restart); nb.get_style_context().add_class("g-btn"); nb.set_can_focus(False); nb.connect("clicked", lambda *_: self.restart()); bar.pack_start(nb, False, False, 0)
        cb = Gtk.Button(label="كفاية كده"); cb.get_style_context().add_class("g-ghost"); cb.set_can_focus(False); cb.connect("clicked", lambda *_: self.close()); bar.pack_start(cb, False, False, 0)
        GLib.timeout_add(100, lambda: (self.av.queue_draw(), self.get_visible())[1])
    def draw_avatar(self, w, cr):
        cr.translate(37, 80 + math.sin(time.monotonic() * 3) * 2); cr.scale(.22, .22); cr.translate(-art.AX, -art.AY); face(self.mood).render_document(cr, RECT)
    def pill(self, k, text): self.pills[k].set_text(text)
    def begin(self): self.show_all(); self.on_event("game_start", None)
    def restart(self): pass
    def finish_round(self, result): self.on_event("game_win", dict(result=result))
    def save(self, key, val): self.scores[key] = val; save_scores(self.scores)

# =====================================================================================  X-O
LINES3 = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]
def winner(b):
    for a, c, d in LINES3:
        if b[a] and b[a] == b[c] == b[d]: return b[a], (a, c, d)
    return (None, None)
def minimax(b, me, turn):
    w, _ = winner(b)
    if w: return (1 if w == me else -1), None
    free = [i for i, v in enumerate(b) if not v]
    if not free: return 0, None
    best, move = (-2 if turn == me else 2), None
    for i in free:
        b[i] = turn; s, _ = minimax(b, me, "X" if turn == "O" else "O"); b[i] = ""
        if (turn == me and s > best) or (turn != me and s < best): best, move = s, i
    return best, move

class XO(Shell):
    S = 330
    def __init__(self, on_event):
        super().__init__("إكس أو", on_event, ("you", "cube", "draw"), "جولة جديدة")
        self.tally = dict(you=self.scores.get("xo_you", 0), cube=self.scores.get("xo_cube", 0), draw=self.scores.get("xo_draw", 0)); self.first = "you"
        self.da = Gtk.DrawingArea(); self.da.set_size_request(self.S, self.S); self.da.set_halign(Gtk.Align.CENTER)
        self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK); self.da.connect("draw", self.draw); self.da.connect("button-press-event", self.click); self.area.pack_start(self.da, False, False, 0)
        self.restart(); self.begin()
    def restart(self):
        self.b = [""] * 9; self.over = False; self.line = None; self.mood = "happy"; self.turn = self.first
        self.first = "cube" if self.first == "you" else "you"
        self.hint.set_text("إنت X وأنا O. دوس على أي مربع." if self.turn == "you" else "أنا هبدأ!"); self.refresh(); self.da.queue_draw()
        if self.turn == "cube": GLib.timeout_add(700, self.cube_move)
    def refresh(self):
        self.pill("you", "إنت: " + ui.ar(self.tally["you"])); self.pill("cube", (ui.CUBE + ": ") + ui.ar(self.tally["cube"])); self.pill("draw", "تعادل: " + ui.ar(self.tally["draw"]))
    def click(self, w, e):
        if self.over or self.turn != "you": return
        i = int(e.y // (self.S / 3)) * 3 + int(e.x // (self.S / 3))
        if 0 <= i < 9 and not self.b[i]: self.b[i] = "X"; self.after("you")
    def cube_move(self):
        if self.over: return False
        self.mood = "think"; free = [i for i, v in enumerate(self.b) if not v]
        _s, m = minimax(self.b[:], "O", "O")
        if random.random() < .22 or m is None: m = random.choice(free)       # sometimes he slips, so you can win
        self.b[m] = "O"; self.after("cube"); return False
    def after(self, who):
        w, line = winner(self.b); self.da.queue_draw()
        if w: self.over = True; self.line = line; res = "you" if w == "X" else "cube"
        elif all(self.b): self.over = True; res = "draw"
        else:
            self.turn = "cube" if who == "you" else "you"; self.mood = "think" if self.turn == "cube" else "happy"
            if self.turn == "cube": GLib.timeout_add(600, self.cube_move)
            return
        self.tally[res] += 1; self.save("xo_" + res, self.tally[res]); self.refresh()
        self.mood = {"you": "sad", "cube": "joy", "draw": "oh"}[res]; self.hint.set_text({"you": "كسبت! برافو عليك.", "cube": "أنا كسبت! جولة تانية؟", "draw": "تعادل.. إحنا ندّين لبعض."}[res])
        self.finish_round(res)
    def draw(self, w, cr):
        S = self.S; c = S / 3; cr.set_source_rgba(1, 1, 1, .07); cr.rectangle(0, 0, S, S); cr.fill(); cr.set_line_width(5); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgba(1, 1, 1, .3)
        for k in (1, 2): cr.move_to(k * c, 12); cr.line_to(k * c, S - 12); cr.move_to(12, k * c); cr.line_to(S - 12, k * c)
        cr.stroke(); cr.set_line_width(11)
        for i, v in enumerate(self.b):
            x, y = (i % 3) * c + c / 2, (i // 3) * c + c / 2; hot = self.line and i in self.line
            if v == "X": cr.set_source_rgb(1, .8, .2) if not hot else cr.set_source_rgb(1, .95, .5); d = c * .26; cr.move_to(x - d, y - d); cr.line_to(x + d, y + d); cr.move_to(x + d, y - d); cr.line_to(x - d, y + d); cr.stroke()
            elif v == "O": cr.set_source_rgb(.3, .85, .95) if not hot else cr.set_source_rgb(.6, 1, 1); cr.arc(x, y, c * .27, 0, math.tau); cr.stroke()

# =====================================================================================  ROCK PAPER SCISSORS
def draw_rps(cr, kind, s):
    cr.save(); cr.translate(s / 2, s / 2); cr.set_line_cap(cairo.LINE_CAP_ROUND)
    if kind == "rock":
        cr.set_source_rgb(.62, .64, .7); cr.arc(0, 0, s * .32, 0, math.tau); cr.fill(); cr.set_source_rgba(1, 1, 1, .35); cr.arc(-s * .1, -s * .1, s * .09, 0, math.tau); cr.fill()
    elif kind == "paper":
        cr.set_source_rgb(.98, .98, 1); cr.rectangle(-s * .26, -s * .32, s * .52, s * .64); cr.fill(); cr.set_source_rgba(.3, .4, .7, .5); cr.set_line_width(2)
        for k in range(4): cr.move_to(-s * .17, -s * .18 + k * s * .12); cr.line_to(s * .17, -s * .18 + k * s * .12)
        cr.stroke()
    else:
        cr.set_line_width(s * .07)
        for sg in (-1, 1): cr.set_source_rgb(.85, .86, .92); cr.move_to(sg * s * .26, -s * .34); cr.line_to(-sg * s * .06, s * .08); cr.stroke()
        cr.set_source_rgb(1, .45, .4)
        for sg in (-1, 1): cr.arc(sg * s * .13, s * .24, s * .1, 0, math.tau); cr.stroke()
    cr.restore()
NAMES = dict(rock="حجر", paper="ورقة", scissors="مقص"); BEATS = dict(rock="scissors", paper="rock", scissors="paper")

class RPS(Shell):
    GOAL = 5
    def __init__(self, on_event):
        super().__init__("حجر ورقة مقص", on_event, ("you", "cube", "total"), "من الأول")
        self.last = None; self.reveal = None
        self.show_da = Gtk.DrawingArea(); self.show_da.set_size_request(380, 130); self.show_da.connect("draw", self.draw_show); self.area.pack_start(self.show_da, False, False, 0)
        row = Gtk.Box(spacing=12); row.set_halign(Gtk.Align.CENTER); self.area.pack_start(row, False, False, 0)
        for k in ("rock", "paper", "scissors"):
            b = Gtk.Button(); b.get_style_context().add_class("g-ghost"); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            da = Gtk.DrawingArea(); da.set_size_request(70, 70); da.connect("draw", lambda w, cr, kk=k: draw_rps(cr, kk, 70)); v.pack_start(da, False, False, 0); v.pack_start(Gtk.Label(label=NAMES[k]), False, False, 0); b.add(v)
            b.connect("clicked", lambda _w, kk=k: self.play(kk)); row.pack_start(b, False, False, 0)
        self.restart(); self.begin()
    def restart(self):
        self.sc = dict(you=0, cube=0); self.reveal = None; self.locked = False; self.mood = "happy"; self.hint.set_text("الأول اللي يوصل لـ %s يكسب. اختار!" % ui.ar(self.GOAL)); self.refresh(); self.show_da.queue_draw()
    def refresh(self):
        self.pill("you", "إنت: " + ui.ar(self.sc["you"])); self.pill("cube", (ui.CUBE + ": ") + ui.ar(self.sc["cube"]))
        self.pill("total", ("الحساب الكلي  إنت %s : %s %s" % (ui.ar(self.scores.get("rps_you", 0)), ui.CUBE, ui.ar(self.scores.get("rps_cube", 0)))))
    def play(self, mine):
        if self.locked or max(self.sc.values()) >= self.GOAL: return
        self.locked = True; self.mood = "think"; self.reveal = (mine, None); self.show_da.queue_draw(); self.hint.set_text("استنى.. بفكّر..")
        GLib.timeout_add(700, lambda: (self.resolve(mine), False)[1])
    def resolve(self, mine):
        # he avoids repeating himself a little, which makes him feel less robotic
        opts = [k for k in NAMES if k != self.last] if random.random() < .35 and self.last else list(NAMES); his = random.choice(opts); self.last = his
        self.reveal = (mine, his)
        if mine == his: txt = "تعادل!"; self.mood = "oh"
        elif BEATS[mine] == his: self.sc["you"] += 1; txt = "%s بتكسب %s.. نقطة ليك!" % (NAMES[mine], NAMES[his]); self.mood = "sad"
        else: self.sc["cube"] += 1; txt = "%s بتكسب %s.. نقطة ليا!" % (NAMES[his], NAMES[mine]); self.mood = "joy"
        self.hint.set_text(txt); self.refresh(); self.show_da.queue_draw(); self.locked = False
        if max(self.sc.values()) >= self.GOAL:
            res = "you" if self.sc["you"] > self.sc["cube"] else "cube"; self.save("rps_" + res, self.scores.get("rps_" + res, 0) + 1); self.refresh()
            self.hint.set_text(("كسبت الماتش! " if res == "you" else "أنا كسبت الماتش! ") + "دوس «من الأول» لو عايز تلعب تاني."); self.finish_round(res)
    def draw_show(self, w, cr):
        if not self.reveal: return
        for side, kind in ((0, self.reveal[0]), (1, self.reveal[1])):
            x = 40 if side == 0 else 230
            cr.set_source_rgba(1, 1, 1, .07); cr.rectangle(x - 10, 5, 130, 120); cr.fill()
            if kind: cr.save(); cr.translate(x, 10); draw_rps(cr, kind, 110); cr.restore()
            else: text(cr, "؟", x, 25, 44, (1, 1, 1, .5), 110)
        text(cr, "إنت", 30, 104, 11, (1, 1, 1, .7), 110); text(cr, ui.CUBE, 220, 104, 11, (1, 1, 1, .7), 110)

# =====================================================================================  GUESS THE NUMBER
class Guess(Shell):
    def __init__(self, on_event):
        super().__init__("خمّن الرقم", on_event, ("tries", "best"), "رقم جديد")
        row = Gtk.Box(spacing=8); self.area.pack_start(row, False, False, 0)
        self.entry = Gtk.Entry(); self.entry.get_style_context().add_class("cmd-entry"); self.entry.set_width_chars(10); self.entry.set_input_purpose(Gtk.InputPurpose.DIGITS)
        self.entry.set_placeholder_text("اكتب رقم من ١ لـ ١٠٠"); self.entry.connect("activate", self.try_it)
        go = Gtk.Button(label="خمّن"); go.get_style_context().add_class("cmd-go"); go.connect("clicked", self.try_it); row.pack_start(self.entry, True, True, 0); row.pack_start(go, False, False, 0)
        self.log = Gtk.Label(); self.log.set_xalign(0); self.log.set_line_wrap(True); self.log.get_style_context().add_class("home-sub"); self.area.pack_start(self.log, False, False, 0)
        self.restart(); self.begin(); self.entry.grab_focus()
    def restart(self):
        self.n = random.randint(1, 100); self.tries = 0; self.lo, self.hi = 1, 100; self.done = False; self.mood = "think"; self.log.set_text("")
        self.hint.set_text("فكّرت في رقم من ١ لـ ١٠٠.. هتعرفه في كام محاولة؟"); self.refresh(); self.entry.set_text(""); self.entry.grab_focus()
    def refresh(self):
        b = self.scores.get("guess_best"); self.pill("tries", "المحاولات: " + ui.ar(self.tries)); self.pill("best", "أحسن نتيجة: " + (ui.ar(b) if b else "—"))
    def try_it(self, *_):
        if self.done: return
        try: g = int(self.entry.get_text().strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")))
        except ValueError: self.hint.set_text("اكتب رقم بس يا باشا."); return
        if not 1 <= g <= 100: self.hint.set_text("من ١ لـ ١٠٠ بس!"); return
        self.tries += 1; self.entry.set_text("")
        if g == self.n:
            self.done = True; self.mood = "sad"; self.hint.set_text("برافووو! الرقم %s وجبته في %s محاولة." % (ui.ar(self.n), ui.ar(self.tries)))
            b = self.scores.get("guess_best")
            if not b or self.tries < b: self.save("guess_best", self.tries); self.hint.set_text(self.hint.get_text() + " ورقم قياسي جديد!")
            self.finish_round("you")
        else:
            up = g < self.n; self.lo, self.hi = (max(self.lo, g + 1), self.hi) if up else (self.lo, min(self.hi, g - 1))
            gap = abs(g - self.n); warm = "سخن أوي! 🔥".replace(" 🔥", "") if gap <= 5 else "قرّبت" if gap <= 15 else "لسه بعيد" if gap <= 35 else "برّد.. بعيد أوي"
            self.mood = "oh" if gap <= 5 else "think"
            self.hint.set_text(("أكبر من كده ↑" if up else "أصغر من كده ↓") + "  —  " + warm)
            self.log.set_text("المدى دلوقتي: من %s لـ %s" % (ui.ar(self.lo), ui.ar(self.hi)))
        self.refresh()

# =====================================================================================  SNAKE
class Snake(Shell):
    N, CELL = 20, 24
    def __init__(self, on_event):
        super().__init__("الثعبان", on_event, ("score", "best"), "من الأول")
        S = self.N * self.CELL; self.da = Gtk.DrawingArea(); self.da.set_size_request(S, S); self.da.set_halign(Gtk.Align.CENTER); self.da.connect("draw", self.draw); self.area.pack_start(self.da, False, False, 0)
        self.hint.set_text("الأسهم أو WASD للتحكم  •  Space للإيقاف والبداية"); self.connect("key-press-event", self.key); self.connect("focus-out-event", lambda *_: self.pause(True))
        self.tid = 0; self.restart(); self.begin()
    def restart(self):
        n = self.N; self.snake = [(n // 2 - i, n // 2) for i in range(3)]; self.dir = (1, 0); self.next_dir = (1, 0); self.score = 0; self.state = "ready"; self.mood = "happy"
        self.food = self.place(); self.delay = 140; self.refresh(); self.da.queue_draw()
        if self.tid: GLib.source_remove(self.tid); self.tid = 0
    def place(self):
        free = [(x, y) for x in range(self.N) for y in range(self.N) if (x, y) not in self.snake]; return random.choice(free)
    def refresh(self): self.pill("score", "النقاط: " + ui.ar(self.score)); self.pill("best", "أحسن نتيجة: " + ui.ar(self.scores.get("snake_best", 0)))
    def key(self, w, e):
        n = Gdk.keyval_name(e.keyval); m = {"Up": (0, -1), "w": (0, -1), "W": (0, -1), "Down": (0, 1), "s": (0, 1), "S": (0, 1), "Left": (-1, 0), "a": (-1, 0), "A": (-1, 0), "Right": (1, 0), "d": (1, 0), "D": (1, 0)}
        if n == "space": self.pause(self.state == "play") if self.state != "over" else self.restart(); return True
        if n in m:
            d = m[n]
            if (d[0] + self.dir[0], d[1] + self.dir[1]) != (0, 0): self.next_dir = d
            if self.state == "ready": self.start()
            return True
        return False
    def start(self):
        self.state = "play"; self.tid = GLib.timeout_add(self.delay, self.step)
    def pause(self, on):
        if self.state == "play" and on:
            self.state = "pause"
            if self.tid: GLib.source_remove(self.tid); self.tid = 0
        elif self.state in ("pause", "ready") and not on: self.start()
        self.da.queue_draw()
    def step(self):
        self.dir = self.next_dir; hx, hy = self.snake[0]; nx, ny = hx + self.dir[0], hy + self.dir[1]
        if not (0 <= nx < self.N and 0 <= ny < self.N) or (nx, ny) in self.snake[:-1]: return self.die()
        self.snake.insert(0, (nx, ny))
        if (nx, ny) == self.food:
            self.score += 10; self.food = self.place(); self.delay = max(60, self.delay - 4); self.mood = "joy"; self.refresh()
            self.tid = GLib.timeout_add(self.delay, self.step); self.da.queue_draw(); return False
        self.snake.pop(); self.da.queue_draw(); return True
    def die(self):
        self.state = "over"; self.tid = 0; self.mood = "sad"; rec = self.score > self.scores.get("snake_best", 0)
        if rec: self.save("snake_best", self.score)
        self.refresh(); self.hint.set_text("خلصت! نقاطك %s%s. دوس Space للعب تاني." % (ui.ar(self.score), " — رقم قياسي جديد!" if rec else "")); self.da.queue_draw()
        self.on_event("game_end", dict(game="snake", score=self.score, level=1 + self.score // 100, record=rec)); return False
    def draw(self, w, cr):
        C, N = self.CELL, self.N; cr.set_source_rgb(.07, .1, .2); cr.rectangle(0, 0, N * C, N * C); cr.fill()
        cr.set_source_rgba(1, 1, 1, .035)
        for i in range(N):
            for j in range(N):
                if (i + j) % 2: cr.rectangle(i * C, j * C, C, C)
        cr.fill()
        fx, fy = self.food; cr.set_source_rgb(.95, .25, .3); cr.arc(fx * C + C / 2, fy * C + C / 2 + 1, C * .38, 0, math.tau); cr.fill(); cr.set_source_rgb(.3, .75, .3); cr.rectangle(fx * C + C / 2 - 1, fy * C + 2, 3, 6); cr.fill()
        for i, (x, y) in enumerate(self.snake):
            t = 1 - i / max(1, len(self.snake)); cr.set_source_rgb(.3 + .1 * t, .7 + .25 * t, .5)
            r = 6 if i else 9; cr.new_sub_path(); cr.arc(x * C + C / 2, y * C + C / 2, C / 2 - 1.5, 0, math.tau); cr.fill()
        hx, hy = self.snake[0]; cr.set_source_rgb(1, 1, 1)
        for s in (-1, 1): cr.arc(hx * C + C / 2 + self.dir[1] * s * 5 + self.dir[0] * 3, hy * C + C / 2 - self.dir[0] * s * 5 + self.dir[1] * 3, 3, 0, math.tau); cr.fill()
        if self.state in ("ready", "pause", "over"):
            cr.set_source_rgba(0, 0, 0, .5); cr.rectangle(0, 0, N * C, N * C); cr.fill(); msg = {"ready": "دوس سهم عشان تبدأ", "pause": "واقف.. دوس Space", "over": "خسرت!"}[self.state]; text(cr, msg, 0, N * C / 2 - 18, 20, (1, 1, 1, 1), N * C)

# =====================================================================================  WHACK-A-CUBE
class Whack(Shell):
    T = 30.0
    def __init__(self, on_event):
        super().__init__("امسك كيوب", on_event, ("score", "time", "best"), "من الأول")
        self.da = Gtk.DrawingArea(); self.da.set_size_request(420, 420); self.da.set_halign(Gtk.Align.CENTER); self.da.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.da.connect("draw", self.draw); self.da.connect("button-press-event", self.click); self.area.pack_start(self.da, False, False, 0)
        self.hint.set_text(ui.CUBE + " بيطلّ من الحفر.. دوس عليه قبل ما يستخبّى! (٣٠ ثانية)"); self.tid = 0; self.restart(); self.begin()
    def restart(self):
        if self.tid: GLib.source_remove(self.tid)
        self.score = 0; self.t0 = time.monotonic(); self.state = "play"; self.holes = [None] * 9; self.mood = "happy"; self.next_pop = 0.4; self.last = time.monotonic(); self.hit = {}
        self.tid = GLib.timeout_add(33, self.tick); self.refresh()
    def refresh(self): self.pill("score", "النقاط: " + ui.ar(self.score)); self.pill("time", "الوقت: " + ui.ar(max(0, int(self.T - (time.monotonic() - self.t0) + .99))) + " ث"); self.pill("best", "أحسن نتيجة: " + ui.ar(self.scores.get("whack_best", 0)))
    def tick(self):
        now = time.monotonic(); dt = now - self.last; self.last = now; el = now - self.t0
        if self.state != "play": return False
        if el >= self.T:
            self.state = "over"; rec = self.score > self.scores.get("whack_best", 0)
            if rec: self.save("whack_best", self.score)
            self.mood = "sad" if self.score >= 15 else "joy"; self.hint.set_text("الوقت خلص! مسكتني %s مرة%s." % (ui.ar(self.score // 10), " — رقم قياسي!" if rec else "")); self.refresh(); self.da.queue_draw(); self.tid = 0
            self.on_event("game_end", dict(game="whack", score=self.score, level=1 + self.score // 150, record=rec)); return False
        self.next_pop -= dt; life = max(.55, 1.1 - el / self.T * .55)
        if self.next_pop <= 0:
            free = [i for i, h in enumerate(self.holes) if h is None]
            if free: self.holes[random.choice(free)] = dict(t=0.0, life=life)
            self.next_pop = random.uniform(.35, .7) * (1.2 - el / self.T * .5)
        for i, h in enumerate(self.holes):
            if h:
                h["t"] += dt
                if h["t"] > h["life"]: self.holes[i] = None
        for k in list(self.hit):
            self.hit[k] -= dt
            if self.hit[k] <= 0: del self.hit[k]
        self.refresh(); self.da.queue_draw(); return True
    def click(self, w, e):
        if self.state != "play": return
        i = int(e.y // 140) * 3 + int(e.x // 140); h = self.holes[i] if 0 <= i < 9 else None
        if h and h["t"] < h["life"]: self.score += 10; self.holes[i] = None; self.hit[i] = .35; self.mood = "oh"
        else: self.score = max(0, self.score - 2); self.mood = "joy"
    def draw(self, w, cr):
        cr.set_source_rgb(.2, .42, .26); cr.rectangle(0, 0, 420, 420); cr.fill()
        for i in range(9):
            cx, cy = (i % 3) * 140 + 70, (i // 3) * 140 + 100; h = self.holes[i]
            cr.save(); cr.rectangle((i % 3) * 140, (i // 3) * 140, 140, 118); cr.clip()
            if h:
                u = h["t"] / h["life"]; up = math.sin(min(1, u * 1.0) * math.pi) ; up = min(1, up * 1.6)
                cr.save(); cr.translate(cx, cy + 90 - up * 100); cr.scale(.2, .2); cr.translate(-art.AX, -art.AY); face("happy").render_document(cr, RECT); cr.restore()
            cr.restore()
            cr.set_source_rgb(.1, .06, .03); cr.save(); cr.translate(cx, cy + 10); cr.scale(1, .32); cr.arc(0, 0, 52, 0, math.tau); cr.fill(); cr.restore()
            cr.set_source_rgb(.34, .2, .1); cr.save(); cr.translate(cx, cy + 18); cr.scale(1, .3); cr.arc(0, 0, 60, 0, math.pi); cr.fill(); cr.restore()
            if i in self.hit: text(cr, "+١٠", cx - 30, cy - 60 - (1 - self.hit[i] / .35) * 20, 18, (1, .9, .3, self.hit[i] / .35), 60)
