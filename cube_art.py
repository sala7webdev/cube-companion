# -*- coding: utf-8 -*-
"""Cube art: builds small SVG documents for each pose, face, mood and prop."""
CUBE = '<g id="cube">\n      \n      <rect x="88" y="270" width="94" height="84" rx="22" style="fill:var(--head,#f6f9fc);stroke:var(--hs,#aab6c6)" stroke-width="3"/>\n      <rect x="108" y="288" width="54" height="28" rx="9" fill="#e8f1ff"/>\n      <circle cx="121" cy="302" r="5" fill="#3ddc84"/><circle cx="135" cy="302" r="5" fill="#ffd23f"/><circle cx="149" cy="302" r="5" fill="#ff6b6b"/>\n      \n      \n      <rect x="62" y="136" width="146" height="134" rx="38" style="fill:var(--head,#f6f9fc);stroke:var(--hs,#aab6c6)" stroke-width="3"/>\n      <ellipse cx="96" cy="154" rx="22" ry="8" fill="#fff" opacity=".4" transform="rotate(-20 96 154)"/>\n      <rect x="46" y="184" width="18" height="38" rx="7" style="fill:var(--head,#f6f9fc);stroke:var(--hs,#aab6c6)" stroke-width="2"/><rect x="206" y="184" width="18" height="38" rx="7" style="fill:var(--head,#f6f9fc);stroke:var(--hs,#aab6c6)" stroke-width="2"/>\n      <path d="M135 136 l-10 -9 l20 -9 l-20 -9 l20 -9 l-10 -8" stroke="#8d9bad" stroke-width="4" fill="none" stroke-linejoin="round" stroke-linecap="round"/>\n      <circle cx="135" cy="82" r="10" fill="#ff6b6b" stroke="#c43b3b" stroke-width="3"/>\n      <!-- dark screen face -->\n      <rect x="76" y="156" width="118" height="92" rx="38" fill="#16303a"/>\n    </g>'
CY, YE, GR = "#5ff0ff", "#ffd23f", "#2ee06f"
ECOL = {"w": CY, "y": YE, "g": GR}
HEAD = {"w": ("#f6f9fc", "#aab6c6"), "y": ("#ffd23f", "#c9971a"), "g": ("#4fd67f", "#249a50")}
ANT = {"w": "#ff6b6b", "y": YE, "g": GR}
# the SVG canvas (user units). The foot-line anchor of the robot is at (135,381) -> pixel (AX,AY)
VBX, VBY, VBW, VBH = -60, -175, 400, 620
AX, AY = 135 - VBX, 381 - VBY
# robot-space point of the antenna ball (used when he hangs from the cursor)
ANT_PX = (135 - VBX, 82 - VBY)

LD = ("M90 292 Q58 305 54 336", (54, 336)); RD = ("M180 292 Q212 305 216 336", (216, 336))
UL = ("M90 292 Q44 262 46 214", (46, 210)); UR = ("M180 292 Q226 262 224 214", (224, 210))
OL = ("M90 292 Q46 292 50 262", (50, 258)); OR = ("M180 292 Q224 292 220 262", (220, 258))
HL = ("M90 292 L50 300 L84 332", (84, 332)); HR = ("M180 292 L220 300 L186 332", (186, 332))
WL = ("M90 292 Q60 296 40 318", (40, 318)); WR = ("M180 292 Q214 300 226 276", (226, 272))
WL2 = ("M90 292 Q58 290 50 262", (50, 258)); WR2 = ("M180 292 Q210 300 224 326", (224, 326))
WAVE = ("M180 292 Q224 270 218 222", (218, 218)); WAVE2 = ("M180 292 Q232 280 238 236", (238, 232))
POSES = {
    "idle": (LD, RD), "walkA": (WL, WR), "walkB": (WL2, WR2), "up": (UL, UR), "out": (OL, OR),
    "hips": (HL, HR), "wave": (LD, WAVE), "wave2": (LD, WAVE2),
    "tuck": (("M90 292 Q92 322 120 314", (121, 314)), ("M180 292 Q178 322 150 314", (149, 314))),
}

