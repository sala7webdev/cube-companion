# -*- coding: utf-8 -*-
"""Weather: current conditions from Open-Meteo (free, no account) for the city's coordinates only,
plus the animated drawings (sky for the home popup, a little rain cloud above Cube)."""
import json, math, random, threading, time, urllib.request
import cairo

def kind_of(code):
    if code == 0: return "clear"
    if code in (1, 2): return "partly"
    if code == 3: return "cloudy"
    if code in (45, 48): return "fog"
    if code in (51, 53, 55, 56, 57): return "drizzle"
    if code in (61, 63, 65, 66, 67, 80, 81, 82): return "rain"
    if code in (71, 73, 75, 77, 85, 86): return "snow"
    if code in (95, 96, 99): return "storm"
    return "cloudy"
TEXT = dict(clear="صافي", partly="غيوم متفرقة", cloudy="غايم", fog="شبورة", drizzle="رذاذ", rain="مطر", snow="تلج", storm="عاصفة رعدية")
def is_rainy(kind): return kind in ("drizzle", "rain", "storm")

def hours_from(hourly, now):
    """The next 24 hours, one entry each, starting with the hour we are in. Empty when the answer has none."""
    try:
        start = next(i for i, t in enumerate(hourly["time"]) if t[:13] >= now[:13])
        return [dict(hour=int(hourly["time"][i][11:13]), temp=round(hourly["temperature_2m"][i]), kind=kind_of(hourly["weather_code"][i]),
                     rain=hourly["precipitation_probability"][i] or 0, day=bool(hourly["is_day"][i])) for i in range(start, min(start + 24, len(hourly["time"])))]
    except (KeyError, IndexError, TypeError, ValueError, StopIteration): return []

def fetch(lat, lon):
    url = ("https://api.open-meteo.com/v1/forecast?latitude=%.2f&longitude=%.2f&current=temperature_2m,weather_code,wind_speed_10m,is_day"
           "&hourly=temperature_2m,weather_code,precipitation_probability,is_day&forecast_days=2&timezone=auto" % (lat, lon))
    req = urllib.request.Request(url, headers={"User-Agent": "CubeCompanion/1.0"})
    reply = json.loads(urllib.request.urlopen(req, timeout=8).read().decode()); cur = reply["current"]
    return dict(temp=round(cur["temperature_2m"]), code=cur["weather_code"], kind=kind_of(cur["weather_code"]), wind=round(cur["wind_speed_10m"]), day=bool(cur["is_day"]), at=time.time(), hours=hours_from(reply.get("hourly"), cur.get("time", "")))

class Weather:
    """Keeps the latest reading; refreshes in a thread every 30 minutes. `data` is None until the first answer."""
    def __init__(self): self.data = None; self.key = None; self.busy = False; self.last = 0; self.override = None
    def update(self, loc, enabled=True):
        if not enabled or not loc: self.data = None; return
        key = (round(loc[0], 2), round(loc[1], 2))
        if key != self.key: self.key = key; self.data = None; self.last = 0
        if self.busy or time.time() - self.last < 1800: return
        self.busy = True; self.last = time.time()
        def work():
            try: self.data = fetch(*key)
            except Exception: self.last = time.time() - 1500          # try again in 5 minutes
            self.busy = False
        threading.Thread(target=work, daemon=True).start()
    def get(self): return self.override or self.data

# ------------------------------------------------------------------ drawing
def _cloud(cr, x, y, s, rgba):
    cr.set_source_rgba(*rgba)
    for dx, dy, r in ((-.9, .15, .55), (-.35, -.3, .75), (.35, -.15, .65), (.95, .2, .5)):
        cr.new_sub_path(); cr.arc(x + dx * s, y + dy * s, r * s, 0, math.tau)
    cr.rectangle(x - .9 * s, y + .1 * s, 1.85 * s, .6 * s); cr.fill()      # one path, one fill: no seams when translucent

