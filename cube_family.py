"""Cube's family: a big brother and a little brother who can be called onto the screen and play games
with him (1 against 1) or all three together. They play on their own; the user watches.

The games are drawn with cairo on a small court at the bottom of the screen. This module never imports
cube_demo: the World hands it the Cube class and the main cube."""
import math, random
import cairo
import gi
import cube_sleep as sleep
gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo

AR = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
def ar(n): return str(n).translate(AR)
def clamp(v, a, b): return max(a, min(b, v))

BROTHERS = {       # by default each looks exactly like Cube, only in his own color (the second one if Cube already wears the first)
    "big":   dict(size=1.0, skill=.10, run=250, colors=("sky", "mint")),
    "small": dict(size=1.0, skill=.20, run=300, colors=("peach", "lavender")),
}
# ready-made sports outfits, offered in the style window
OUTFITS = {
    "captain": dict(hat="sweatband", glasses="none", clothes="stripes", antenna="star", cheeks="none", extra="coach", shoes="boots"),
    "sporty":  dict(hat="capback", glasses="goggles", clothes="bigvest", antenna="heart", cheeks="freckles", extra="bandage", shoes="sneakers"),
}
STYLE_KEYS = ("color", "shape", "glasses", "clothes", "hat", "antenna", "antstem", "antcolor", "cheeks", "extra", "shoes")

def brother_style(key, cfg):
    """Cube's own look, recolored, with whatever the user changed for this brother on top."""
    style = {k: cfg["style_" + k] for k in STYLE_KEYS}
    first, second = BROTHERS[key]["colors"]; style["color"] = second if style["color"] == first else first
    style.update(cfg.get("bro_" + key) or {})
    return style

MAIN_SKILL, MAIN_RUN = .15, 275          # skill = chance to miss a ball

# id -> (name, players, icon)
GAMES = {
    "pingpong":   ("بينج بونج", 2, "🏓"), "tug": ("شد الحبل", 2, "🪢"), "pillow": ("خناقة المخدات", 2, "🛏"), "tennis": ("تنس", 2, "🎾"), "volley": ("كورة طايرة", 2, "🏐"),
    "basket":     ("كورة سلة", 2, "🏀"), "football": ("كورة قدم", 2, "⚽"),
    "middle":     ("الكورة في النص", 3, "🤾"), "rope": ("نط الحبل", 3, "➰"), "chairs": ("الكراسي الموسيقية", 3, "🪑"),
}

def text(cr, s, x, y, size=13, color=(1, 1, 1), box=None):
    lay = PangoCairo.create_layout(cr); lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold %d" % size)); lay.set_text(s, -1)
    w, h = lay.get_pixel_size()
    if box:
        bx, by, bw, bh = x - w / 2 - 16, y - h / 2 - 6, w + 32, h + 12; r = bh / 2
        cr.new_sub_path(); cr.arc(bx + bw - r, by + r, r, -math.pi / 2, math.pi / 2); cr.arc(bx + r, by + r, r, math.pi / 2, 1.5 * math.pi); cr.close_path()
        cr.set_source_rgba(*box); cr.fill_preserve(); cr.set_source_rgb(.31, .89, .96); cr.set_line_width(2); cr.stroke()
    cr.set_source_rgb(*color); cr.move_to(x - w / 2, y - h / 2); PangoCairo.show_layout(cr, lay)

# --------------------------------------------------------------------------- arms
# Hands are placed in the robot's own drawing units: feet at (135,381), shoulders at (90,292) and (180,292).
SHOULDER = ((90, 292), (180, 292))
UPPER = 36                                 # upper arm and forearm
REACH = 104                                # the furthest a hand gets when he stretches

def reach(side, x, y):
    """Keep a hand (side 0 = left of the picture, 1 = right) within reach and out of his own face."""
    sx, sy = SHOULDER[side]; dx, dy = x - sx, y - sy; d = math.hypot(dx, dy)
    if d > REACH: x, y = sx + dx * REACH / d, sy + dy * REACH / d
    if y < 256: x = min(x, 52) if side == 0 else max(x, 218)
    return x, y

def arm_path(side, x, y):
    """A jointed arm from the shoulder to the hand: the elbow bends out and down."""
    sx, sy = SHOULDER[side]; d = max(1.0, math.hypot(x - sx, y - sy)); h = math.sqrt(max(0, UPPER ** 2 - (d / 2) ** 2))
    mx, my = (sx + x) / 2, (sy + y) / 2; nx, ny = -(y - sy) / d, (x - sx) / d
    out = -1 if side == 0 else 1
    if ny + .8 * out * nx < 0: nx, ny = -nx, -ny
    return ("M%d %d Q%d %d %d %d" % (sx, sy, mx + nx * h * 1.5, my + ny * h * 1.5, x, y), (x, y))

def tool_svg(p):
    """A paddle or racket held in the hand. p = ("arm", lx, ly, rx, ry, tool, side, angle)."""
    _, lx, ly, rx, ry, tool, side, ang = p
    if not tool: return ""
    x, y = (lx, ly) if side == 0 else (rx, ry)
    head = ('<circle cx="0" cy="-48" r="23" fill="#d9262f" stroke="#7d1119" stroke-width="4"/>' if tool == "paddle" else
            '<ellipse cx="0" cy="-62" rx="28" ry="35" fill="#fff7c2" fill-opacity=".85" stroke="#e8334a" stroke-width="7"/>'
            '<path d="M-18 -87 V-37 M-9 -93 V-31 M0 -96 V-28 M9 -93 V-31 M18 -87 V-37 M-21 -84 H21 M-26 -73 H26 M-27 -62 H27 M-26 -51 H26 M-22 -40 H22" stroke="#2b3550" stroke-width="2.2" fill="none"/>')
    return ('<!--FRONT--><g transform="translate(%d %d) rotate(%d)"><path d="M0 8 V-28" stroke="#6b4423" stroke-width="11" stroke-linecap="round"/>%s</g>'
            '<circle cx="%d" cy="%d" r="10" fill="#ffd23f" stroke="#c9971a" stroke-width="2"/>') % (x, y, ang, head, x, y)

