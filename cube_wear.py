# -*- coding: utf-8 -*-
"""Cute extras for Cube's look: dresses and more clothes, hats, antenna tops, cheeks, headphones, wings.
Everything is SVG drawn in Cube's own coordinate space (head x 62-207 y 135-270, body x 87-182 y 269-354, antenna ball at 135,82)."""
import math

def _flower(x, y, r, petal, centre="#ffd23f"):
    s = "".join('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" stroke="#00000022" stroke-width="1"/>' % (x + math.cos(a * math.tau / 5) * r, y + math.sin(a * math.tau / 5) * r, r * .72, petal) for a in range(5))
    return s + '<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s"/>' % (x, y, r * .6, centre)

def _skirt(fill, edge, dots=None, hem=361):
    n = 6; xs = [206 - i * (142 / n) for i in range(n + 1)]
    d = "M88 312 L182 312 L206 %d " % hem
    for i in range(n): d += "Q%.1f %d %.1f %d " % ((xs[i] + xs[i + 1]) / 2, hem + 12, xs[i + 1], hem)
    d += "Z"; out = '<path d="%s" fill="%s" stroke="%s" stroke-width="3" stroke-linejoin="round"/>' % (d, fill, edge)
    if dots:
        for (x, y) in ((100, 332), (126, 346), (150, 330), (174, 348), (84, 350), (192, 334), (136, 324)): out += '<circle cx="%d" cy="%d" r="3.6" fill="%s"/>' % (x, y, dots)
    return out

