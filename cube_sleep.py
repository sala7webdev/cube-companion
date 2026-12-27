"""Cube's sleep: he walks to the edge of the screen, pulls his bed out of his backpack, lies down and
sleeps until the time the user chose is over, then packs up and gets back to work.

Phases: walk -> unpack -> lie -> asleep -> rise -> pack. The state lives in cube.sl."""
import math
import cairo

UNPACK, LIE, RISE, PACK = 2.2, .8, .8, 1.4
WALK = 170

def clamp(v, a, b): return max(a, min(b, v))
def smooth(u): u = clamp(u, 0, 1); return u * u * (3 - 2 * u)

def start(c, seconds, others=()):
    """others = the other cubes already in bed, so that the beds stand next to each other."""
    side = -1 if c.px < c.W / 2 else 1
    used = {o.sl["slot"] for o in others if o is not c and o.mode == "sleep" and o.sl["side"] == side}
    slot = min(set(range(4)) - used)
    c.sl = dict(phase="walk", t=0.0, side=side, slot=slot, left=float(seconds), total=float(seconds))
    c.mode = "sleep"; c.ride = None; c.lift = 0.0; c.props = None; c.override = None; c.bubble = None; c.fall = None
    c.py, c.rot, c.scale, c.sx, c.sy = c.H, 0.0, 1.0, 1.0, 1.0

def left(c):
    """Seconds of sleep still to come (0 when awake or already getting up)."""
    s = getattr(c, "sl", None)
    return s["left"] if c.mode == "sleep" and s and s["phase"] not in ("rise", "pack") else 0.0

def wake(c):
    s = getattr(c, "sl", None)
    if c.mode != "sleep" or not s or s["phase"] in ("rise", "pack"): return
    s["phase"], s["t"] = ("pack", PACK * .5) if s["phase"] in ("walk", "unpack") else ("rise", 0.0)
    c.bubble = None

def geometry(c):
    """Where the bed stands: x of its outer end, its length, the mattress height, where his feet go."""
    s = c.sl; side = s["side"]; h = 313 * c.s
    length, top = h + 46, 30 * c.s + 8
    end = 8 if side < 0 else c.W - 8                       # headboard end, against the edge of the screen
    end -= side * s["slot"] * (length + 130)               # or next to the bed that is already there
    feet = end - side * (h + 20)
    return side, end, length, top, feet

def update(c, dt):
    """Returns True on the frame he is fully awake again."""
    s = c.sl; s["t"] += dt
    if s["phase"] not in ("rise", "pack"): s["left"] -= dt
    side, end, length, top, feet = geometry(c)
    start_x = feet - side * 40                              # beside the bed, where he stands to unpack
    c.anchor = c.home_anchor; c.scale = 1.0; c.sx = c.sy = 1.0; c.props = None
    lie_y = c.H - top - 66 * c.s; lie_rot = 90 * side
    if s["left"] <= 0 and s["phase"] in ("walk", "unpack", "lie", "asleep"): wake(c)
    p, t = s["phase"], s["t"]
    if p == "walk":
        d = start_x - c.px; mv = 0 if c.near else clamp(d, -WALK * dt, WALK * dt); c.px += mv; c.py, c.rot = c.H, 0.0
        step = "stand" if c.near else "walkA" if int(t * 4) % 2 == 0 else "walkB"; c.pose, c.leg = "idle" if c.near else step, step; c.eye = 8 if d > 0 else -8; c.kind = "happy"
        if abs(d) < 3: s["phase"], s["t"] = "unpack", 0.0
    elif p == "unpack":
        c.px, c.py, c.rot = start_x, c.H, 0.0; c.pose, c.leg, c.eye, c.kind = "out", "crouch" if t < 1.0 else "stand", side * 8, "happy"
        if t >= UNPACK: s["phase"], s["t"] = "lie", 0.0
    elif p in ("lie", "rise"):
        u = smooth(t / (LIE if p == "lie" else RISE))
        if p == "rise": u = 1 - u
        c.px = start_x + (feet - start_x) * u; c.py = c.H + (lie_y - c.H) * u - math.sin(u * math.pi) * 50; c.rot = lie_rot * u
        c.pose, c.leg, c.eye, c.kind = "idle", "stand", 0, "sleepy" if p == "lie" else "oh"
        if t >= (LIE if p == "lie" else RISE): s["phase"], s["t"] = ("asleep" if p == "lie" else "pack"), 0.0
    elif p == "asleep":
        c.px, c.py, c.rot = feet, lie_y, lie_rot; c.pose, c.leg, c.eye, c.kind = "idle", "stand", 0, "sleepy"
        b = 1 + .02 * math.sin(t * 2); c.sx = b                                  # breathing
    elif p == "pack":
        c.px, c.py, c.rot = start_x, c.H, 0.0; c.pose, c.leg, c.eye, c.kind = "out", "stand", side * 8, "happy"
        if t >= PACK: return True
    return False

def rr(cr, x, y, w, h, r):
    r = max(0, min(r, w / 2, h / 2))
    cr.new_sub_path(); cr.arc(x + w - r, y + r, r, -math.pi / 2, 0); cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi); cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); cr.close_path()

