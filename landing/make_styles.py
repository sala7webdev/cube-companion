# -*- coding: utf-8 -*-
"""Draws the landing page's logo, tab icon and the hero's looks from the real app art."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
import cube_art as art, cube_family as family
import gi; gi.require_version("Rsvg", "2.0")
from gi.repository import Rsvg
import cairo
OUT = os.path.join(HERE, "img")

# name -> (style, mood, face, pose)
LOOKS = {
    "classic": (dict(), "w", "happy", "wave"),
    "girl":    (dict(color="pink", shape="soft", clothes="dress", hat="bow", cheeks="blush", antenna="heart"), "w", "joy", "up"),
    "captain": (dict(family.OUTFITS["captain"], color="sky"), "w", "happy", "hips"),
    "sporty":  (dict(family.OUTFITS["sporty"], color="peach", shape="round"), "w", "joy", "up"),
    "boss":    (dict(color="white", hat="fez", clothes="tie", glasses="round"), "w", "happy", "idle"),
    "chill":   (dict(color="mint", shape="round", clothes="hoodie", extra="headphones", cheeks="freckles"), "w", "happy", "idle"),
    "hero":    (dict(color="lavender", clothes="cape", hat="crown", antenna="star"), "w", "joy", "hips"),
}
base, white = dict(art.STYLE), art.HEAD["w"]
for name, (style, mood, kind, pose) in LOOKS.items():
    art.STYLE.clear(); art.STYLE.update(base); art.STYLE.update(style); art.HEAD["w"] = art.COLORS[art.STYLE["color"]]
    s = art.svg(mood, kind, 0, pose)
    s = s.replace('width="%d" height="%d" viewBox="%d %d %d %d"' % (art.VBW, art.VBH, art.VBX, art.VBY, art.VBW, art.VBH), 'width="468" height="704" viewBox="18 40 234 352"', 1)
    open(os.path.join(OUT, "style-%s.svg" % name), "w", encoding="utf-8").write(s)
art.STYLE.clear(); art.STYLE.update(base); art.HEAD["w"] = white

# the face: head, ears, antenna and the screen with his eyes
FACE = ('<svg xmlns="http://www.w3.org/2000/svg" width="180" height="180" viewBox="39 77 192 192">'
        '<path d="M135 138 V106" stroke="#8d9bad" stroke-width="9" stroke-linecap="round"/><circle cx="135" cy="96" r="17" fill="#ff6b6b" stroke="#c43b3b" stroke-width="4"/>'
        '<g fill="#f6f9fc" stroke="#8a97ab" stroke-width="5"><rect x="44" y="176" width="24" height="46" rx="10"/><rect x="202" y="176" width="24" height="46" rx="10"/><rect x="58" y="128" width="154" height="138" rx="42"/></g>'
        '<rect x="74" y="150" width="122" height="96" rx="38" fill="#16303a"/>'
        '<ellipse cx="108" cy="188" rx="13" ry="17" fill="#5ff0ff"/><ellipse cx="162" cy="188" rx="13" ry="17" fill="#5ff0ff"/><circle cx="113" cy="181" r="4" fill="#fff"/><circle cx="167" cy="181" r="4" fill="#fff"/>'
        '<path d="M119 220 Q135 234 151 220" stroke="#5ff0ff" stroke-width="7" fill="none" stroke-linecap="round"/></svg>')
open(os.path.join(OUT, "logo.svg"), "w", encoding="utf-8").write(FACE)
surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 180, 180); r = Rsvg.Rectangle(); r.x = r.y = 0; r.width = r.height = 180
Rsvg.Handle.new_from_data(FACE.encode()).render_document(cairo.Context(surf), r); surf.write_to_png(os.path.join(OUT, "favicon.png"))
print("done", list(LOOKS))
