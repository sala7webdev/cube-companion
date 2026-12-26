# -*- coding: utf-8 -*-
"""Dominoes (double six): the user against one, two or all three cubes."""
import math, random
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, Pango, PangoCairo
import cube_zoom as zoom

SET = [(a, b) for a in range(7) for b in range(a, 7)]        # the 28 tiles
def pips(hand): return sum(a + b for a, b in hand)

# ------------------------------------------------------------------ the rules (no GTK here)
class Game:
    """Seat 0 is the user. 7 tiles each; with 2 or 3 players the rest is the boneyard."""
    def __init__(self, n, target=101, rng=None):
        assert 2 <= n <= 4
        self.n, self.target, self.rng = n, target, rng or random.Random()
        self.scores = [0] * n; self.starter = None; self.round = 0
        self.new_round()
    def new_round(self):
        tiles = SET[:]; self.rng.shuffle(tiles)
        self.hands = [tiles[i * 7:(i + 1) * 7] for i in range(self.n)]; self.yard = tiles[self.n * 7:]
        self.chain = []; self.first = 0; self.passes = 0; self.over = None; self.round += 1
        self.lacks = [set() for _ in range(self.n)]           # numbers a player showed he doesn't have (everyone saw it)
        if self.starter is None:                              # first round: the highest double starts, with that tile
            held = [(a == b, a + b, b, p, (a, b)) for p, h in enumerate(self.hands) for a, b in h]
            best = max(held); self.turn, self.opening = best[3], best[4]
        else: self.turn, self.opening = self.starter, None    # later: the last winner starts with any tile
    def ends(self):
        return (self.chain[0][0], self.chain[-1][1]) if self.chain else None
    def legal(self, p):
        """[(tile, side)] that may be played now; side is "L" or "R"."""
        if self.over: return []
        if not self.chain: return [(t, "R") for t in self.hands[p] if self.opening in (None, t)]
        l, r = self.ends(); out = []
        for t in self.hands[p]:
            if l in t: out.append((t, "L"))
            if r in t: out.append((t, "R"))
        return out
    def play(self, p, tile, side):
        assert p == self.turn and (tile, side) in self.legal(p), "not a legal move"
        a, b = tile
        if not self.chain: self.chain = [(a, b)]
        elif side == "R": end = self.chain[-1][1]; self.chain.append((a, b) if a == end else (b, a))
        else: end = self.chain[0][0]; self.chain.insert(0, (a, b) if b == end else (b, a)); self.first += 1
        self.hands[p].remove(tile); self.passes = 0; self.opening = None
        if not self.hands[p]: self._finish(p, blocked=False)
        else: self.turn = (p + 1) % self.n
    def can_draw(self, p): return not self.over and p == self.turn and not self.legal(p) and bool(self.yard)
    def can_pass(self, p): return not self.over and p == self.turn and not self.legal(p) and not self.yard
    def draw(self, p):
        assert self.can_draw(p)
        self.lacks[p] = set(self.ends() or ())
        t = self.yard.pop(); self.hands[p].append(t); return t
    def pass_turn(self, p):
        assert self.can_pass(p)
        self.lacks[p] |= set(self.ends() or ()); self.passes += 1
        if self.passes >= self.n: self._finish(None, blocked=True)
        else: self.turn = (p + 1) % self.n
    def _finish(self, winner, blocked):
        left = [pips(h) for h in self.hands]
        if blocked:                                           # nobody can move: the lightest hand wins, a tie counts for nobody
            low = min(left); winner = left.index(low) if left.count(low) == 1 else None
        points = 0 if winner is None else sum(x for i, x in enumerate(left) if i != winner)
        if winner is not None: self.scores[winner] += points; self.starter = winner
        elif self.starter is None: self.starter = self.turn
        self.over = dict(winner=winner, points=points, blocked=blocked, left=left)
    def champion(self):
        best = max(range(self.n), key=lambda i: self.scores[i])
        return best if self.scores[best] >= self.target else None
    def choose(self, p, level=2):
        """A cube's move. He only looks at his own tiles and at what everyone has seen. level 0 is careless, 2 is sharp."""
        moves = self.legal(p)
        if len(moves) == 1: return moves[0]
        if level == 0 and self.rng.random() < .45: return self.rng.choice(moves)
        def worth(m):
            t, side = m; a, b = t
            rest = [x for x in self.hands[p] if x != t]
            if not self.chain: new = [a, b]
            else:
                l, r = self.ends(); end = l if side == "L" else r; other = r if side == "L" else l
                new = [b if a == end else a, other]
            v = a + b + (7 if a == b else 0)                                              # shed heavy tiles and doubles early
            v += 4 * sum(1 for x in rest if x[0] in new or x[1] in new)                    # keep something to play next time
            if level >= 2: v += 3 * sum(1 for i in range(self.n) if i != p for e in new if e in self.lacks[i])   # shut the others out
            return v + self.rng.random()
        return max(moves, key=worth)