def clothes(c):
    if c == "dress":
        return (_skirt("#ff8fb8", "#c94c78", "#ffe0ee") + '<path d="M88 306 Q88 272 112 270 L158 270 Q182 272 182 306 L182 316 L88 316Z" fill="#ff8fb8" stroke="#c94c78" stroke-width="3" stroke-linejoin="round"/>'
                '<rect x="88" y="308" width="94" height="9" fill="#ffd0e2" stroke="#c94c78" stroke-width="2"/><polygon points="135,312 117,301 117,323" fill="#fff" stroke="#c94c78" stroke-width="2" stroke-linejoin="round"/>'
                '<polygon points="135,312 153,301 153,323" fill="#fff" stroke="#c94c78" stroke-width="2" stroke-linejoin="round"/><circle cx="135" cy="312" r="5" fill="#ff8fb8" stroke="#c94c78" stroke-width="2"/>')
    if c == "dress2":
        return (_skirt("#8fd3ff", "#3f8fc4", "#ffffff") + '<path d="M88 306 Q88 272 112 270 L158 270 Q182 272 182 306 L182 316 L88 316Z" fill="#8fd3ff" stroke="#3f8fc4" stroke-width="3" stroke-linejoin="round"/>'
                '<path d="M110 270 Q135 292 160 270" fill="#fff" stroke="#3f8fc4" stroke-width="3"/><circle cx="135" cy="288" r="4" fill="#ff7aa0"/><rect x="88" y="309" width="94" height="7" fill="#fff" stroke="#3f8fc4" stroke-width="2"/>')
    if c == "dress3":      # princess: purple, ruffled layers and a golden belt
        return (_skirt("#b79cff", "#6b4fc4", "#ffd23f", hem=364) + _skirt("#cdbbff", "#6b4fc4", None, hem=348).replace('M88 312', 'M92 312') +
                '<path d="M88 306 Q88 272 112 270 L158 270 Q182 272 182 306 L182 316 L88 316Z" fill="#b79cff" stroke="#6b4fc4" stroke-width="3"/><rect x="88" y="306" width="94" height="9" fill="#ffd23f" stroke="#c28a00" stroke-width="2"/>'
                '<polygon points="135,282 140,292 151,293 143,300 145,311 135,305 125,311 127,300 119,293 130,292" fill="#ffd23f" stroke="#c28a00" stroke-width="1.5" stroke-linejoin="round"/>')
    if c == "hoodie":
        return ('<rect x="87" y="269" width="95" height="85" rx="22" fill="#3fb6a8" stroke="#1d7d72" stroke-width="3"/><path d="M92 272 Q135 306 178 272 Q135 262 92 272Z" fill="#2c9a8d" stroke="#1d7d72" stroke-width="3" stroke-linejoin="round"/>'
                '<path d="M123 290 V314 M147 290 V314" stroke="#fff" stroke-width="3.5" stroke-linecap="round"/><circle cx="123" cy="316" r="3" fill="#fff"/><circle cx="147" cy="316" r="3" fill="#fff"/>'
                '<path d="M104 332 H166 L160 350 H110Z" fill="#2c9a8d" stroke="#1d7d72" stroke-width="2.5" stroke-linejoin="round"/>')
    if c == "cape":       # the cape itself is drawn behind (see back()); the front shows the clasp and collar
        return ('<path d="M96 276 Q135 296 174 276" stroke="#ffd23f" stroke-width="6" fill="none" stroke-linecap="round"/><circle cx="135" cy="286" r="8" fill="#ffd23f" stroke="#c28a00" stroke-width="2.5"/>'
                '<polygon points="135,281 137,285 141,285 138,288 139,292 135,290 131,292 132,288 129,285 133,285" fill="#e0405a"/>')
    if c == "apron":
        return ('<path d="M104 272 L166 272 L176 352 L94 352Z" fill="#fff4dc" stroke="#d9a45a" stroke-width="3" stroke-linejoin="round"/><path d="M108 270 L100 290 M162 270 L170 290" stroke="#d9a45a" stroke-width="3" stroke-linecap="round"/>'
                '<path d="M135 312 C118 300 122 292 129 292 C133 292 135 295 135 297 C135 295 137 292 141 292 C148 292 152 300 135 312Z" fill="#ff7aa0" stroke="#c94c78" stroke-width="2"/><rect x="112" y="326" width="46" height="18" rx="5" fill="#ffe9bd" stroke="#d9a45a" stroke-width="2"/>')
    if c == "stripes":    # the captain's football shirt, one size too tight, with shorts
        bars = "".join('<rect x="%d" y="269" width="12" height="70" fill="#fff"/>' % x for x in (100, 129, 158))
        return ('<rect x="87" y="269" width="95" height="70" rx="20" fill="#e0262f"/><clipPath id="stc"><rect x="87" y="269" width="95" height="70" rx="20"/></clipPath><g clip-path="url(#stc)">' + bars + '</g>'
                '<rect x="87" y="269" width="95" height="70" rx="20" fill="none" stroke="#8f1d1d" stroke-width="3"/><polygon points="115,270 135,289 155,270" fill="#1d1d24"/>'
                '<path d="M92 334 H178 L181 358 H144 L135 346 L126 358 H89Z" fill="#1d1d24" stroke="#000" stroke-width="2" stroke-linejoin="round"/><path d="M97 340 L95 354 M173 340 L175 354" stroke="#fff" stroke-width="3.5"/>'
                '<circle cx="135" cy="314" r="17" fill="#ffd23f" stroke="#1d1d24" stroke-width="2.5"/><text x="135" y="322" text-anchor="middle" font-family="DejaVu Sans" font-weight="bold" font-size="23" fill="#1d1d24">1</text>')
    if c == "bigvest":    # a basketball vest meant for someone three times his size
        return ('<path d="M94 270 H114 Q135 304 156 270 H176 Q170 298 188 306 L192 355 Q135 369 78 355 L82 306 Q100 298 94 270Z" fill="#ffb31a" stroke="#6b3fc4" stroke-width="5" stroke-linejoin="round"/>'
                '<path d="M80 340 Q135 353 190 340" stroke="#6b3fc4" stroke-width="7" fill="none"/><text x="135" y="334" text-anchor="middle" font-family="DejaVu Sans" font-weight="bold" font-size="32" fill="#6b3fc4">99</text>')
    if c == "sweater":
        stripes = "".join('<rect x="87" y="%d" width="95" height="7" fill="#ffe9d6"/>' % y for y in (292, 312, 332))
        return ('<rect x="87" y="269" width="95" height="85" rx="22" fill="#f08c5a" stroke="#b5532a" stroke-width="3"/><clipPath id="swc"><rect x="87" y="269" width="95" height="85" rx="22"/></clipPath><g clip-path="url(#swc)">' + stripes + '</g>'
                '<rect x="104" y="262" width="62" height="16" rx="8" fill="#f8a577" stroke="#b5532a" stroke-width="3"/>')
    return ""