# --------------------------------------------------------------------------- players and ball
class Player:
    def __init__(self, key, cube, name, skill, run):
        self.key, self.cube, self.name, self.skill, self.run = key, cube, name, skill, run
        self.x = cube.px; self.tx = cube.px; self.jump_t = None; self.jump_h = 0; self.swing = 0; self.face = 1; self.mood = None; self.walk = 0.0
        self.hands = [58.0, 330.0, 212.0, 330.0]; self.angle = 0.0; self.clock = random.uniform(0, 6)
    @property
    def height(self): return 313 * self.cube.s            # feet to antenna, in pixels
    def jump(self, h): self.jump_t, self.jump_h = 0.0, h
    def arrived(self): return abs(self.tx - self.x) < 3
    def step(self, dt, floor):
        c = self.cube; d = self.tx - self.x; mv = clamp(d, -self.run * dt, self.run * dt); self.x += mv
        moving = abs(d) > 3; off = 0.0
        if moving: self.walk += dt * self.run / 90; self.face = 1 if d > 0 else -1
        if self.jump_t is not None:
            self.jump_t += dt / .7; u = self.jump_t
            if u >= 1: self.jump_t = None
            else: off = self.jump_h * 4 * u * (1 - u)
        self.swing = max(0, self.swing - dt)
        c.px, c.py, c.rot = self.x, floor - off, 0.0; c.scale = 1.0; c.sx = c.sy = 1.0; c.anchor = c.home_anchor; c.lift = 0.0; c.props = None; c.override = None
        step = "walkA" if int(self.walk * 2.5) % 2 == 0 else "walkB"
        if self.jump_t is not None: c.pose, c.leg = "up", "jump"
        elif self.swing > 0: c.pose, c.leg = "out", "stand"
        elif moving: c.pose, c.leg = step, step
        else: c.pose, c.leg = "idle", "stand"
        c.eye = self.face * 8
        c.kind = self.mood or "happy"; c.mood = "w"
    def world(self, ux, uy): c = self.cube; return c.px + (ux - 135) * c.s, c.py + (uy - 381) * c.s
    def units(self, x, y): c = self.cube; return 135 + (x - c.px) / c.s, 381 + (y - c.py) / c.s
    def hand(self, side): return self.world(self.hands[side * 2], self.hands[side * 2 + 1])
    def pose_arms(self, dt, left, right, tool=None, side=1, angle=0.0, quick=18):
        """Move both hands smoothly toward where they should be, then draw him like that."""
        k = 1 - math.exp(-dt * quick)
        goal = reach(0, *left) + reach(1, *right)
        self.hands = [a + (b - a) * k for a, b in zip(self.hands, goal)]; self.angle += (angle - self.angle) * k
        q = [int(round(v / 6.0) * 6) for v in self.hands]
        self.cube.props = ("arm", q[0], q[1], q[2], q[3], tool, side, int(round(self.angle / 10.0) * 10))

class Flight:
    """One or more arcs: [(x0, y0, x1, y1, seconds, arc height), ...]."""
    def __init__(self, segs): self.segs, self.i, self.t = segs, 0, 0.0; self.x, self.y = segs[0][0], segs[0][1]
    def step(self, dt):
        """Returns True when the last arc has landed."""
        self.t += dt
        while True:
            x0, y0, x1, y1, T, h = self.segs[self.i]
            if self.t < T or self.i == len(self.segs) - 1: break
            self.t -= T; self.i += 1
        u = clamp(self.t / T, 0, 1); self.x = x0 + (x1 - x0) * u; self.y = y0 + (y1 - y0) * u - 4 * h * u * (1 - u)
        return self.i == len(self.segs) - 1 and self.t >= T

# --------------------------------------------------------------------------- matches
class Match:
    target = 5
    def __init__(self, gid, players, W, H):
        self.gid, self.p, self.W, self.H = gid, players, W, H
        self.name = GAMES[gid][0]; self.cx = W / 2; self.hw = min(self.half_width(), W / 2 - 110)
        self.score = [0] * len(players); self.phase = "walk"; self.t = 0.0; self.flight = None; self.spin = 0.0; self.done = False; self.banner = ""
        for pl, x in zip(players, self.homes()): pl.tx = x; pl.mood = None
    def half_width(self): return 300
    def homes(self): return [self.cx - self.hw, self.cx + self.hw]
    def update(self, dt):
        self.t += dt; self.spin += dt * 8
        if self.phase == "walk":
            if all(p.arrived() for p in self.p) or self.t > 8:
                for i, p in enumerate(self.p): p.x = p.tx; p.face = 1 if p.x < self.cx else -1
                self.phase, self.t = "ready", 0.0
        elif self.phase == "ready":
            if self.t > 1.2: self.begin()
        elif self.phase == "play": self.play(dt)
        elif self.phase == "point":
            if self.flight: self.flight.step(dt)
            if self.t > 1.8:
                for p in self.p: p.mood = None
                if max(self.score) >= self.target: self.finish()
                else: self.begin()
        elif self.phase == "over":
            for i, p in enumerate(self.p):
                if i == self.winner and p.jump_t is None: p.jump(50)
            if self.t > 4.5: self.done = True
        for i, p in enumerate(self.p):
            p.step(dt, self.H); p.clock += dt
            self.arms(i, p, dt)
    # -- arms
    def idle_arms(self, p):
        """Running, cheering, sulking or just waiting."""
        t = p.clock
        if p.mood == "joy": return (46, 214 + 16 * math.sin(t * 11)), (224, 214 - 16 * math.sin(t * 11))
        if p.mood == "sad": return (74, 346), (196, 346)
        if p.mood == "dizzy": return (40, 268 + 30 * math.sin(t * 9)), (230, 268 - 30 * math.sin(t * 9))
        if not p.arrived(): sw = 24 * math.sin(p.walk * 2.5 * math.pi); return (58 + sw * .5, 316 - sw), (212 + sw * .5, 316 + sw)
        b = 3 * math.sin(t * 3); return (56, 326 + b), (214, 326 + b)
    def arms(self, i, p, dt): p.pose_arms(dt, *self.idle_arms(p))
    def aim(self, p, x, y, apart=22):
        """Both hands go toward a point on the screen (a ball coming in)."""
        ux, uy = p.units(x, y); return (ux - apart, uy), (ux + apart, uy)
    def held(self, p): return p.world(135, 302)               # a ball held in both hands, in front of him
    def point(self, i, why=""):
        self.score[i] += 1; self.phase, self.t = "point", 0.0; self.banner = why or ("نقطة لـ " + self.p[i].name)
        for j, p in enumerate(self.p): p.mood = "joy" if j == i else "sad"; p.tx = p.x
        self.p[i].jump(35)
    def finish(self, winner=None):
        self.winner = winner if winner is not None else max(range(len(self.p)), key=lambda i: self.score[i])
        self.phase, self.t, self.flight = "over", 0.0, None; self.banner = "%s كسب!" % self.p[self.winner].name
        for j, p in enumerate(self.p): p.mood = "joy" if j == self.winner else "sad"
    # -- drawing
    def rect(self): return (self.cx - self.hw - 160, self.H - 430, self.cx + self.hw + 160, self.H)
    def draw_back(self, cr):
        cr.set_source_rgba(.07, .1, .2, .35); cr.rectangle(self.cx - self.hw - 90, self.H - 5, 2 * self.hw + 180, 5); cr.fill()
    def draw_front(self, cr):
        if self.flight: self.draw_ball(cr, self.flight.x, self.flight.y)
        top = self.H - 345
        score = "   ".join("%s %s" % (p.name, ar(s)) for p, s in zip(self.p, self.score))
        text(cr, self.name + "  |  " + score, self.cx, top, 13, (1, 1, 1), (.07, .1, .2, .92))
        if self.phase in ("point", "over"): text(cr, self.banner, self.cx, top + 56, 15, (1, .82, .25), (.07, .1, .2, .92))
    def draw_ball(self, cr, x, y):
        r, col = dict(pingpong=(6, (1, 1, 1)), tennis=(9, (.82, .95, .2)), volley=(15, (.98, .96, .9)), basket=(16, (.95, .5, .12)),
                      football=(15, (1, 1, 1)), middle=(14, (.95, .3, .35)), rope=(0, (0, 0, 0)))[self.gid]
        cr.save(); cr.translate(x, y); cr.rotate(self.spin)
        cr.arc(0, 0, r, 0, math.tau); cr.set_source_rgb(*col); cr.fill_preserve(); cr.set_source_rgb(.2, .2, .25); cr.set_line_width(2); cr.stroke()
        cr.set_line_width(1.5)
        if self.gid in ("basket", "volley", "tennis"):
            cr.move_to(-r, 0); cr.curve_to(-r / 3, -r / 2, r / 3, r / 2, r, 0); cr.stroke(); cr.move_to(0, -r); cr.curve_to(r / 2, -r / 3, -r / 2, r / 3, 0, r); cr.stroke()
        elif self.gid == "football":
            for k in range(5):
                a = k * math.tau / 5; cr.arc(math.cos(a) * r * .62, math.sin(a) * r * .62, r * .2, 0, math.tau); cr.fill()
            cr.arc(0, 0, r * .28, 0, math.tau); cr.fill()
        cr.restore()

