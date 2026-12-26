# -*- coding: utf-8 -*-
"""Cube's extra reactions: each one has its own colour, face, arms, legs and little moving extras."""
import math
import cube_art as A

FRAMES = 8                                   # one loop of an animation
#          head       edge       eyes
COLORS = dict(rage=("#ff6458", "#b32a22", "#fff27a"), love=("#ffb0d0", "#e05c97", "#ff5c9d"), proud=("#c2a2ff", "#7650d6", "#ffd23f"),
              cry=("#93c4f5", "#3f78bd", "#9fe4ff"), hot=("#ffae52", "#cf6f14", "#ffe08a"), cold=("#d4f1ff", "#6aaed3", "#8fe9ff"),
              shy=("#ffd0b5", "#dd8a63", "#ff9ab5"), bored=("#c5cad3", "#878e9c", "#aab8c6"))
NAMES = tuple(COLORS)

def line(d, c, w=5): return '<path d="%s" stroke="%s" stroke-width="%s" fill="none" stroke-linecap="round" stroke-linejoin="round"/>' % (d, c, w)
def heart(x, y, r, c):
    return ('<path d="M%.1f %.1f C%.1f %.1f %.1f %.1f %.1f %.1f C%.1f %.1f %.1f %.1f %.1f %.1fZ" fill="%s"/>'
            % (x, y + r, x - 1.7 * r, y, x - r, y - 1.3 * r, x, y - .4 * r, x + r, y - 1.3 * r, x + 1.7 * r, y, x, y + r, c))
def star(x, y, r, c):
    pts = " ".join("%.1f,%.1f" % (x + math.cos(i * math.pi / 5 - math.pi / 2) * (r if i % 2 == 0 else r * .45), y + math.sin(i * math.pi / 5 - math.pi / 2) * (r if i % 2 == 0 else r * .45)) for i in range(10))
    return '<polygon points="%s" fill="%s"/>' % (pts, c)
def drop(x, y, r): return '<path d="M%.1f %.1f q%.1f %.1f 0 %.1f q%.1f %.1f 0 %.1fZ" fill="#5fc4ff" stroke="#2b7fc0" stroke-width="2"/>' % (x, y, r * 1.4, r * 1.7, r * 2, -r * 1.4, -r * .3, -r * 2)
def puff(x, y, r, a=1.0):
    return '<g fill="#eef1f6" stroke="#aab3c2" stroke-width="3" opacity="%.2f"><circle cx="%.1f" cy="%.1f" r="%.1f"/><circle cx="%.1f" cy="%.1f" r="%.1f"/><circle cx="%.1f" cy="%.1f" r="%.1f"/></g>' % (
        a, x, y, r, x + r, y - r * .6, r * .8, x - r * .9, y - r * .4, r * .7)