def back(c, e):
    out = ""
    if e == "wings":
        for sg in (-1, 1):
            x = lambda v: 135 + sg * (v - 135)
            out += '<path d="M%.0f 292 Q%.0f 238 %.0f 276 Q%.0f 288 %.0f 296 Q%.0f 300 %.0f 308 Q%.0f 314 %.0f 322 Z" fill="#fff" stroke="#c5d0e6" stroke-width="3" stroke-linejoin="round"/>' % (x(92), x(30), x(22), x(34), x(44), x(52), x(60), x(78), x(94))
    if c == "cape":
        out += '<path d="M98 274 L172 274 L214 374 Q135 398 56 374Z" fill="#e0405a" stroke="#9c1f38" stroke-width="3" stroke-linejoin="round"/><path d="M135 280 V384" stroke="#9c1f38" stroke-opacity=".35" stroke-width="3"/>'
    return out

def hat(h):
    if h == "bow":
        return ('<polygon points="176,142 146,122 146,162" fill="#ff7aa0" stroke="#c94c78" stroke-width="3" stroke-linejoin="round"/><polygon points="176,142 206,122 206,162" fill="#ff7aa0" stroke="#c94c78" stroke-width="3" stroke-linejoin="round"/>'
                '<circle cx="176" cy="142" r="9" fill="#ff9fc0" stroke="#c94c78" stroke-width="3"/><circle cx="156" cy="136" r="2.6" fill="#fff"/><circle cx="196" cy="136" r="2.6" fill="#fff"/>')
    if h == "crown":
        return ('<path d="M90 146 L96 98 L116 124 L135 90 L154 124 L174 98 L180 146Z" fill="#ffd23f" stroke="#c28a00" stroke-width="3.5" stroke-linejoin="round"/><rect x="90" y="136" width="90" height="10" rx="3" fill="#ffb800" stroke="#c28a00" stroke-width="2.5"/>'
                '<circle cx="135" cy="125" r="5" fill="#ff4d6d"/><circle cx="110" cy="134" r="3.5" fill="#4b8bff"/><circle cx="160" cy="134" r="3.5" fill="#4b8bff"/><circle cx="96" cy="98" r="4" fill="#ff7aa0"/><circle cx="135" cy="90" r="4.5" fill="#ff7aa0"/><circle cx="174" cy="98" r="4" fill="#ff7aa0"/>')
    if h == "flowers":
        leaves = '<path d="M72 148 Q135 112 198 148" stroke="#4fae5a" stroke-width="7" fill="none" stroke-linecap="round"/>'
        fl = "".join(_flower(x, y, 8, col) for x, y, col in ((78, 146, "#ff9fc0"), (100, 132, "#fff"), (122, 126, "#ffd23f"), (148, 126, "#ff9fc0"), (170, 132, "#fff"), (192, 146, "#ffd23f")))
        return leaves + fl
    if h == "catears":
        return ('<path d="M66 152 L68 98 L116 136Z" fill="#f2a65a" stroke="#b86a22" stroke-width="3.5" stroke-linejoin="round"/><path d="M78 138 L79 114 L100 132Z" fill="#ffc4d6"/>'
                '<path d="M204 152 L202 98 L154 136Z" fill="#f2a65a" stroke="#b86a22" stroke-width="3.5" stroke-linejoin="round"/><path d="M192 138 L191 114 L170 132Z" fill="#ffc4d6"/>')
    if h == "bunny":
        return ('<g transform="rotate(-12 100 138)"><ellipse cx="100" cy="92" rx="15" ry="46" fill="#fff" stroke="#aab6c6" stroke-width="3.5"/><ellipse cx="100" cy="96" rx="7" ry="32" fill="#ffc4d6"/></g>'
                '<g transform="rotate(12 170 138)"><ellipse cx="170" cy="92" rx="15" ry="46" fill="#fff" stroke="#aab6c6" stroke-width="3.5"/><ellipse cx="170" cy="96" rx="7" ry="32" fill="#ffc4d6"/></g>')
    if h == "beanie":
        return ('<path d="M70 148 Q70 100 135 98 Q200 100 200 148Z" fill="#7a5cff" stroke="#4b34b8" stroke-width="3.5"/><rect x="66" y="132" width="138" height="18" rx="8" fill="#9a82ff" stroke="#4b34b8" stroke-width="3"/>'
                '<path d="M86 134 V148 M104 134 V148 M122 134 V148 M140 134 V148 M158 134 V148 M176 134 V148 M194 134 V148" stroke="#4b34b8" stroke-opacity=".4" stroke-width="2.5"/><circle cx="135" cy="94" r="13" fill="#fff" stroke="#c5ccd8" stroke-width="3"/>')
    if h == "grad":
        return ('<path d="M96 128 V150 Q135 168 174 150 V128" fill="#2f3850" stroke="#0f1320" stroke-width="3"/><polygon points="135,96 218,122 135,148 52,122" fill="#232a3d" stroke="#0f1320" stroke-width="3.5" stroke-linejoin="round"/>'
                '<path d="M135 122 L206 128 V158" stroke="#ffd23f" stroke-width="3.5" fill="none" stroke-linecap="round"/><rect x="201" y="156" width="10" height="20" rx="4" fill="#ffd23f" stroke="#c28a00" stroke-width="2"/>')
    if h == "sweatband":  # a fat towel headband with two knot tails flapping
        return ('<path d="M66 156 Q64 134 80 132 Q135 118 190 132 Q206 134 204 156 Q135 138 66 156Z" fill="#fff" stroke="#9aa3b5" stroke-width="3" stroke-linejoin="round"/>'
                '<path d="M70 147 Q135 128 200 147" stroke="#e0262f" stroke-width="7" fill="none"/>'
                '<path d="M200 140 Q226 126 240 134 L232 142 L244 150 Q222 152 202 150Z M200 148 Q220 158 224 176 L215 171 L209 181 Q204 164 196 154Z" fill="#e0262f" stroke="#8f1d1d" stroke-width="2.5" stroke-linejoin="round"/>')
    if h == "capback":    # cap worn backwards, the brim sticking out behind
        return ('<path d="M74 146 Q38 140 30 158 Q56 164 90 152Z" fill="#4b2a96" stroke="#321a6b" stroke-width="3" stroke-linejoin="round"/>'
                '<path d="M70 150 Q70 102 135 102 Q200 102 200 150Z" fill="#7a4fe0" stroke="#321a6b" stroke-width="3.5"/><path d="M112 150 Q113 130 135 130 Q157 130 158 150Z" fill="#2b1b4f"/>'
                '<path d="M114 144 H156" stroke="#ffb31a" stroke-width="5"/><circle cx="135" cy="103" r="6" fill="#ffb31a" stroke="#321a6b" stroke-width="2"/>')
    if h == "halo":
        return '<ellipse cx="135" cy="118" rx="40" ry="10" fill="none" stroke="#ffd23f" stroke-width="7"/><ellipse cx="135" cy="118" rx="40" ry="10" fill="none" stroke="#fff6bf" stroke-width="2.5"/>'
    return ""