def eyes(c, y=195, ry=19, rx=14, dx=0, dy=0, hl=True):
    s = '<ellipse cx="%d" cy="%d" rx="%d" ry="%d" fill="%s"/><ellipse cx="%d" cy="%d" rx="%d" ry="%d" fill="%s"/>' % (108+dx, y+dy, rx, ry, c, 162+dx, y+dy, rx, ry, c)
    if hl: s += '<circle cx="%d" cy="%d" r="5" fill="#fff"/><circle cx="%d" cy="%d" r="5" fill="#fff"/>' % (104+dx, y-8+dy, 158+dx, y-8+dy)
    return s
def smile(c): return '<path d="M120 226 Q135 240 150 226" stroke="%s" stroke-width="4.5" fill="none" stroke-linecap="round"/>' % c
def cheeks(): return '<ellipse cx="90" cy="226" rx="8" ry="5" fill="#ff7aa0" opacity=".85"/><ellipse cx="180" cy="226" rx="8" ry="5" fill="#ff7aa0" opacity=".85"/>'
def arc(c, x, y, up=True, w=6):
    q = -24 if up else 24
    return '<path d="M%d %d Q%d %d %d %d" stroke="%s" stroke-width="%d" fill="none" stroke-linecap="round"/>' % (x-14, y, x, y+q, x+14, y, c, w)