def scene(cr, W, H, w, t):
    """Sky background for the top of the home popup. w = weather dict (or None for a calm evening sky)."""
    kind = w["kind"] if w else "clear"; day = w["day"] if w else (6 <= time.localtime().tm_hour < 18)
    g = cairo.LinearGradient(0, 0, 0, H)
    if kind in ("cloudy", "fog", "drizzle", "rain", "storm"): top, bot = ((.40, .48, .58), (.62, .68, .74)) if day else ((.10, .13, .22), (.20, .24, .34))
    elif kind == "snow": top, bot = ((.55, .66, .80), (.86, .91, .96)) if day else ((.14, .18, .30), (.32, .38, .52))
    else: top, bot = ((.20, .55, .92), (.62, .83, .98)) if day else ((.05, .08, .22), (.16, .20, .42))
    if kind == "storm": top = tuple(c * .6 for c in top)
    g.add_color_stop_rgb(0, *top); g.add_color_stop_rgb(1, *bot); cr.set_source(g); cr.paint()
    rnd = random.Random(7)
    if not day:
        for i in range(34):
            x, y = rnd.random() * W, rnd.random() * H * .8; a = .35 + .5 * abs(math.sin(t * 1.3 + i)); cr.set_source_rgba(1, 1, 1, a * (.5 if kind in ("cloudy", "rain", "storm", "fog") else 1)); cr.arc(x, y, 1.3, 0, math.tau); cr.fill()
        cr.set_source_rgba(.98, .96, .85, .95); cr.arc(W * .84, H * .28, 26, 0, math.tau); cr.fill(); cr.set_source_rgba(top[0], top[1], top[2], 1); cr.arc(W * .84 + 11, H * .28 - 5, 23, 0, math.tau); cr.fill()
    elif kind in ("clear", "partly"):
        sx, sy = W * .84, H * .30
        for k in range(14):
            a = k * math.tau / 14 + t * .3; cr.set_source_rgba(1, .9, .4, .35); cr.set_line_width(5); cr.move_to(sx + math.cos(a) * 40, sy + math.sin(a) * 40); cr.line_to(sx + math.cos(a) * (56 + 6 * math.sin(t * 2 + k)), sy + math.sin(a) * (56 + 6 * math.sin(t * 2 + k))); cr.stroke()
        cr.set_source_rgba(1, .86, .28, 1); cr.arc(sx, sy, 32, 0, math.tau); cr.fill()
    if kind != "clear" or False:
        n = 2 if kind == "partly" else 5; heavy = kind in ("rain", "storm", "drizzle")
        for i in range(n):
            x = ((t * (10 + i * 4) + i * W / n * 1.2) % (W + 240)) - 120; y = H * (.16 + .13 * (i % 3)); s = 34 + (i % 3) * 10
            _cloud(cr, x, y, s, (.30, .33, .40, .95) if heavy and day else (.22, .25, .33, .9) if heavy else (1, 1, 1, .92 if day else .35))
    if kind in ("rain", "drizzle", "storm"):
        n = 40 if kind == "drizzle" else 85; cr.set_line_width(1.6)
        for i in range(n):
            sp = 260 + (i * 37) % 120; x = (i * 53.7 + t * 40) % (W + 60) - 30; y = (t * sp + i * 91) % (H + 30) - 15
            cr.set_source_rgba(.75, .87, 1, .65); cr.move_to(x, y); cr.line_to(x - 4, y + 14); cr.stroke()
        if kind == "storm" and (t * 2) % 6 < .18:
            cr.set_source_rgba(1, 1, .85, .35); cr.paint()
    elif kind == "snow":
        for i in range(60):
            x = (i * 47.3 + math.sin(t + i) * 14) % W; y = (t * (30 + i % 5 * 9) + i * 71) % (H + 10) - 5
            cr.set_source_rgba(1, 1, 1, .9); cr.arc(x, y, 1.8 + i % 3 * .7, 0, math.tau); cr.fill()
    elif kind == "fog":
        for i in range(4):
            cr.set_source_rgba(1, 1, 1, .16); cr.rectangle(-10 + math.sin(t * .4 + i) * 30, H * (.25 + i * .2), W + 20, 24); cr.fill()

def rain_cloud(cr, cx, y, size, t, storm=False):
    """A small cloud with falling drops, centred on cx, its bottom at y (screen pixels). Drops fall about 1.2*size."""
    s = size * .22; bob = math.sin(t * 2.2) * 2.5; yy = y - s * .5 + bob
    fall = size * 1.15
    cr.set_line_width(max(1.6, size * .028))
    for i in range(14):
        ph = (t * 1.6 + i * .37) % 1.0; x = cx + (-.85 + (i * .131) % 1.7) * s * 1.05; yd = yy + s * .6 + ph * fall
        cr.set_source_rgba(.28, .55, 1, .9 * (1 - ph) + .1); cr.move_to(x, yd); cr.line_to(x - 2, yd + size * .09); cr.stroke()
    _cloud(cr, cx, yy, s, (.40, .44, .53, .97) if storm else (.56, .62, .72, .97))
    cr.set_source_rgba(1, 1, 1, .22); cr.arc(cx - .3 * s, yy - .55 * s, .35 * s, 3.4, 5.2); cr.set_line_width(2); cr.stroke()