ANT_COLORS = dict(red="#ff5a5a", yellow="#ffd23f", green="#3ddc84", blue="#4fb8ff", pink="#ff7ac0", purple="#a98bff", white="#ffffff", black="#2b3040")
STEMS = dict(spring="M135 136 l-10 -9 l20 -9 l-20 -9 l20 -9 l-10 -8", rod="M135 136 V90", bent="M135 136 C108 122 112 98 135 88",
             curl="M135 136 C135 126 156 124 154 112 C152 100 122 102 122 114 C122 124 142 120 135 90")

def antenna(style, col, stem="spring", color="auto"):
    """The whole antenna: stem and top. "none" leaves the head bare."""
    if style == "none": return ""
    col = ANT_COLORS.get(color, col)                       # "auto" keeps the colour that shows his mood
    line = lambda d: '<path d="%s" stroke="#8d9bad" stroke-width="4" fill="none" stroke-linejoin="round" stroke-linecap="round"/>' % d
    if stem == "twin":
        top = _top(style, col)
        return "".join(line("M%d 138 Q%d 112 %d 90" % (135 + k * 30, 135 + k * 44, 135 + k * 48)) + '<g transform="translate(%d 0)">%s</g>' % (k * 48, top) for k in (-1, 1))
    return line(STEMS.get(stem, STEMS["spring"])) + _top(style, col)