EXTRA_FACES = {}          # faces added by cube_feel
def face(kind, m, dx=0):
    c = ECOL[m]
    if kind in EXTRA_FACES: return EXTRA_FACES[kind](c)
    if kind == "happy": return eyes(c, dx=dx) + smile(c) + (cheeks() if m == "g" else "")
    if kind == "blink": return arc(c, 108+dx, 200, False, 5.5) + arc(c, 162+dx, 200, False, 5.5) + smile(c)
    if kind == "oh": return eyes(c, dx=dx) + '<ellipse cx="135" cy="229" rx="7" ry="8" fill="%s"/>' % c
    if kind == "scared":
        return ('<circle cx="108" cy="198" r="18" fill="%s"/><circle cx="162" cy="198" r="18" fill="%s"/><circle cx="%d" cy="198" r="7" fill="#16303a"/><circle cx="%d" cy="198" r="7" fill="#16303a"/>'
                '<path d="M116 230 Q125 222 135 230 Q145 238 154 230" stroke="%s" stroke-width="4" fill="none" stroke-linecap="round"/>') % (c, c, 108+dx//2, 162+dx//2, c)
    if kind == "dizzy":
        return ''.join('<circle cx="%d" cy="198" r="15" fill="none" stroke="%s" stroke-width="4"/><circle cx="%d" cy="198" r="7" fill="none" stroke="%s" stroke-width="3.5"/>' % (x, c, x, c) for x in (108, 162)) + '<path d="M116 232 Q125 224 135 232 Q145 240 154 230" stroke="%s" stroke-width="4" fill="none" stroke-linecap="round"/>' % c
    if kind == "ouch": return '<path d="M96 184 L120 198 L96 212 M174 184 L150 198 L174 212" stroke="%s" stroke-width="6" fill="none" stroke-linecap="round" stroke-linejoin="round"/><path d="M118 230 Q135 246 152 230 Z" fill="%s"/>' % (c, c)
    if kind == "joy": return arc(c, 108, 205, True, 6) + arc(c, 162, 205, True, 6) + '<path d="M118 220 Q135 248 152 220 Z" fill="%s"/>' % c + cheeks()
    if kind == "nag":
        return ('<path d="M90 172 L124 184" stroke="%s" stroke-width="5" stroke-linecap="round"/><path d="M180 172 L146 184" stroke="%s" stroke-width="5" stroke-linecap="round"/>' % (c, c)
                + eyes(c, 204, 13, hl=False) + '<path d="M120 232 L150 232" stroke="%s" stroke-width="4.5" stroke-linecap="round"/>' % c)
    if kind == "sleepy": return '<path d="M94 202 L122 202 M148 202 L176 202" stroke="%s" stroke-width="6" stroke-linecap="round"/><ellipse cx="135" cy="230" rx="6" ry="5" fill="%s"/>' % (c, c)
    if kind == "sad":
        return ('<path d="M92 184 L124 174" stroke="%s" stroke-width="4.5" stroke-linecap="round"/><path d="M178 184 L146 174" stroke="%s" stroke-width="4.5" stroke-linecap="round"/>' % (c, c)
                + eyes(c, 202, 15) + '<path d="M120 236 Q135 222 150 236" stroke="%s" stroke-width="4.5" fill="none" stroke-linecap="round"/>' % c)
    if kind == "relax": return arc(c, 108, 204, False, 5.5) + arc(c, 162, 204, False, 5.5) + smile(c)
    if kind == "think": return eyes(c, 186, 17, dx=4) + '<path d="M116 230 Q128 224 135 230 Q142 236 154 230" stroke="%s" stroke-width="4" fill="none" stroke-linecap="round"/>' % c
    return eyes(c, dx=dx) + smile(c)

def arms(L, R, m):
    hd, hs = HEAD[m]; o = ""
    for p, (hx, hy) in (L, R):
        o += ('<path d="%s" stroke="%s" stroke-width="20" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
              '<path d="%s" stroke="%s" stroke-width="14" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
              '<circle cx="%d" cy="%d" r="10" fill="#ffd23f" stroke="#c9971a" stroke-width="2"/>') % (p, hs, p, hd, hx, hy)
    return o

# ---- props (robot-space coordinates) ----
def parachute(sc=1.0):
    return ('<g transform="translate(135,10) scale(%s) translate(-135,-10)"><path d="M-10 10 L90 285 M62 10 L90 285 M208 10 L180 285 M280 10 L180 285" stroke="#6b7788" stroke-width="3" fill="none"/>'
            '<path d="M-10 10 Q0 -130 135 -135 Q270 -130 280 10 Q243 -8 208 10 Q172 -8 135 10 Q98 -8 62 10 Q27 -8 -10 10Z" fill="#e5483a" stroke="#a82a20" stroke-width="4"/>'
            '<path d="M62 10 Q70 -110 135 -135 Q200 -110 208 10 Q172 -8 135 10 Q98 -8 62 10Z" fill="#fff" opacity=".9"/></g>') % sc
STREAMER = '<path d="M135 74 Q158 30 120 -10 Q150 -50 132 -90" stroke="#e5483a" stroke-width="8" fill="none" stroke-linecap="round"/>'
def umbrella(open_=True):
    pole = '<line x1="218" y1="236" x2="218" y2="-50" stroke="#444" stroke-width="7" stroke-linecap="round"/>'
    if not open_: return pole + '<path d="M203 -30 L233 -30 L218 -150Z" fill="#8a5cc2" stroke="#5b3a86" stroke-width="4" stroke-linejoin="round"/>'
    return pole + ('<path d="M110 -50 Q218 -150 326 -50 Q302 -64 272 -50 Q245 -66 218 -50 Q191 -66 164 -50 Q134 -64 110 -50Z" fill="#8a5cc2" stroke="#5b3a86" stroke-width="4"/>'
                   '<path d="M218 -50 L218 -118 M218 -50 L150 -92 M218 -50 L286 -92" stroke="#5b3a86" stroke-width="3" fill="none"/>')
def propeller(w, blur=True):
    o = '<line x1="135" y1="124" x2="135" y2="100" stroke="#8d9bad" stroke-width="6"/><ellipse cx="135" cy="138" rx="42" ry="16" fill="#e5483a" stroke="#a82a20" stroke-width="3"/><circle cx="135" cy="124" r="6" fill="#ffd23f"/>'
    o += '<ellipse cx="135" cy="96" rx="%d" ry="7" fill="#ffd23f" stroke="#c9971a" stroke-width="2"/>' % w
    if blur: o += '<ellipse cx="135" cy="96" rx="%d" ry="11" fill="#ffd23f" opacity=".3"/>' % int(w*.85)
    return o

# ---- user style: color of the default (white) look, head shape, glasses, clothes, hat
COLORS = {"white": ("#f6f9fc", "#aab6c6"), "sky": ("#8fd3ff", "#4a9ed1"), "pink": ("#ffb3cf", "#d9709a"), "lavender": ("#c9b6ff", "#8b6fd6"),
          "mint": ("#a8f0cf", "#4dbb91"), "peach": ("#ffcba4", "#d9895a"), "steel": ("#b5bcc8", "#6f7889"), "night": ("#4a5166", "#1f2433")}
SHAPES = {"sharp": (8, 14, 8), "square": (38, 38, 22), "soft": (54, 44, 30), "round": (67, 46, 40)}     # head rx, screen rx, body rx
import cube_wear as wear
STYLE = dict(color="white", shape="square", glasses="none", clothes="none", hat="none", antenna="ball", antstem="spring", antcolor="auto", cheeks="none", extra="none", shoes="none")
def set_style(cfg):
    for k in STYLE:
        v = cfg.get("style_" + k)
        if v is not None: STYLE[k] = v
    HEAD["w"] = COLORS.get(STYLE["color"], COLORS["white"])

def glasses_svg(g):
    if g == "round":
        return ('<g fill="rgba(255,255,255,.14)" stroke="#e8c04a" stroke-width="4.5"><circle cx="108" cy="198" r="25"/><circle cx="162" cy="198" r="25"/></g>'
                '<path d="M133 196 Q135 190 137 196" stroke="#e8c04a" stroke-width="4" fill="none"/><path d="M83 196 L62 190 M187 196 L208 190" stroke="#e8c04a" stroke-width="4" stroke-linecap="round"/>')
    if g == "square":
        return ('<g fill="rgba(255,255,255,.14)" stroke="#2a2f3a" stroke-width="5"><rect x="84" y="178" width="48" height="38" rx="9"/><rect x="138" y="178" width="48" height="38" rx="9"/></g>'
                '<path d="M132 194 L138 194" stroke="#2a2f3a" stroke-width="5"/><path d="M84 192 L62 188 M186 192 L208 188" stroke="#2a2f3a" stroke-width="4" stroke-linecap="round"/>')
    if g == "sun":
        return ('<g fill="#0d0f14" fill-opacity=".92" stroke="#000" stroke-width="4"><path d="M82 180 H134 V200 Q134 218 112 218 H102 Q82 216 82 200Z"/><path d="M136 180 H188 V200 Q188 216 168 218 H158 Q136 218 136 200Z"/></g>'
                '<path d="M132 186 H138" stroke="#000" stroke-width="5"/><path d="M90 188 L104 186 M144 188 L158 186" stroke="#fff" stroke-opacity=".5" stroke-width="3" stroke-linecap="round"/>'
                '<path d="M82 186 L62 184 M188 186 L208 184" stroke="#000" stroke-width="4" stroke-linecap="round"/>')
    if g == "thick":
        return ('<g fill="rgba(255,255,255,.12)" stroke="#d6403a" stroke-width="8"><circle cx="108" cy="198" r="26"/><circle cx="162" cy="198" r="26"/></g>'
                '<path d="M134 198 H136" stroke="#d6403a" stroke-width="8"/><path d="M82 196 L62 190 M188 196 L208 190" stroke="#d6403a" stroke-width="6" stroke-linecap="round"/>')
    return ""
def clothes_svg(c):
    if c == "tie":
        return ('<polygon points="110,270 135,286 116,290" fill="#fff" stroke="#c5ccd8" stroke-width="2"/><polygon points="160,270 135,286 154,290" fill="#fff" stroke="#c5ccd8" stroke-width="2"/>'
                '<polygon points="127,274 143,274 140,285 130,285" fill="#d6403a" stroke="#8f1d1d" stroke-width="2" stroke-linejoin="round"/>'
                '<polygon points="130,285 140,285 147,328 135,342 123,328" fill="#d6403a" stroke="#8f1d1d" stroke-width="2" stroke-linejoin="round"/>')
    if c == "bow":
        return ('<polygon points="135,279 106,266 106,292" fill="#d6403a" stroke="#8f1d1d" stroke-width="2.5" stroke-linejoin="round"/><polygon points="135,279 164,266 164,292" fill="#d6403a" stroke="#8f1d1d" stroke-width="2.5" stroke-linejoin="round"/>'
                '<rect x="129" y="271" width="12" height="16" rx="4" fill="#b02a2a" stroke="#8f1d1d" stroke-width="2"/>')
    if c == "scarf":
        return ('<path d="M156 282 L178 282 L184 332 L158 336Z" fill="#e8553a" stroke="#a63a22" stroke-width="3" stroke-linejoin="round"/><path d="M160 318 L182 316 M160 326 L183 324" stroke="#fff" stroke-opacity=".7" stroke-width="4"/>'
                '<path d="M161 336 V344 M168 335 V343 M175 334 V342 M182 333 V341" stroke="#a63a22" stroke-width="3" stroke-linecap="round"/>'
                '<rect x="80" y="262" width="110" height="26" rx="13" fill="#e8553a" stroke="#a63a22" stroke-width="3"/><path d="M104 264 V286 M126 264 V286 M148 264 V286 M170 264 V286" stroke="#fff" stroke-opacity=".6" stroke-width="5"/>')
    if c == "vest":
        return ('<polygon points="88,276 124,270 132,354 110,354 90,342" fill="#2b4a7d" stroke="#1a2f55" stroke-width="3" stroke-linejoin="round"/><polygon points="182,276 146,270 138,354 160,354 180,342" fill="#2b4a7d" stroke="#1a2f55" stroke-width="3" stroke-linejoin="round"/>'
                '<circle cx="123" cy="312" r="3.5" fill="#ffd23f"/><circle cx="123" cy="334" r="3.5" fill="#ffd23f"/><circle cx="147" cy="312" r="3.5" fill="#ffd23f"/>')
    if c == "jersey":
        return ('<rect x="88" y="270" width="94" height="84" rx="22" fill="#d62828" stroke="#8f1d1d" stroke-width="3"/><polygon points="116,270 135,288 154,270" fill="#fff" stroke="#c5ccd8" stroke-width="2"/>'
                '<path d="M90 342 H180" stroke="#fff" stroke-width="5" stroke-opacity=".85"/><text x="135" y="332" text-anchor="middle" font-family="DejaVu Sans" font-weight="bold" font-size="30" fill="#fff">10</text>')
    return wear.clothes(c)
def hat_svg(h):
    if h == "cap":
        return ('<path d="M68 148 Q68 104 135 104 Q202 104 202 148Z" fill="#2a6fd6" stroke="#1a4691" stroke-width="3.5"/><path d="M160 140 Q214 138 226 156 Q190 160 156 150Z" fill="#1f56ad" stroke="#1a4691" stroke-width="3"/>'
                '<circle cx="135" cy="105" r="5" fill="#1a4691"/>')
    if h == "party":
        return ('<polygon points="96,146 174,146 135,58" fill="#7a5cff" stroke="#4b34b8" stroke-width="3.5" stroke-linejoin="round"/><g fill="#ffd23f"><circle cx="128" cy="118" r="4"/><circle cx="146" cy="128" r="4"/><circle cx="120" cy="136" r="4"/><circle cx="140" cy="100" r="3.5"/></g>'
                '<circle cx="135" cy="56" r="9" fill="#ff7aa0" stroke="#c94c78" stroke-width="2.5"/>')
    if h == "fez":
        return ('<polygon points="94,146 176,146 166,102 104,102" fill="#c4262e" stroke="#7d1219" stroke-width="3.5" stroke-linejoin="round"/><ellipse cx="135" cy="102" rx="31" ry="7" fill="#d9373f" stroke="#7d1219" stroke-width="3"/>'
                '<path d="M135 102 Q170 104 176 124" stroke="#1d1d22" stroke-width="3" fill="none"/><rect x="172" y="122" width="8" height="18" rx="3" fill="#1d1d22"/><polygon points="94,146 176,146 174,138 96,138" fill="#7d1219" opacity=".45"/>')
    return wear.hat(h)


# leg poses: (dx, dy) of the left and right foot. dy < 0 lifts the foot, dy > 0 stretches the leg down.
LEG_POSES = {
    "stand": ((0, 0), (0, 0)), "jump": ((-4, -13), (4, -13)), "tuck": ((-3, -9), (3, -9)), "crouch": ((-9, 1), (9, 1)),
    "dangleA": ((-6, 8), (8, 11)), "dangleB": ((6, 11), (-8, 8)), "flailA": ((-15, -11), (14, 5)), "flailB": ((15, 5), (-14, -11)),
    "tapA": ((0, -8), (0, 0)), "tapB": ((0, 0), (0, -8)), "hopA": ((-3, -9), (3, 0)), "hopB": ((-3, 0), (3, -9)),
}
def legs(hd, hs, leg="stand", face=0):
    """Two short legs with yellow feet. Walking swings one leg forward (the way he faces) and lifts the other."""
    if leg in ("walkA", "walkB"):
        fw = 12 if face >= 0 else -12; bk = -fw * .65
        pair = ((fw, -12), (bk, 0)) if leg == "walkA" else ((bk, 0), (fw, -12))
    else: pair = LEG_POSES.get(leg, LEG_POSES["stand"])
    out = []
    for cx, (dx, dy) in zip((108, 162), pair):
        top = 346; bot = 372 + dy
        out.append('<g><rect x="%d" y="%d" width="20" height="%d" rx="9" fill="#46546a" stroke="#2b3340" stroke-width="2.5" transform="rotate(%d %d %d)"/>'
                   '<ellipse cx="%d" cy="%d" rx="17" ry="8" fill="#ffd23f" stroke="#c9971a" stroke-width="2.5"/></g>'
                   % (cx - 10 + int(dx) // 2, top, bot - top, -dx * 1.2, cx, top, cx + dx + 4, bot + 3))
        if STYLE.get("shoes", "none") != "none": out[-1] += shoe(STYLE["shoes"], cx + dx + 4, bot + 3)
    return "".join(out)

def shoe(kind, x, y):
    """Football boots with striped socks, or fat red sneakers."""
    if kind == "boots":
        return ('<rect x="%d" y="%d" width="22" height="17" rx="4" fill="#e0262f" stroke="#8f1d1d" stroke-width="2"/><path d="M%d %d h22" stroke="#fff" stroke-width="4"/>' % (x - 15, y - 21, x - 15, y - 14) +
                '<ellipse cx="%d" cy="%d" rx="19" ry="9" fill="#1d1d24" stroke="#000" stroke-width="2"/><path d="M%d %d l5 8 M%d %d l5 8" stroke="#fff" stroke-width="2.5"/>' % (x, y, x - 4, y - 6, x + 4, y - 6))
    return ('<ellipse cx="%d" cy="%d" rx="21" ry="11" fill="#e8334a" stroke="#8f1d2a" stroke-width="2.5"/><path d="M%d %d q21 9 42 0" stroke="#fff" stroke-width="5" fill="none"/>' % (x, y - 1, x - 21, y + 2) +
            '<path d="M%d %d l10 6 M%d %d l-10 6" stroke="#fff" stroke-width="2.5"/>' % (x - 6, y - 10, x + 4, y - 10))

def _shaped_cube(hd, hs):
    c = CUBE.replace("var(--head,#f6f9fc)", hd).replace("var(--hs,#aab6c6)", hs)
    hr, sr, br = SHAPES.get(STYLE["shape"], SHAPES["square"])
    c = c.replace('width="146" height="134" rx="38"', 'width="146" height="134" rx="%d"' % hr)
    c = c.replace('width="118" height="92" rx="38"', 'width="118" height="92" rx="%d"' % sr)
    c = c.replace('width="94" height="84" rx="22"', 'width="94" height="84" rx="%d"' % br)
    c = c[:c.index('<path d="M135 136')] + c[c.index("<!-- dark screen face -->"):]      # the antenna is a choice: wear.antenna draws it
    return c

def svg(mood="w", kind="happy", dx=0, pose="idle", props="", L=None, R=None, leg=None):
    hd, hs = HEAD[mood]
    ll, rr = POSES[pose] if L is None else (L, R)
    walk = "" if "<!--NOLEGS-->" in props else legs(hd, hs, leg or (pose if pose in ("walkA", "walkB") else "stand"), dx)
    pback, props = props.split("<!--FRONT-->", 1) if "<!--FRONT-->" in props else ("", props)
    ant = wear.antenna(STYLE["antenna"], ANT[mood], STYLE["antstem"], STYLE["antcolor"])
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="%d %d %d %d"><defs>%s</defs>'
            '<g>%s%s<use href="#cube"/>%s%s%s%s%s%s%s%s</g></svg>') % (VBW, VBH, VBX, VBY, VBW, VBH, _shaped_cube(hd, hs), pback, walk + wear.back(STYLE["clothes"], STYLE["extra"]), ant, clothes_svg(STYLE["clothes"]), face(kind, mood, dx) + wear.cheeks(STYLE["cheeks"]),
                                                                 glasses_svg(STYLE["glasses"]), arms(ll, rr, mood), wear.extra(STYLE["extra"], dx), hat_svg(STYLE["hat"]) + (wear.goggles() if STYLE["glasses"] == "goggles" else ""), props)