# ------------------------------------------------------------------ faces
def _cheeks(o, rx): return "".join('<ellipse cx="%d" cy="227" rx="%d" ry="7" fill="#ff5d8a" opacity="%s"/>' % (x, rx, o) for x in (92, 178))
FACES = dict(
    rage=lambda c: line("M86 170 L126 188", c, 8) + line("M184 170 L144 188", c, 8) + A.eyes(c, 204, 12, hl=False) + '<rect x="112" y="224" width="46" height="18" rx="5" fill="%s"/>' % c + line("M124 224 V242 M135 224 V242 M146 224 V242", "#16303a", 3),
    love=lambda c: heart(108, 198, 20, c) + heart(162, 198, 20, c) + line("M117 226 Q135 246 153 226", c) + _cheeks(.6, 9),
    proud=lambda c: star(108, 196, 22, c) + star(162, 196, 22, c) + '<path d="M112 224 Q135 256 158 224Z" fill="%s"/>' % c,
    cry=lambda c: line("M92 190 Q108 180 124 186", c) + line("M146 186 Q162 180 178 190", c) + line("M96 204 Q108 214 120 204 M150 204 Q162 214 174 204", c) + line("M119 242 Q135 222 151 242", c),
    hot=lambda c: line("M94 198 H122 M148 198 H176", c, 6) + '<path d="M118 222 H152 Q150 244 135 244 Q120 244 118 222Z" fill="%s"/><path d="M127 236 q8 18 16 0Z" fill="#ff6f86"/>' % c,
    cold=lambda c: A.eyes(c, 198, 15, 11) + line("M112 232 l8 -7 l8 7 l8 -7 l8 7 l8 -7 l6 6", c, 4),
    shy=lambda c: A.eyes(c, 200, 15, 12) + line("M124 232 q6 7 11 0 q5 -7 11 0", c, 4) + _cheeks(1, 16),
    bored=lambda c: line("M94 192 H122 M148 192 H176", c, 4) + '<path d="M97 196 H119 Q119 208 108 208 Q97 208 97 196Z M151 196 H173 Q173 208 162 208 Q151 208 151 196Z" fill="%s"/><ellipse cx="135" cy="232" rx="13" ry="11" fill="%s"/>' % (c, c),
)
for _k, (_head, _edge, _eyes) in COLORS.items(): A.HEAD[_k] = (_head, _edge); A.ECOL[_k] = _eyes; A.ANT[_k] = _edge
A.EXTRA_FACES.update(FACES)

# ------------------------------------------------------------------ arms and legs
def arm(sx, ctrl, hand): return ("M%d 292 Q%d %d %d %d" % (sx, ctrl[0], ctrl[1], hand[0], hand[1]), hand)
def arms(name, f):
    u = f / FRAMES; s = math.sin(u * math.tau)
    if name == "rage": return A.POSES["hips"]
    if name == "love": return arm(90, (84, 322), (122, 306 + int(3 * s))), arm(180, (186, 322), (148, 306 + int(3 * s)))
    if name == "proud": return A.POSES["up"]
    if name == "cry": return arm(90, (60, 320), (68, 350)), arm(180, (210, 320), (202, 350))
    if name == "hot": return A.POSES["idle"][0], arm(180, (232, 300), (226 + int(8 * s), 250))
    if name == "cold": return arm(90, (70, 330), (160, 318)), arm(180, (200, 344), (110, 330))
    if name == "shy": return arm(90, (34, 262), (106, 200)), arm(180, (236, 262), (164, 200 + (30 if f in (5, 6) else 0)))     # peeks now and then
    return arm(90, (52, 310), (58, 352)), arm(180, (214, 262), (170, 232 if f < 5 else 262))                                  # bored: a yawn
def legs(name, f):
    if name == "rage": return "walkA" if f % 4 < 2 else "stand"                       # stamping
    if name == "proud": return "jump" if f % 4 < 2 else "crouch"
    return dict(cry="crouch", hot="dangleA", cold="tuck", shy="walkB", bored="tapA" if f % 4 < 2 else "stand").get(name, "stand")