# ------------------------------------------------------------------ where the tiles lie
BW, BH, HALF, ROW, GAP = 880, 340, 30, 70, 2
def layout(chain, first):
    """[(x, y, w, h, value at left/top, value at right/bottom)] for every tile, in chain order.
    The opening tile sits in the middle; one arm runs right and then downwards, the other left and then upwards.
    A tile's place depends only on the tiles between it and the middle, so nothing already down ever moves."""
    if not chain: return []
    cx, cy = BW / 2, BH / 2; out = [None] * len(chain)
    def box(x, y, double, near, far, d):
        if double: return (x if d > 0 else x - HALF, y - HALF, HALF, HALF * 2, near, far)
        lo, hi = (near, far) if d > 0 else (far, near)
        return (x if d > 0 else x - HALF * 2, y - HALF / 2, HALF * 2, HALF, lo, hi)
    a, b = chain[first]; w0 = HALF if a == b else HALF * 2
    out[first] = box(cx - w0 / 2, cy, a == b, a, b, 1)
    for step, d, indices in ((1, 1, range(first + 1, len(chain))), (-1, -1, range(first - 1, -1, -1))):
        x, y = cx + d * (w0 / 2 + GAP), cy
        for i in indices:
            l, r = chain[i]; near, far = (l, r) if step > 0 else (r, l); length = HALF if l == r else HALF * 2
            if (d > 0 and x + length > BW - 8) or (d < 0 and x - length < 8):     # the row is full: turn to the next one
                y += step * ROW; d = -d; x = 8 if d > 0 else BW - 8
            out[i] = box(x, y, l == r, near, far, d)
            x += d * (length + GAP)
    return out

def next_slot(chain, first, side):
    """Where a tile added at this end would go."""
    if not chain: return (BW / 2 - HALF, BH / 2 - HALF / 2, HALF * 2, HALF)
    l, r = chain[0][0], chain[-1][1]
    if side == "R": pos = layout(chain + [(r, -1)], first)[-1]
    else: pos = layout([(-1, l)] + chain, first + 1)[0]
    return pos[:4]

# ------------------------------------------------------------------ drawing
DOTS = {0: (), 1: ((0, 0),), 2: ((-1, -1), (1, 1)), 3: ((-1, -1), (0, 0), (1, 1)), 4: ((-1, -1), (1, -1), (-1, 1), (1, 1)),
        5: ((-1, -1), (1, -1), (0, 0), (-1, 1), (1, 1)), 6: ((-1, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (1, 1))}
INK = (.10, .14, .26)
def rounded(cr, x, y, w, h, r):
    cr.new_sub_path(); cr.arc(x + w - r, y + r, r, -math.pi / 2, 0); cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi); cr.arc(x + r, y + r, r, math.pi, math.pi * 1.5); cr.close_path()

def draw_tile(cr, x, y, w, h, a, b, face=(1, .98, .93), edge=(.55, .58, .68), line=1.5):
    wide = w > h
    rounded(cr, x + .5, y + .5, w - 1, h - 1, min(w, h) * .18); cr.set_source_rgb(*face); cr.fill_preserve(); cr.set_source_rgb(*edge); cr.set_line_width(line); cr.stroke()
    cr.set_source_rgb(*INK); cr.set_line_width(1.2)
    if wide: cr.move_to(x + w / 2, y + 4); cr.line_to(x + w / 2, y + h - 4)
    else: cr.move_to(x + 4, y + h / 2); cr.line_to(x + w - 4, y + h / 2)
    cr.stroke()
    side = min(w, h)
    for half, value in enumerate((a, b)):
        cx, cy = (x + w * (.25 + .5 * half), y + h / 2) if wide else (x + w / 2, y + h * (.25 + .5 * half))
        for dx, dy in DOTS[value]:
            cr.arc(cx + dx * side * .26, cy + dy * side * .26, side * .085, 0, math.tau); cr.fill()

def write(cr, text, x, y, size=14, color=(1, 1, 1)):
    lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Sans Bold %d" % size)); lay.set_text(text, -1)
    w, h = lay.get_pixel_size(); cr.set_source_rgb(*color); cr.move_to(x - w / 2, y - h / 2); PangoCairo.show_layout(cr, lay)

DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
def ar(n): return str(n).translate(DIGITS)

# what the cubes say at the table
SAY = dict(start=["يلا يا معلّم!", "هغلبك النهاردة.", "وزّع وقول يا رب."], play=["", "", "", "خد دي!", "على مهلك عليّا.", "إيه رأيك؟"],
           double=["دش! خد دي.", "الدبل ده كان تاقل عليّا."], draw=["بسحب.. ماتبصّش.", "هو الرقم ده خلص من الدنيا؟"],
           pass_=["عدّيت.", "مفيش.. عدّي."], won=["دومينو! هات النقط.", "أنا المعلّم!"], lost=["المرة دي بس.", "الورق كان وحش.."], block=["اتقفلت!"])

# ------------------------------------------------------------------ the table
CSS = b"""
.game-win button.pick:checked { background-image: none; background-color: #34508a; border: 3px solid #ffd23f; color: #ffd23f; }
"""
_css = []
def styles():
    if _css: return
    p = Gtk.CssProvider(); p.load_from_data(CSS); _css.append(p)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 5)
SIDE = 140        # width of a player sitting left or right of the table

class DominoWindow(Gtk.Window):
    def __init__(self, seats, user_name, on_event=None, show=True):
        """seats: [dict(key, name, picture() -> Gtk widget, level, asleep)] for the three cubes."""
        super().__init__(title="دومينو"); styles()
        self.seats, self.user_name, self.on_event = seats, user_name, on_event or (lambda *a: None)
        self.game = None; self.timer = 0; self.selected = None; self.rects = []; self.slots = []; self.players = []
        self.set_keep_above(True); self.set_position(Gtk.WindowPosition.CENTER); self.set_resizable(False)
        self.get_style_context().add_class("game-win")
        self.connect("destroy", lambda *_: self.stop_timer())
        self.body = None; self.showing = show
        self.setup()
    def swap(self, box):
        if self.body: self.body.destroy()
        box.set_border_width(16); self.body = box; self.add(box)
        zoom.refit(self)
        if self.showing: self.show_all()
    def label(self, text, cls="home-sub"):
        l = Gtk.Label(label=text); l.get_style_context().add_class(cls); return l
    def button(self, text, fn, cls="g-btn"):
        b = Gtk.Button(label=text); b.get_style_context().add_class(cls); b.set_can_focus(False); b.connect("clicked", lambda *_: fn()); return b

    # -- choosing who plays
    def setup(self):
        self.stop_timer(); self.game = None
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.pack_start(self.label("دومينو", "g-title"), False, False, 0)
        box.pack_start(self.label("اختار هتلعب ضد مين: واحد، اتنين، أو التلاتة."), False, False, 0)
        row = Gtk.Box(spacing=12); row.set_halign(Gtk.Align.CENTER); box.pack_start(row, False, False, 0)
        chosen = {p["key"] for p in self.players} or {"main"}
        self.toggles = {}
        for s in self.seats:
            t = Gtk.ToggleButton(); t.get_style_context().add_class("g-ghost"); t.get_style_context().add_class("pick"); v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            v.pack_start(s["picture"](), False, False, 0); v.pack_start(Gtk.Label(label=s["name"] + (" (نايم)" if s["asleep"] else "")), False, False, 0)
            t.add(v); t.set_active(s["key"] in chosen and not s["asleep"]); t.set_sensitive(not s["asleep"]); row.pack_start(t, False, False, 0); self.toggles[s["key"]] = t
        tr = Gtk.Box(spacing=8); tr.set_halign(Gtk.Align.CENTER); box.pack_start(tr, False, False, 0)
        tr.pack_start(self.label("الماتش لحد:"), False, False, 0)
        self.short = Gtk.RadioButton.new_with_label(None, "٥١"); self.long = Gtk.RadioButton.new_with_label_from_widget(self.short, "١٠١"); self.long.set_active(True)
        for r in (self.short, self.long): r.set_mode(False); r.get_style_context().add_class("g-ghost"); r.get_style_context().add_class("pick"); tr.pack_start(r, False, False, 0)
        self.note = self.label("٢٨ حجر، كل واحد ياخد ٧. اللي يخلّص ورقه ياخد نقط الباقيين، ولو اتقفلت الأخف يكسب."); self.note.set_line_wrap(True); self.note.set_max_width_chars(60); box.pack_start(self.note, False, False, 0)
        go = self.button("يلا نلعب", self.start); go.set_halign(Gtk.Align.CENTER); box.pack_start(go, False, False, 0)
        fs = zoom.button(self); fs.set_halign(Gtk.Align.CENTER); box.pack_start(fs, False, False, 0)
        self.swap(box)
    def start(self):
        players = [s for s in self.seats if self.toggles[s["key"]].get_active() and not s["asleep"]]
        if not players: self.note.set_text("اختار واحد على الأقل يلعب قصادك."); return
        self.players = players; self.target = 51 if self.short.get_active() else 101
        self.game = Game(len(players) + 1, self.target); self.speech = [""] + [random.choice(SAY["start"]) for _ in players]
        self.table(); self.on_event("game_start", None); self.advance()

    # -- the table itself
    def name(self, i): return self.user_name if i == 0 else self.players[i - 1]["name"]
    def table(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.info = self.label("", "g-title"); box.pack_start(self.info, False, False, 0)
        sides = len(self.players) == 3       # four at the table: one on each side, in turn order (you, right, across, left)
        top = Gtk.Box(spacing=18); top.set_halign(Gtk.Align.CENTER); box.pack_start(top, False, False, 0)
        self.seat_ui = []; self.seat_box = []
        for i, p in enumerate(self.players, 1):
            beside = sides and i != 2
            h = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if beside else Gtk.Orientation.HORIZONTAL, spacing=8)
            h.set_size_request(SIDE if beside else 270, -1); h.pack_start(p["picture"](), False, False, 0)
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2); v.set_valign(Gtk.Align.CENTER); h.pack_start(v, not beside, not beside, 0)
            who = self.label("", "g-pill"); who.set_halign(Gtk.Align.CENTER if beside else Gtk.Align.START)
            bw = SIDE - 30 if beside else 190
            backs = zoom.canvas(Gtk.DrawingArea(), bw, 26, lambda w, cr, i=i, bw=bw: self.draw_backs(w, cr, i, bw))
            backs.set_halign(Gtk.Align.CENTER if beside else Gtk.Align.START)
            say = self.label(""); say.set_ellipsize(Pango.EllipsizeMode.END); say.set_max_width_chars(16 if beside else 24); say.set_xalign(.5 if beside else 0)
            if beside: say.set_ellipsize(Pango.EllipsizeMode.NONE); say.set_line_wrap(True); say.set_justify(Gtk.Justification.CENTER); say.set_size_request(SIDE, 44)
            for x in (who, backs, say): v.pack_start(x, False, False, 0)
            h.set_valign(Gtk.Align.CENTER); self.seat_ui.append((who, backs, say)); self.seat_box.append(h)
            if not beside: top.pack_start(h, False, False, 0)
        self.board = zoom.canvas(Gtk.DrawingArea(), BW, BH, self.draw_board, click=self.board_click); self.board.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        if sides:
            mid = Gtk.Box(spacing=8); mid.set_direction(Gtk.TextDirection.LTR); box.pack_start(mid, False, False, 0)
            for x in (self.seat_box[2], self.board, self.seat_box[0]): mid.pack_start(x, False, False, 0)
        else: box.pack_start(self.board, False, False, 0)
        self.status = self.label(""); box.pack_start(self.status, False, False, 0)
        self.hand = zoom.canvas(Gtk.DrawingArea(), BW, 100, self.draw_hand, click=self.hand_click); self.hand.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        box.pack_start(self.hand, False, False, 0)
        self.bar = Gtk.Box(spacing=8); self.bar.set_halign(Gtk.Align.CENTER); self.bar.set_size_request(-1, 40); box.pack_start(self.bar, False, False, 0)
        self.swap(box)
    def stop_timer(self):
        if self.timer: GLib.source_remove(self.timer); self.timer = 0
    def refresh(self):
        g = self.game
        self.info.set_text("دومينو  |  إنت: %s من %s  |  الدور %s  |  في السحب: %s" % (ar(g.scores[0]), ar(g.target), ar(g.round), ar(len(g.yard))))
        for i, (who, backs, say) in enumerate(self.seat_ui, 1):
            who.set_text(("◀ " if g.turn == i and not g.over else "") + "%s: %s" % (self.name(i), ar(g.scores[i]))); say.set_text(self.speech[i]); backs.queue_draw()
        if g.over: text = self.result_text()
        elif g.turn != 0: text = "دور %s.." % self.name(g.turn)
        elif g.opening and not g.chain: text = "دورك: ابدأ بالحجر المنوّر."
        elif self.selected: text = "الحجر ده ينفع في الطرفين.. حطّه فين؟"
        elif g.legal(0): text = "دورك: دوس على حجر منوّر."
        elif g.yard: text = "دورك: مفيش حجر يمشي.. اسحب."
        else: text = "دورك: مفيش حجر ومفيش سحب.. عدّي."
        self.status.set_text(text)
        for w in self.bar.get_children(): w.destroy()
        if g.over:
            if g.champion() is None: self.bar.pack_start(self.button("الدور الجاي", self.next_round), False, False, 0)
            else: self.bar.pack_start(self.button("ماتش جديد", self.setup), False, False, 0)
        elif g.turn == 0:
            if self.selected:
                l, r = g.ends()
                for side, value in (("L", l), ("R", r)):
                    self.bar.pack_start(self.button("على الـ%s" % ar(value), lambda s=side: self.user_play(self.selected, s)), False, False, 0)
            elif g.can_draw(0): self.bar.pack_start(self.button("اسحب", self.user_draw), False, False, 0)
            elif g.can_pass(0): self.bar.pack_start(self.button("عدّي", self.user_pass), False, False, 0)
        self.bar.pack_start(zoom.button(self), False, False, 0); self.bar.pack_start(self.button("كفاية كده", self.destroy, "g-ghost"), False, False, 0)
        if self.showing: self.bar.show_all()
        self.board.queue_draw(); self.hand.queue_draw()
    def result_text(self):
        g = self.game; o = g.over; w = o["winner"]
        head = "اتقفلت! " if o["blocked"] else "دومينو! "
        if w is None: return head + "تعادل في الأخف.. محدّش ياخد نقط."
        who = "إنت كسبت" if w == 0 else "%s كسب" % self.name(w)
        champ = g.champion()
        tail = "" if champ is None else ("  —  إنت كسبت الماتش! 🏆" if champ == 0 else "  —  %s كسب الماتش! 🏆" % self.name(champ))
        return head + "%s الدور وخد %s نقطة.%s" % (who, ar(o["points"]), tail)
    def advance(self):
        """Show the new state and, if it is a cube's turn, let him move after a short think."""
        self.stop_timer(); self.refresh()
        if self.game and not self.game.over and self.game.turn != 0: self.timer = GLib.timeout_add(1100, self.cube_turn)
    def after(self, mover):
        g = self.game
        if g.over:
            o = g.over
            for i in range(1, g.n):
                self.speech[i] = random.choice(SAY["block" if o["blocked"] else "won" if o["winner"] == i else "lost"])
            champ = g.champion()
            if champ is not None: self.on_event("game_win", dict(result="you" if champ == 0 else "cube"))
        self.advance()
    def cube_turn(self):
        self.timer = 0; g = self.game; p = g.turn
        if g.over or p == 0: return False
        if g.legal(p):
            tile, side = g.choose(p, self.players[p - 1]["level"])
            self.speech[p] = random.choice(SAY["double" if tile[0] == tile[1] else "play"]); g.play(p, tile, side)
        elif g.can_draw(p): g.draw(p); self.speech[p] = random.choice(SAY["draw"])
        else: self.speech[p] = random.choice(SAY["pass_"]); g.pass_turn(p)
        self.after(p); return False
    def user_play(self, tile, side):
        g = self.game
        if g.turn != 0 or (tile, side) not in g.legal(0): return
        self.selected = None; g.play(0, tile, side); self.after(0)
    def user_draw(self):
        if self.game.can_draw(0): self.game.draw(0); self.advance()
    def user_pass(self):
        if self.game.can_pass(0): self.game.pass_turn(0); self.after(0)
    def next_round(self):
        self.game.new_round(); self.selected = None; self.speech = [""] * self.game.n; self.advance()

    # -- clicks
    def hand_click(self, w, e):
        g = self.game
        if g.over or g.turn != 0: return True
        for tile, (x, y, tw, th) in self.rects:
            if x <= e.x <= x + tw and y <= e.y <= y + th:
                sides = [s for t, s in g.legal(0) if t == tile]
                if not sides: self.status.set_text("الحجر ده مايمشيش دلوقتي."); return True
                if len(sides) == 2 and g.ends()[0] != g.ends()[1]: self.selected = None if self.selected == tile else tile; self.refresh()
                else: self.user_play(tile, sides[-1])
                break
        return True
    def board_click(self, w, e):
        if not self.selected: return True
        for side, (x, y, sw, sh) in self.slots:
            if x - 8 <= e.x <= x + sw + 8 and y - 8 <= e.y <= y + sh + 8: self.user_play(self.selected, side); break
        return True

    # -- painting
    def draw_board(self, w, cr):
        g = self.game
        rounded(cr, 0, 0, BW, BH, 18); cr.set_source_rgb(.07, .36, .30); cr.fill()
        spots = layout(g.chain, g.first)
        cr.set_source_rgba(1, .98, .93, .45); cr.set_line_width(3); cr.set_dash([5, 5])
        for p, q in zip(spots, spots[1:]):                                     # where the line turns to another row, join the two
            (px, py), (qx, qy) = (p[0] + p[2] / 2, p[1] + p[3] / 2), (q[0] + q[2] / 2, q[1] + q[3] / 2)
            if abs(py - qy) > ROW / 2: out = -1 if min(px, qx) < BW / 2 else 1; edge = px + out * 36; cr.move_to(px, py); cr.curve_to(edge, py, edge, qy, qx, qy); cr.stroke()
        cr.set_dash([])
        for x, y, tw, th, a, b in spots: draw_tile(cr, x, y, tw, th, a, b)
        self.slots = []
        if g.over: self.draw_result(cr); return
        if g.chain:
            for side in ("L", "R"):
                x, y, sw, sh = next_slot(g.chain, g.first, side); value = g.ends()[0 if side == "L" else 1]
                if self.selected:
                    rounded(cr, x, y, sw, sh, 6); cr.set_source_rgba(1, .82, .25, .35); cr.fill_preserve(); cr.set_source_rgb(1, .82, .25); cr.set_line_width(2.5); cr.stroke()
                    self.slots.append((side, (x, y, sw, sh)))
                cr.arc(x + sw / 2, y + sh / 2, 12, 0, math.tau); cr.set_source_rgba(0, 0, 0, .35); cr.fill()
                write(cr, ar(value), x + sw / 2, y + sh / 2, 12, (1, .82, .25))
        else: write(cr, "الترابيزة فاضية", BW / 2, BH / 2, 14, (.75, .9, .85))
    def draw_result(self, cr):
        """The round is over: show what everybody was left holding."""
        g = self.game; rows = g.n; h = 36 + rows * 52; y0 = (BH - h) / 2
        rounded(cr, 90, y0, BW - 180, h, 16); cr.set_source_rgba(.05, .08, .18, .93); cr.fill()
        write(cr, "اللي فاضل في إيد كل واحد", BW / 2, y0 + 20, 13, (1, .82, .25))
        for i in range(g.n):
            y = y0 + 40 + i * 52; win = g.over["winner"] == i
            write(cr, "%s (%s)" % (self.name(i), ar(g.over["left"][i])), BW - 180, y + 22, 13, (1, .82, .25) if win else (1, 1, 1))
            hand = g.hands[i]; step = min(26, 500 / max(1, len(hand)))
            for k, (a, b) in enumerate(hand): draw_tile(cr, 110 + k * step, y, min(22, step - 2), 44, a, b)
            if not hand: write(cr, "خلّص ورقه!", 200, y + 22, 13, (.6, 1, .7))
    def draw_hand(self, w, cr):
        g = self.game; hand = g.hands[0]; self.rects = []
        playable = {t for t, _ in g.legal(0)} if g.turn == 0 else set()
        step = min(52, (BW - 10) / max(1, len(hand))); tw = step - 6; th = min(88, tw * 2)
        x0 = (BW - step * len(hand)) / 2 + 3
        for k, t in enumerate(hand):
            on = t in playable; x, y = x0 + k * step, 96 - th - (8 if on else 0)
            draw_tile(cr, x, y, tw, th, *t, face=(1, .98, .93) if on or g.turn != 0 else (.62, .64, .72),
                      edge=(1, .75, .15) if t == self.selected else (.14, .82, .9) if on else (.55, .58, .68), line=3.5 if on else 1.5)
            self.rects.append((t, (x, y, tw, th)))
    def draw_backs(self, w, cr, i, width=190):
        n = len(self.game.hands[i]); step = min(14, (width - 2) / max(1, n)); cr.translate(max(0, (width - step * n) / 2) if width < 190 else 0, 0)
        for k in range(n):
            rounded(cr, k * step + 1, 1, min(12, step - 1), 23, 3); cr.set_source_rgb(1, .98, .93); cr.fill_preserve(); cr.set_source_rgb(.45, .5, .65); cr.set_line_width(1.2); cr.stroke()