class Net(Match):
    """Ping-pong, tennis, volleyball: hit it over; a miss gives the other side the point."""
    CFG = dict(pingpong=dict(hw=170, arc=55, T=.62, net=72), tennis=dict(hw=330, arc=120, T=1.0, net=62),
               volley=dict(hw=300, arc=150, T=1.35, net=122))
    HIT = dict(pingpong=((222, 268), 45), tennis=((220, 270), 45), volley=((232, 196), 0))     # hand and racket angle at contact
    LEAP = 70                                                   # volleyball: how high he jumps to hit
    def half_width(self): return self.CFG[self.gid]["hw"]
    def racket_head(self):
        (x, y), a = self.HIT[self.gid]; d = dict(pingpong=48, tennis=62, volley=0)[self.gid]; a = math.radians(a)
        return x + d * math.sin(a), y - d * math.cos(a)
    def contact(self, i):
        """Where player i meets the ball, measured from where he stands."""
        hx, hy = self.racket_head(); s = self.p[i].cube.s; d = 1 if i == 0 else -1
        return d * (hx - 135) * s, self.H - (381 - hy) * s - (self.LEAP if self.gid == "volley" else 0)
    def begin(self):
        self.phase, self.t = "play", 0.0; self.banner = ""; self.server = random.randrange(2) if not sum(self.score) else 1 - getattr(self, "server", 0)
        self.rally = 0
        for p, x in zip(self.p, self.homes()): p.tx = x
        off, y = self.contact(self.server); p = self.p[self.server]; p.swing = .3
        if self.gid == "volley": p.jump(self.LEAP)
        self.send(self.server, p.x + off, y)
    def send(self, frm, x0, y0):
        g = self.CFG[self.gid]; to = 1 - frm; pl = self.p[to]; side = -1 if to == 0 else 1
        off, y_hit = self.contact(to)
        hx = self.homes()[to] + off; self.miss = random.random() < pl.skill + self.rally * .02; self.to = to; self.rally += 1
        tx = hx + random.uniform(-.14, .14) * self.hw * (1 if self.gid != "pingpong" else .4)
        x1 = tx + (side * 75 if self.miss else 0); y1 = self.H - 12 if self.miss else y_hit
        T = g["T"] * random.uniform(.92, 1.1); arc = g["arc"] * random.uniform(.85, 1.15)
        if self.gid == "pingpong":                                  # one bounce on the far half of the table
            bx = self.cx + side * self.hw * random.uniform(.3, .55); ty = self.H - 66
            segs = [(x0, y0, bx, ty, T * .6, arc * .55), (bx, ty, x1, y1, T * .45, arc * .25)]
        else: segs = [(x0, y0, x1, y1, T, arc)]
        self.flight = Flight(segs); self.total = sum(s[4] for s in segs); self.age = 0.0
        pl.tx = tx - off - (side * 30 if self.miss else 0)
    def play(self, dt):
        self.age += dt; pl = self.p[self.to]
        if self.gid == "volley" and not self.miss and pl.jump_t is None and self.total - self.age < .36: pl.jump(self.LEAP)
        if self.flight.step(dt):
            if self.miss: self.point(1 - self.to)
            else:
                pl.swing = .3; pl.face = 1 if self.to == 0 else -1
                self.send(self.to, self.flight.x, self.flight.y)
    def arms(self, i, p, dt):
        """Written for a player facing right (hitting hand on the right), mirrored for the other side."""
        d = 1 if i == 0 else -1; volley = self.gid == "volley"
        mirror = lambda q: q if d > 0 else (270 - q[0], q[1])
        left, right = self.idle_arms(p)
        hit, free = (right, left) if d > 0 else (mirror(left), mirror(right))
        ang, quick = 30, 18
        if p.mood == "joy": ang = -15
        elif p.mood == "sad": ang = 165
        if self.phase == "play":
            rem = self.total - self.age if self.to == i and self.flight else 9
            free = (50, 300) if p.jump_t is None else (48, 232)
            if p.swing > 0: hit, ang, quick = ((226, 318) if volley else (214, 226)), (0 if volley else -30), 26          # follow through
            elif rem < .14: hit, ang, quick = *self.HIT[self.gid], 30                                                     # strike
            elif rem < .45: hit, ang, quick = ((224, 232) if volley else (190, 322)), (0 if volley else -70), 22          # wind up
            else: hit, ang = (214, 300), 35                                                                               # ready
        racket = None if volley else "paddle" if self.gid == "pingpong" else "racket"
        a, b = (free, hit) if d > 0 else (mirror(hit), mirror(free))
        p.pose_arms(dt, a, b, racket, 1 if d > 0 else 0, ang * d, quick)
    def draw_back(self, cr):
        super().draw_back(cr); g = self.CFG[self.gid]; H, cx = self.H, self.cx
        if self.gid == "pingpong":
            w = self.hw * .75
            cr.set_source_rgb(.1, .45, .35); cr.rectangle(cx - w, H - 60, 2 * w, 10); cr.fill()
            cr.set_source_rgb(.85, .9, .95); cr.rectangle(cx - w, H - 61, 2 * w, 2); cr.fill()
            cr.set_source_rgb(.2, .25, .35); cr.set_line_width(5)
            for x in (cx - w + 14, cx + w - 14): cr.move_to(x, H - 50); cr.line_to(x, H); cr.stroke()
            self.draw_net(cr, H - 60, g["net"] - 42, 13, 30)
        else:
            h = g["net"]; self.draw_net(cr, H, h, 17, h if self.gid == "tennis" else 58)     # volleyball: open under the net

    def draw_net(self, cr, floor, h, w, depth):
        """Seen a little from the side: the near post on the left, the far one on the right and higher."""
        cx, rise = self.cx, w * .55; top = floor - h
        a, b = (cx - w, top + rise / 2), (cx + w, top - rise / 2)            # tops of the two posts
        depth = min(depth, h - rise)
        cr.save()
        def band():
            cr.move_to(*a); cr.line_to(*b); cr.line_to(b[0], b[1] + depth); cr.line_to(a[0], a[1] + depth); cr.close_path()
        band(); cr.set_source_rgba(.1, .13, .22, .28); cr.fill_preserve(); cr.clip()
        cr.set_line_width(1.3); cr.set_source_rgb(.5, .56, .7)
        x = a[0]
        while x <= b[0]:
            cr.move_to(x, b[1] - 2); cr.line_to(x, a[1] + depth); x += 5.5
        y = 7.0
        while y < depth:
            cr.move_to(a[0], a[1] + y); cr.line_to(b[0], b[1] + y); y += 7
        cr.stroke(); cr.restore(); cr.save()
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for width, col in ((6, (.16, .2, .3)), (3.4, (1, 1, 1))):            # the tape along the top
            cr.set_line_width(width); cr.set_source_rgb(*col); cr.move_to(*a); cr.line_to(*b); cr.stroke()
        cr.set_line_width(5); cr.set_source_rgb(.55, .61, .75)
        for x, y in (a, b): cr.move_to(x, floor); cr.line_to(x, y - 3); cr.stroke()
        cr.restore()

