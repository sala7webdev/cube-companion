# -*- coding: utf-8 -*-
"""GitHub issues #1-#3, typed into the real request handler. On Windows the programs are really started (then closed);
elsewhere they are only recorded. Run from the project folder: python tests/test_issues.py"""
import datetime, os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT); sys.dont_write_bytecode = True
import cube_demo as d, cube_ui as ui, cube_commands as commands

tmp = tempfile.mkdtemp(); ui.TASKS_PATH = os.path.join(tmp, "tasks.json"); ui.ROUTINE_PATH = os.path.join(tmp, "routine.json")
ui.Settings.save = lambda self: None; d.sound.play = d.sound.stop = lambda *a, **k: None
bad = []
def check(name, ok, got=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  -> %r" % (got,))); ok or bad.append(name)

lines = d.Lines(os.path.join(ROOT, "lines.json"), False, "يا باشا")
app = d.App.__new__(d.App); app.world = d.World(1920, 1050, ui.Settings(), lines, 1.0, True); app.task_win = None; app.debug = False
app.tasks = ui.Tasks(); app.tasks.items = []; app.tasks.save = lambda: None
calendar = []; ui.add_to_calendar = lambda item, holidays=None: calendar.append(item["text"]) if ui.MEETING.search(item["text"]) else None      # never open a real browser from a test

# 1: «بكرة» right after «ذكرني», and «بعد» (the same rule used to cut its first letter)
tomorrow = (datetime.date.today() + datetime.timedelta(days=1))
for typed, name in (("ذكرني بكرة الساعة 10 اجيب العيش", "اجيب العيش"), ("فكرني بكره الساعه 9 ص اكلم احمد", "اكلم احمد")):
    app.run_command(typed); t = app.tasks.items[-1]
    check(typed, t["text"] == name and datetime.datetime.fromtimestamp(t.get("due", 0)).date() == tomorrow, t)
app.run_command("فكرني بعد 20 دقيقة اشرب مية"); t = app.tasks.items[-1]
check("reminder after 20 minutes", t["text"] == "اشرب مية" and t.get("due"), t)
app.run_command("فكرني بالاجتماع الساعة 11 ص"); check("a meeting task goes to the calendar", calendar == ["الاجتماع"], calendar); check("«بالاجتماع» still loses its «ب»", app.tasks.items[-1]["text"] == "الاجتماع", app.tasks.items[-1])

# 2: the menu's own words end the focus session
for typed in ("إنهاء التركيز", "إلغاء التركيز", "خلاص التركيز", "كفاية تركيز", "وقف التركيز"):
    app.run_command("ركز 25 دقيقة"); was = app.world.brain.in_focus(); app.run_command(typed)
    check(typed, was and not app.world.brain.in_focus())

# 3: built-in apps open on this system
real, started = subprocess.Popen, []
def popen(args, **how):
    p = real(args, **how) if os.name == "nt" else None
    started.append((args[0], p)); return p
d.subprocess.Popen = popen
if os.name != "nt": d.shutil.which = lambda name: name
for typed, win, other in (("افتح الحاسبة", "calc", "gnome-calculator"), ("افتح نوت باد", "notepad", "gnome-text-editor"),
                          ("افتح الملفات", "explorer", "nautilus"), ("افتح التيرمنال", ("wt", "powershell", "cmd"), "gnome-terminal")):
    n = len(started); app.run_command(typed)
    exe = os.path.splitext(os.path.basename(started[-1][0]))[0].lower() if len(started) > n else None
    check("%s starts %s" % (typed, exe), exe is not None and (exe in (win if os.name == "nt" else other)), exe)
for _exe, p in started:
    if p and p.poll() is None: p.kill()
print("FAILED:", bad or "nothing"); sys.exit(1 if bad else 0)