def _top(style, col):
    s = 'stroke="#222" stroke-opacity=".25" stroke-width="2"'
    if style == "heart": return '<path d="M135 97 C108 80 113 59 127 59 C132 59 135 64 135 67 C135 64 138 59 143 59 C157 59 162 80 135 97Z" fill="%s" %s/>' % (col, s)
    if style == "star":
        pts = " ".join("%.1f,%.1f" % (135 + math.cos(i * math.pi / 5 - math.pi / 2) * (15 if i % 2 == 0 else 7), 80 + math.sin(i * math.pi / 5 - math.pi / 2) * (15 if i % 2 == 0 else 7)) for i in range(10))
        return '<polygon points="%s" fill="%s" %s stroke-linejoin="round"/>' % (pts, col, s)
    if style == "flower": return _flower(135, 80, 8.5, col, "#fff6bf")
    if style == "bulb": return '<circle cx="135" cy="77" r="12" fill="%s" %s/><rect x="128" y="87" width="14" height="8" rx="2" fill="#9aa3b5" stroke="#222" stroke-opacity=".25" stroke-width="2"/><circle cx="131" cy="73" r="3" fill="#fff" opacity=".7"/>' % (col, s)
    if style == "ring": return '<circle cx="135" cy="79" r="11" fill="none" stroke="%s" stroke-width="7"/>' % col
    if style == "bolt": return '<polygon points="141,56 122,84 133,84 126,104 149,74 137,74" fill="%s" %s stroke-linejoin="round"/>' % (col, s)
    if style == "moon": return '<path d="M142 64 C118 62 112 96 140 98 C126 90 126 72 142 64Z" fill="%s" %s stroke-linejoin="round"/>' % (col, s)
    return '<circle cx="135" cy="82" r="10" fill="%s" %s/>' % (col, s)

def goggles():
    """Swimming goggles pushed up on the forehead: he dresses for every sport at once."""
    return ('<path d="M64 170 Q135 148 206 170" stroke="#1d1d24" stroke-width="6" fill="none"/>'
            + "".join('<ellipse cx="%d" cy="156" rx="19" ry="13" fill="#59e0c8" fill-opacity=".85" stroke="#12806f" stroke-width="4"/><path d="M%d 151 l8 -3" stroke="#fff" stroke-width="3" stroke-linecap="round"/>' % (x, x - 10) for x in (110, 160))
            + '<path d="M129 155 H141" stroke="#12806f" stroke-width="4"/>')