class Football(Match):
    target = 3
    def half_width(self): return 340
    def homes(self): return [self.cx - self.hw * .62, self.cx + self.hw * .62]
    def goal_x(self, i): return self.cx + (-1 if i == 0 else 1) * (self.hw + 55)
    def begin(self):
        self.phase, self.t = "play", 0.0; self.banner = ""
        for p, x in zip(self.p, self.homes()): p.tx = x
        k = random.randrange(2); self.kick(k, self.cx)
    def kick(self, frm, x0):
        """frm kicks toward the other side; the defender saves it or it goes in."""
        to = 1 - frm; pl = self.p[to]; self.to = to; self.goal = random.random() < pl.skill + .04
        stop = random.uniform(self.cx + (-1 if to == 0 else 1) * self.hw * .3, self.homes()[to])
        x1 = self.goal_x(to) if self.goal else stop; y = self.H - 16
        T = random.uniform(.8, 1.15); arc = random.choice((0, 0, 45, 95))
        self.flight = Flight([(x0, y, x1, y, T, 0 if arc == 0 else arc)])
        pl.tx = stop + (random.choice((-1, 1)) * 90 if self.goal else 0)
        if self.goal and arc: pl.jump(30)
        self.p[frm].swing = .25; self.p[frm].tx = self.homes()[frm] + random.uniform(-60, 60)
    def play(self, dt):
        if self.flight.step(dt):
            if self.goal: self.point(1 - self.to, "جوووول! " + self.p[1 - self.to].name)
            else: self.kick(self.to, self.flight.x)
    def arms(self, i, p, dt):
        if self.phase != "play" or not self.flight: return super().arms(i, p, dt)
        d = 1 if i == 0 else -1; rem = self.flight.segs[0][4] - self.flight.t
        mirror = lambda q: q if d > 0 else (270 - q[0], q[1])
        if p.swing > 0: a, b = (40, 258), (206, 334)                      # balance while kicking
        elif self.to == i and rem < .45: a, b = (66, 346), (232, 326)     # both hands low for the ball
        elif self.to == i: a, b = (34, 290), (236, 290)                   # keeper: arms wide
        else: return super().arms(i, p, dt)
        if d > 0: p.pose_arms(dt, a, b, quick=22)
        else: p.pose_arms(dt, mirror(b), mirror(a), quick=22)
    def draw_back(self, cr):
        super().draw_back(cr)
        for i in (0, 1):
            gx = self.goal_x(i); d = -1 if i == 0 else 1; h = 105
            cr.set_source_rgba(1, 1, 1, .35); cr.set_line_width(1)
            for k in range(7):
                cr.move_to(gx + d * k * 7, self.H - h + k * 3); cr.line_to(gx + d * k * 7, self.H); cr.stroke()
                cr.move_to(gx, self.H - h + k * 16); cr.line_to(gx + d * 44, self.H - h + 14 + k * 14); cr.stroke()
            cr.set_source_rgb(1, 1, 1); cr.set_line_width(6); cr.move_to(gx, self.H); cr.line_to(gx, self.H - h); cr.line_to(gx + d * 44, self.H - h + 16); cr.line_to(gx + d * 44, self.H); cr.stroke()

