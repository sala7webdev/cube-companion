# -*- coding: utf-8 -*-
"""Flat vector pictures of fruits, animals and pets for the memory game (drawn with cairo in a 100x100 box)."""
import math
INK = (.16, .17, .22)

def _fs(cr, col, lw=2.6, stroke=True):
    cr.set_source_rgb(*col)
    if stroke: cr.fill_preserve(); cr.set_source_rgb(*INK); cr.set_line_width(lw); cr.set_line_join(1); cr.set_line_cap(1); cr.stroke()
    else: cr.fill()
def ell(cr, cx, cy, rx, ry, col, lw=2.6, stroke=True, rot=0):
    cr.save(); cr.translate(cx, cy); cr.rotate(rot); cr.scale(rx, ry); cr.arc(0, 0, 1, 0, math.tau); cr.restore(); _fs(cr, col, lw, stroke)
def poly(cr, pts, col, lw=2.6, stroke=True):
    cr.move_to(*pts[0]); [cr.line_to(*p) for p in pts[1:]]; cr.close_path(); _fs(cr, col, lw, stroke)
def line(cr, pts, col=INK, lw=2.6):
    cr.move_to(*pts[0]); [cr.line_to(*p) for p in pts[1:]]; cr.set_source_rgb(*col); cr.set_line_width(lw); cr.set_line_cap(1); cr.stroke()
def eye(cr, x, y, r=3.2): ell(cr, x, y, r, r, INK, stroke=False)

def apple(cr):
    cr.move_to(50, 30); cr.curve_to(30, 14, 8, 34, 14, 60); cr.curve_to(20, 86, 40, 92, 50, 86); cr.curve_to(60, 92, 80, 86, 86, 60); cr.curve_to(92, 34, 70, 14, 50, 30); cr.close_path(); _fs(cr, (.9, .22, .2))
    ell(cr, 30, 48, 6, 10, (1, 1, 1), stroke=False, rot=.5); cr.set_source_rgba(1, 1, 1, .4); cr.fill()
    line(cr, [(50, 30), (54, 12)], (.4, .25, .12), 4); cr.move_to(54, 20); cr.curve_to(60, 6, 80, 8, 82, 14); cr.curve_to(76, 26, 60, 26, 54, 20); _fs(cr, (.3, .7, .3))
def banana(cr):
    cr.move_to(24, 24); cr.curve_to(22, 70, 60, 94, 90, 62); cr.curve_to(92, 56, 86, 54, 82, 58); cr.curve_to(60, 76, 40, 62, 40, 22); cr.close_path(); _fs(cr, (1, .84, .2))
    cr.move_to(24, 24); cr.line_to(40, 22); cr.line_to(38, 12); cr.line_to(26, 12); cr.close_path(); _fs(cr, (.45, .33, .15))
    line(cr, [(34, 30), (40, 56), (60, 72)], (.85, .66, .1), 2)
def orange(cr):
    ell(cr, 50, 56, 36, 34, (1, .6, .1)); ell(cr, 36, 42, 8, 5, (1, 1, 1), stroke=False, rot=-.6); cr.set_source_rgba(1, 1, 1, .4); cr.fill()
    for x, y in ((40, 62), (60, 58), (52, 74), (68, 72), (34, 76), (50, 50)): ell(cr, x, y, 1.6, 1.6, (.85, .45, .05), stroke=False)
    line(cr, [(50, 22), (50, 14)], (.4, .25, .12), 4); cr.move_to(52, 20); cr.curve_to(60, 6, 78, 8, 80, 14); cr.curve_to(72, 26, 58, 26, 52, 20); _fs(cr, (.3, .7, .3))
def strawberry(cr):
    cr.move_to(50, 90); cr.curve_to(12, 66, 14, 30, 50, 34); cr.curve_to(86, 30, 88, 66, 50, 90); cr.close_path(); _fs(cr, (.9, .15, .25))
    for x, y in ((38, 46), (52, 46), (64, 52), (30, 58), (44, 60), (58, 64), (70, 62), (40, 74), (54, 76), (48, 86)): ell(cr, x, y, 1.9, 2.8, (1, .9, .4), stroke=False)
    pts = [(50, 30), (60, 18), (62, 32), (78, 28), (66, 40), (34, 40), (22, 28), (38, 32), (40, 18)]
    poly(cr, pts, (.3, .7, .3)); line(cr, [(50, 32), (50, 12)], (.4, .25, .12), 4)