def box(cr, x, y, w, h, r, fill, line=(.2, .16, .2)):
    rr(cr, x, y, w, h, r); cr.set_source_rgb(*fill); cr.fill_preserve(); cr.set_source_rgb(*line); cr.set_line_width(2); cr.stroke()

def grown(s):
    """0..1: how much of the bed is out of the bag."""
    if s["phase"] == "walk": return 0.0
    if s["phase"] == "unpack": return smooth((s["t"] - .6) / 1.4)
    if s["phase"] == "pack": return 1 - smooth(s["t"] / (PACK * .8))
    return 1.0

def bag_pos(c):
    side, end, length, top, feet = geometry(c)
    return feet - side * 95, c.H

def draw_bag(cr, x, y, k, open_=False):
    w, h = 40 * k, 46 * k
    box(cr, x - w / 2, y - h, w, h, 12 * k, (.93, .38, .22))
    box(cr, x - w * .35, y - h * .5, w * .7, h * .36, 6 * k, (.98, .55, .25))
    cr.set_source_rgb(.45, .2, .15); cr.set_line_width(3)
    cr.arc(x, y - h, w * .24, math.pi, math.tau); cr.stroke()
    if open_: cr.set_source_rgb(.2, .1, .1); cr.rectangle(x - w * .36, y - h + 2, w * .72, 5); cr.fill()

def draw_back(cr, c):
    """Behind him: the backpack on his back while walking, and the bed."""
    s = c.sl; side, end, length, top, feet = geometry(c); k = c.s / .42
    if s["phase"] == "walk": draw_bag(cr, c.px - (30 * k if c.eye > 0 else -30 * k), c.H - 24 * k, k * .95); return
    g = grown(s); bx, by = bag_pos(c)
    draw_bag(cr, bx, by, k, open_=s["phase"] in ("unpack", "pack"))
    if g <= .02: return
    cr.save()
    # the bed comes out of the bag: it starts small at the bag and grows into place
    mid = end - side * length / 2
    cr.translate(bx + (mid - bx) * g, c.H - (1 - g) * 80 - math.sin(g * math.pi) * 30); cr.scale(g, g); cr.translate(-mid, 0)
    x0 = min(end, end - side * length); H = 0
    wood = (.55, .34, .2)
    head_x = end - 12 if side > 0 else end
    foot_x = end - length if side > 0 else end + length - 10
    for x, hh in ((head_x, top + 66 * k), (foot_x, top + 26 * k)): box(cr, x, H - hh, 12 if x == head_x else 10, hh, 5, wood)
    box(cr, x0, H - top + 8, length, 12, 4, wood)
    box(cr, x0 + 4, H - top - 6, length - 8, 16, 8, (.96, .97, 1))                    # mattress
    pillow_x = end - 62 * k - 10 if side > 0 else end + 10
    box(cr, pillow_x, H - top - 22 * k - 2, 62 * k, 22 * k + 2, 10, (.72, .85, 1))
    cr.restore()

def draw_front(cr, c):
    """In front of him: the blanket, and the little z's."""
    s = c.sl
    if s["phase"] not in ("lie", "asleep", "rise"): return
    side, end, length, top, feet = geometry(c); k = c.s / .42
    u = smooth(s["t"] / LIE) if s["phase"] == "lie" else 1 - smooth(s["t"] / RISE) if s["phase"] == "rise" else 1.0
    if u <= .05: return
    x0 = feet - 14 if side < 0 else None
    w = 40 * k * u                                          # from his feet up to his chin, the face stays out
    bx = feet - 12 if side > 0 else feet + 12 - (w + 12)
    base = c.H - top + 2; th = 66 * k + (math.sin(s["t"] * 2) * 2 if s["phase"] == "asleep" else 0)
    box(cr, bx, base - th, w + 12, th, 18, (.36, .42, .86), (.2, .22, .5))
    cr.set_source_rgb(1, .82, .25)
    for i in range(3):
        px = bx + (w + 12) * (i + .7) / 3.4; py = base - th * (.35 if i % 2 else .65)
        cr.arc(px, py, 3.5 * k, 0, math.tau); cr.fill()
    fold = bx if side > 0 else bx + w + 2
    box(cr, fold - (0 if side > 0 else 0), base - th, 10, th, 5, (.93, .95, 1), (.2, .22, .5))
    if s["phase"] != "asleep": return
    hx = end - side * 55 * k
    for i in range(3):                                      # z z z drifting up, clear of the countdown
        v = (s["t"] * .45 + i / 3) % 1; size = 9 + 11 * v
        x = hx - side * (105 * k + 40 * v); y = c.H - top - 62 * k - 70 * v
        for colour, lw in (((.1, .13, .25), 5), ((1, 1, 1), 2.6)):
            cr.set_source_rgba(*colour, 1 - v * v); cr.set_line_width(lw); cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.move_to(x, y); cr.line_to(x + size, y); cr.line_to(x, y + size); cr.line_to(x + size, y + size); cr.stroke()

def rect(c):
    """Area to repaint."""
    side, end, length, top, feet = geometry(c)
    xs = (end, feet - side * 140, c.px - side * 80, c.px + side * 80)
    return (min(xs) - 20, c.H - 340 * c.s - 80, max(xs) + 20, c.H)