def cheeks(style):
    if style == "blush": return '<ellipse cx="94" cy="226" rx="10" ry="5.5" fill="#ff7aa0" opacity=".8"/><ellipse cx="176" cy="226" rx="10" ry="5.5" fill="#ff7aa0" opacity=".8"/>'
    if style == "hearts":
        h = lambda x, y: '<path d="M%d %d C%d %d %d %d %d %d C%d %d %d %d %d %d Z" fill="#ff7aa0"/>' % (x, y + 6, x - 9, y - 1, x - 5, y - 8, x, y - 3, x + 5, y - 8, x + 9, y - 1, x, y + 6)
        return h(94, 226) + h(176, 226)
    if style == "freckles":
        return "".join('<circle cx="%d" cy="%d" r="1.8" fill="#ffb27a" opacity=".9"/>' % (x, y) for x, y in ((88, 224), (96, 229), (101, 222), (169, 222), (174, 229), (182, 224)))
    if style == "sparkle":
        s = lambda x, y: '<path d="M%d %d L%d %d L%d %d L%d %d L%d %d L%d %d L%d %d L%d %d Z" fill="#fff6bf"/>' % (x, y - 8, x + 2, y - 2, x + 8, y, x + 2, y + 2, x, y + 8, x - 2, y + 2, x - 8, y, x - 2, y - 2)
        return s(92, 224) + s(178, 224)
    return ""

def extra(e, dx=0):
    if e == "coach":      # a huge mustache and the whistle he never stops blowing
        return ('<g transform="translate(%d 0)"><path d="M135 213 C127 204 112 205 106 214 C100 221 93 219 91 212 C90 228 106 232 118 225 C126 221 132 218 135 219 C138 218 144 221 152 225 C164 232 180 228 179 212 C177 219 170 221 164 214 C158 205 143 204 135 213Z" fill="#3a2418" stroke="#f4e3d3" stroke-width="1.8" stroke-linejoin="round"/></g>' % dx +
                '<path d="M104 270 Q112 312 148 318 M166 270 Q166 296 156 312" stroke="#1d1d24" stroke-width="3" fill="none"/>'
                '<path d="M146 310 H172 V320 H166 Q166 334 154 334 Q142 334 142 322 Q142 312 146 310Z" fill="#c9d2e3" stroke="#5d687d" stroke-width="2.5" stroke-linejoin="round"/><circle cx="154" cy="322" r="4" fill="#5d687d"/>')
    if e == "bandage":    # a plaster on the forehead from the last match
        return ('<g transform="rotate(-24 196 236)"><rect x="180" y="229" width="32" height="13" rx="6" fill="#f5d2a8" stroke="#b9895a" stroke-width="2"/><rect x="190" y="229" width="12" height="13" fill="#e8bd8c"/></g>')
    if e == "headphones":
        return ('<path d="M60 196 Q58 118 135 118 Q212 118 210 196" fill="none" stroke="#ff7aa0" stroke-width="9" stroke-linecap="round"/><path d="M60 196 Q58 118 135 118 Q212 118 210 196" fill="none" stroke="#c94c78" stroke-width="2" stroke-linecap="round" stroke-opacity=".5"/>'
                '<rect x="42" y="176" width="22" height="48" rx="10" fill="#ff7aa0" stroke="#c94c78" stroke-width="3"/><rect x="206" y="176" width="22" height="48" rx="10" fill="#ff7aa0" stroke="#c94c78" stroke-width="3"/>')
    if e == "pearls":
        return "".join('<circle cx="%.1f" cy="%.1f" r="5" fill="#fff" stroke="#cfd6e6" stroke-width="1.8"/>' % (135 + (i - 4) * 9.5, 276 + 11 * (1 - ((i - 4) / 4.2) ** 2)) for i in range(9))
    if e == "scarfmini":
        return '<rect x="97" y="262" width="76" height="14" rx="7" fill="#ff7aa0" stroke="#c94c78" stroke-width="2.5"/><path d="M150 274 L162 304 L148 306 L142 276" fill="#ff9fc0" stroke="#c94c78" stroke-width="2.5" stroke-linejoin="round"/>'
    return ""
