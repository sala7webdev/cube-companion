# -*- coding: utf-8 -*-
"""Records the short samples that play when a family game picture is hovered, from the real app code (offscreen)."""
import os, sys, random, tempfile, argparse
os.environ["GDK_BACKEND"] = "x11"; os.environ["HOME"] = tempfile.mkdtemp()      # no personal settings or tasks
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE)); os.chdir(os.path.dirname(HERE)); sys.argv = [sys.argv[0]]
import gi; gi.require_version("Gtk", "3.0")
import cairo
from PIL import Image
import cube_demo as D

W, H, FPS = 540, 370, 15
app = D.App(argparse.Namespace(scale=0, female=False, name="", fast=1.0, seconds=0, no_reminders=True, debug=False))
app.cfg.save = lambda: None; app.cfg.update(style_color="white", cube_name="Cube", cube_female=False, sleep_on=False) if "sleep_on" in app.cfg else app.cfg.update(style_color="white", cube_name="Cube", cube_female=False)

def record(gid, keys, seconds, skip=0.0):
    random.seed(7)
    world = D.World(W, H, app.cfg, app.world.lines, reminders=False)
    for k in ("big", "small"): world.family.call(k)
    cubes = [world.cube] + list(world.family.members.values())
    for _ in range(90): world.update(1 / 30)
    for c in cubes: c.bubble = None
    why = world.family.start(gid, keys)
    assert why is None, why
    for k in ("big", "small"):
        if k not in keys: world.family.members[k].mode = "hidden"; del world.family.members[k]
    if "main" not in keys: world.cube.mode = "hidden"
    m = world.family.match
    for _ in range(600):
        if m.phase == "play": break
        world.update(1 / 30)
    for _ in range(int(skip * 30)): world.update(1 / 30)
    frames = []
    for n in range(int(seconds * FPS)):
        for _ in range(30 // FPS): world.update(1 / 30)
        S = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); cr = cairo.Context(S)
        g = cairo.LinearGradient(0, 0, 0, H); g.add_color_stop_rgb(0, .082, .122, .247); g.add_color_stop_rgb(1, .188, .275, .49); cr.set_source(g); cr.paint()
        for c in cubes: c.bubble = None
        world.family.draw_back(cr)
        if "main" in keys: world.cube.draw(cr)
        else:
            for c in world.family.members.values(): c.draw(cr)
        world.family.draw_front(cr); S.flush()
        frames.append(Image.frombuffer("RGBA", (W, H), bytes(S.get_data()), "raw", "BGRA", S.get_stride(), 1).convert("RGB"))
    out = os.path.join(HERE, "img", "play-%s.webp" % gid)
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=1000 // FPS, loop=0, quality=70, method=4)
    frames[len(frames) // 2].save(os.path.join(tempfile.gettempdir(), "play-%s-mid.png" % gid))
    print(gid, len(frames), "frames", os.path.getsize(out) // 1024, "KB")

record("pingpong", ["main", "big"], 5)
record("rope", ["main", "big", "small"], 5)
record("tug", ["main", "big"], 5)
record("pillow", ["main", "big"], 5)
record("chairs", ["main", "big", "small"], 7)