class Basket(Match):
    """Take turns: dribble, jump, shoot at the hoop on the far side; the other one tries to block."""
    HOOP = 215
    def half_width(self): return 320
    def homes(self): return [self.cx - self.hw * .5, self.cx + self.hw * .5]
    def hoop_x(self, i): return self.cx + (1 if i == 0 else -1) * (self.hw + 40)        # the hoop player i shoots at
    def begin(self):
        self.banner = ""; self.turn = random.randrange(2) if not sum(self.score) else 1 - self.turn
        self.take(self.turn)
    def take(self, i):
        self.phase, self.t, self.turn, self.flight, self.shot = "play", 0.0, i, None, False
        a, b = self.p[i], self.p[1 - i]; d = 1 if i == 0 else -1
        a.tx = self.cx + d * random.uniform(-.1, .35) * self.hw; b.tx = a.tx + d * 120
    def play(self, dt):
        i = self.turn; a, b = self.p[i], self.p[1 - i]; d = 1 if i == 0 else -1
        if not self.shot:
            hand = a.x + d * (68 * a.cube.s + 14); u = (self.t * 2.4) % 1
            self.flight = Flight([(hand, 0, hand, 0, 1, 0)]); self.flight.y = self.H - 16 - abs(math.sin(u * math.pi)) * a.height * .42
            if a.arrived() and self.t > 1.3:
                self.shot = True; a.jump(60); b.jump(70); self.inside = random.random() < .62 - a.skill
                hx, hy = self.hoop_x(i), self.H - self.HOOP
                self.flight = Flight([(a.x + d * 30, self.H - a.height - 25, hx + (0 if self.inside else -d * 24), hy - 6, 1.05, 130)]); self.shot_done = False
        elif self.flight.step(dt):
            if not self.shot_done:
                self.shot_done = True; hx, hy = self.hoop_x(i), self.H - self.HOOP
                if self.inside: self.flight = Flight([(hx, hy, hx, self.H - 16, .5, 0)])
                else: self.flight = Flight([(self.flight.x, self.flight.y, b.x, self.H - b.height * .6, .8, 70)]); b.tx = b.x
            elif self.inside: self.point(i, "سلّة! " + a.name)
            else: self.take(1 - i)
    def arms(self, i, p, dt):
        if self.phase != "play": return super().arms(i, p, dt)
        d = 1 if i == self.turn else -1
        d = d if self.turn == 0 else -d                                   # which way he faces
        mirror = lambda q: q if d > 0 else (270 - q[0], q[1])
        def both(a, b, quick=20):
            if d > 0: p.pose_arms(dt, a, b, quick=quick)
            else: p.pose_arms(dt, mirror(b), mirror(a), quick=quick)
        if i == self.turn:
            if not self.shot:                                             # dribbling: the hand rides on the ball
                top = self.flight.y - 16 if self.flight else self.H
                both((48, 300), (234, clamp(p.units(p.x, top)[1], 262, 334)), 34)
            elif p.jump_t is not None and p.jump_t < .4: both((48, 200), (224, 186), 30)      # shoot
            else: both((60, 300), (230, 232))                             # wrist still up
        elif p.jump_t is not None: both((46, 196), (224, 196), 30)        # block
        elif not self.shot: both((28, 296), (242, 296))                   # guard
        else: super().arms(i, p, dt)
    def draw_back(self, cr):
        super().draw_back(cr)
        for i in (0, 1):
            hx = self.hoop_x(i); d = 1 if i == 0 else -1; hy = self.H - self.HOOP
            cr.set_source_rgb(.55, .6, .72); cr.set_line_width(7); cr.move_to(hx + d * 34, self.H); cr.line_to(hx + d * 34, hy - 30); cr.stroke()
            cr.set_source_rgb(.95, .97, 1); cr.rectangle(hx + d * 24 - 5, hy - 55, 10, 62); cr.fill()
            cr.set_source_rgb(.95, .35, .12); cr.set_line_width(5); cr.move_to(hx - 22, hy); cr.line_to(hx + 22, hy); cr.stroke()
            cr.set_source_rgba(1, 1, 1, .7); cr.set_line_width(1.5)
            for k in range(-2, 3): cr.move_to(hx + k * 10, hy + 2); cr.line_to(hx + k * 6, hy + 28); cr.stroke()

class Middle(Match):
    """Two throw over the one in the middle; if he catches it, the thrower takes his place. First to 2 catches wins."""
    target = 2
    def half_width(self): return 280
    def homes(self): return [self.cx - self.hw, self.cx, self.cx + self.hw]
    def begin(self):
        self.banner = ""
        if not hasattr(self, "seat"): self.seat = [0, 1, 2]           # seat[0] left, seat[1] middle, seat[2] right: player numbers
        self.holder = 0; self.throws = 0
        for s, x in enumerate(self.homes()): self.p[self.seat[s]].tx = x
        self.phase, self.t, self.flight = "play", 0.0, None
    def play(self, dt):
        if not self.flight:
            if self.t < .9 or not all(p.arrived() for p in self.p): return
            a = self.p[self.seat[self.holder]]; to = 2 - self.holder; b = self.p[self.seat[to]]; m = self.p[self.seat[1]]
            self.throws += 1; self.caught = random.random() < min(.55, .12 + .05 * self.throws) - m.skill * .3
            end = (m.x, self.H - m.height - 45) if self.caught else (b.x, self.H - b.height * .65)
            x0, y0 = self.held(a); self.thrower = self.seat[self.holder]
            self.flight = Flight([(x0, y0, end[0], end[1], 1.0, 150 if not self.caught else 110)]); a.swing = .3; self.age = 0.0
            m.tx = self.cx + random.uniform(-60, 60); return
        self.age += dt; m = self.p[self.seat[1]]
        if m.jump_t is None and .55 < self.age < .7: m.jump(75)
        if self.flight.step(dt):
            if self.caught:
                got, thrower = self.seat[1], self.seat[self.holder]
                self.seat[1], self.seat[self.holder] = thrower, got; self.point(got, self.p[got].name + " مسكها!")
            else: self.holder = 2 - self.holder; self.flight, self.t = None, .4

    def arms(self, i, p, dt):
        if self.phase != "play": return super().arms(i, p, dt)
        holder, middle = self.seat[self.holder], self.seat[1]
        if not self.flight:
            if i == holder and p.arrived(): p.pose_arms(dt, (98, 318), (172, 318))
            elif i == middle and p.arrived(): p.pose_arms(dt, (30, 262), (240, 262))
            else: super().arms(i, p, dt)
            return
        target = self.seat[1] if self.caught else self.seat[2 - self.holder]
        if i == self.thrower:
            if p.swing > 0: d = 1 if self.p[target].x > p.x else -1; p.pose_arms(dt, *self.aim(p, p.cube.px + d * 60, p.cube.py - p.height, 40), quick=26)
            else: super().arms(i, p, dt)
        elif i == middle or i == target: p.pose_arms(dt, *self.aim(p, self.flight.x, self.flight.y))
        else: super().arms(i, p, dt)
    def draw_front(self, cr):
        super().draw_front(cr)
        if self.phase == "play" and not self.flight and self.t >= .5:
            a = self.p[self.seat[self.holder]]
            if a.arrived(): self.draw_ball(cr, *self.held(a))

