# -*- coding: utf-8 -*-
"""Vehicles Cube rides while roaming, and the gadgets he falls with. All SVG is in robot space
(robot centre x=135, wheels touch y=381). A prop string may hold "<!--FRONT-->": what comes before it is
drawn behind the robot, what comes after is drawn in front.
Rides:  RIDES[name] = dict(lift, speed, ...)  -> ride(name, dir, frame)
Falls:  FALLS = list of gadget names          -> gadget(name, a, b)"""
import math

def _mir(d, s): return '<g transform="translate(135,0) scale(%d,1) translate(-135,0)">%s</g>' % (d, s)
def _wheel(cx, cy, r, ang, tire="#2b3340", hub="#c9d3df", spokes=6):
    o = '<circle cx="%s" cy="%s" r="%s" fill="none" stroke="%s" stroke-width="%s"/>' % (cx, cy, r - 2, tire, max(4, r // 5))
    for i in range(spokes):
        a = math.radians(ang + i * 360 / spokes)
        o += '<line x1="%s" y1="%s" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="2"/>' % (cx, cy, cx + math.cos(a) * (r - 4), cy + math.sin(a) * (r - 4), hub)
    return o + '<circle cx="%s" cy="%s" r="4" fill="%s"/>' % (cx, cy, hub)

# ------------------------------------------------------------------ rides
def _leg(hx, hy, fx, fy, k=16, bend=18):
    """A white tube leg from the hip to the foot with a knee bent forward, like Cube's arms; foot is yellow."""
    from cube_art import HEAD
    hd, hs = HEAD["w"]; mx, my = (hx + fx) / 2 + bend, (hy + fy) / 2 - 4
    path = "M%s %s Q%.1f %.1f %s %s" % (hx, hy, mx, my, fx, fy)
    return ('<path d="%s" stroke="%s" stroke-width="%d" fill="none" stroke-linecap="round"/><path d="%s" stroke="%s" stroke-width="%d" fill="none" stroke-linecap="round"/>'
            '<circle cx="%s" cy="%s" r="8" fill="#ffd23f" stroke="#c9971a" stroke-width="2"/>') % (path, hs, k + 6, path, hd, k, fx, fy)
RIDES = {
    "bike":    dict(lift=82, speed=120, ar="عجلة"),
    "moto":    dict(lift=70, speed=230, ar="موتوسيكل"),
    "skate":   dict(lift=26, speed=160, ar="سكيت"),
    "car":     dict(lift=38, speed=200, ar="عربية"),
    "scooter": dict(lift=26, speed=135, ar="سكوتر"),
    "chair":   dict(lift=44, speed=95,  ar="كرسي المكتب"),
    "carpet":  dict(lift=26, speed=105, ar="سجادة سحرية"),
}
HG = ("M180 292 Q216 302 198 338", (198, 338)); HGL = ("M90 292 Q54 302 72 338", (72, 338))
def ride_arms(name, d):
    from cube_art import POSES
    if name in ("bike", "moto"): return (POSES["hips"][0], HG) if d > 0 else (HGL, POSES["hips"][1])
    if name == "scooter": return (POSES["out"][0], ("M180 292 Q204 288 206 302", (206, 302))) if d > 0 else (("M90 292 Q66 288 64 302", (64, 302)), POSES["out"][1])
    if name == "car": return (("M90 292 Q104 330 142 338", (142, 338)), ("M180 292 Q190 320 168 336", (168, 336)))
    if name == "skate": return POSES["out"]
    return POSES["up"]

def ride(name, d, f):
    return ("<!--NOLEGS-->" if name in ("bike", "moto", "car") else "") + _ride(name, d, f)
def _ride(name, d, f):
    """d = +1 / -1 screen direction, f = animation frame (wheel angle steps)."""
    ang = f * 40
    if name == "bike":
        th = math.radians(ang * 2); cx, cy = 126, 421
        nx, ny = cx + 15 * math.cos(th), cy + 15 * math.sin(th); fx, fy = cx - 15 * math.cos(th), cy - 15 * math.sin(th)
        back = _leg(150, 374, fx, fy, 16) + '<rect x="%.1f" y="%.1f" width="16" height="7" rx="3" fill="#2b3340"/>' % (fx - 8, fy - 3)
        s = (_wheel(70, 421, 40, -ang) + _wheel(200, 421, 40, -ang) +
             '<path d="M70 421 L112 384 L186 368 L200 421 M112 384 L126 421 L186 368 M70 421 L126 421" stroke="#e5483a" stroke-width="7" fill="none" stroke-linejoin="round" stroke-linecap="round"/>'
             '<path d="M186 368 L196 336" stroke="#e5483a" stroke-width="7" stroke-linecap="round"/><path d="M188 336 L208 334" stroke="#2b3340" stroke-width="8" stroke-linecap="round"/>'
             '<rect x="86" y="360" width="100" height="24" rx="12" fill="#2b3340" stroke="#161b24" stroke-width="3"/>'
             '<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="#2b3340" stroke-width="5"/>' % (nx, ny, fx, fy) + _leg(116, 374, nx, ny, 16) +
             '<rect x="%.1f" y="%.1f" width="16" height="7" rx="3" fill="#2b3340"/>' % (nx - 8, ny - 3))
        return _mir(d, back) + "<!--FRONT-->" + _mir(d, s)
    if name == "moto":
        back = _leg(156, 376, 156, 410, 16, 22) + '<rect x="146" y="406" width="22" height="8" rx="3" fill="#2b3340"/>'
        s = (_wheel(62, 415, 36, -ang * 1.6, spokes=8) + _wheel(208, 415, 36, -ang * 1.6, spokes=8) +
             '<path d="M208 415 L192 346" stroke="#8d9bad" stroke-width="9" stroke-linecap="round"/><path d="M178 338 L204 336" stroke="#2b3340" stroke-width="9" stroke-linecap="round"/>'
             '<path d="M62 415 L112 396" stroke="#5e6b7d" stroke-width="8" stroke-linecap="round"/>'
             '<rect x="104" y="390" width="66" height="30" rx="8" fill="#8d9bad" stroke="#5e6b7d" stroke-width="3"/><circle cx="122" cy="405" r="7" fill="#5e6b7d"/><circle cx="150" cy="405" r="7" fill="#5e6b7d"/>'
             '<rect x="146" y="364" width="52" height="30" rx="14" fill="#2f80ed" stroke="#1d57a8" stroke-width="3"/>'
             '<rect x="80" y="360" width="84" height="26" rx="13" fill="#2b3340" stroke="#161b24" stroke-width="3"/>'
             '<circle cx="214" cy="352" r="9" fill="#ffd23f" stroke="#c9971a" stroke-width="2"/>'
             '<rect x="14" y="402" width="64" height="11" rx="5" fill="#c9d3df" stroke="#8d9bad" stroke-width="2"/>'
             '<path d="M30 372 L-8 372 M36 388 L-18 388 M26 400 L-4 400" stroke="#fff" stroke-width="3" stroke-linecap="round" opacity="%s"/>' % (.85 if f % 2 else .35) +
             _leg(112, 376, 120, 414, 16, 24) + '<rect x="108" y="410" width="24" height="9" rx="4" fill="#2b3340"/>')
        return _mir(d, back) + "<!--FRONT-->" + _mir(d, s)
    if name == "skate":
        s = ('<path d="M52 379 Q50 393 70 394 L200 394 Q220 393 218 379 L211 385 L59 385Z" fill="#ffb02e" stroke="#b87a00" stroke-width="3" stroke-linejoin="round"/>'
             '<rect x="76" y="394" width="26" height="5" fill="#8d9bad"/><rect x="168" y="394" width="26" height="5" fill="#8d9bad"/>'
             '<g>%s%s</g>' % (_wheel(88, 400, 8, -ang * 2, "#2b3340", "#fff", 4), _wheel(182, 400, 8, -ang * 2, "#2b3340", "#fff", 4)))
        return _mir(d, '<g transform="translate(0,5)">' + s + '</g>')
    if name == "car":
        s = ('<path d="M26 376 Q24 344 52 344 L176 344 Q190 344 196 330 L210 330 L218 346 L236 350 Q250 354 250 376 L250 398 Q250 404 244 404 L32 404 Q26 404 26 398Z" fill="#e5483a" stroke="#a82a20" stroke-width="4" stroke-linejoin="round"/>'
             '<path d="M184 346 L196 326 L210 326 L216 346Z" fill="#bfeaff" stroke="#a82a20" stroke-width="3" opacity=".95"/>'
             '<rect x="84" y="364" width="62" height="5" rx="2" fill="#a82a20" opacity=".5"/>'
             '<circle cx="240" cy="372" r="7" fill="#ffd23f" stroke="#c9971a" stroke-width="2"/><rect x="28" y="364" width="9" height="14" rx="3" fill="#ffd23f"/>'
             '<rect x="22" y="396" width="232" height="8" rx="4" fill="#8d9bad"/>'
             + _wheel(74, 401, 19, -ang * 1.4, "#2b3340", "#c9d3df", 5) + _wheel(206, 401, 19, -ang * 1.4, "#2b3340", "#c9d3df", 5))
        return "<!--FRONT-->" + _mir(d, s)
    if name == "scooter":
        deck = ('<rect x="44" y="384" width="184" height="12" rx="6" fill="#1fb8a6" stroke="#0e7b6e" stroke-width="3"/>'
                + _wheel(66, 395, 16, -ang * 2, "#2b3340", "#fff", 5) + _wheel(218, 395, 16, -ang * 2, "#2b3340", "#fff", 5))
        bar = '<path d="M224 392 L206 296" stroke="#8d9bad" stroke-width="8" stroke-linecap="round"/><path d="M190 294 L224 294" stroke="#2b3340" stroke-width="9" stroke-linecap="round"/>'
        return _mir(d, deck) + "<!--FRONT-->" + _mir(d, bar)
    if name == "chair":
        w = (f % 2) * 3
        s = ('<rect x="135" y="388" width="10" height="24" fill="#8d9bad" transform="translate(-5 0)"/>'
             '<path d="M135 410 L80 424 M135 410 L190 424 M135 410 L104 428 M135 410 L166 428" stroke="#2b3340" stroke-width="6" stroke-linecap="round"/>'
             '<g fill="#2b3340"><circle cx="78" cy="%d" r="7"/><circle cx="192" cy="%d" r="7"/><circle cx="102" cy="%d" r="7"/><circle cx="168" cy="%d" r="7"/></g>'
             '<rect x="70" y="352" width="130" height="28" rx="14" fill="#3b4a6b" stroke="#232d45" stroke-width="3"/>') % (424 + w, 424 + w, 428 - w, 428 - w)
        return s + "<!--FRONT-->" + '<rect x="58" y="338" width="12" height="40" rx="5" fill="#232d45"/><rect x="200" y="338" width="12" height="40" rx="5" fill="#232d45"/>'
    if name == "carpet":
        ph = f * .9
        pts = [(40 + i * 21, 388 + math.sin(ph + i * .9) * 4) for i in range(10)]
        d = "M%.1f %.1f " % pts[0] + " ".join("L%.1f %.1f" % p for p in pts[1:]) + " L%.1f %.1f " % (pts[-1][0], pts[-1][1] + 12) + " ".join("L%.1f %.1f" % (p[0], p[1] + 12) for p in reversed(pts[:-1])) + "Z"
        s = ('<path d="%s" fill="#7a4bd1" stroke="#ffd23f" stroke-width="3" stroke-linejoin="round"/>' % d +
             "".join('<circle cx="%.1f" cy="%.1f" r="3" fill="#ffd23f"/>' % (p[0] + 4, p[1] + 6) for p in pts[::2]) +
             "".join('<path d="M%.1f %.1f l0 9" stroke="#ffd23f" stroke-width="3" stroke-linecap="round"/>' % (x, y) for x, y in ((pts[0][0], pts[0][1] + 12), (pts[-1][0], pts[-1][1] + 12))))
        return "<!--FRONT-->" + s
    return ""

# ------------------------------------------------------------------ falls
FALLS = ["plain", "parachute", "umbrella", "helicopter", "rocket", "balloons", "cape", "spring", "glider", "ufo", "bubble", "wings"]
WEIGHT = [3, 3, 3, 3, 3, 2, 2, 2, 2, 2, 2, 2]
def spring_len(b): return 46 * max(.35, 1 - b * .65)

# ------------------------------------------------------------------ the wooden bat (4th "remind me later")
BAT_HAND = ((232, 236), (232, 236), (240, 252), (200, 318))      # frames: waggle, waggle, wind-up, hit
def bat_arms(frame):
    from cube_art import POSES
    x, y = BAT_HAND[frame]
    path = "M180 292 Q214 %d %d %d" % (330 if frame == 3 else 296, x, y)
    return (POSES["hips"][0], (path, (x, y)))
def bat(frame):
    x, y = BAT_HAND[frame]
    wood = 'fill="#c98a45" stroke="#6e4218" stroke-width="4" stroke-linejoin="round"'
    vein = '<g transform="translate(70 118)" stroke="#e5352a" stroke-width="7" fill="none" stroke-linecap="round"><path d="M-6 -20 Q-4 -5 -20 -5 M6 -20 Q4 -5 20 -5 M-6 20 Q-4 5 -20 5 M6 20 Q4 5 20 5"/></g>'
    if frame == 3:                                             # swung at the screen: the fat end comes toward you
        return "<!--FRONT-->" + ('<path d="M%d %d L86 318 L122 236 Z" %s/><circle cx="96" cy="272" r="66" %s/><circle cx="96" cy="272" r="44" fill="none" stroke="#9a6128" stroke-width="5"/>'
                                 '<circle cx="96" cy="272" r="22" fill="none" stroke="#9a6128" stroke-width="5"/><circle cx="%d" cy="%d" r="17" fill="#ffd23f" stroke="#c9971a" stroke-width="3"/>') % (x + 10, y + 8, wood, wood, x, y) + vein
    ang = (24, 38, 72)[frame]
    return "<!--FRONT-->" + ('<g transform="translate(%d %d) rotate(%d)"><path d="M-8 22 L-9 -14 Q-10 -50 -25 -112 Q-31 -156 0 -158 Q31 -156 25 -112 Q10 -50 9 -14 L8 22 Z" %s/>'
                             '<ellipse cx="0" cy="25" rx="13" ry="7" %s/><path d="M-8 -6 h16 M-8 6 h16" stroke="#6e4218" stroke-width="4"/><path d="M-13 -138 Q-18 -112 -10 -82" stroke="#e8b473" stroke-width="6" fill="none" stroke-linecap="round"/></g>'
                             '<circle cx="%d" cy="%d" r="15" fill="#ffd23f" stroke="#c9971a" stroke-width="3"/>') % (x, y, ang, wood, wood, x, y) + vein

def gadget_arms(name):
    from cube_art import POSES
    if name == "balloons": return (POSES["out"][0], POSES["up"][1])
    if name == "glider": return POSES["up"]
    if name == "cape": return (POSES["hips"][0], ("M180 292 Q244 262 236 172", (236, 166)))      # hand on hip, fist to the sky
    if name == "rocket": return (("M90 292 Q60 300 66 316", (66, 316)), ("M180 292 Q210 300 204 316", (204, 316)))
    return POSES["up"]

def gadget(name, a=0, b=0):
    """a = animation frame (small int), b = extra parameter (0..1)."""
    if name == "rocket":
        fl = 28 + (a % 3) * 10
        def booster(x):
            return ('<path d="M%d 262 Q%d 226 %d 262Z" fill="#fff" stroke="#8d9bad" stroke-width="3"/><rect x="%d" y="262" width="28" height="70" rx="6" fill="#e5483a" stroke="#a82a20" stroke-width="3"/>'
                    '<circle cx="%d" cy="290" r="7" fill="#bfeaff" stroke="#a82a20" stroke-width="2"/><path d="M%d 318 l-12 20 l12 -6Z M%d 318 l12 20 l-12 -6Z" fill="#a82a20"/>'
                    '<path d="M%d 334 Q%d %d %d 334Z" fill="#ffd23f"/><path d="M%d 334 Q%d %d %d 334Z" fill="#ff8a1f" opacity=".9"/>') % (x, x + 14, x + 28, x, x + 14, x, x + 28, x + 4, x + 14, 334 + fl, x + 24, x + 9, x + 14, 334 + fl * .6, x + 19)
        return "<!--FRONT-->" + booster(8) + booster(234)
    if name == "balloons":
        sw = math.sin(a * .7) * 10; cols = ("#ff5a7a", "#ffd23f", "#4fd0ff", "#7be37b", "#b48cff")
        pos = ((205, -40), (250, -66), (190, -96), (232, -108), (276, -46))
        o = ""
        for (x, y), c in zip(pos, cols):
            x += sw
            o += '<path d="M224 218 L%.1f %d" stroke="#6b7788" stroke-width="2" fill="none"/><ellipse cx="%.1f" cy="%d" rx="27" ry="33" fill="%s" stroke="#00000033" stroke-width="2"/><ellipse cx="%.1f" cy="%d" rx="7" ry="10" fill="#fff" opacity=".45"/><path d="M%.1f %d l-5 8 h10Z" fill="%s"/>' % (x, y + 33, x, y, c, x - 9, y - 12, x, y + 31, c)
        return "<!--FRONT-->" + o
    if name == "cape":
        w = math.sin(a * 1.3) * 16
        def side(s):
            return ('<g transform="translate(135 0) scale(%d 1) translate(-135 0)"><path d="M100 288 Q%.1f 272 %.1f %.1f Q%.1f %.1f %.1f %.1f Q%.1f %.1f 94 262Z" fill="#e5483a" stroke="#a82a20" stroke-width="4" stroke-linejoin="round"/>'
                    '<path d="M100 288 Q%.1f 272 %.1f %.1f" stroke="#ffd23f" stroke-width="5" fill="none" stroke-linecap="round"/></g>') % (
                s, 30 + w, -20 + w, 120 - w, 20, 150, 18 + w, 190 + w * .5, 64, 232, 20 + w, -20 + w, 120 - w)
        back = side(1) + side(-1)
        return back + "<!--FRONT-->" + '<circle cx="135" cy="283" r="7" fill="#ffd23f" stroke="#c9971a" stroke-width="2"/>'
    if name == "spring":
        c = max(.35, 1 - b * .65); L = 46 * c; o = '<path d="M108 382 '
        n = 6
        for i in range(n): o += "L%d %.1f L%d %.1f " % (92 if i % 2 == 0 else 178, 382 + L * (i + .5) / n, 178 if i % 2 == 0 else 92, 382 + L * (i + 1) / n)
        o += 'L135 %.1f" stroke="#5e6b7d" stroke-width="7" fill="none" stroke-linejoin="round"/>' % (382 + L)
        return "<!--FRONT-->" + o + '<rect x="84" y="%.1f" width="102" height="8" rx="4" fill="#e5483a" stroke="#a82a20" stroke-width="2"/>' % (380 + L)
    if name == "glider":
        return "<!--FRONT-->" + ('<path d="M-30 78 L135 -92 L300 78 Q215 52 135 66 Q55 52 -30 78Z" fill="#ff9f1c" stroke="#b86600" stroke-width="4" stroke-linejoin="round"/>'
                                 '<path d="M135 -92 L135 66 M135 -92 L55 62 M135 -92 L215 62" stroke="#b86600" stroke-width="3" fill="none"/>'
                                 '<path d="M46 214 L40 64 M224 214 L230 64" stroke="#6b7788" stroke-width="3"/>')
    if name == "ufo":
        return "<!--FRONT-->" + ('<defs><linearGradient id="bm" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d6ff7a" stop-opacity=".32"/><stop offset="1" stop-color="#d6ff7a" stop-opacity=".06"/></linearGradient></defs>'
                                 '<path d="M95 -36 L175 -36 L250 392 L20 392Z" fill="url(#bm)"/>'
                                 '<ellipse cx="135" cy="-40" rx="96" ry="22" fill="#9aa7b8" stroke="#5e6b7d" stroke-width="4"/><path d="M85 -48 Q135 -118 185 -48Z" fill="#7fe3ff" stroke="#3aa5c6" stroke-width="3" opacity=".9"/>'
                                 '<circle cx="80" cy="-38" r="5" fill="#ffd23f"/><circle cx="135" cy="-32" r="5" fill="#ff6b6b"/><circle cx="190" cy="-38" r="5" fill="#ffd23f"/>')
    if name == "bubble":
        return "<!--FRONT-->" + ('<circle cx="135" cy="250" r="200" fill="#bfeaff" fill-opacity=".16" stroke="#e8fbff" stroke-width="5" stroke-opacity=".8"/>'
                                 '<path d="M-6 190 Q10 110 78 70" stroke="#fff" stroke-width="9" fill="none" stroke-linecap="round" opacity=".75"/><circle cx="266" cy="360" r="9" fill="#fff" opacity=".5"/>')
    if name == "wings":
        ang = (-38, 6, 40)[a % 3]
        def wing(sx):
            return ('<g transform="translate(%d 262) scale(%d 1) rotate(%d)">'
                    '<path d="M0 0 Q70 -40 130 -12 Q110 4 124 22 Q96 18 94 36 Q64 24 52 44 Q30 24 0 18Z" fill="#fff" stroke="#aab6c6" stroke-width="4" stroke-linejoin="round"/></g>') % (135 + sx * 56, sx, ang)
        return wing(1) + wing(-1) + "<!--FRONT-->"
    if name == "helicopter":
        return "<!--FRONT-->" + _heli(a, b)
    return ""

def _heli(a, b):
    w = (62, 40, 62, 14)[a % 4]
    return ('<line x1="135" y1="124" x2="135" y2="96" stroke="#8d9bad" stroke-width="6"/><ellipse cx="135" cy="138" rx="42" ry="16" fill="#e5483a" stroke="#a82a20" stroke-width="3"/>'
            '<ellipse cx="135" cy="92" rx="%d" ry="7" fill="#ffd23f" stroke="#c9971a" stroke-width="2"/><ellipse cx="135" cy="92" rx="%d" ry="11" fill="#ffd23f" opacity=".3"/>') % (w, int(w * .85))

# ------------------------------------------------------------------ what he holds when the computer needs something
HOLD_HANDS = ((106, 340), (164, 340))
def holding(kind, frame=0):
    """"plug": the battery is running low. "cable": the internet is gone, the two ends in his hands."""
    if kind == "plug":
        body = ('<path d="M135 356 C135 388 196 366 214 384" fill="none" stroke="#3b4560" stroke-width="8" stroke-linecap="round"/>'
                '<rect x="112" y="322" width="46" height="36" rx="10" fill="#eef1f7" stroke="#3b4560" stroke-width="4"/>'
                '<path d="M124 322 V304 M146 322 V304" stroke="#c9971a" stroke-width="8" stroke-linecap="round"/>'
                '<path d="M139 328 L127 343 H136 L131 353 L145 336 H136 Z" fill="#ffc933" stroke="#8a6a00" stroke-width="1.5"/>')
    else:
        spark = "#ffc933" if frame % 2 == 0 else "#ff7aa0"
        body = ('<path d="M60 384 Q62 346 106 340 L122 336" fill="none" stroke="#3b4560" stroke-width="9" stroke-linecap="round"/>'
                '<path d="M210 384 Q208 346 164 340 L148 336" fill="none" stroke="#3b4560" stroke-width="9" stroke-linecap="round"/>'
                '<path d="M122 336 l8 -7 M122 336 l10 1 M122 336 l7 8 M148 336 l-8 -7 M148 336 l-10 1 M148 336 l-7 8" stroke="#c9971a" stroke-width="3" stroke-linecap="round"/>'
                '<path d="M135 318 V304 M126 321 L118 310 M144 321 L152 310 M135 352 V364" stroke="%s" stroke-width="4" stroke-linecap="round"/>') % spark
    hands = "".join('<circle cx="%d" cy="%d" r="10" fill="#ffd23f" stroke="#c9971a" stroke-width="2"/>' % h for h in HOLD_HANDS)
    return "<!--FRONT-->" + body + hands

# ---- things he carries on the two occasions ------------------------------------
LANTERN_HAND = (222, 296)
TREAT_HANDS = ((52, 300), (218, 300))

def lantern(angle=0):
    """A Ramadan فانوس hanging from his right hand; angle makes it swing."""
    x, y = LANTERN_HAND
    body = ('<path d="M0 0 V14" stroke="#8a5a00" stroke-width="4"/><circle cx="0" cy="3" r="6" fill="none" stroke="#c28a00" stroke-width="3"/>'
            '<path d="M-7 22 Q0 6 7 22Z" fill="#ffd23f" stroke="#8a5a00" stroke-width="3" stroke-linejoin="round"/>'
            '<path d="M-19 30 L-9 21 H9 L19 30Z" fill="#e8a317" stroke="#8a5a00" stroke-width="3" stroke-linejoin="round"/>'
            '<circle cx="0" cy="52" r="34" fill="#ffe680" opacity=".22"/>'
            '<path d="M-17 30 L-24 52 L-15 76 H15 L24 52 L17 30Z" fill="#ffd95a" stroke="#8a5a00" stroke-width="3.5" stroke-linejoin="round"/>'
            '<path d="M-6 30 L-9 52 L-5 76 H5 L9 52 L6 30Z" fill="#fff4b8" stroke="#8a5a00" stroke-width="2.5" stroke-linejoin="round"/>'
            '<path d="M-17 33 L-14 52 L-13 73 L-21 52Z" fill="#e5483a"/><path d="M17 33 L14 52 L13 73 L21 52Z" fill="#2fa86b"/>'
            '<path d="M-19 76 H19 L13 86 H-13Z" fill="#e8a317" stroke="#8a5a00" stroke-width="3" stroke-linejoin="round"/>'
            '<circle cx="0" cy="91" r="4" fill="#ffd23f" stroke="#8a5a00" stroke-width="2"/>')
    return ('<!--FRONT--><g transform="translate(%d %d) rotate(%d)">%s</g>'
            '<circle cx="%d" cy="%d" r="10" fill="#ffd23f" stroke="#c9971a" stroke-width="2"/>') % (x, y, angle, body, x, y)

def treats(frame=0):
    """Eid: a peanut in one hand and a biscuit in the other."""
    (lx, ly), (rx, ry) = TREAT_HANDS; tilt = 10 if frame % 2 else -10
    peanut = ('<path d="M0 -40 C16 -40 20 -22 11 -13 C7 -9 7 -6 12 -2 C22 8 16 24 0 24 C-16 24 -22 8 -12 -2 C-7 -6 -7 -9 -11 -13 C-20 -22 -16 -40 0 -40Z" fill="#d9a15b" stroke="#8a5a2b" stroke-width="3.5"/>'
              '<path d="M-9 -30 L7 -18 M-12 -20 L0 -11 M-10 3 L9 17 M-13 12 L-2 20 M3 -34 L11 -27 M1 2 L13 11" stroke="#a9743a" stroke-width="2" fill="none" stroke-linecap="round"/>')
    biscuit = ('<circle cx="0" cy="-12" r="27" fill="#f2c46d" stroke="#a86f22" stroke-width="3.5" stroke-dasharray="11 3"/><circle cx="0" cy="-12" r="19" fill="none" stroke="#d99f45" stroke-width="2.5"/>'
               '<g fill="#7a4a1a"><circle cx="-8" cy="-19" r="2.8"/><circle cx="8" cy="-19" r="2.8"/><circle cx="0" cy="-12" r="2.8"/><circle cx="-8" cy="-5" r="2.8"/><circle cx="8" cy="-5" r="2.8"/></g>')
    out = "<!--FRONT-->"
    for (x, y), art_, a in (((lx, ly), peanut, tilt), ((rx, ry), biscuit, -tilt)):
        out += '<g transform="translate(%d %d) rotate(%d)">%s</g><circle cx="%d" cy="%d" r="10" fill="#ffd23f" stroke="#c9971a" stroke-width="2"/>' % (x, y - 4, a, art_, x, y)
    return out