def watermelon(cr):
    cr.new_path(); cr.arc(50, 28, 44, 0, math.pi); cr.close_path(); _fs(cr, (.2, .6, .25))
    cr.arc(50, 28, 38, 0, math.pi); cr.close_path(); cr.set_source_rgb(.95, .98, .9); cr.fill()
    cr.arc(50, 28, 34, 0, math.pi); cr.close_path(); cr.set_source_rgb(.93, .2, .25); cr.fill()
    for x, y in ((34, 42), (50, 50), (66, 42), (42, 60), (58, 62), (50, 36), (30, 34), (70, 34)): ell(cr, x, y, 2.6, 4, INK, stroke=False, rot=.3)
    line(cr, [(6, 28), (94, 28)], INK, 2.6)
def grapes(cr):
    for x, y in ((32, 40), (50, 38), (68, 40), (40, 56), (60, 56), (30, 54), (70, 54), (50, 72), (50, 54)):
        ell(cr, x, y, 12, 12, (.5, .25, .65)); ell(cr, x - 4, y - 4, 3, 2.4, (1, 1, 1), stroke=False)
    line(cr, [(50, 28), (52, 12)], (.4, .25, .12), 4); cr.move_to(52, 18); cr.curve_to(60, 4, 82, 6, 84, 14); cr.curve_to(76, 28, 60, 26, 52, 18); _fs(cr, (.3, .7, .3))
def cat(cr):
    poly(cr, [(18, 44), (20, 12), (44, 28)], (.93, .62, .3)); poly(cr, [(82, 44), (80, 12), (56, 28)], (.93, .62, .3))
    poly(cr, [(24, 36), (25, 20), (38, 29)], (1, .7, .75), stroke=False); poly(cr, [(76, 36), (75, 20), (62, 29)], (1, .7, .75), stroke=False)
    ell(cr, 50, 58, 34, 30, (.93, .62, .3))
    for dx in (-1, 1): line(cr, [(50 + dx * 8, 32), (50 + dx * 6, 40)], (.75, .4, .15), 3); line(cr, [(50 + dx * 18, 34), (50 + dx * 14, 42)], (.75, .4, .15), 3)
    for x in (36, 64): ell(cr, x, 54, 7, 6, (.6, .85, .4)); ell(cr, x, 54, 1.8, 5, INK, stroke=False)
    poly(cr, [(45, 66), (55, 66), (50, 72)], (1, .55, .6), 1.8); line(cr, [(50, 72), (50, 76)], INK, 2); cr.move_to(42, 80); cr.curve_to(46, 82, 50, 78, 50, 76); cr.curve_to(50, 78, 54, 82, 58, 80); cr.set_source_rgb(*INK); cr.set_line_width(2); cr.stroke()
    for dy in (-3, 3): line(cr, [(30, 70 + dy), (8, 66 + dy * 2)], INK, 1.6); line(cr, [(70, 70 + dy), (92, 66 + dy * 2)], INK, 1.6)
def dog(cr):
    for sx in (1, -1): ell(cr, 50 + sx * 33, 52, 11, 24, (.45, .28, .15), rot=sx * .12)
    ell(cr, 50, 54, 29, 32, (.82, .6, .36)); ell(cr, 50, 70, 17, 13, (.96, .88, .75)); ell(cr, 50, 63, 7, 5, INK, stroke=False)
    for x in (38, 62): eye(cr, x, 46, 3.4)
    for sx in (1, -1): line(cr, [(50 + sx * 14, 36), (50 + sx * 6, 40)], (.45, .28, .15), 3)
    line(cr, [(50, 68), (50, 74)], INK, 2); cr.move_to(40, 74); cr.curve_to(46, 82, 54, 82, 60, 74); cr.set_source_rgb(*INK); cr.set_line_width(2); cr.stroke()
    ell(cr, 50, 80, 5, 6, (1, .5, .55))
def fish(cr):
    poly(cr, [(74, 50), (96, 28), (92, 50), (96, 72)], (1, .55, .2)); ell(cr, 44, 50, 34, 22, (1, .55, .2))
    poly(cr, [(30, 30), (48, 16), (58, 32)], (.95, .4, .15)); poly(cr, [(40, 66), (50, 80), (58, 66)], (.95, .4, .15))
    for x in (46, 58, 70): cr.move_to(x, 36); cr.curve_to(x + 6, 44, x + 6, 56, x, 64); cr.set_source_rgb(1, 1, 1); cr.set_line_width(4.5); cr.stroke()
    ell(cr, 24, 46, 6, 6, (1, 1, 1)); eye(cr, 23, 46, 2.8)
    cr.move_to(14, 56); cr.curve_to(18, 60, 22, 60, 24, 58); cr.set_source_rgb(*INK); cr.set_line_width(2); cr.stroke()