class Rope(Match):
    """Two turn the rope, one jumps until he trips; everyone gets one go. The most jumps wins."""
    def half_width(self): return 190
    def homes(self): return [self.cx - self.hw, self.cx, self.cx + self.hw]
    def begin(self):
        self.jumper = getattr(self, "jumper", -1) + 1
        if self.jumper >= len(self.p): self.finish(); return
        others = [i for i in range(len(self.p)) if i != self.jumper]
        self.ends = others; spots = self.homes()                     # with two players the far end of the rope is tied to a post
        self.p[others[0]].tx, self.p[self.jumper].tx = spots[0], spots[1]
        if len(others) > 1: self.p[others[1]].tx = spots[2]
        self.phase, self.t, self.banner, self.angle = "play", 0.0, "", math.pi; self.trip_at = None; self.n = 0
    def finish(self, winner=None):
        super().finish(winner)
    def play(self, dt):
        j = self.p[self.jumper]
        if self.t < 1.0 or not all(p.arrived() for p in self.p): return
        before = int(self.angle / math.tau); speed = math.tau * (1.05 + .035 * self.n)
        self.angle += speed * dt
        for i in self.ends: self.p[i].swing = .1
        phase = (self.angle % math.tau) / math.tau                  # 0 = rope at the feet
        if j.jump_t is None and .78 < phase < .9:
            if random.random() < .012 + j.skill * .25 + self.n * .004: self.trip_at = before + 1
            if self.trip_at is None: j.jump(min(70, j.height * .5))
        if int(self.angle / math.tau) > before:
            if self.trip_at is not None:
                self.phase, self.t = "point", 0.0; self.banner = "%s نط %s" % (j.name, ar(self.n)); j.mood = "dizzy"
                for i in self.ends: self.p[i].mood = "joy"
            else: self.n += 1; self.score[self.jumper] = self.n
    def point(self, i, why=""): pass
    def arms(self, i, p, dt):
        if self.phase != "play": return super().arms(i, p, dt)
        if i == self.jumper:
            if p.jump_t is None: p.pose_arms(dt, (48, 310), (222, 310))
            else: p.pose_arms(dt, (36, 262), (234, 262))
            return
        turning = self.t >= 1.0 and all(q.arrived() for q in self.p)
        x, y = 222 + (12 * math.sin(self.angle) if turning else 0), 286 + (26 * math.cos(self.angle) if turning else 16)
        if not p.arrived(): super().arms(i, p, dt)
        elif i == self.ends[0]: p.pose_arms(dt, (62, 322), (x, y), quick=40)            # left end: right hand turns
        else: p.pose_arms(dt, (270 - x, y), (208, 322), quick=40)
    def update(self, dt):
        if self.phase == "point" and self.t > 1.8:
            for p in self.p: p.mood = None
            self.begin()
        else: super().update(dt)
    target = 10 ** 6
    def draw_front(self, cr):
        super().draw_front(cr)
        if self.phase != "play": return
        a = self.p[self.ends[0]]
        x0, y0 = a.hand(1)
        if len(self.ends) > 1: x1, y1 = self.p[self.ends[1]].hand(0)
        else:
            x1, y1 = self.homes()[2], self.H - 92 * a.cube.s
            cr.set_source_rgb(.55, .34, .2); cr.set_line_width(9); cr.move_to(x1, self.H); cr.line_to(x1, y1 - 8); cr.stroke()
        mid = (y0 + y1) / 2; bottom = self.H - 4; dip = mid + (bottom - mid) * math.cos(self.angle) * (1 if math.cos(self.angle) > 0 else 1.7)
        cr.set_source_rgb(.95, .35, .45); cr.set_line_width(4)
        cr.move_to(x0, y0); cr.curve_to(x0 + 70, dip + (dip - mid) * .3, x1 - 70, dip + (dip - mid) * .3, x1, y1); cr.stroke()

class Tug(Match):
    """Tug of war: pull until the other one is dragged over the line. First to 3."""
    target = 3
    def half_width(self): return 120
    def begin(self):
        self.phase, self.t, self.banner, self.pull, self.force, self.wait = "play", 0.0, "", 0.0, 0.0, 0.0
        for p, x in zip(self.p, self.homes()): p.tx = x
    def play(self, dt):
        self.wait -= dt
        if self.wait <= 0:                                    # a new heave; the clumsier one gives way a bit more often
            self.wait = random.uniform(.35, .7); power = 80 + self.t * 9
            self.force = random.uniform(-power, power) + (self.p[0].skill - self.p[1].skill) * 250
        self.pull += self.force * dt
        for p, x in zip(self.p, self.homes()): p.tx = x + self.pull
        if abs(self.pull) > 70:
            w = 1 if self.pull > 0 else 0; self.point(w, self.p[w].name + " شدّه!"); self.p[1 - w].mood = "dizzy"
    def arms(self, i, p, dt):
        if self.phase != "play": return super().arms(i, p, dt)
        heave = 8 * math.sin(p.clock * 14)
        if i == 0: p.pose_arms(dt, (178 + heave, 322), (232 + heave, 312), quick=30)
        else: p.pose_arms(dt, (38 - heave, 312), (92 - heave, 322), quick=30)
    def draw_front(self, cr):
        super().draw_front(cr)
        if self.phase not in ("play", "ready"): return
        a, b = self.p; pts = [a.hand(0), a.hand(1), b.hand(0), b.hand(1)]
        cr.save(); cr.set_line_cap(cairo.LINE_CAP_ROUND)
        for width, col in ((7, (.35, .22, .1)), (4, (.82, .62, .32))):
            cr.set_line_width(width); cr.set_source_rgb(*col); cr.move_to(pts[0][0] - 14, pts[0][1] + 14)
            for q in pts: cr.line_to(*q)
            cr.line_to(pts[3][0] + 14, pts[3][1] + 14); cr.stroke()
        mx, my = (pts[1][0] + pts[2][0]) / 2, (pts[1][1] + pts[2][1]) / 2                # the red rag that shows who is winning
        cr.set_source_rgb(.92, .2, .25); cr.move_to(mx - 7, my); cr.line_to(mx + 7, my); cr.line_to(mx, my + 20); cr.close_path(); cr.fill()
        cr.set_source_rgba(1, 1, 1, .8); cr.set_line_width(3); cr.move_to(self.cx, self.H); cr.line_to(self.cx, self.H - 16); cr.stroke(); cr.restore()

class Pillow(Match):
    """Pillow fight: they take turns swinging; the other one may hop out of the way. First to 4 hits."""
    target = 4
    def half_width(self): return 168 * self.p[0].cube.s
    def begin(self):
        self.turn = 1 - getattr(self, "turn", random.randrange(2)); self.phase, self.t, self.banner = "play", 0.0, ""; self.dodged = None; self.puff = None
        for p, x in zip(self.p, self.homes()): p.tx = x
    def play(self, dt):
        other = self.p[1 - self.turn]
        if self.dodged is None and self.t > .75:                 # decided once per swing
            self.dodged = random.random() < .2 + other.skill
            if self.dodged: other.jump(95)
        if self.t > 1.0:
            if other.jump_t is None:
                self.puff = (other.x, self.H - other.height * .62); self.point(self.turn, "طاخ! " + self.p[self.turn].name); other.mood = "dizzy"
            else:
                self.turn = 1 - self.turn; self.t, self.dodged = 0.0, None
    def angle(self, i):
        """Where the pillow points: up and back to wind up, then down on the other one's head."""
        d = 1 if i == 0 else -1
        if self.phase == "play" and i == self.turn:
            if self.t < .75: return -d * min(1.0, self.t / .5) * 1.0
            return d * min(1.45, -1.0 + (self.t - .75) / .25 * 2.45)
        if self.phase == "point" and i == self.turn and self.t < .4: return d * 1.45
        return d * .25
    def arms(self, i, p, dt):
        d = 1 if i == 0 else -1; a = self.angle(i)
        hand = (135 + d * 60 + 45 * math.sin(a), 290 - 45 * math.cos(a)); free = (135 - d * 75, 320)
        p.pose_arms(dt, *((free, hand) if d > 0 else (hand, free)), quick=30)
    def draw_front(self, cr):
        super().draw_front(cr)
        for i, p in enumerate(self.p):
            x, y = p.hand(1 if i == 0 else 0); k = p.cube.s / .42
            cr.save(); cr.translate(x, y); cr.rotate(self.angle(i)); cr.scale(k * .8, k * .8)
            cr.move_to(-17, -4); cr.curve_to(-24, -20, -24, -42, -18, -56); cr.curve_to(-6, -50, 6, -50, 18, -56)
            cr.curve_to(24, -42, 24, -20, 17, -4); cr.curve_to(6, -10, -6, -10, -17, -4); cr.close_path()
            cr.set_source_rgb(1, .98, .93); cr.fill_preserve(); cr.set_source_rgb(.3, .36, .55); cr.set_line_width(2.5); cr.stroke()
            cr.set_source_rgb(*((.35, .6, .95) if i == 0 else (.95, .45, .55))); cr.set_line_width(5)
            for yy in (-40, -24): cr.move_to(-17, yy); cr.curve_to(-6, yy + 4, 6, yy + 4, 17, yy); cr.stroke()
            cr.restore()
        if self.phase == "point" and self.puff and self.t < 1.2:                       # feathers everywhere
            x, y = self.puff
            for n in range(14):
                a = n * 2.4; r = 18 + self.t * (40 + n * 5)
                cr.save(); cr.translate(x + math.cos(a) * r, y + math.sin(a) * r * .7 + self.t * self.t * 40); cr.rotate(a + self.t * 6); cr.scale(1, .35)
                cr.arc(0, 0, 7, 0, math.tau); cr.set_source_rgba(1, 1, 1, 1 - self.t / 1.2); cr.fill_preserve(); cr.set_source_rgba(.5, .55, .7, 1 - self.t / 1.2); cr.set_line_width(1.5); cr.stroke(); cr.restore()

