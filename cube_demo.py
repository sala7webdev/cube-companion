#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cube desktop companion: Linux demo.

A transparent, click-through overlay covers the work area. Cube rolls along the screen
edges, climbs walls, hangs from the top, jumps, reminds you to drink water and stand up
(his color changes if you ignore him), and can be dragged and dropped from the top.
Only Cube's body accepts mouse input, everything else passes through to your windows.

Run:   python3 cube_demo.py            (right-click Cube for the menu, Quit is in there)
Stop:  right-click > Quit, or  pkill -f cube_demo.py
"""
import os, sys, json, math, random, time, argparse, re
WINDOWS = os.name == "nt"
if not WINDOWS: os.environ.setdefault("GDK_BACKEND", "x11")      # Wayland sessions: use XWayland so windows can be positioned
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Gdk", "3.0")
gi.require_version("Rsvg", "2.0"); gi.require_version("Pango", "1.0"); gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Gdk, GLib, Rsvg, Pango, PangoCairo
import cairo

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cube_art as art
import cube_props as P
import cube_ui as ui
import cube_games as games
import cube_games2 as games2
import cube_commands as commands
import cube_research as research
import cube_shortcut as shortcut
import cube_bridge as bridge
import cube_prayer as prayer
import cube_weather as wx
import datetime
import cube_sound as sound
import threading, shutil, subprocess
from gi.repository import Gio

AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
def ar(n): return str(n).translate(AR_DIGITS)
ADHAN_OPENING = "الله أكبر الله أكبر.."
def clamp(v, a, b): return max(a, min(b, v))
def smooth(u): u = clamp(u, 0, 1); return u * u * (3 - 2 * u)

# --------------------------------------------------------------------------- text library
class Lines:
    def __init__(self, path, female=False, name="يا باشا"):
        data = json.load(open(path, encoding="utf-8"))
        self.cats = {c["id"]: c["lines"] for c in data["categories"]}
        self.pools = data["meta"]["addressPools"]
        self.female, self.name, self.last = female, name, {}
        self.cube_name, self.cube_female = "كيوب", False
    @property
    def pool(self): return self.pools["female" if self.female else "male"]
    def render(self, t, **v):
        def f(m):
            i = m.group(1)
            if i == "addr": return random.choice(self.pool)
            if i == "name": return self.name
            if i in v: return str(v[i])
            if "|" in i:
                a, b = i.split("|", 1); return b if self.female else a
            return i if self.female else ""
        t = re.sub(r"\{([^{}]*)\}", f, t)
        if self.cube_name != "كيوب": t = re.sub(r"(?<![\u0621-\u064a])ال?كيوب(?![\u0621-\u064a])", self.cube_name, t)
        if self.cube_female: t = self.feminise(t)
        return t
    SELF_ADJ = {"جاهز": "جاهزة", "فخور": "فخورة", "مستنّي": "مستنّية", "مستني": "مستنّية", "طاير": "طايرة", "نعسان": "نعسانة", "فرحان": "فرحانة", "قاعد": "قاعدة", "ساكت": "ساكتة", "جعان": "جعانة",
                "قلقان": "قلقانة", "حاسس": "حاسّة", "عارف": "عارفة", "مبسوط": "مبسوطة", "زعلان": "زعلانة", "تعبان": "تعبانة", "زهقان": "زهقانة", "شبعان": "شبعانة", "مشغول": "مشغولة", "متحمس": "متحمسة", "مستعد": "مستعدة"}
    def feminise(self, t):
        """Cube is a girl: the word(s) right after «أنا» become feminine when they are self-describing adjectives (verbs are the same in Egyptian)."""
        def fix(w):
            core = w.strip("،.!؟:"); pre = "و" if core.startswith("و") and core[1:] in self.SELF_ADJ else ""; base = core[len(pre):]; return pre + self.SELF_ADJ.get(base, base) + w[len(core):] if core else w
        def f(m): return m.group(1) + " ".join(fix(w) for w in m.group(2).split(" "))
        return re.sub(r"((?:أنا|انا|وأنا)\s+)(\S+(?: \S+)?)", f, t)
    def pick(self, cid, **v):
        lines = self.cats.get(cid) or ["..."]
        for _ in range(4):
            l = random.choice(lines)
            if l != self.last.get(cid): break
        self.last[cid] = l
        v.setdefault("time", ar(time.strftime("%H:%M")))
        v.setdefault("n", ar(3)); v.setdefault("task", "المهمة"); v.setdefault("min", ar(5)); v.setdefault("hours", ar(2))
        return self.render(l, **v)

# --------------------------------------------------------------------------- sprites
RIDE_CHANCE = 0.45
RIDE_MIN, RIDE_MAX = 60, 180         # each ride lasts a random 1-3 minutes, and he never stops moving while on it
FALL_LINES = dict(parachute="fall_parachute", umbrella="fall_umbrella", helicopter="fall_propeller", rocket="fall_jetpack", balloons="fall_balloons", cape="fall_cape",
                  spring="fall_spring", glider="fall_glider", ufo="fall_ufo", bubble="fall_bubble", wings="fall_wings")
FALL_CFG = dict(parachute=dict(open=.38, vt=150), umbrella=dict(open=.38, vt=170), helicopter=dict(open=.3, vt=110), rocket=dict(open=.25, vt=135),
                balloons=dict(open=.3, vt=85, sway=24), cape=dict(open=.2, vt=210), spring=dict(open=0, vt=0), glider=dict(open=.35, vt=95),
                ufo=dict(open=.5, vt=75, sway=14), bubble=dict(open=.1, vt=120), wings=dict(open=.1, vt=190))
RECT = Rsvg.Rectangle(); RECT.x = RECT.y = 0; RECT.width = art.VBW; RECT.height = art.VBH
class Sprites:
    def __init__(self): self.cache = {}
    def props_svg(self, p):
        if not p: return ""
        k = p[0]
        if k == "para": return art.parachute(p[1])
        if k == "streamer": return art.STREAMER
        if k == "umb": return art.umbrella(bool(p[1]))
        if k == "prop": return art.propeller(p[1], p[2])
        if k == "ride": return P.ride(p[1], p[2], p[3])
        if k == "g": return P.gadget(p[1], p[2], p[3])
        if k == "bat": return P.bat(p[1])
        return ""
    def get(self, mood, kind, dx, pose, props=None, leg=None):
        key = (mood, kind, dx, pose, props, leg)
        h = self.cache.get(key)
        if h is None:
            L = R = None
            if props and props[0] == "umb": L, R = art.POSES[pose][0], ("M180 292 Q224 290 218 242", (218, 238))
            elif props and props[0] == "ride": L, R = P.ride_arms(props[1], props[2])
            elif props and props[0] == "g": L, R = P.gadget_arms(props[1])
            elif props and props[0] == "bat": L, R = P.bat_arms(props[1])
            svg = art.svg(mood, kind, dx, pose, self.props_svg(props), L, R, leg)
            h = self.cache[key] = Rsvg.Handle.new_from_data(svg.encode())
        return h

# --------------------------------------------------------------------------- geometry
def perim(t, W, H, d=34):
    """Point on the rectangle around the work area. Returns x, y, angle (deg, clockwise)."""
    P = 2 * (W + H); t %= P
    segs = (W, H, W, H); i = 0; o = t
    while o >= segs[i]: o -= segs[i]; i += 1
    L = segs[i]
    x, y = ((o, H), (W, H - o), (W - o, 0), (0, o))[i]
    cur = -90 * i; a = cur
    if o < d:
        w = smooth(0.5 + o / (2 * d)); a = (-90 * (i - 1)) * (1 - w) + cur * w
    elif o > L - d:
        w = smooth(0.5 - (L - o) / (2 * d)); a = cur * (1 - w) + (-90 * (i + 1)) * w
    return x, y, a
def surface_of(t, W, H):
    P = 2 * (W + H); t %= P
    for i, s in enumerate((W, H, W, H)):
        if t < s: return i
        t -= s
    return 0
def up_vec(deg): r = math.radians(deg); return math.sin(r), -math.cos(r)

# --------------------------------------------------------------------------- the world
class Cube:
    def __init__(self, W, H, s, lines):
        self.W, self.H, self.s, self.lines = W, H, s, lines
        self.sprites = Sprites()
        self.t = W * 0.5; self.dir = 1; self.speed = 0.0
        self.action, self.action_t = "idle", 1.0
        self.mode = "pop"                       # pop | roam | drag | fall | land | remind | out
        self.mood, self.kind, self.pose, self.eye = "w", "happy", "idle", 0
        self.px = self.py = 0.0; self.rot = 0.0; self.sx = self.sy = 1.0; self.scale = 0.0
        self.props = None; self.override = None; self.ride = None; self.lift = 0.0; self.ride_x = None; self.ride_dir = 1; self.ride_until = 0.0; self.ride_dist = 0.0; self.leg = None; self.step_n = 0
        self.armed = False; self.smash_at = None; self.crack = None; self.btn_rects = []; self.grudge = 0
        self.anchor = (art.AX, art.AY)
        self.walk_t = 0.0; self.blink = 3.0; self.blink_on = 0.0
        self.jump_u = None; self.jump_h = 0
        self.fall = None; self.land_t = 0; self.pop_t = 0.0; self.pop_dir = 1
        self.suspended = False; self.quiet = False; self.quiet_kind = "sleepy"; self.rain = None; self.near = False; self.allow_color = False; self.sway = 0.0; self.next_chat = 1e9; self.chat_every = 0
        self.particles = []
        self.bubble = None
        self.clock = 0.0; self._le = -1
    # ----- helpers
    def set_chat(self, secs):
        """Idle chatter every `secs` seconds (0 = never). The first one comes a full interval from now."""
        if secs != self.chat_every: self.next_chat = self.clock + secs if secs else 1e9
        self.chat_every = secs
    def surface(self): return surface_of(self.t, self.W, self.H)
    def on_floor(self):
        x, y, a = perim(self.t, self.W, self.H); return self.surface() == 0 and abs(a) < 1
    def say(self, text, secs=4.5, footer=None, mood=None, persist=False, buttons=None):
        self.bubble = dict(text=text, footer=footer, until=None if persist else self.clock + secs, mood=mood or self.mood, buttons=buttons)
    def burst(self, x, y, kind="dust", n=6):
        for i in range(n):
            ang = random.uniform(0, math.tau) if kind != "dust" else (math.pi if i % 2 else 0) + random.uniform(-.3, .3)
            sp = random.uniform(40, 110)
            self.particles.append(dict(k=kind, x=x, y=y, vx=math.cos(ang) * sp, vy=(math.sin(ang) * sp * (.5 if kind == "dust" else 1)) - (30 if kind == "dust" else 0), life=0.6, age=0))
    def react(self, secs, **kw): self.override = (self.clock + secs, kw)
    # ----- state starters
    def start_roam(self):
        self.mode = "roam"; self.props = None; self.choose()
    def choose(self):
        r = random.random()
        s = self.surface()
        x0 = perim(self.t, self.W, self.H)[0]
        if self.ride and self.clock < self.ride_until and not self.quiet and not self.grudge:      # keeps riding the same thing for the whole minute
            self.action = "roll"; self.action_t = 99.0; self.speed = P.RIDES[self.ride]["speed"]      # keeps going around the same way
            return
        if self.ride: self.ride_cool = self.clock + 45        # a rest on foot after each lap
        self.ride = None
        if r < .60:
            self.action = "roll"; self.action_t = random.uniform(2.5, 6.0)
            self.speed = random.uniform(70, 120)
            if random.random() < .5: self.dir *= -1
            if not self.quiet and not self.grudge and self.clock > getattr(self, 'ride_cool', 0) and random.random() < RIDE_CHANCE:      # sometimes he rides something
                self.ride = random.choice(list(P.RIDES)); self.speed = P.RIDES[self.ride]["speed"]; self.action_t = 99.0
                self.ride_x = None; self.ride_dist = 0.0; self.ride_until = self.clock + random.uniform(RIDE_MIN, RIDE_MAX); self.say(self.lines.pick("ride_" + self.ride), 3.2, mood="g")
        elif r < .78: self.action = "idle"; self.action_t = random.uniform(1.5, 3.2); self.wave = random.random() < .5
        else:
            self.action = "jump"; self.action_t = 0.9; self.jump_u = 0.0; self.jump_h = random.uniform(70, 120)
            self.speed = random.uniform(35, 65)
        # sliding down a wall is fun, make it likely when on a wall
        if not self.ride and s in (1, 3) and self.action == "roll" and random.random() < .5:
            self.dir = 1 if s == 3 else -1; self.speed = 170
    def detach_and_fall(self, gadget=None):
        x, y, a = perim(self.t, self.W, self.H); ux, uy = up_vec(a)
        self.start_fall(x + ux * 20 * self.s, y + uy * 20 * self.s, random.uniform(-60, 60), -80 if self.surface() == 0 else 0, gadget)
    def start_fall(self, x, y, vx=0, vy=0, gadget=None):
        if gadget is None:
            pool = [(g, w) for g, w in zip(P.FALLS, P.WEIGHT) if y > 400 or g not in ("rocket", "glider", "ufo", "parachute")]
            gadget = random.choices([g for g, _ in pool], [w for _, w in pool])[0]
        if y > self.H - 140: gadget = "plain"
        self.mode = "fall"; self.fall = dict(x=x, y=y, vx=vx, vy=vy, g=gadget, t=0.0, open=False, y0=y, bounces=0, ot=0.0, dir=random.choice((-1, 1)))
        self.anchor = (art.AX, art.AY); self.sway = 0; self.ride = None; self.lift = 0.0
        cat = random.choice(("fall_plummet", "fall_scream")) if gadget == "plain" else FALL_LINES[gadget]
        self.say(self.lines.pick(cat), 2.8, mood="y" if gadget == "plain" else "g")          # the ONLY sentence of this fall
        self.override = None
    def land(self):
        f = self.fall; self.mode = "land"; self.land_t = 0.0
        self.t = clamp(f["x"], 30, self.W - 30); self.dir = random.choice((-1, 1)); self.action = "idle"; self.props = None; self.lift = 0.0
        hard = f["g"] == "plain"
        self.burst(f["x"], self.H, "dust", 8)
        if hard: self.hard = True; self.burst(f["x"], self.H - 90 * self.s * 2, "star", 4)
        else:
            self.hard = False
            if f["g"] == "bubble": self.burst(f["x"], self.H - 100 * self.s * 2, "star", 10)
    # ----- per-frame
    def update(self, dt):
        self.clock += dt; c = self.clock
        for p in self.particles:
            p["age"] += dt; p["x"] += p["vx"] * dt; p["y"] += p["vy"] * dt; p["vy"] += 200 * dt
        self.particles = [p for p in self.particles if p["age"] < p["life"]]
        if self.bubble and self.bubble["until"] and c > self.bubble["until"]: self.bubble = None
        if self.override and c > self.override[0]: self.override = None
        self.blink -= dt
        if self.blink <= 0: self.blink_on = 0.13; self.blink = random.uniform(2.5, 5.5)
        if self.blink_on > 0: self.blink_on -= dt
        if self.ride and self.mode != "roam": self.ride = None; self.lift = 0.0; self.props = None
        getattr(self, "u_" + self.mode)(dt)
        self.finish_look()

    def u_pop(self, dt):
        self.pop_t += dt
        u = clamp(self.pop_t / 0.7, 0, 1)
        if self.pop_dir > 0:
            self.scale = (smooth(u) * 1.0) + math.sin(u * math.pi) * 0.12
            if u >= 1: self.scale = 1.0; self.mode = "roam"; self.start_roam(); self.on_popped()
        else:
            self.scale = 1 - smooth(u)
            if u >= 1: self.scale = 0.0; self.mode = "out"; self.out_t = 3.5
        x, y, a = perim(self.t, self.W, self.H); self.px, self.py, self.rot = x, y, a
        if random.random() < .35 and 0.1 < u < .9: self.burst(x, y - 60 * self.s, "spark", 1)
        self.sx = self.sy = 1.0
    def on_popped(self): pass
    def u_out(self, dt):
        self.out_t -= dt
        if self.out_t <= 0:
            self.t = random.uniform(self.W * .15, self.W * .85); self.pop_t = 0; self.pop_dir = 1; self.mode = "pop"

    def u_roam(self, dt):
        self.scale = 1.0; self.sx = self.sy = 1.0
        if self.quiet and self.action != "jump": self.action = "idle"; self.action_t = 1.0
        self.action_t -= dt
        off = 0.0; moving = False
        if self.action == "roll" and self.near and not self.ride:           # mouse is close (not while riding: he keeps going): stop and wait so he is easy to click
            self.action_t += dt
        elif self.action == "roll":
            self.t += self.dir * self.speed * dt; moving = True
            self.walk_t += dt * ((P.RIDES[self.ride]["speed"] if self.ride else self.speed) / 90.0)
            if self.ride and self.clock >= self.ride_until: self.action_t = 0      # the ride time is over
        elif self.action == "jump":
            self.jump_u += dt / 0.9; u = self.jump_u
            self.t += self.dir * self.speed * dt; moving = True
            off = self.jump_h * 4 * clamp(u, 0, 1) * (1 - clamp(u, 0, 1))
            if u < .14: self.sx, self.sy = 1 + .12 * (1 - u / .14), 1 - .16 * (1 - u / .14)
            elif u > .88: self.sx, self.sy = 1 + .14 * ((u - .88) / .12), 1 - .18 * ((u - .88) / .12)
            if u >= 1: self.action_t = 0; self.jump_u = None; self.burst(*perim(self.t, self.W, self.H)[:2], "dust", 4)
        if moving and self.action == "roll" and not self.ride:       # walking: the body bobs with each step and the feet kick up a little dust
            ph = self.walk_t * 2.5; off += abs(math.sin(ph * math.pi)) * 5
            if int(ph) != self.step_n:
                self.step_n = int(ph)
                if random.random() < .45: self.burst(*perim(self.t, self.W, self.H)[:2], "dust", 1)
        if self.action_t <= 0 and self.action != "jump" or (self.action == "jump" and self.jump_u is None):
            self.choose()
        x, y, a = perim(self.t, self.W, self.H)
        if self.ride:                                       # riding: drives around the whole screen edge, the vehicle turns with the surface
            if self.quiet: self.ride = None
            else: self.ride_dir = 1 if self.dir > 0 else -1
        ux, uy = up_vec(a); self.px, self.py, self.rot = x + ux * off, y + uy * off, a
        self.anchor = (art.AX, art.AY)
        if self.ride:
            r = P.RIDES[self.ride]; bob = math.sin(self.clock * 4) * 6 if self.ride == "carpet" else 0
            self.lift = r["lift"] + bob; self.anchor = (art.AX, art.AY + self.lift)
            self.props = ("ride", self.ride, self.ride_dir, int(self.walk_t * 3) % 9)
            self.rot += math.sin(self.clock * 7) * (2.5 if self.ride in ("chair", "skate") else .8)
            self.pose = "idle"
            if self.ride in ("moto", "car") and random.random() < .1: self.burst(x - ux * 0 - self.ride_dir * 70 * self.s * math.cos(math.radians(a)), y - 12 * self.s, "dust", 1)
        else: self.lift = 0.0; self.props = None
        s = self.surface(); sliding = (s == 3 and self.dir > 0 or s == 1 and self.dir < 0) and self.action == "roll" and self.speed > 150
        # appearance
        if self.ride: self.kind = "joy" if self.ride in ("moto", "car", "chair") else "happy"
        elif self.action == "jump": self.pose = "up" if .12 < (self.jump_u or 0) < .9 else "out"; self.kind = "joy" if self.mood == "g" else "happy"
        elif sliding: self.pose = "up"; self.kind = "joy"
        elif moving and not self.ride: self.pose = "walkA" if int(self.walk_t * 2.5) % 2 == 0 else "walkB"; self.kind = "happy"; self.rot += math.sin(self.walk_t * 6) * 1.6 * (1 if a == 0 else 0)
        else:
            self.pose = ("wave" if int(self.clock * 2) % 2 == 0 else "wave2") if getattr(self, "wave", False) else "idle"; self.kind = "happy"
        # legs
        self.leg = None
        if self.ride:      # on his vehicle: a wide balanced stance on the skateboard / carpet, kicking feet on the chair, pushing off on the scooter
            self.leg = {"skate": "crouch", "chair": "dangleA" if int(self.clock * 3) % 2 == 0 else "dangleB",
                        "scooter": "tapA" if int(self.clock * 2.2) % 2 == 0 else "stand", "carpet": "tuck" if int(self.clock) % 2 == 0 else "stand"}.get(self.ride)
        elif self.action == "jump":
            u = self.jump_u or 0; self.leg = "jump" if .12 < u < .88 else "crouch"
        elif sliding: self.leg = "dangleA" if int(self.clock * 6) % 2 == 0 else "dangleB"      # feet kicking as he slides down the wall
        elif moving: self.leg = "walkA" if int(self.walk_t * 2.5) % 2 == 0 else "walkB"
        elif getattr(self, "wave", False): self.leg = None
        elif (self.clock % 5.0) < .5: self.leg = "tapA" if int(self.clock / 5.0) % 2 == 0 else "tapB"      # a little foot tap while he waits
        if moving: self.eye = int(self.dir * 8)
        elif int(self.clock * 1.3) != self._le: self._le = int(self.clock * 1.3); self.eye = random.choice((-8, 0, 8))
        if not self.override: self.mood = "w"
        # chatter
        if self.clock > self.next_chat:
            if self.bubble or self.quiet: self.next_chat = self.clock + 20          # busy talking, try again soon
            else:
                self.next_chat = self.clock + self.chat_every * random.uniform(.85, 1.15)
                cat = random.choices(["idle_chatter", "jokes", "compliments", "motivation", "proverbs"], [4, 2, 1, 2, 1])[0]
                if self.grudge: self.next_chat = self.clock + 20; return
                t = self.lines.pick(cat); self.say(t, clamp(len(t) * .12 + 4, 7, 15))

    def u_remind(self, dt):
        # standing on the floor, waiting for the user
        self.scale = 1.0; self.walk_t += dt
        x, y, a = perim(self.t, self.W, self.H); self.px, self.py, self.rot = x, y, a
        self.sx = 1 + .015 * math.sin(self.clock * 5); self.sy = 1 - .015 * math.sin(self.clock * 5)
        self.leg = "tapA" if int(self.clock * 3.5) % 2 == 0 else "tapB"          # impatient foot tapping
    def u_drag(self, dt):
        self.scale = 1.0
        self.sway += (self.sway_target - self.sway) * min(1, 8 * dt)
        self.rot = clamp(self.sway, -28, 28); self.sx = self.sy = 1.0
        self.anchor = art.ANT_PX
        self.pose = "up"; self.kind = "scared"      # holding him: expression changes, color does not
        self.leg = "dangleA" if math.sin(self.clock * 7 + self.sway * .08) > 0 else "dangleB"      # feet dangle and swing
    def u_fall(self, dt):
        f = self.fall; f["t"] += dt; g = f["g"]
        self.scale = 1.0; self.anchor = (art.AX, art.AY)
        cfg = FALL_CFG.get(g)
        if cfg and not f["open"] and f["t"] > cfg["open"]:
            f["open"] = True; f["ot"] = 0.0
            if g == "rocket": f["vy"] = -250
            if g == "cape": f["vx"] = f["dir"] * 150
        if not cfg or not f["open"]: f["vy"] += 1900 * dt
        else:
            f["ot"] += dt; ot = f["ot"]; vt = cfg["vt"]
            rate = 3.0 if g == "rocket" else 5
            if g == "wings": vt += 90 * math.sin(ot * 13)
            if g == "spring": f["vy"] += 1900 * dt                                   # bouncing: plain gravity
            else: f["vy"] += (vt - f["vy"]) * min(1, rate * dt)
            if g == "glider": f["vx"] = f["dir"] * 150 * math.sin(ot * 1.5 + 1.2)
            elif g == "cape": pass
            elif g == "bubble": f["vx"] = 50 * math.sin(ot * 1.6)
            elif g == "propeller" or g == "helicopter": f["vx"] = 22 * math.sin(ot * 3)
            elif g in ("parachute", "umbrella", "balloons", "ufo"): f["vx"] = cfg.get("sway", 34) * math.sin(ot * 2.3)
            elif g == "wings": f["vx"] = 30 * math.sin(ot * 2)
            if g == "rocket" and random.random() < .5: self.burst(f["x"] + random.choice((-62, 62)) * self.s, f["y"] - 40 * self.s, "dust", 1)
        f["x"] += f["vx"] * dt; f["y"] += f["vy"] * dt
        if f["x"] < 0 or f["x"] > self.W: f["x"] = clamp(f["x"], 0, self.W); f["vx"] = 0; f["dir"] *= -1
        tilt = {"glider": f["vx"] * .12, "cape": 62 * f["dir"], "rocket": 0}.get(g, 0)
        if g == "plain": tilt = math.sin(f["t"] * 9) * 18                                  # flailing
        self.rot += (tilt - self.rot) * min(1, 6 * dt) + (math.sin(f["t"] * 5) * 1.2 if g not in ("plain", "glider") else 0)
        self.sx, self.sy = 1, (1 + clamp(f["vy"] / 6000, 0, .15) if g == "plain" else 1)
        self.px, self.py = f["x"], f["y"]
        self.pose = "up"; self.kind = "scared" if g == "plain" else ("joy" if f["open"] else "oh")
        fr = int(f["t"] * 14)
        if g == "parachute": self.props = ("para", round(min(1.0, f.get("ot", 0) / 0.25) * .5 + .5, 1)) if f["open"] else ("streamer",)
        elif g == "umbrella": self.props = ("umb", 1 if f["open"] else 0)
        elif g == "plain": self.props = None
        elif g == "spring":
            comp = round(clamp(f.get("comp", 0), 0, 1) * 4) / 4; self.props = ("g", g, 0, comp); self.anchor = (art.AX, art.AY + P.spring_len(comp)); self.kind = "joy"
        elif not f["open"]: self.props = ("g", g, 0, 0) if g in ("helicopter", "bubble", "wings") else None
        else:
            self.props = ("g", g, fr % (4 if g == "helicopter" else 3 if g in ("rocket", "wings") else 12), 0)
        if g == "cape" and f["open"]: self.pose = "up"
        if g == "spring": f["comp"] = max(0, f.get("comp", 0) - 5 * dt)
        if g == "plain": self.leg = "flailA" if int(f["t"] * 8) % 2 == 0 else "flailB"
        elif g == "spring": self.leg = "crouch" if f.get("comp", 0) > .3 else "jump"
        elif g in ("rocket", "cape", "glider", "wings"): self.leg = "tuck"
        else: self.leg = "dangleA" if int(f["t"] * 2.5) % 2 == 0 else "dangleB"     # hanging from the parachute / umbrella / balloons...
        floor = self.H
        if f["y"] >= floor:
            if g == "spring" and f["bounces"] < 3 and f["vy"] > 150:
                f["bounces"] += 1; f["vy"] = -f["vy"] * .62; f["y"] = floor - 1; f["comp"] = 1.0; self.burst(f["x"], floor, "dust", 3)
            else: f["y"] = floor; self.px, self.py = f["x"], floor; self.land()
    def u_land(self, dt):
        self.land_t += dt; u = self.land_t / (0.5 if self.hard else 0.35); self.scale = 1.0
        x, y, a = perim(self.t, self.W, self.H); self.px, self.py, self.rot = x, y, 0.0
        sq = math.sin(clamp(u, 0, 1) * math.pi) * (0.28 if self.hard else 0.16)
        self.sx, self.sy = 1 + sq * 1.2, 1 - sq
        self.pose = "out"; self.kind = "dizzy" if self.hard else "joy"; self.props = None
        self.leg = "crouch" if (u < 1.0 or self.hard) else None
        if self.hard and int(self.land_t * 10) % 3 == 0 and random.random() < .1: self.burst(self.px, self.py - 110 * self.s * 2, "star", 1)
        if self.land_t > (1.9 if self.hard else 1.0): self.mode = "roam"; self.action = "idle"; self.action_t = 1.0
    def finish_look(self):
        """Decide the final face/pose, honoring temporary overrides and blinking."""
        if self.mode == "remind" and self.armed:
            if self.smash_at is None: frame = int(self.clock * 3) % 2
            else: frame = 2 if self.clock - self.smash_at < SMASH_WINDUP else 3
            self.props = ("bat", frame); self.px += math.sin(self.clock * 34) * 2.5                 # shaking with anger
            if self.smash_at is not None and frame == 3 and self.crack is None: self.make_crack()
        elif self.grudge and not self.quiet and self.grudge >= 3 and self.mode in ("roam", "remind") and not self.ride: self.props = ("bat", int(self.clock * 2) % 2)
        elif self.props and self.props[0] == "bat": self.props = None
        cross = bool(self.grudge) and not self.quiet
        if cross and self.smash_at is None and self.mode in ("roam", "remind") and self.pose not in ("walkA", "walkB"): self.pose = "hips"
        if self.mode in ("roam", "remind") and self.override:
            for k, v in self.override[1].items(): setattr(self, k, v)
        if self.mode == "roam" and self.override and self.pose == "up" and not self.ride: self.leg = "hopA" if int(self.clock * 7) % 2 == 0 else "hopB"      # happy little hops
        elif self.mode == "roam" and self.override and self.pose == "hips": self.leg = "tapA" if int(self.clock * 4) % 2 == 0 else "tapB"
        if self.quiet and self.mode == "roam" and not self.override: self.leg = None
        if cross or self.armed:                          # still cross: stays yellow and never smiles, whatever he is doing
            self.mood = "y"
            if self.kind in SMILES: self.kind = "nag"
        if not self.allow_color: self.mood = "w"        # always white, except while a reminder is going on
        if self.quiet and self.mode == "roam" and not self.override and not self.bubble: self.kind = self.quiet_kind; self.pose = "idle"
        if self.blink_on > 0 and self.kind in ("happy",): self.kind_draw = "blink"
        else: self.kind_draw = self.kind

    # ----- the cracked screen
    def make_crack(self):
        x0, y0, x1, y1 = self.bbox()
        cx = clamp((x0 + x1) / 2 - 40, 270, self.W - 270); cy = clamp((y0 + y1) / 2 - 30, 270, self.H - 190)
        rnd = random.Random(); rays = []
        for i in range(13):
            ang = i * math.tau / 13 + rnd.uniform(-.2, .2); r = 0; pts = [(cx, cy)]
            end = rnd.uniform(130, 260)
            while r < end:
                r += rnd.uniform(28, 62); a = ang + rnd.uniform(-.17, .17); pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
            rays.append(pts)
        self.crack = dict(x=cx, y=cy, rays=rays, t=self.clock)
        self.burst(cx, cy, "star", 12)
        sound.smash()
    def crack_rect(self):
        k = self.crack; return (k["x"] - 290, k["y"] - 290, k["x"] + 290, k["y"] + 290)
    def draw_crack(self, cr):
        k = self.crack; age = self.clock - k["t"]
        if age > CRACK_SECONDS: self.crack = None if self.smash_at is None else self.crack; return
        a = clamp((CRACK_SECONDS - age) / 1.5, 0, 1); cr.save(); cr.set_line_join(cairo.LINE_JOIN_MITER)
        if age < .15: cr.set_source_rgba(1, 1, 1, .55 * (1 - age / .15)); cr.arc(k["x"], k["y"], 280, 0, math.tau); cr.fill()
        def path():
            for pts in k["rays"]:
                cr.move_to(*pts[0])
                for p in pts[1:]: cr.line_to(*p)
            for n in (1, 2, 3):                                        # the rings of the spider web
                ring = [r[n] for r in k["rays"] if len(r) > n]
                for i, p in enumerate(ring):
                    if (i + n) % 4: q = ring[(i + 1) % len(ring)]; cr.move_to(*p); cr.line_to(*q)
        path(); cr.set_source_rgba(.05, .08, .12, .6 * a); cr.set_line_width(4.5); cr.stroke()
        cr.translate(-1, -1); path(); cr.set_source_rgba(.93, .98, 1, .95 * a); cr.set_line_width(1.8); cr.stroke()
        cr.restore()

    # ----- rendering
    def sprite_xform(self):
        s = self.s * self.scale
        return self.px, self.py, self.rot, s * self.sx, s * self.sy
    def bbox(self, full=False):
        px, py, rot, sx, sy = self.sprite_xform()
        ax, ay = self.anchor
        r = math.radians(rot); c, sn = math.cos(r), math.sin(r)
        box = (0, 0, art.VBW, art.VBH) if full else ((70, 247, 320, 560 + self.lift) if self.ride else (106, 247, 284, 560 + self.lift))
        pts = []
        for (x, y) in ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])):
            dx, dy = (x - ax) * sx, (y - ay) * sy
            pts.append((px + dx * c - dy * sn, py + dx * sn + dy * c))
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        return min(xs), min(ys), max(xs), max(ys)
    def draw(self, cr):
        if self.scale <= 0.01 or self.suspended: return
        h = self.sprites.get(self.mood, self.kind_draw, self.eye, self.pose, self.props, self.leg)
        px, py, rot, sx, sy = self.sprite_xform(); ax, ay = self.anchor
        cr.save(); cr.translate(px, py); cr.rotate(math.radians(rot)); cr.scale(sx, sy); cr.translate(-ax, -ay)
        h.render_document(cr, RECT); cr.restore()
        if self.rain and self.mode in ("roam", "remind") and self.scale > .9 and abs(self.rot) < 5 and not self.quiet:
            bx0, by0, bx1, by1 = self.bbox(); size = (bx1 - bx0) * 1.5
            if by0 > size * .5 + 10: cr.save(); wx.rain_cloud(cr, (bx0 + bx1) / 2, by0 + 6, size, self.clock, self.rain == "storm"); cr.restore()
        for p in self.particles:
            a = 1 - p["age"] / p["life"]
            if p["k"] == "dust":
                cr.set_source_rgba(.9, .92, .95, .8 * a); cr.arc(p["x"], p["y"], 5 + 4 * (1 - a), 0, math.tau); cr.fill()
            else:
                cr.set_source_rgba(1, .82, .25, a); r = 7 if p["k"] == "star" else 5
                cr.move_to(p["x"], p["y"] - r);
                for k in range(8):
                    ang = k * math.pi / 4 - math.pi / 2; rad = r if k % 2 == 0 else r * .4
                    cr.line_to(p["x"] + math.cos(ang) * rad, p["y"] + math.sin(ang) * rad)
                cr.close_path(); cr.fill()
        if self.crack: self.draw_crack(cr)
        self.btn_rects = []
        if self.bubble: self.draw_bubble(cr)
    def draw_bubble(self, cr):
        b = self.bubble
        if "t0" not in b: b["t0"] = self.clock
        age = self.clock - b["t0"]
        m = b["mood"] if (b["mood"] in ("w", "y", "g") and self.allow_color) else "w"
        lay = PangoCairo.create_layout(cr)
        lay.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold 14"))
        lay.set_text(b["text"], -1)
        if lay.get_pixel_size()[0] > 290:
            lay.set_width(290 * Pango.SCALE); lay.set_wrap(Pango.WrapMode.WORD_CHAR); lay.set_alignment(Pango.Alignment.CENTER)
            lay.set_width((lay.get_pixel_size()[0] + 6) * Pango.SCALE)   # shrink the box to the real text width so centering is exact
        tw, th = lay.get_pixel_size()
        tw = max(tw, lay.get_width() // Pango.SCALE if lay.get_width() > 0 else 0)
        fh = fw = 0
        if b["footer"]:
            fl = PangoCairo.create_layout(cr); fl.set_font_description(Pango.FontDescription("Noto Sans Arabic UI 10"))
            fl.set_text(b["footer"], -1); fw, fh = fl.get_pixel_size(); tw = max(tw, fw); fh += 6
        buttons = b.get("buttons"); btns = []; btn_h = 0
        if buttons:
            for bid, label in buttons:
                bl = PangoCairo.create_layout(cr); bl.set_font_description(Pango.FontDescription("Noto Sans Arabic Bold 12")); bl.set_text(label, -1)
                btns.append((bid, bl, bl.get_pixel_size()))
            tw = max(tw, sum(s[0] + 28 for _, _, s in btns) + 10); btn_h = max(s[1] for _, _, s in btns) + 10 + 10
        pad = 18; bw, bh = tw + pad * 2, th + fh + btn_h + pad * 2
        x0, y0, x1, y1 = self.bbox(); cx = (x0 + x1) / 2
        bx = clamp(cx - bw / 2, 10, self.W - bw - 10)
        above = y0 - bh - 26 > 8
        by = y0 - bh - 22 if above else min(y1 + 22, self.H - bh - 12)
        fill = {"w": (1, 1, 1), "y": (1, .97, .78), "g": (.88, 1, .92)}[m]
        edge = {"w": (.25, .3, .4), "y": (.85, .45, .05), "g": (.1, .55, .3)}[m]
        # pop-in with overshoot, then a gentle bob and a tiny tilt, like a cartoon balloon
        u = clamp(age / .28, 0, 1)
        k = max(.05, (smooth(u) * 1.0) + math.sin(u * math.pi) * .15)
        bob = math.sin(self.clock * 3.2) * 2.5
        tilt = math.sin(self.clock * 1.7) * 1.8 + (2.0 if m == "y" else 0)
        shake = math.sin(self.clock * 38) * 1.6 if (m == "y" and b["until"] is None) else 0
        tx = clamp(cx, bx + 30, bx + bw - 30); ty = by + bh if above else by
        def rr(x, y, w, h, r):
            cr.new_sub_path(); cr.arc(x + w - r, y + r, r, -math.pi / 2, 0); cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
            cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi); cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); cr.close_path()
        def body():
            rr(bx, by, bw, bh, 20)
            # curly tail
            d = 1 if above else -1
            cr.new_sub_path(); cr.move_to(tx - 14, ty - d * 2); cr.curve_to(tx - 6, ty + d * 10, tx + 2, ty + d * 16, tx + 6, ty + d * 24)
            cr.curve_to(tx + 8, ty + d * 12, tx + 12, ty + d * 6, tx + 16, ty - d * 2); cr.close_path()
        cr.save()
        pivot_y = (by + bh + 24) if above else (by - 24)
        cr.identity_matrix(); cr.translate(tx + shake, pivot_y + bob); cr.scale(k, k); cr.rotate(math.radians(tilt)); cr.translate(-tx, -pivot_y)
        # offset hard shadow, cartoon style
        cr.save(); cr.translate(4, 5); body(); cr.set_source_rgba(0, 0, 0, .22); cr.fill(); cr.restore()
        body(); cr.set_source_rgb(*fill); cr.fill_preserve(); cr.set_source_rgb(*edge); cr.set_line_width(3.5); cr.set_line_join(cairo.LINE_JOIN_ROUND); cr.stroke()
        # erase the seam between balloon and tail
        cr.set_source_rgb(*fill); 
        if above: cr.rectangle(tx - 12, by + bh - 4, 26, 6)
        else: cr.rectangle(tx - 12, by - 2, 26, 6)
        cr.fill()
        # decorations: little sparkles on the corner, hearts/stars/steam by mood
        def star(x, y, r, col):
            cr.set_source_rgb(*col); cr.move_to(x, y - r)
            for i in range(8):
                ang = i * math.pi / 4 - math.pi / 2; rad = r if i % 2 == 0 else r * .38
                cr.line_to(x + math.cos(ang) * rad, y + math.sin(ang) * rad)
            cr.close_path(); cr.fill()
        if m == "g":
            star(bx + bw - 6, by - 2, 9 + math.sin(self.clock * 6) * 2, (1, .82, .2)); star(bx + 4, by + 4, 6, (1, .82, .2))
        elif m == "y":
            for i, ox in enumerate((-18, 0, 18)):   # angry puffs
                yy = by - 8 - ((self.clock * 22 + i * 9) % 18)
                cr.set_source_rgba(.85, .45, .05, .8 - ((self.clock * 22 + i * 9) % 18) / 24); cr.arc(bx + bw - 34 + ox, yy, 4, 0, math.tau); cr.fill()
        else:
            star(bx + bw - 8, by + 2, 6, (.45, .8, .95))
        cr.set_source_rgb(.13, .17, .24); cr.move_to(bx + pad + (tw - (lay.get_width() // Pango.SCALE if lay.get_width() > 0 else lay.get_pixel_size()[0])) / 2, by + pad); PangoCairo.show_layout(cr, lay)
        if b["footer"]:
            # footer as a little button-like pill
            pw = fw + 18; pxl = bx + bw / 2 - pw / 2; pyl = by + pad + th + 3
            rr(pxl, pyl, pw, fh + 2, 10); cr.set_source_rgba(*edge, .15); cr.fill()
            cr.set_source_rgb(*edge); cr.move_to(pxl + 9, pyl + 2); PangoCairo.show_layout(cr, fl)
        if btns:                                                   # right-to-left: the first button sits on the right
            total = sum(s[0] + 28 for _, _, s in btns) + 10; xr = bx + bw / 2 + total / 2; yb = by + pad + th + fh + 10; hb = btn_h - 10
            mx = cr.get_matrix()
            for i, (bid, bl, (lw, lh)) in enumerate(btns):
                wb = lw + 28; xl = xr - wb
                rr(xl, yb, wb, hb, 12); cr.set_source_rgb(*((.16, .66, .38) if i == 0 else (.93, .94, .97))); cr.fill_preserve()
                cr.set_source_rgb(*((.08, .45, .24) if i == 0 else (.45, .5, .6))); cr.set_line_width(2); cr.stroke()
                cr.set_source_rgb(*((1, 1, 1) if i == 0 else (.13, .17, .24))); cr.move_to(xl + 14, yb + (hb - lh) / 2); PangoCairo.show_layout(cr, bl)
                p, q = mx.transform_point(xl, yb), mx.transform_point(xl + wb, yb + hb)
                self.btn_rects.append((bid, min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])))
                xr = xl - 10
        cr.restore()
        self.bubble_rect = (bx - 14, by - 28, bx + bw + 14, by + bh + 36)

# --------------------------------------------------------------------------- reminders
REMINDERS = {
    "water": dict(cats=("water1", "water2", "water3"), face="oh", pose="wave"),
    "stand": dict(cats=("standup1", "standup2", "standup3"), face="happy", pose="hips"),
    "eyes":  dict(cats=("eyes", "eyes", "eyes"), face="relax", pose="idle"),
    "task":  dict(cats=("task_overdue", "task_overdue", "task_overdue"), face="oh", pose="wave"),
}
SNOOZE_SECONDS = 300
SMASH_WINDUP, CRACK_SECONDS = 0.7, 6.0
SMILES = ("happy", "joy", "relax", "blink", "ouch", "think", "sleepy")      # faces an angry Cube must not show
YES_LABEL = {"pray": "أيوه، صلّيت", "water": "أيوه، شربت", "stand": "أيوه، قمت", "eyes": "أيوه، ريّحت", "task": "أيوه، خلّصت"}
LATER_LABEL = "فكّرني كمان ٥ دقايق"
TASK_PHRASE = {"pray": "تصلّي{ي}", "water": "تشرب{ي} مية", "stand": "تقوم{ي} تتحرك{ي}", "eyes": "تريّح{ي} عين{ك|كي}", "task": "تخلّص{ي} المهمة"}
class Brain:
    """Scheduler: reminders with escalation, acknowledgement and stats. Pure logic, no GTK."""
    def __init__(self, cube, lines, cfg, fast=1.0, enabled=True):
        self.cube, self.lines, self.cfg, self.fast, self.off = cube, lines, cfg, fast, not enabled
        self.due, self.every = {}, {}
        self.active = None; self.stats = dict(water=0, stand=0, eyes=0, task=0, pray=0, pokes=0)
        self.snoozes = {}          # how many times in a row each reminder was put off
        self.snooze_items = {}; self.next_grumble = 0
        self.missed = set(); self.anger = 0
        self.tasks = None; self.pending_task = None; self.alarm_cb = None; self.alarm_busy = lambda: False; self.save_tasks = lambda: None
        self.esc = (120, 120, 120); self.log = []; self.color_until = 0; self.meeting_until = 0; self.focus_until = 0
        self.sync()
    def sync(self):
        """Re-read the settings. A reminder whose interval or switch changed restarts its countdown."""
        now = self.cube.clock if hasattr(self, "cube") else 0
        for k in ('water', 'stand', 'eyes'):
            ev = self.cfg[k + "_min"] * 60 / self.fast
            if self.cfg[k + "_on"] and not self.off:
                if k not in self.due or abs(ev - self.every.get(k, -1)) > 1e-6: self.due[k] = now + ev
            else: self.due.pop(k, None)
            self.every[k] = ev
        n = self.cfg["nag_min"] * 60; self.esc = (n, n, n)    # seconds per nag level (not sped up by --fast)
    def now(self): return self.cube.clock
    def in_meeting(self): return time.time() < self.meeting_until
    def in_focus(self): return time.time() < self.focus_until
    def pending(self):
        """Reminders that were put off or ignored (and prayers not confirmed) and are still not done."""
        out = []
        for k in ("water", "eyes", "stand", "pray", "task"):
            if k not in self.missed: continue
            if k == "task":
                if self.snooze_items.get(k, {}).get("done"): self.missed.discard(k); continue
            elif not self.cfg["prayer_on" if k == "pray" else k + "_on"] or (self.off and k != "pray"): continue
            out.append(k)
        return out
    def grudge(self):
        """(how angry, about what). Two delays make him cross; he stays cross until EVERY missed reminder is done."""
        left = self.pending()
        if not left: self.anger = 0
        return (self.anger, left[0] if self.anger else None)
    def phrase(self, keys): return " و".join(self.lines.render(TASK_PHRASE[k]) for k in keys)
    def done_buttons(self): return tuple(("done:" + k, YES_LABEL[k]) for k in self.pending())
    def grumble(self, cat="grumble", secs=9):
        c = self.cube; self.next_grumble = self.now() + random.uniform(25, 45)
        if not self.grudge()[0]: return
        c.say(self.lines.pick(cat, task=self.phrase(self.pending())), secs, mood="y", buttons=self.done_buttons())
    def settle(self, k):
        """One reminder is done: forget its delays. Anger only goes when nothing is left."""
        self.snoozes.pop(k, None); self.missed.discard(k)
        self.cube.grudge = self.grudge()[0]
    def done(self, k):
        """The user says it is done while he is walking around."""
        c = self.cube; self.stats[k] += 1; self.color_until = self.now() + 4
        it = self.snooze_items.pop(k, None)
        if it: it["done"] = True; self.save_tasks()
        if k in self.cfg_timers() and self.cfg[k + "_on"] and not self.off: self.due[k] = self.now() + self.every[k]
        self.settle(k); c.armed = False; c.allow_color = True
        if c.grudge: self.grumble("still_missing"); return              # not enough yet
        c.mood = "g"
        c.say(self.lines.pick(random.choice(("thanks", "compliments"))), 4.0, mood="g")
        c.burst(c.px, c.py - 120 * c.s, "spark", 7); c.react(3.5, mood="g", kind="joy", pose="up")
    def cfg_timers(self): return ("water", "stand", "eyes")
    def prayer_called(self):
        """The adhan: remember the prayer until the user says it is prayed."""
        self.missed.add("pray")
    def tick(self):
        c = self.cube
        c.grudge = self.grudge()[0]
        c.quiet = self.in_meeting() or self.in_focus(); c.quiet_kind = "sleepy" if self.in_meeting() else "think"
        if c.quiet: return                                     # meeting / focus mode: no reminders, no alarms, no chatter
        if self.alarm_cb and self.tasks is not None and not self.alarm_busy():
            now = time.time()
            for it in self.tasks.items:
                if not it["done"] and it.get("due") and now >= it["due"] and not it.get("notified"):
                    it["notified"] = True; self.save_tasks(); self.alarm_cb(it); break
        c.allow_color = bool(self.active) or bool(c.grudge) or self.now() < self.color_until
        if c.grudge and not self.active and c.mode == "roam" and not c.bubble and self.now() >= self.next_grumble: self.grumble()
        if self.active:
            a = self.active
            if c.mode == "fall": return                       # he tumbled off, wait until he lands
            if c.mode == "land": return
            if a.get("leave_at") is not None:                  # he is answering a "remind me later"
                if self.now() >= a["leave_at"]: self.finish(a, acked=False, later=True)
                return
            if c.mode == "roam": a["waiting"] = False; self.begin_wait(a)      # landed: settle on the floor and ask again
            if a["level"] < 3 and self.now() - a["t_level"] > self.esc[a["level"] - 1]: self.escalate()
            elif a["level"] == 3 and self.now() - a["t_level"] > self.esc[2]: self.give_up()
            return
        if c.mode != "roam" or c.bubble and c.bubble["until"] is None: return
        if c.action != "jump" and self.tasks is not None and self.check_tasks(): return
        for k, t in sorted(self.due.items(), key=lambda kv: kv[1]):
            if self.now() >= t and c.action != "jump": self.start(k); break
    def check_tasks(self):
        """Tasks with a due time: a heads-up 10 minutes before, a reminder when the time comes."""
        now = time.time()
        for it in self.tasks.items:
            if it["done"] or not it.get("due"): continue
            if now >= it["due"] and not it.get("notified") and not self.alarm_cb:
                it["notified"] = True; self.save_tasks(); self.pending_task = it; self.start("task", item=it); return True
            if now >= it["due"] - 600 and now < it["due"] and not it.get("warned") and not self.cube.bubble:
                it["warned"] = True; self.save_tasks(); mins = max(1, int((it["due"] - now) / 60 + .5))
                pool = [l for l in self.lines.cats["meeting_soon"] if "اجتماع" not in l and "ميتينج" not in l and "الميك" not in l]
                self.cube.say(self.lines.render(random.choice(pool), task=it["text"], min=ar(mins)), 9, mood="w"); self.cube.react(3, kind="oh", pose="wave"); return True
        return False
    def start(self, kind, item=None):
        c = self.cube
        self.active = dict(kind=kind, level=1, t_level=self.now(), waiting=False, item=item)
        self.log.append(("start", kind))
        if c.on_floor(): self.begin_wait(self.active)
        else: c.detach_and_fall()                              # leave the wall or ceiling, funny fall
    def begin_wait(self, a):
        if a["waiting"]: return
        c = self.cube; a["waiting"] = True; c.mode = "remind"; c.props = None
        a["t_level"] = self.now(); self.show(a)
    def show(self, a):
        c = self.cube; r = REMINDERS[a["kind"]]; lv = a["level"]
        c.allow_color = True
        text = self.lines.pick(r["cats"][lv - 1], n=ar(self.stats["water"] + 1 if a["kind"] == "water" else 3), task=(a["item"]["text"] if a.get("item") else "المهمة"))
        n = min(self.snoozes.get(a["kind"], 0), 3)
        if n: text = self.lines.pick("again_%d" % n, task=self.lines.render(TASK_PHRASE[a["kind"]]))
        elif self.grudge()[0]: text = self.lines.pick("grumble", task=self.phrase([a["kind"]])); n = 2      # already cross about something else
        c.armed = n >= 3
        if n >= 2: c.mood, c.kind, c.pose = "y", "nag", "hips"
        elif lv == 1: c.mood, c.kind, c.pose = "w", r["face"], r["pose"]
        elif lv == 2: c.mood, c.kind, c.pose = "y", "nag", "hips"
        else: c.mood, c.kind, c.pose = "y", "ouch" if a["kind"] != "eyes" else "nag", "up"
        c.override = None
        c.say(text, persist=True, footer=None, mood=c.mood, buttons=(("yes", YES_LABEL[a["kind"]]), ("later", LATER_LABEL)))
    def escalate(self):
        a = self.active; a["level"] += 1; a["t_level"] = self.now(); self.log.append(("level", a["level"])); self.show(a)
    def press(self, button):
        a = self.active
        if button.startswith("done:"):
            sound.stop(); k = button[5:]
            if a and a["kind"] == k and a.get("leave_at") is None: self.ack()
            else: self.done(k)
            return
        if not a or a.get("leave_at") is not None: return
        sound.stop()
        if button == "yes": self.ack()
        else: self.snooze()
    def snooze(self):
        """"Remind me in 5 minutes": fine the first time, annoyed the second, furious (with a bat) the third, and the fourth time he hits the screen."""
        c = self.cube; a = self.active; k = a["kind"]
        n = self.snoozes[k] = self.snoozes.get(k, 0) + 1; self.log.append(("snooze", n))
        if a.get("item"): self.snooze_items[k] = a["item"]
        self.missed.add(k)
        if n >= 2: self.anger = max(self.anger, min(n, 3))
        self.next_grumble = self.now() + random.uniform(12, 20)
        cat, mood, face, pose, secs = (("snooze_ok", "w", "happy", "wave", 3.0), ("snooze_angry", "y", "nag", "hips", 3.5),
                                       ("snooze_rage", "y", "nag", "hips", 4.5), ("snooze_smash", "y", "nag", "idle", SMASH_WINDUP + 3.8))[min(n, 4) - 1]
        a["waiting"] = False; a["leave_at"] = self.now() + secs; c.override = None
        c.mood, c.kind, c.pose = mood, face, pose; c.armed = n >= 3; c.smash_at = c.clock if n >= 4 else None; c.crack = None
        c.say(self.lines.pick(cat, task=self.lines.render(TASK_PHRASE[k])), secs, mood=mood)
    def give_up(self):
        c = self.cube; a = self.active; self.missed.add(a["kind"])
        if a.get("item"): self.snooze_items[a["kind"]] = a["item"]
        self.color_until = self.now() + 5
        self.cube.allow_color = True
        c.say(self.lines.pick("ignored"), 5.0, mood="y"); c.mood = "y"; c.react(5, mood="y", kind="sad", pose="idle")
        self.finish(a, acked=False)
    def ack(self, quiet=False, keep_anger=False):
        c = self.cube; a = self.active; self.color_until = self.now() + 4; c.allow_color = True; self.log.append(("ack", a["kind"] if a else None))
        if not a: return False
        self.stats[a["kind"]] += 1
        if not keep_anger: self.settle(a["kind"])
        c.armed = False; c.smash_at = None
        n = self.stats["water"]
        c.mood = "g"; c.kind = "joy"; c.pose = "up"
        if not quiet: c.say(self.lines.pick(random.choice(("thanks", "compliments")) if a["kind"] != "water" or n < 8 else "water_goal", n=ar(n)), 4.0, mood="g")
        else: c.bubble = None
        c.burst(c.px, c.py - 120 * c.s, "spark", 7)
        c.react(3.5, mood="g", kind="joy", pose="up")
        self.finish(a, acked=True)
        if c.grudge and not quiet: c.override = None; self.grumble("still_missing")      # one done, others still waiting
        return True
    def finish(self, a, acked, later=False):
        c = self.cube; k = a["kind"]; c.armed = False; c.smash_at = None
        if later:
            if k == "task":
                if a.get("item"): a["item"].update(due=time.time() + SNOOZE_SECONDS / self.fast, notified=False, warned=True); self.save_tasks()
            else: self.due[k] = self.now() + SNOOZE_SECONDS / self.fast
            self.active = None; c.mode = "roam"; c.action = "idle"; c.action_t = 1.0; c.speed = 80; c.mood = "w"
            return
        if k == "task":
            if not acked and a.get("item") and not a["item"]["done"]:    # ignored: come back and nag again in 15 minutes
                a["item"]["due"] = time.time() + 900; a["item"]["notified"] = False; self.save_tasks()
            self.active = None; c.mode = "roam"; c.action = "jump" if acked else "idle"; c.action_t = 1.0; c.jump_u = 0.0 if acked else None; c.jump_h = 90; c.speed = 80
            if not acked: c.mood = "w"
            return
        if self.cfg[k + "_on"] and not self.off: self.due[k] = self.now() + self.every[k]
        else: self.due.pop(k, None)
        self.active = None
        c.mode = "roam"; c.action = "jump" if acked else "idle"; c.action_t = 1.0; c.jump_u = 0.0 if acked else None; c.jump_h = 90
        c.speed = 80
        if not acked: c.mood = "w"
    def trigger(self, kind): self.due[kind] = self.now()

class World:
    def __init__(self, W, H, cfg, lines, fast=1.0, reminders=True):
        self.W, self.H, self.cfg = W, H, cfg
        self.cube = Cube(W, H, cfg["scale"], lines)
        self.brain = Brain(self.cube, lines, cfg, fast, reminders)
        self.lines = lines
        self.apply_settings()
        self.cube.t = random.uniform(W * .35, W * .65)
        self.cube.on_popped = lambda: self.cube.say(self.greeting(), 5.5, mood="g")
    def apply_settings(self):
        c, cfg = self.cube, self.cfg
        art.set_style(cfg); c.sprites.cache.clear()
        c.s = cfg["scale"]; self.lines.female = bool(cfg["female"]); self.lines.name = cfg["name"]
        self.lines.cube_name = cfg["cube_name"] or "كيوب"; self.lines.cube_female = bool(cfg["cube_female"]); ui.CUBE = self.lines.cube_name
        c.set_chat(cfg["chat_min"] * 60 if cfg["chat_on"] else 0)
        self.brain.sync()
    def greeting(self):
        h = int(time.strftime("%H")); L = self.lines
        cat = "greet_morning" if 5 <= h < 12 else "greet_afternoon" if h < 17 else "greet_evening" if h < 21 else "greet_late"
        return L.pick(cat) if random.random() < .6 else L.pick("startup")
    def update(self, dt):
        self.cube.update(dt); self.brain.tick()
    def render(self, cr): self.cube.draw(cr)
    # ----- interactions
    def poke(self):
        """A click closes the speech bubble (and counts as 'done' for a reminder). No new text."""
        c = self.cube; self.brain.stats["pokes"] += 1; sound.stop()        # a click also stops a playing adhan
        had = c.bubble is not None; c.bubble = None
        a = self.brain.active
        if a and a.get("waiting"):
            if self.brain.grudge()[0]: self.brain.show(a)      # angry: only the button counts
            else: self.brain.ack(quiet=True)
            return
        if not a and c.grudge and c.mode == "roam": self.brain.grumble(); return
        if c.mode in ("roam", "remind") and not had:       # nothing to close: just a happy little hop
            c.react(1.2, kind="joy", pose="up")
            c.action, c.action_t = "jump", 1; c.jump_u = 0.0; c.jump_h = 60; c.speed = 0
    def begin_drag(self, x, y):
        c = self.cube; c.mode = "drag"; c.sway = 0; c.sway_target = 0; c.props = None; c.override = None
        c.px, c.py = x, y; c.say(self.lines.pick("pickup"), 6.0, mood="y")
        self.brain_hold()
    def brain_hold(self): pass
    def drag_to(self, x, y, vx):
        c = self.cube; c.px, c.py = x, y; c.sway_target = clamp(-vx * 0.04, -28, 28)
    def drop(self, x, y, vx, vy):
        c = self.cube
        self.cube.start_fall(x, y + 299 * c.s, vx, vy)
        if self.brain.active: self.brain.active["waiting"] = False
    def drop_from_top(self):
        c = self.cube
        c.start_fall(random.uniform(self.W * .15, self.W * .85), 10, 0, 0, None)
        if self.brain.active: self.brain.active["waiting"] = False
    def hide(self):
        c = self.cube
        if c.mode in ("roam",): c.mode = "pop"; c.pop_dir = -1; c.pop_t = 0

# --------------------------------------------------------------------------- the GTK shell
class App:
    def __init__(self, a):
        self.a = a
        disp = Gdk.Display.get_default(); mon = disp.get_primary_monitor() or disp.get_monitor(0)
        wa = mon.get_workarea(); self.wa = wa; self.W, self.H = wa.width, wa.height
        ui.rtl(); ui.install_css()
        self.cfg = ui.Settings()
        if a.scale: self.cfg["scale"] = a.scale
        if a.female: self.cfg["female"] = True
        if a.name: self.cfg["name"] = a.name
        lines = Lines(os.path.join(HERE, "lines.json"), self.cfg["female"], self.cfg["name"])
        self.world = World(self.W, self.H, self.cfg, lines, a.fast, not a.no_reminders)
        self.weather = wx.Weather(); self.prayed = set(); self.was_rain = False; self.was_meeting = False; self.was_focus = False; self.focus_total = 0; self.focus_win = None
        self.settings_win = None; self.hub = None; self.mem = None; self.task_win = None; self.tasks = ui.Tasks(); self.world.brain.tasks = self.tasks; self.alarm = None; self.world.brain.alarm_cb = self.show_task_alarm; self.world.brain.alarm_busy = lambda: self.alarm is not None; self.world.brain.save_tasks = self.tasks.save
        self.win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL); w = self.win
        w.set_title("Cube"); w.set_decorated(False); w.set_keep_above(True); w.set_skip_taskbar_hint(True); w.set_skip_pager_hint(True)
        w.set_accept_focus(False); w.set_focus_on_map(False); w.set_app_paintable(True); w.set_resizable(False); w.stick()
        w.set_default_size(self.W, self.H)
        vis = w.get_screen().get_rgba_visual()
        if vis: w.set_visual(vis)
        w.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.BUTTON_RELEASE_MASK | Gdk.EventMask.POINTER_MOTION_MASK | Gdk.EventMask.BUTTON1_MOTION_MASK)
        w.connect("draw", self.on_draw); w.connect("button-press-event", self.on_press)
        w.connect("button-release-event", self.on_release); w.connect("motion-notify-event", self.on_motion)
        w.connect("realize", self.on_realize); w.connect("destroy", lambda *_: Gtk.main_quit())
        self.press = None; self.hist = []; self.last_shape = None; self.prev_dirty = None; self.last = time.monotonic()
        self.debug = a.debug; self.events = []
        self.menu = self.make_menu()
    def preview(self, what):
        c = self.world.cube; L = self.world.lines
        if what == "talk": c.say(L.pick(random.choice(("idle_chatter", "jokes", "compliments", "motivation", "proverbs"))), 7)
        elif what == "adhan":
            c.say(L.render(ADHAN_OPENING + " حان الآن موعد الأذان يا {addr}."), 8, mood="w")
            if not sound.play_file(self.cfg["adhan_file"]): c.say("مش لاقي مشغّل صوت على جهازك (pw-play / paplay / ffplay).", 5)
        elif what == "water": c.say(L.pick("water1"), 7, mood="w"); c.react(7, kind="oh", pose="wave")
    def open_settings(self):
        if self.settings_win and self.settings_win.get_visible(): self.settings_win.present_again(); return
        self.settings_win = ui.SettingsWindow(self.cfg, self.world.apply_settings, self.preview)
        self.settings_win.connect("destroy", lambda *_: setattr(self, "settings_win", None))
    def task_event(self, kind, text):
        c = self.world.cube; L = self.world.lines
        cat = {"added": "task_added", "edited": "task_added", "done": "task_done", "all_done": "tasks_all_done"}[kind]
        c.say(L.pick(cat, task=text), 5.5, mood="g")
        if kind not in ("added", "edited"): c.react(3, mood="g", kind="joy", pose="up"); c.burst(c.px, c.py - 120 * c.s, "spark", 6)
    def game_event(self, kind, data):
        c = self.world.cube; L = self.world.lines
        if kind == "game_start": c.say(L.pick("game_accept"), 4, mood="g"); c.react(2.5, mood="g", kind="joy", pose="up")
        elif kind == "game_end":
            good = data["record"] or data["level"] >= 2
            c.say(L.pick("game_user_wins" if good else "game_cube_wins"), 7, mood="g")
            c.react(5, mood="g", kind="joy" if not good else "oh", pose="up")
        elif kind == "game_win":
            r = data.get("result"); cat = {"you": "game_user_wins", "cube": "game_cube_wins", "draw": "game_draw", "solo": "game_user_wins"}[r]
            c.say(L.pick(cat), 7, mood="g" if r in ("cube", "draw") else "y")
            if r == "cube": c.react(5, mood="g", kind="joy", pose="up"); c.burst(c.px, c.py - 120 * c.s, "spark", 10)
            else: c.react(5, mood="y", kind="sad", pose="idle")
            c.action, c.action_t, c.jump_u, c.jump_h, c.speed = "jump", 1, 0.0, 90, 0
    def open_memory(self):
        if self.mem and self.mem.get_visible(): self.mem.present(); return
        self.mem = games.MemoryGame(self.game_event)
    def open_rocks(self):
        if getattr(self, "rocks", None) and self.rocks.get_visible(): self.rocks.present(); return
        self.rocks = games.RocksGame(self.game_event)
    def open_race(self):
        if getattr(self, "race", None) and self.race.get_visible(): self.race.present(); return
        self.race = games.RaceGame(self.game_event)
    def open_game2(self, key):
        cls = dict(xo=games2.XO, rps=games2.RPS, guess=games2.Guess, snake=games2.Snake, whack=games2.Whack)[key]
        setattr(self, "g2_" + cls.__name__, cls(self.game_event))
    def open_games(self):
        if self.hub and self.hub.get_visible(): self.hub.present(); return
        mk = lambda cls: (lambda: setattr(self, "g2_" + cls.__name__, cls(self.game_event)))
        self.hub = games.GamesHub([("▦", "pink", "كروت الذاكرة", self.open_memory), ("◌", "blue", "كسّر الصخور", self.open_rocks), ("▶", "green", "عربية السباق", self.open_race),
                                   ("✕", "blue", "إكس أو", mk(games2.XO)), ("✊", "pink", "حجر ورقة مقص", mk(games2.RPS)), ("?", "green", "خمّن الرقم", mk(games2.Guess)),
                                   ("∿", "green", "الثعبان", mk(games2.Snake)), ("◉", "pink", "امسك كيوب", mk(games2.Whack))])
    def run_command(self, text):
        """Do what the user typed: open a site, search, add a task, open a window, or say something."""
        c = self.world.cube; L = self.world.lines
        r = commands.parse(text)
        if r["kind"] == "empty": return
        say = lambda t, mood="w": c.say(L.render(t), clamp(len(t) * .1 + 4, 6, 14), mood=mood)
        def hop(): c.react(2.5, kind="joy", pose="up"); c.action, c.action_t, c.jump_u, c.jump_h, c.speed = "jump", 1, 0.0, 80, 0
        if r["kind"] == "url":
            url = r["url"]
            if not url.startswith(("https://", "http://")): say("ده مش لينك سليم."); return
            say(r["reply"]); hop()
            try: Gio.AppInfo.launch_default_for_uri(url, None)
            except Exception as e: say("مقدرتش أفتح المتصفح: %s" % e)
        elif r["kind"] == "local":
            exe = next((x for x in r["cmds"] if shutil.which(x)), None)
            if not exe: say("مش لاقي %s على جهازك." % r["name"], "y"); return
            say(r["reply"]); hop(); subprocess.Popen([exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        elif r["kind"] == "research":
            say(self.world.lines.render("ثواني أسأل جوجل يا {addr}.."), "y"); hop()
            url, query = r["url"], r["query"]
            if bridge.serve_started:                                           # the Cube browser extension pictures Google's answer and closes this tab
                waiting = []
                oid = bridge.expect(lambda res: (waiting.clear(), GLib.idle_add(self.on_overview, query, res)))
                waiting.append(oid); url += "&cube=" + oid
                def too_late():
                    bridge.forget(oid)
                    if waiting: self.world.cube.say("مقدرتش أصوّر رد جوجل.. النتايج مفتوحة في المتصفح.", 7, mood="y")
                    return False
                GLib.timeout_add_seconds(25, too_late)
            try: Gio.AppInfo.launch_default_for_uri(url, None)                 # a new browser tab with exactly what was typed
            except Exception as e: say("مقدرتش أفتح المتصفح: %s" % e)
        elif r["kind"] == "task":
            self.tasks.items.append(dict(text=r["text"], done=False, **({"due": r["due"]} if r.get("due") else {}))); self.tasks.save()
            if self.task_win: self.task_win.render()
            say(r["reply"] + ((" (" + ui.fmt_due(r["due"]) + ")") if r.get("due") else "")); hop()
        elif r["kind"] == "app" and r["action"] in ("focus", "focus_end"):
            if r["action"] == "focus": self.start_focus(r["minutes"])
            elif self.world.brain.in_focus(): self.end_focus()
            else: say("مفيش وقت تركيز شغّال دلوقتي.")
        elif r["kind"] == "app" and r["action"] in ("meeting", "meeting_end", "prayer", "weather"):
            if r["action"] == "meeting": self.start_meeting(r["minutes"])
            elif r["action"] == "meeting_end":
                if self.world.brain.in_meeting(): self.end_meeting()
                else: say("مفيش اجتماع شغّال دلوقتي.")
            elif r["action"] == "prayer": self.open_prayer()
            else: self.say_weather()
        elif r["kind"] == "app":
            say(r["reply"]); hop()
            {"settings": self.open_settings, "style": self.open_style, "memory": self.open_memory, "rocks": self.open_rocks, "race": self.open_race, "games": self.open_games, "tasks": self.open_tasks, **{k: self.open_game2(k) for k in ()}}.get(r["action"], lambda: self.open_game2(r["action"]))()
        elif r["kind"] == "fun":
            say(L.pick(r["category"], task="")); hop()
        else: say(r["reply"], "y")
    # ----- weather, prayer, meeting
    def loc(self): return prayer.resolve_city(self.cfg["city"])
    def t12(self, dt): return "%s %s" % (ui.ar("%d:%02d" % (dt.hour % 12 or 12, dt.minute)), "ص" if dt.hour < 12 else "م")
    def prayer_name(self, k, dt):
        return "الجمعة" if k == "dhuhr" and dt.weekday() == 4 else dict(prayer.PRAYERS)[k]
    def housekeeping(self):
        """Every 15 seconds: weather refresh, rain cloud, meeting end, prayer reminder."""
        c = self.world.cube; L = self.world.lines; loc = self.loc()
        self.weather.update(loc[1:3] if loc else None, bool(self.cfg["weather_on"]))
        w = self.weather.get(); kind = w["kind"] if w else None
        c.rain = (("storm" if kind == "storm" else "rain") if wx.is_rainy(kind) else None) if self.cfg["weather_on"] else None
        brain = self.world.brain; meeting = brain.in_meeting()
        if self.was_meeting and not meeting: self.end_meeting(natural=True)
        self.was_meeting = meeting
        if meeting: return True
        if c.rain and not self.was_rain and c.mode == "roam" and not c.bubble:
            c.say(L.render(random.choice(("بتمطّر برّه يا {addr}! خد شمسية معاك.", "السما بتشتّي برّه، شايفاني شايل سحابتي؟", "المطر نازل، ما تنساش الشمسية يا {addr}!"))), 7, mood="w"); self.was_rain = True
        if not c.rain: self.was_rain = False
        if self.cfg["prayer_on"] and loc and c.mode == "roam" and not c.bubble and not brain.active and self.alarm is None:
            now = datetime.datetime.now(); mins = self.cfg["prayer_before"]
            for day in (now.date(), now.date() + datetime.timedelta(days=1)):
                pt = prayer.prayer_times(day, loc[1], loc[2], loc[3])
                for k, _n in prayer.PRAYERS:
                    t = pt.get(k)
                    if not t: continue
                    left = (t - now).total_seconds()
                    if 0 < left <= mins * 60 and (k, t.date()) not in self.prayed:
                        self.prayed.add((k, t.date())); n = max(1, int(left / 60 + .5)); nm = self.prayer_name(k, t)
                        line = random.choice(("{p} كمان {m} دقايق يا {addr}.. قوم اتوضّى وخد بريك من الشغل.", "فاضل {m} دقايق على أذان {p}، سيب اللي في إيدك وجهّز نفسك.",
                                              "يا {addr}، {p} قربت! {m} دقايق وتبقى الصلاة، والشغل مش هيهرب.", "الصلاة نور يا {addr}! {p} بعد {m} دقايق."))
                        c.say(L.render(ADHAN_OPENING + " " + line.replace("{p}", nm).replace("{m}", ui.ar(n))), 16, mood="w"); c.react(4, kind="oh", pose="wave"); return True
                    if self.cfg["prayer_at_on"] and -60 <= left <= 0 and (k + "_at", t.date()) not in self.prayed:       # the moment of the adhan itself
                        self.prayed.add((k + "_at", t.date())); nm = self.prayer_name(k, t)
                        self.world.brain.prayer_called()
                        c.say(L.render(ADHAN_OPENING + " حان الآن موعد أذان %s يا {addr}." % nm), 16, mood="w", buttons=(("done:pray", YES_LABEL["pray"]),)); c.react(4, kind="oh", pose="wave")
                        sound.play_file(self.cfg["adhan_file"])          # the chosen adhan, or a calm chime when none is chosen
                        return True
        return True
    def start_meeting(self, mins):
        brain = self.world.brain; c = self.world.cube
        if brain.active: brain.ack(quiet=True, keep_anger=True)
        brain.meeting_until = time.time() + mins * 60; self.was_meeting = True; c.bubble = None
        c.say(self.world.lines.render("تمام يا {addr}، هقعد هادي %s. بالتوفيق في الاجتماع!" % ui.dur(mins, "").strip()), 5, mood="w")
    def end_meeting(self, natural=False):
        brain = self.world.brain; c = self.world.cube; brain.meeting_until = 0; c.quiet = False; self.was_meeting = False
        for k in list(brain.due): brain.due[k] = brain.now() + 90 + 30 * list(brain.due).index(k)       # reminders come back one after another, not all at once
        c.say(self.world.lines.render("الاجتماع خلّص يا {addr}! وحشتني.. هاتلي حاجة أرغي فيها."), 6, mood="g"); c.react(3, kind="joy", pose="up")
    # ----- focus timer
    def start_focus(self, mins, extend=False):
        brain = self.world.brain; c = self.world.cube
        if brain.active and not extend: brain.ack(quiet=True, keep_anger=True)
        brain.focus_until = (max(brain.focus_until, time.time()) if extend else time.time()) + mins * 60
        if extend: self.focus_total += mins
        else: self.focus_total = mins
        self.was_focus = True
        c.say(self.world.lines.render("تمام يا {addr}، %s تركيز! هقعد ساكت.. بالتوفيق." % ui.dur(mins, "").strip()) if not extend else "زوّدتلك %s دقايق.. كمّل يا بطل!" % ui.ar(mins), 5, mood="w")
    def end_focus(self, silent=False):
        brain = self.world.brain; brain.focus_until = 0; self.was_focus = False; self.world.cube.quiet = False
        if not silent: self.world.cube.say("تمام، وقّفت التركيز.", 4, mood="w")
    def focus_check(self):
        brain = self.world.brain
        if self.was_focus and not brain.in_focus() and not getattr(self, "focus_win", None):
            self.was_focus = False; c = self.world.cube; c.bubble = None; sound.play()
            mon = Gdk.Display.get_default().get_primary_monitor(); wa = mon.get_workarea()
            def more(): sound.stop(); self.focus_win = None; prior = self.focus_total; self.start_focus(10); self.focus_total = prior + 10
            def brk():
                sound.stop(); self.focus_win = None
                c.say(self.world.lines.render("بريك مستاهل يا {addr}! قوم اتمشّى، اشرب مية وريّح عينيك."), 9, mood="g"); c.react(5, mood="g", kind="joy", pose="up"); self.world.brain.color_until = 0
            self.focus_win = ui.FocusDone((wa.x + wa.width / 2, wa.y + wa.height / 2), int(getattr(self, "focus_total", 0)), more, brk)
            self.focus_win.connect("destroy", lambda *_: (sound.stop(), setattr(self, "focus_win", None)))
        return True
    def open_focus(self):
        if self.world.brain.in_focus(): self.end_focus(); return
        mon = Gdk.Display.get_default().get_primary_monitor(); wa = mon.get_workarea()
        self.focus_pick = ui.FocusWindow((wa.x + wa.width / 2, wa.y + wa.height / 2), self.start_focus)
    def open_meeting(self):
        if self.world.brain.in_meeting(): self.end_meeting(); return
        mon = Gdk.Display.get_default().get_primary_monitor(); wa = mon.get_workarea()
        self.meeting_win = ui.MeetingWindow((wa.x + wa.width / 2, wa.y + wa.height / 2), self.start_meeting)
    def prayer_data(self):
        loc = self.loc(); today = datetime.date.today()
        if not loc: return dict(error="مش عارف مدينتك من توقيت الجهاز (%s). اختار مدينتك من الإعدادات." % (prayer.system_timezone() or "?"), city="")
        pt = prayer.prayer_times(today, loc[1], loc[2], loc[3]); nxt = prayer.next_prayer(loc[1], loc[2], loc[3])
        rows = [(self.prayer_name(k, pt[k]), self.t12(pt[k]), bool(nxt and nxt[0] == k and nxt[2].date() == today)) for k, _n in prayer.PRAYERS if k in pt]
        left = int((nxt[2] - datetime.datetime.now()).total_seconds() / 60) if nxt else 0
        nt = "الصلاة الجاية: %s بعد %s" % (self.prayer_name(nxt[0], nxt[2]), (ui.ar(left // 60) + " ساعة و" if left >= 60 else "") + ui.ar(left % 60) + " دقيقة") if nxt else ""
        return dict(city=loc[0] + "  —  بتوقيت جهازك", date=prayer.DAYS[today.weekday()] + " " + ui.ar(today.strftime("%d/%m/%Y")),
                    hijri=prayer.hijri_text(today, self.cfg["hijri_adjust"], ui.ar), rows=rows, next_text=nt)
    def open_prayer(self):
        mon = Gdk.Display.get_default().get_primary_monitor(); wa = mon.get_workarea()
        self.prayer_win = ui.PrayerWindow((wa.x + wa.width / 2, wa.y + wa.height / 2), self.prayer_data())
    def say_weather(self):
        c = self.world.cube; w = self.weather.get(); loc = self.loc()
        if not self.cfg["weather_on"]: c.say("الطقس مقفول من الإعدادات يا باشا.", 5); return
        if not w: c.say("لسه بجيب الطقس.. ثواني وجرّب تاني.", 5); return
        c.say(self.world.lines.render("الجو في %s: %s، الحرارة %s° والهوا %s كم/س." % (loc[0] if loc else "مدينتك", wx.TEXT[w["kind"]], ui.ar(w["temp"]), ui.ar(w["wind"]))), 8, mood="w")
    def on_overview(self, query, res):
        c = self.world.cube
        if not res.get("found"): c.say(self.world.lines.render("جوجل ماعندوش رد جاهز يا {addr}، سيبتلك النتايج مفتوحة."), 6, mood="w"); return False
        mon = Gdk.Display.get_default().get_primary_monitor(); wa = mon.get_workarea()
        if getattr(self, "shot_win", None): self.shot_win.destroy()
        try: self.shot_win = ui.ShotWindow((wa.x + wa.width / 2, wa.y + wa.height / 2), query, res["image"], wa.width * .6, wa.height * .7)
        except Exception as e: c.say("الصورة وصلت بايظة: %s" % e, 6, mood="y"); return False
        c.say(self.world.lines.render("اتفضل رد جوجل يا {addr}، وقفلت التاب."), 6, mood="g")
        return False
    def open_command(self):
        if getattr(self, "cmd_win", None) and self.cmd_win.get_visible(): self.cmd_win.present(); return
        mon = Gdk.Display.get_default().get_primary_monitor(); wa = mon.get_workarea()
        self.cmd_win = ui.CommandWindow((wa.x + wa.width / 2, wa.y + wa.height / 2), self.run_command)
    def show_task_alarm(self, item):
        c = self.world.cube; L = self.world.lines
        mon = Gdk.Display.get_default().get_primary_monitor(); wa = mon.get_workarea()
        c.suspended = True; c.bubble = None
        def back():
            c.suspended = False; c.mode = "pop"; c.pop_dir = 1; c.pop_t = 0.0; c.scale = 0.0; c.action = "idle"; c.on_popped = lambda: None
        def done():
            item["done"] = True; self.tasks.save(); self.task_event("all_done" if self.tasks.open_count() == 0 else "done", item["text"]); back()
            if self.task_win: self.task_win.render()
        def snooze():
            item["due"] = time.time() + 600; item["notified"] = False; item["warned"] = True; self.tasks.save(); back()
            c.say(L.pick("task_snooze", min=ui.ar(10)), 5, mood="w")
            if self.task_win: self.task_win.render()
        def ok(): back()
        line = L.pick("task_overdue", task=item["text"])
        sound.play()
        self.alarm = ui.TaskAlarm(item, line, (wa.x + wa.width / 2, wa.y + wa.height / 2), done, snooze, ok)
        self.alarm.connect("destroy", lambda *_: (setattr(self, "alarm", None), sound.stop()))
    def open_style(self):
        if getattr(self, "style_win", None) and self.style_win.get_visible(): self.style_win.present(); return
        self.style_win = ui.StyleWindow(self.cfg, self.world.apply_settings)
    def open_tasks(self):
        if self.task_win: self.task_win.present(); return
        self.task_win = ui.TaskWindow(self.tasks, self.task_event)
        self.task_win.connect("destroy", lambda *_: setattr(self, "task_win", None))
    def show_menu(self, e):
        self.menu = self.make_menu(); self.menu.popup_at_pointer(e)
    def menu_items(self):
        L = self.world.lines; c = self.world.cube; b = self.world.brain
        talk = lambda: c.say((lambda t: t)(L.pick(random.choice(("idle_chatter", "jokes", "compliments", "motivation", "proverbs")))), 7)
        extra = []
        it = b.pending_task
        if it and not it["done"]:
            def done_it():
                it["done"] = True; self.tasks.save(); b.pending_task = None; self.task_event("all_done" if self.tasks.open_count() == 0 else "done", it["text"])
                if self.task_win: self.task_win.render()
            def snooze():
                it["due"] = time.time() + 600; it["notified"] = False; it["warned"] = True; self.tasks.save(); b.pending_task = None
                c.say(L.pick("task_snooze", min=ui.ar(10)), 5, mood="w")
                if self.task_win: self.task_win.render()
            extra = [("✔", "green", "خلّصتها!", done_it), ("⏰", "yellow", "أجّلها ١٠ دقايق", snooze), None]
        sec = lambda t: ("§", t)
        return ((([sec("المهمة دلوقتي")] + extra) if extra else []) + [
            sec("يومي وشغل"),
            ("☪", "green", "مواقيت الصلاة", self.open_prayer),
            ("◎", "red" if b.in_focus() else "cyan", ("إنهاء التركيز (باقي %s د)" % ui.ar(int((b.focus_until - time.time()) / 60) + 1)) if b.in_focus() else "وقت تركيز", self.open_focus),
            ("◔", "red" if b.in_meeting() else "gray", ("إنهاء الاجتماع (باقي %s د)" % ui.ar(int((b.meeting_until - time.time()) / 60) + 1)) if b.in_meeting() else "وضع الاجتماع", self.open_meeting),
            ("☑", "green", "مهامي" + (" (" + ui.ar(self.tasks.open_count()) + ")" if self.tasks.open_count() else ""), self.open_tasks),
            ("▦", "pink", "ألعاب", self.open_games),
            ("☁", "gray", "استخبّى شوية", self.world.hide),
            sec("هزار وضبط"),
            ("✦", "yellow", "شكل كيوب", self.open_style),
            ("⚙", "blue", "الإعدادات", self.open_settings),
            ("✖", "red", "سيبني أروّح", Gtk.main_quit)])
    def make_menu(self): return ui.build_menu(self.menu_items())
    def sky_pills(self):
        out = []; loc = self.loc(); w = self.weather.get(); today = datetime.date.today()
        if self.cfg["weather_on"]:
            g = dict(clear="☀", partly="☁", cloudy="☁", fog="≋", drizzle="☂", rain="☂", snow="❄", storm="⚡")
            out.append((g[w["kind"]] + " %s° · %s" % (ui.ar(w["temp"]), wx.TEXT[w["kind"]]) + ((" · " + loc[0]) if loc else "")) if w else "☁ بجيب الطقس..")
        out.append(prayer.DAYS[today.weekday()] + " " + prayer.hijri_text(today, self.cfg["hijri_adjust"], ui.ar))
        if loc and self.cfg["prayer_on"]:
            nx = prayer.next_prayer(loc[1], loc[2], loc[3])
            if nx: out.append("☪ %s %s" % (self.prayer_name(nx[0], nx[2]), self.t12(nx[2])))
        if self.world.brain.in_meeting(): out.append("◔ في اجتماع")
        if self.world.brain.in_focus(): out.append("◎ تركيز: باقي %s د" % ui.ar(int((self.world.brain.focus_until - time.time()) / 60) + 1))
        return out
    def show_home(self):
        if getattr(self, "home", None) and self.home.get_visible(): self.home.close(); return
        b = self.world.brain; name = self.cfg["name"]; h = int(time.strftime("%H"))
        sub = ("صباح الفل" if 5 <= h < 12 else "يوم جميل" if h < 17 else "مساء الخير" if h < 21 else "لسه صاحي؟ نام يا باشا") + ".. محتاج حاجة؟"
        open_n = self.tasks.open_count()
        nxt = sorted([t for t in self.tasks.items if not t["done"] and t.get("due")], key=lambda t: t["due"])
        info = dict(title="أهلاً " + name, sub=sub,
                    pills=["مية: " + ui.ar(b.stats["water"]), "قمت: " + ui.ar(b.stats["stand"]), "مهام مفتوحة: " + ui.ar(open_n)],
                    on_command=self.run_command, weather=(self.weather.get() if self.cfg["weather_on"] else None), sky=self.sky_pills(),
                    
                    next=("أقرب ميعاد: " + nxt[0]["text"] + "  —  " + ui.fmt_due(nxt[0]["due"])) if nxt else None)
        mon = Gdk.Display.get_default().get_primary_monitor(); wa = mon.get_workarea()
        self.home = ui.HomePopup(self.menu_items(), info, (wa.x + wa.width / 2, wa.y + wa.height / 2))
    def log(self, *x):
        self.events.append(x)
        if self.debug: print(*x, flush=True)
    def show(self):
        self.win.show_all(); self.win.move(self.wa.x, self.wa.y); self.win.resize(self.W, self.H)
        GLib.timeout_add(16, self.tick); GLib.timeout_add_seconds(15, self.housekeeping); GLib.timeout_add_seconds(1, self.focus_check); GLib.timeout_add(1500, lambda: (self.housekeeping(), False)[1])
        if self.a.seconds: GLib.timeout_add_seconds(self.a.seconds, lambda: (Gtk.main_quit(), False)[1])
    def on_realize(self, w):
        self.update_shape(force=True)
    def on_draw(self, w, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE); cr.set_source_rgba(0, 0, 0, 0); cr.paint(); cr.set_operator(cairo.OPERATOR_OVER)
        self.world.render(cr)
    def update_shape(self, force=False):
        gw = self.win.get_window()
        if not gw: return
        c = self.world.cube
        if WINDOWS: return self.clip_window(gw)
        if c.mode == "out" or c.scale < .05 or c.suspended: rect = (0, 0, 1, 1)
        else:
            x0, y0, x1, y1 = c.bbox(); pad = 6
            rect = (int(x0 - pad), int(y0 - pad), int(x1 - x0 + 2 * pad), int(y1 - y0 + 2 * pad))
        extra = tuple((max(0, int(r[1])), max(0, int(r[2])), int(r[3] - r[1]), int(r[4] - r[2])) for r in c.btn_rects) if c.bubble else ()      # the bubble buttons must be clickable
        moved = len(extra) != len(getattr(self, "last_extra", ())) or any(abs(a - b) > 3 for p, q in zip(extra, getattr(self, "last_extra", ())) for a, b in zip(p, q))
        if force or moved or self.last_shape is None or any(abs(a - b) > 1 for a, b in zip(rect, self.last_shape)):
            x, y, w, h = rect
            x, y = max(0, x), max(0, y); w, h = max(1, min(w, self.W - x)), max(1, min(h, self.H - y))
            region = cairo.Region(cairo.RectangleInt(x, y, w, h))
            for r in extra: region.union(cairo.RectangleInt(*r))
            gw.input_shape_combine_region(region, 0, 0); self.last_shape = rect; self.last_extra = extra
    def clip_window(self, gw):
        """Windows: cut the full screen window down to what is being drawn, so every other click reaches your programs."""
        c = self.world.cube
        if c.mode == "out" or c.scale < .05 or c.suspended: x0, y0, x1, y1 = 0, 0, 1, 1
        elif self.prev_dirty: x0, y0, x1, y1 = self.prev_dirty
        else: x0, y0, x1, y1 = [int(v) for v in c.bbox(full=True)]
        x, y = max(0, int(x0)), max(0, int(y0)); rect = (x, y, max(1, min(int(x1), self.W) - x), max(1, min(int(y1), self.H) - y))
        if rect != self.last_shape: gw.shape_combine_region(cairo.Region(cairo.RectangleInt(*rect)), 0, 0); self.last_shape = rect
    def tick(self):
        now = time.monotonic(); dt = min(0.05, now - self.last); self.last = now
        self.world.cube.near = self.pointer_near()
        self.world.update(dt)
        self.update_shape()
        c = self.world.cube
        x0, y0, x1, y1 = c.bbox(full=True)
        if c.bubble and getattr(c, "bubble_rect", None):
            bx0, by0, bx1, by1 = c.bubble_rect; x0, y0, x1, y1 = min(x0, bx0), min(y0, by0), max(x1, bx1), max(y1, by1)
        if c.crack: kx0, ky0, kx1, ky1 = c.crack_rect(); x0, y0, x1, y1 = min(x0, kx0), min(y0, ky0), max(x1, kx1), max(y1, ky1)
        cur = (int(x0) - 20, int(y0) - 20 - (130 if c.rain else 0), int(x1) + 20, int(y1) + 20)
        u = cur if not self.prev_dirty else (min(cur[0], self.prev_dirty[0]), min(cur[1], self.prev_dirty[1]), max(cur[2], self.prev_dirty[2]), max(cur[3], self.prev_dirty[3]))
        self.prev_dirty = cur
        self.win.queue_draw_area(max(0, u[0]), max(0, u[1]), max(1, u[2] - max(0, u[0])), max(1, u[3] - max(0, u[1])))
        return True
    def pointer_near(self):
        try:
            _s, px, py = Gdk.Display.get_default().get_default_seat().get_pointer().get_position()
        except Exception: return False
        c = self.world.cube
        if c.mode != "roam" or c.scale < .5: return False
        x0, y0, x1, y1 = c.bbox(); px -= self.wa.x; py -= self.wa.y; m = 90
        return x0 - m < px < x1 + m and y0 - m < py < y1 + m
    # ----- input
    def on_press(self, w, e):
        if e.button == 3: self.log("menu"); self.show_menu(e); return True
        if e.button == 1:
            c = self.world.cube
            for bid, x0, y0, x1, y1 in (c.btn_rects if c.bubble else ()):
                if x0 <= e.x <= x1 and y0 <= e.y <= y1: self.press = None; self.log("bubble-button", bid); self.world.brain.press(bid); return True
        if e.button == 1: self.press = dict(x=e.x, y=e.y, t=time.monotonic(), drag=False); self.hist = [(time.monotonic(), e.x, e.y)]; self.log("press", int(e.x), int(e.y))
        return True
    def on_motion(self, w, e):
        p = self.press
        if not p: return False
        now = time.monotonic(); self.hist.append((now, e.x, e.y)); self.hist = self.hist[-6:]
        if not p["drag"] and math.hypot(e.x - p["x"], e.y - p["y"]) > 8:
            p["drag"] = True; self.world.begin_drag(e.x, e.y); self.log("drag-start")
        if p["drag"]:
            vx = (self.hist[-1][1] - self.hist[0][1]) / max(.016, self.hist[-1][0] - self.hist[0][0])
            self.world.drag_to(e.x, e.y, vx)
        return True
    def on_release(self, w, e):
        p, self.press = self.press, None
        if not p or e.button != 1: return True
        if p["drag"]:
            dt = max(.016, self.hist[-1][0] - self.hist[0][0])
            vx = clamp((self.hist[-1][1] - self.hist[0][1]) / dt, -900, 900); vy = clamp((self.hist[-1][2] - self.hist[0][2]) / dt, -900, 900)
            self.world.drop(e.x, e.y, vx, vy); self.log("drop", int(e.x), int(e.y), self.world.cube.fall["g"])
        else:
            self.world.poke(); self.log("poke"); self.show_home()
        return True

def main():
    ap = argparse.ArgumentParser(description="Cube desktop companion (demo)")
    ap.add_argument("--scale", type=float, default=0, help="override Cube size")
    ap.add_argument("--female", action="store_true", help="address the user with female forms")
    ap.add_argument("--name", default="")
    ap.add_argument("--fast", type=float, default=1.0, help="speed up the reminder timers N times (demo only; chatter uses the setting as is)")
    ap.add_argument("--seconds", type=int, default=0, help="quit automatically after N seconds")
    ap.add_argument("--no-reminders", action="store_true")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--ask", action="store_true", help="open the request window of the running Cube (used by the keyboard shortcut)")
    a = ap.parse_args()
    if a.ask and shortcut.send("ask"): return
    app = App(a); app.show()
    bridge.serve()
    app.sock = shortcut.serve(lambda m: GLib.idle_add(lambda: (app.open_command(), False)[1]))
    if a.ask: GLib.timeout_add(600, lambda: (app.open_command(), False)[1])
    Gtk.main()
if __name__ == "__main__": main()
