# -*- coding: utf-8 -*-
"""Renders one picture per ride / fall gadget for the landing page and prints the HTML cards."""
import os, sys, json, io, cairo, gi
gi.require_version("Rsvg", "2.0")
from gi.repository import Rsvg
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); os.chdir(os.path.dirname(HERE))
import cube_art as A, cube_props as P, cube_demo as D
sp = D.Sprites(); cats = {c["id"]: c["lines"] for c in json.load(open("lines.json", encoding="utf-8"))["categories"]}
def quote(cat):
    ok = [l for l in cats[cat] if "{" not in l]; return ok[0] if ok else cats[cat][0]
def shot(name, pose, props, leg):
    h = sp.get("w", "happy", 0, pose, props, leg); S = cairo.ImageSurface(cairo.FORMAT_ARGB32, A.VBW * 2, A.VBH * 2); cr = cairo.Context(S); cr.scale(2, 2)
    r = Rsvg.Rectangle(); r.x = r.y = 0; r.width = A.VBW; r.height = A.VBH; h.render_document(cr, r)
    buf = io.BytesIO(); S.write_to_png(buf); im = Image.open(io.BytesIO(buf.getvalue())).convert("RGBA")
    bb = im.getbbox(); im = im.crop((max(0, bb[0] - 14), max(0, bb[1] - 14), min(im.width, bb[2] + 14), min(im.height, bb[3] + 14)))
    sc = 300 / im.height; im = im.resize((int(im.width * sc), 300), Image.LANCZOS)
    c = Image.new("RGBA", (300, 300), (0, 0, 0, 0)); c.paste(im, ((300 - im.width) // 2, 0), im)
    c.save(os.path.join(HERE, "img", name + ".webp"), "WEBP", quality=90, method=6)
RIDE_LEG = {"skate": "crouch", "chair": "dangleA", "scooter": "tapA", "carpet": "stand"}
rides = []
for r in P.RIDES:
    shot("mv-ride-" + r, "idle", ("ride", r, 1, 2), RIDE_LEG.get(r)); rides.append((r, P.RIDES[r]["ar"], quote("ride_" + r)))
FALLS = [("plain", "من غير حاجة", "fall_plummet", "flailA", None), ("parachute", "باراشوت", "fall_parachute", "dangleA", ("para", 1.0)), ("umbrella", "شمسية", "fall_umbrella", "dangleA", ("umb", 1)),
         ("helicopter", "هليكوبتر", "fall_propeller", "dangleA", ("g", "helicopter", 1, 0)), ("rocket", "صاروخ", "fall_jetpack", "tuck", ("g", "rocket", 1, 0)), ("balloons", "بالونات", "fall_balloons", "dangleA", ("g", "balloons", 1, 0)),
         ("cape", "عباية سوبر", "fall_cape", "stand", ("g", "cape", 1, 0)), ("spring", "نطّاطة", "fall_spring", "jump", ("g", "spring", 0, .5)), ("glider", "طيّارة شراعية", "fall_glider", "tuck", ("g", "glider", 1, 0)),
         ("ufo", "طبق طائر", "fall_ufo", "dangleA", ("g", "ufo", 1, 0)), ("bubble", "فقاعة", "fall_bubble", "dangleA", ("g", "bubble", 1, 0)), ("wings", "أجنحة", "fall_wings", "tuck", ("g", "wings", 1, 0))]
falls = []
for g, ar, cat, leg, props in FALLS:
    shot("mv-fall-" + g, "up", props, leg); falls.append((g, ar, quote(cat)))
card = lambda k, n, ar, q: '<div class="mv"><img loading="lazy" src="img/mv-%s-%s.webp" alt="كيوب %s" width="300" height="300"><b>%s</b><q>%s</q></div>' % (k, n, ar, ar, q)
html = "\n".join("      " + card("ride", n, ar, q) for n, ar, q in rides), "\n".join("      " + card("fall", n, ar, q) for n, ar, q in falls)
json.dump(html, open("/tmp/claude-1000/s/129205275020/scratchpad/mv_html.json", "w"), ensure_ascii=False); print(len(rides), len(falls))