class Chairs(Match):
    """Musical chairs: they dance round, the music stops, and there is one chair too few. Two times left standing loses."""
    target = 2
    sit = out = None
    def half_width(self): return 230
    def homes(self): return [self.cx + self.hw * (2 * i / (len(self.p) - 1) - 1) for i in range(len(self.p))]
    def seats(self): return [self.cx] if len(self.p) == 2 else [self.cx - 62, self.cx + 62]
    def begin(self):
        self.phase, self.t, self.banner = "play", 0.0, ""; self.music = random.uniform(3.0, 6.0); self.sit = None; self.out = None
    def play(self, dt):
        if self.sit is None:
            if self.t < self.music:
                for i, p in enumerate(self.p): p.tx = self.cx + self.hw * math.sin(self.t * 1.5 + i * math.tau / len(self.p)); p.mood = "joy"
                return
            self.out = random.choices(range(len(self.p)), weights=[.3 + p.skill * 2 for p in self.p])[0]
            sitters = sorted((i for i in range(len(self.p)) if i != self.out), key=lambda i: self.p[i].x)
            self.sit = dict(zip(sitters, self.seats())); self.stopped = self.t
            for i, p in enumerate(self.p):
                p.mood = None; p.tx = self.sit.get(i, self.cx + (-self.hw if p.x < self.cx else self.hw))
        elif self.t - self.stopped > 1.3 or all(p.arrived() for p in self.p):
            out = self.out; self.score[out] += 1; self.phase, self.t = "point", 0.0; self.banner = "من غير كرسي: " + self.p[out].name
            for j, p in enumerate(self.p): p.mood = "dizzy" if j == out else "joy"; p.tx = self.sit.get(j, p.x)
    def finish(self, winner=None):
        self.sit = None; super().finish(min(range(len(self.p)), key=lambda i: self.score[i]))
    def arms(self, i, p, dt):
        if self.phase == "play" and self.sit is None:
            s = 26 * math.sin(p.clock * 9 + i); return p.pose_arms(dt, (48, 260 + s), (222, 260 - s), quick=25)       # dancing
        super().arms(i, p, dt)
        if self.sit and i in self.sit and abs(p.x - self.sit[i]) < 4: p.cube.py = self.H - 17; p.cube.pose = "idle"; p.cube.leg = "tuck"
    def draw_back(self, cr):
        super().draw_back(cr)
        for x in self.seats():
            cr.save(); cr.set_line_cap(cairo.LINE_CAP_ROUND)
            for width, col in ((10, (.28, .16, .07)), (6, (.75, .5, .25))):
                cr.set_line_width(width); cr.set_source_rgb(*col)
                for dx in (-42, 42): cr.move_to(x + dx, self.H - 4); cr.line_to(x + dx, self.H - 116)          # legs and back posts
                cr.stroke()
            for top, tall in ((116, 30), (40, 13)):                                   # the back rest and the seat
                cr.rectangle(x - 46, self.H - top, 92, tall); cr.set_source_rgb(.86, .24, .28); cr.fill_preserve()
                cr.set_source_rgb(.28, .16, .07); cr.set_line_width(2.5); cr.stroke()
            cr.restore()
    def draw_front(self, cr):
        super().draw_front(cr)
        if self.phase == "play":
            if self.sit is None:
                for n in range(5):
                    u = (self.t * .5 + n * .2) % 1
                    text(cr, "♪" if n % 2 else "♫", self.cx - 180 + n * 90 + 12 * math.sin(u * 7), self.H - 190 - u * 80, 20, (1, .82, .25))
            else: text(cr, "الأغنية وقفت!", self.cx, self.H - 289, 15, (1, .82, .25), (.07, .1, .2, .92))

KINDS = dict(tug=Tug, pillow=Pillow, chairs=Chairs, pingpong=Net, tennis=Net, volley=Net, basket=Basket, football=Football, middle=Middle, rope=Rope)