# ------------------------------------------------------------------ extras drawn over him
def extras(name, f):
    u = f / FRAMES; s = math.sin(u * math.tau); o = []
    if name == "rage":
        for x, d in ((48, -1), (222, 1)):
            for k in (0, .5):
                p = (u + k) % 1; o.append(puff(x + d * p * 14, 146 - p * 66, 10 + p * 9, 1 - p * .8))
    elif name == "love":
        for i, (x, c) in enumerate(((44, "#ff5c9d"), (232, "#ff86b8"), (214, "#ff5c9d"), (60, "#ff86b8"))):
            p = (u + i / 4) % 1; o.append('<g opacity="%.2f">%s</g>' % (1 - p * .7, heart(x + 8 * math.sin(p * math.tau), 196 - p * 140, 9 + i % 2 * 6, c)))
    elif name == "proud":
        cols = ("#ff5c9d", "#3ddc84", "#4fb8ff", "#ffd23f", "#ff6458")
        for i, x in enumerate((26, 58, 92, 190, 214, 248, 18, 258)):
            y = 20 + ((u + i * .37) % 1) * 210; o.append('<rect x="%d" y="%.1f" width="11" height="7" fill="%s" transform="rotate(%d %d %.1f)"/>' % (x, y, cols[i % 5], (f * 45 + i * 40) % 360, x, y))
    elif name == "cry":
        for x in (104, 166):
            o.append(line("M%d 214 Q%d 236 %d %d" % (x, x + (-5 if x < 135 else 5), x + (-3 if x < 135 else 3), 252), "#5fc4ff", 8))
        for x, d in ((60, -1), (210, 1)):
            p = (u + (0 if d < 0 else .5)) % 1; o.append(drop(x + d * p * 22, 208 + p * p * 120, 7))
        o.append('<ellipse cx="135" cy="394" rx="%.1f" ry="9" fill="#7cc8ff" opacity=".6"/>' % (78 + 14 * s))
    elif name == "hot":
        x = 226 + 8 * s
        o.append('<g stroke="#8a4b0d" stroke-width="2" transform="rotate(%.1f %.1f 250)"><path d="M%.1f 250 l-30 -54 a62 62 0 0 1 66 4Z" fill="#fff3d6"/><path d="M%.1f 250 l-14 -60 M%.1f 250 l6 -62 M%.1f 250 l24 -56" fill="none"/></g>' % (18 * s, x, x, x, x, x))
        for i, (dx, dy) in enumerate(((54, 150), (36, 196), (212, 140))):
            p = (u + i / 3) % 1; o.append(drop(dx, dy + p * 50, 7 - p * 3))
    elif name == "cold":
        o.append('<g fill="#e8485a" stroke="#98202f" stroke-width="3"><rect x="80" y="260" width="110" height="24" rx="12"/><path d="M158 280 h24 l6 52 h-26Z"/></g>')
        o.append(line("M34 190 l-12 8 l12 8 l-12 8 M236 190 l12 8 l-12 8 l12 8" if f % 2 else "M28 194 l-12 8 l12 8 M242 194 l12 8 l-12 8", "#6aaed3", 4))
        for i, x in enumerate((40, 226, 250, 14, 190)):
            y = 30 + ((u + i * .23) % 1) * 190; o.append(line("M%d %.1f v18 M%d %.1f l16 10 M%d %.1f l16 -10" % (x, y, x - 8, y + 4, x - 8, y + 14), "#8fd3ff", 3))
    elif name == "shy":
        for x, y in ((108, 200), (162, 200 + (30 if f in (5, 6) else 0))):      # the mittens that hide his eyes
            o.append('<g fill="#ffd23f" stroke="#c9971a" stroke-width="3"><ellipse cx="%d" cy="%d" rx="25" ry="22"/></g>' % (x, y) +
                     line("M%d %d v-12 M%d %d v-14 M%d %d v-12" % (x - 10, y - 4, x, y - 5, x + 10, y - 4), "#c9971a", 3))
        o.append(line("M40 160 l16 8 M36 182 h18 M44 202 l14 -6", "#dd8a63", 4) + heart(226, 130 - 8 * s, 9, "#ff9ab5"))
    elif name == "bored":
        o.append('<text x="214" y="%.1f" font-family="DejaVu Sans" font-weight="bold" font-size="34" fill="#878e9c">z</text><text x="238" y="%.1f" font-family="DejaVu Sans" font-weight="bold" font-size="26" fill="#878e9c">z</text>' % (136 - 14 * u, 108 - 20 * u))
        x = 214 + 40 * max(0.0, s)
        o.append('<circle cx="%.1f" cy="386" r="11" fill="#8d8173" stroke="#5c5248" stroke-width="3"/>' % x + line("M%.1f 380 l-14 4 M%.1f 394 l-18 0" % (x - 22, x - 20), "#878e9c", 4))
    return "<!--FRONT-->" + "".join(o)