def rabbit(cr):
    for sx in (-1, 1):
        ell(cr, 50 + sx * 13, 28, 9, 25, (.93, .93, .96), rot=sx * .1); ell(cr, 50 + sx * 13, 30, 4.2, 18, (1, .72, .78), stroke=False, rot=sx * .1)
    ell(cr, 50, 68, 27, 24, (.93, .93, .96))
    for x in (38, 62): eye(cr, x, 62, 3.4)
    poly(cr, [(46, 72), (54, 72), (50, 77)], (1, .55, .6), 1.8)
    line(cr, [(50, 77), (50, 80)], INK, 2); cr.move_to(42, 82); cr.curve_to(46, 84, 50, 80, 50, 80); cr.curve_to(50, 80, 54, 84, 58, 82); cr.set_source_rgb(*INK); cr.set_line_width(2); cr.stroke()
    poly(cr, [(46, 82), (54, 82), (54, 90), (46, 90)], (1, 1, 1), 1.6)
    for dy in (-2, 3): line(cr, [(30, 74 + dy), (10, 72 + dy * 2)], INK, 1.5); line(cr, [(70, 74 + dy), (90, 72 + dy * 2)], INK, 1.5)
def camel(cr):
    sand = (.85, .66, .38); dark = (.7, .5, .26)
    for x in (26, 38, 60, 72): poly(cr, [(x, 62), (x + 8, 62), (x + 7, 94), (x + 1, 94)], dark)
    cr.move_to(70, 50); cr.curve_to(76, 40, 76, 28, 80, 24); cr.line_to(92, 28); cr.curve_to(90, 40, 88, 48, 86, 54); cr.close_path(); _fs(cr, sand)
    ell(cr, 46, 58, 32, 17, sand); ell(cr, 44, 40, 14, 14, sand); ell(cr, 86, 25, 10, 7, sand, rot=.3); eye(cr, 86, 22, 2.2)
    line(cr, [(14, 56), (8, 74)], dark, 4); ell(cr, 8, 77, 3, 4, dark, stroke=False)
    ell(cr, 80, 17, 3, 4, sand, 2)
    line(cr, [(24, 66), (70, 66)], (.95, .85, .6), 2)
def duck(cr):
    cr.move_to(8, 74); cr.curve_to(30, 66, 70, 66, 92, 74); cr.curve_to(80, 94, 20, 94, 8, 74); cr.close_path(); cr.set_source_rgb(.3, .65, .95); cr.fill()
    ell(cr, 44, 58, 30, 22, (1, .85, .2)); ell(cr, 66, 30, 17, 17, (1, .85, .2))
    ell(cr, 44, 60, 16, 10, (.95, .72, .1), rot=.2); poly(cr, [(18, 48), (6, 40), (22, 58)], (1, .85, .2))
    cr.move_to(80, 30); cr.curve_to(96, 28, 98, 40, 82, 40); cr.curve_to(80, 36, 80, 34, 80, 30); _fs(cr, (1, .5, .1))
    eye(cr, 70, 26, 3)
    for x in (10, 36, 62): cr.move_to(x, 82); cr.curve_to(x + 6, 76, x + 14, 88, x + 22, 82); cr.set_source_rgb(1, 1, 1); cr.set_line_width(2.2); cr.stroke()

ICONS = {"تفاحة": apple, "موزة": banana, "برتقانة": orange, "فراولة": strawberry, "بطيخ": watermelon, "عنب": grapes,
         "قطة": cat, "كلب": dog, "سمكة": fish, "أرنب": rabbit, "جمل": camel, "بطة": duck}
RIM = {"تفاحة": (.9, .25, .25), "موزة": (1, .75, .15), "برتقانة": (1, .6, .1), "فراولة": (.9, .2, .35), "بطيخ": (.25, .7, .35), "عنب": (.55, .3, .7),
       "قطة": (.93, .62, .3), "كلب": (.6, .42, .25), "سمكة": (1, .55, .2), "أرنب": (.7, .7, .8), "جمل": (.8, .6, .3), "بطة": (.3, .65, .95)}