# --------------------------------------------------------------------------- the family
FLY_HEIGHT, FLY_RAMP, FLY_CLIMB = 420, 190, 520        # how high he flies over a game, how early he takes off, how fast he climbs
class Family:
    def __init__(self, main, make_cube, lines):
        """make_cube(size, style) -> a new Cube; `main` is the user's own Cube."""
        self.main, self.make_cube, self.lines = main, make_cube, lines
        self.members = {}; self.match = None
    # -- calling and sending home
    def call(self, key):
        c = self.members.get(key)
        if c:
            if c.mode == "pop" and c.pop_dir < 0: c.pop_dir = 1; c.pop_t = 0.0
            return
        b = BROTHERS[key]; c = self.make_cube(b["size"], key); c.t = clamp(self.main.px + (-230 if key == "big" else 230), 80, c.W - 80)
        c.on_popped = lambda: c.say(self.lines.pick("family_%s_hello" % key), 4.0, mood="w")
        self.members[key] = c
    def dismiss(self, key=None):
        self.stop()
        for k, c in list(self.members.items()):
            if key in (None, k) and not (c.mode == "pop" and c.pop_dir < 0):
                if c.mode == "sleep": c.t = clamp(c.px, 60, c.W - 60); c.anchor = c.home_anchor; c.timers = []
                c.mode = "pop"; c.pop_dir = -1; c.pop_t = 0.0; c.ride = None; c.lift = 0.0; c.props = None; c.say(self.lines.pick("family_bye"), 1.0, mood="w")
    # -- games
    def cube(self, k): return self.main if k == "main" else self.members.get(k)
    def asleep(self, k): c = self.cube(k); return bool(c) and c.mode == "sleep"
    def present(self):
        """Everyone on the screen and not on his way out."""
        return ["main"] + [k for k, m in self.members.items() if not (m.mode == "pop" and m.pop_dir < 0)]
    def arrange(self, gid, keys):
        """Who really plays: a sleeper is left in bed and the others play. Returns (game, players, why not)."""
        if len(keys) != GAMES[gid][1]: return gid, keys, "اللعبة دي محتاجة %s" % ar(GAMES[gid][1])
        if any(k not in self.present() for k in keys): return gid, keys, "نادي على إخواته الأول."
        if "main" in keys and self.main.away: return gid, keys, "%s مستخبّي.. نادي عليه الأول." % self.lines.cube_name
        awake = [k for k in keys if not self.asleep(k)]
        if len(awake) < len(keys):
            need = min(len(keys), 2)
            awake += [k for k in self.present() if k not in keys and not self.asleep(k)][:max(0, need - len(awake))]
            if len(awake) < 2: return gid, awake, "مفيش غير واحد صاحي.. مايلعبش لوحده."
            if gid == "middle" and len(awake) == 2: gid = "volley"      # nobody to stand in the middle
        return gid, awake, None
    def can_play(self, gid, keys):
        """None when the match can start, else why not."""
        gid, keys, why = self.arrange(gid, keys)
        if why: return why
        if "main" in keys and self.main.grudge and not self.asleep("main"): return self.lines.pick("family_angry")
        if self.main.suspended or self.main.quiet: return "مش وقت لعب دلوقتي."
        return None
    def start(self, gid, keys):
        why = self.can_play(gid, keys)
        if why: return why
        gid, keys, _ = self.arrange(gid, keys)
        self.stop()
        players = []
        for k in keys:
            c = self.main if k == "main" else self.members[k]
            name, skill, run = (self.lines.cube_name, MAIN_SKILL, MAIN_RUN) if k == "main" else (self.lines.bro_names[k], BROTHERS[k]["skill"], BROTHERS[k]["run"])
            self.take(c); players.append(Player(k, c, name, skill, run))
        self.match = KINDS[gid](gid, players, self.main.W, self.main.H)
        return None
    def take(self, c):
        """A cube stops what it is doing and walks onto the court."""
        x = clamp(c.px, 60, c.W - 60); c.mode = "play"; c.ride = None; c.lift = 0.0; c.props = None; c.bubble = None; c.override = None; c.fall = None
        c.action = "idle"; c.anchor = c.home_anchor; c.px, c.py, c.rot = x, c.H, 0.0; c.scale = 1.0
    def release(self, c):
        if c.mode == "play":
            c.props = None
            c.t = clamp(c.px, 60, c.W - 60); c.mode = "roam"; c.action = "idle"; c.action_t = random.uniform(.6, 2.0); c.mood = "w"; c.kind = "happy"
    def carry_on(self, gid, keys):
        """Somebody went to bed in the middle of a match: the ones still awake keep playing."""
        self.stop()
        return self.start(gid, keys)
    def stop(self):
        m, self.match = self.match, None
        if m:
            for p in m.p: self.release(p.cube)
    # -- per frame
    def update_match(self, dt, busy):
        """Runs before the cubes' own update. `busy` = a reminder or alarm needs the main Cube."""
        m = self.match
        if not m: return
        if busy or any(p.cube.mode != "play" for p in m.p) or self.main.suspended or self.main.quiet: self.stop(); return
        if any(p.cube.near for p in m.p): return            # the mouse is on a player: the game holds still
        m.update(dt)
        if m.done:
            w = m.p[m.winner]; self.stop(); w.cube.say(self.lines.pick("family_win"), 4.0, mood="w"); w.cube.react(3.0, kind="joy", pose="up")
    def update(self, dt):
        for k, c in list(self.members.items()):
            c.quiet = self.main.quiet; c.quiet_kind = self.main.quiet_kind; c.ride_cool = float("inf"); c.update(dt)
            n = sleep.left(c); c.timers = [("sleep", n, n / c.sl["total"])] if n else []
            if c.mode == "out": del self.members[k]
        self.fly_over(dt)
    def fly_over(self, dt):
        """While two play, whoever is left out flies over the court instead of walking through them."""
        m = self.match; playing = {p.key for p in m.p} if m else set()
        for k in ["main"] + list(self.members):
            c = self.cube(k); air = getattr(c, "air", 0.0)
            floor = c.mode == "roam" and c.t % (2 * (c.W + c.H)) < c.W or c.mode == "sleep" and c.sl["phase"] == "walk"
            if not floor or k in playing:
                if air and c.mode != "fall" and c.props and c.props[:2] == ("g", "cape"): c.props = None
                c.air = 0.0; continue
            want = 0.0
            if m:
                x0, x1 = m.cx - m.hw - 60, m.cx + m.hw + 60; outside = max(x0 - c.px, c.px - x1, 0.0)
                want = max(0.0, min(1.0, 1 - outside / FLY_RAMP)) * FLY_HEIGHT
            air += clamp(want - air, -FLY_CLIMB * dt, FLY_CLIMB * dt); c.air = air
            if air < 1: continue
            c.py = c.H - air
            if c.mode == "roam":                                   # no stopping (or turning back) in mid-air
                if getattr(c, "air_dir", None) is None: c.air_dir = 1 if c.dir >= 0 else -1
                c.dir = c.air_dir; c.action = "roll"; c.action_t = max(c.action_t, .6); c.speed = max(c.speed, 150)
                c.ride = None; c.lift = 0.0; c.anchor = c.home_anchor; c.rot = 6.0 * c.air_dir
                c.props = ("g", "cape", int(c.clock * 14) % 12, 0); c.pose = "up"; c.leg = "stand"; c.kind = "joy"
        for k in ["main"] + list(self.members):
            c = self.cube(k)
            if getattr(c, "air", 0.0) < 1: c.air_dir = None
    def resize(self, W, H):
        self.stop()
        for c in self.members.values(): c.W, c.H = W, H; c.t = clamp(c.px, 60, W - 60)
    # -- drawing and areas
    def draw_back(self, cr):
        if self.match and not self.main.suspended: self.match.draw_back(cr)
        for c in self.members.values(): c.draw(cr)
    def draw_front(self, cr):
        if self.match and not self.main.suspended: self.match.draw_front(cr)
    def rects(self):
        """Everything that has to be repainted."""
        out = [self.match.rect()] if self.match else []
        for c in self.members.values():
            out.append(c.bbox(full=True))
            if c.mode == "sleep": out.append(sleep.rect(c))
            if c.timers_rect: out.append(c.timers_rect)
            if c.bubble and getattr(c, "bubble_rect", None): out.append(c.bubble_rect)
        return out
    def hit(self, x, y):
        for k, c in self.members.items():
            x0, y0, x1, y1 = c.bbox()
            if x0 <= x <= x1 and y0 <= y <= y1: return k
        return None
