# -*- coding: utf-8 -*-
"""Cube visits: the timers, the deleting of messages, and Cube himself during a visit. Opens no window."""
import os, sys, tempfile, argparse
os.environ["HOME"] = os.environ["USERPROFILE"] = tempfile.mkdtemp(); os.environ.setdefault("GDK_BACKEND", "x11")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
import cube_guests as G

bad = []
def ok(c, what):
    print("ok  " if c else "FAIL", what)
    if not c: bad.append(what)

# ---- the rules alone, with a made-up clock ------------------------------------------------
class Bench:
    def __init__(self):
        friends = G.Friends(os.path.join(tempfile.mkdtemp(), "friends.json")); friends.add("ماجد"); self.f = G.FakeFriend(friends); self.v = G.Visits(self.f); self.t = 1000.0; self.held = False; self.sent = []
        self.f.reply_to = lambda text, now, *a, **k: self.sent.append(text); self.run(0)
    def run(self, seconds, step=1.0):
        self.v.tick(self.t, self.held)
        end = self.t + seconds
        while self.t < end - 1e-9:
            self.t = min(end, self.t + step); self.v.tick(self.t, self.held)
    def visit(self):
        self.f.visit(self.t); self.run(1); return self.v.msg

b = Bench(); m = b.visit()
ok(b.v.state == "greeting", "the visitor arrives")
b.run(G.GREET_SECONDS - 3); ok(b.v.state == "greeting", "still there just before 30 seconds")
b.run(4); ok(b.v.state == "envelope" and b.v.has_envelope and m.text, "not opened: he leaves after 30 seconds, the envelope stays")
b.run(G.LIFE_SECONDS - G.GREET_SECONDS - 10, 30); ok(b.v.msg is m, "still there before 30 minutes")
b.run(20); ok(b.v.msg is None and m.text is None and not b.v.has_envelope, "not opened: gone and wiped 30 minutes after sending")

b = Bench(); m = b.visit(); words = b.v.open(b.t)
ok(words and b.v.state == "open", "a click shows the words")
b.run(G.READ_SECONDS - 10); ok(b.v.msg is m and abs(b.v.left - 10) < 1.5, "the countdown runs")
b.run(15); ok(b.v.msg is None and m.text is None, "opened, no answer: wiped after 5 minutes")

b = Bench(); m = b.visit(); b.v.open(b.t); b.run(60); before = b.v.left
for _ in range(120): b.v.typing(b.t); b.run(1)
ok(abs(b.v.left - before) < 1.5, "the countdown stands still while typing")
b.run(G.TYPING_PAUSE + 20); ok(before - b.v.left > 15, "and goes on when the typing stops")

b = Bench(); m = b.visit(); b.v.open(b.t); b.run(30); b.v.close()
ok(b.v.state == "closed" and b.v.has_envelope, "closed early: back to an envelope")
b.run(100); ok(b.v.open(b.t) == m.text and b.v.left < G.READ_SECONDS - 125, "it can be reopened, and the time kept running")
b.v.close(); b.run(G.READ_SECONDS); ok(b.v.msg is None and m.text is None and b.v.open(b.t) is None, "wiped when the time ends, even while closed")

b = Bench(); m = b.visit(); ok(not b.v.answer("x", b.t), "no answer before opening"); b.v.open(b.t)
ok(not b.v.answer("   ", b.t), "an empty answer is not sent")
ok(b.v.answer("ا" * 200, b.t) and len(b.sent[-1]) == G.MAX_TEXT, "an answer is cut to 80 letters")
ok(b.v.msg is None and m.text is None, "answering wipes the original at once")

b = Bench(); b.held = True; b.f.visit(b.t); b.run(5 * 60, 5)
ok(b.v.state == "waiting" and "arrive" not in b.v.events and b.v.has_envelope, "held during a meeting or sleep: nobody shows up, the envelope does")
ok(b.v.open(b.t) == b.v.msg.text, "and a click opens it")
b.run(2); ok(b.v.state == "open", "it stays open although still busy")
b = Bench(); b.held = True; b.f.visit(b.t); b.run(5 * 60, 5)
b.held = False; b.run(2); ok(b.v.state == "greeting", "he comes when it ends")
b = Bench(); b.held = True; b.f.visit(b.t); b.run(G.LIFE_SECONDS + 60, 30)
ok(b.v.msg is None, "the 30 minutes keep running while held")
b = Bench(); m = b.visit(); b.v.open(b.t); b.held = True; b.run(2); ok(b.v.state == "closed", "a meeting shuts an open message")

b = Bench(); first = b.visit(); b.f.friends.add("منى"); b.f.states["منى"] = "online"; b.f.visit(b.t, 0, "منى"); b.run(5)
ok(b.v.msg is first and len(b.v.queue) == 1, "one visitor at a time")
b.v.open(b.t); b.v.answer("👍", b.t); b.run(2); ok(b.v.msg is not None and b.v.msg is not first, "then the next one")

b = Bench(); ok(b.v.send("إزيك", b.t, "ماجد") and b.v.send("تاني", b.t, "ماجد"), "a second message goes without waiting for an answer")
b.run(30); ok(b.v.reply is not None and b.v.send("وكمان", b.t, "ماجد"), "and an unread reply does not block the next one")
b = Bench(); b.v.send("إزيك", b.t, "ماجد")
b.run(20); r = b.v.reply; ok(r is not None and b.v.open_reply() == r.text, "the reply comes back and opens")
b.v.end_reply(); ok(b.v.reply is None and r.text is None, "closed: the reply is wiped")
b.v.send("تاني", b.t, "ماجد"); b.run(20); r = b.v.reply; b.v.open_reply(); b.v.end_reply("تمام", b.t)
ok(r.text is None and b.sent[-1] == "تمام", "answered: the reply is wiped")

ok(G.clean("a\u202eb\x00c\n d") == "abc d", "control and direction characters are removed")
ok(G.safe_style(dict(color="mint", hat="<svg/>", image="data:...", shape="round", glasses=["x"])) == dict(color="mint", shape="round"), "only known style settings")
import inspect
src = inspect.getsource(G)
ok(not any(w in src for w in ("print(", "logging", "cube_commands", "run_command", "use_markup")), "no logs, commands or markup")

# ---- the friends list ------------------------------------------------------------------------
p = os.path.join(tempfile.mkdtemp(), "friends.json"); fr = G.Friends(p)
ok(fr.add("  منى  ") == "منى" and fr.add("منى") is None and fr.add("   ") is None, "add a friend once, never an empty name")
ok(G.Friends(p).names() == ["منى"] and G.Friends(p).style("منى") == fr.style("منى"), "the list is still there next time")
f = G.FakeFriend(fr); v = G.Visits(f); f.queue.append((0, "visit", "غريب", "هاي")); v.tick(1)
ok(v.msg is None and not v.queue, "someone not on the list never arrives")
ok(not v.send("هاي", 1, "غريب"), "and cannot be written to")
f.visit(1); v.tick(2); m = v.msg; fr.remove("منى"); v.forget("منى")
ok(m is not None and m.text is None and v.msg is None and not fr.names(), "removing a friend wipes what was waiting from them")
ok(not f.visit(3), "nobody left to visit")

# ---- invite codes ---------------------------------------------------------------------------
cp = os.path.join(tempfile.mkdtemp(), "codes.json"); codes = G.Codes(cp)
made_codes = [codes.new() for _ in range(2000)]
ok(len(set(made_codes)) == 2000 and all(G.normal_code(c) == c for c in made_codes), "2000 codes, all different")
feed = iter(made_codes[0] + "ZZZZZZZZ"); fresh = G.Codes(cp).new(pick=lambda _letters: next(feed))
ok(fresh == "ZZZZZZZZ", "a code made before is never made again, even after a restart")
ok(codes.check(made_codes[0]) == (None, "own") and codes.check("abc") == (None, "bad") and codes.check("0000-0000") == (None, "bad"), "own and malformed codes are refused")
ok(codes.check(" abcd-efg٢ ") == ("ABCDEFG2", None), "spaces, dashes, small letters and Arabic digits are fine")
codes.spend("ABCDEFG2"); ok(G.Codes(cp).check("ABCD-EFG2") == (None, "used"), "a used code is not accepted again")

# ---- Cube himself -------------------------------------------------------------------------
import cube_demo as D
D.sound.stop = lambda: None
G.ui.PopWindow.finish = lambda self: None          # no window is put on the screen
made = []
class Win:
    def __init__(self, center, title, message, on_answer, on_typing, on_closed, above=None, on_touch=None, **k):
        self.message, self.answer, self.typing, self.closed, self.above, self.touch = message, on_answer, on_typing, on_closed, above, on_touch; self.gone = False; self.left = None; made.append(self)
    def set_left(self, s): self.left = s
    def shut(self): self.gone = True
    def show_text(self, text): self.message = text
real_window = G.MessageWindow; G.MessageWindow = Win
a = argparse.Namespace(scale=0, female=False, name="", fast=1.0, seconds=0, no_reminders=False, debug=False, demo_visit=True)
app = D.App(a); clock = [5000.0]
ok(app.world.guests is None and not any(i[2] == "قايمة الأصحاب" for i in app.menu_items() if i and len(i) > 2), "without the flag nothing changes")
app.start_visits(clock=lambda: clock[0]); guests = app.world.guests; guests.source.friends.add("ماجد"); c = app.world.cube; brain = app.world.brain
def frames(seconds, dt=1 / 20):
    for _ in range(int(seconds / dt)):
        clock[0] += dt; app.world.update(dt)
def calm():
    brain.active = None; c.bubble = None
    for k in brain.due: brain.due[k] = brain.now() + 3600
calm(); frames(6); calm(); frames(2)
guests.source.visit(clock[0]); frames(3)
g = guests.cube
ok(g is not None and g not in app.world.family.members.values() and not app.world.family.members, "the visitor is not one of the brothers")
ok(g is not None and g.mode == "roam" and g.name == "ماجد" and abs(g.px - c.px) > 200, "he stands near, with his name")
surface = __import__("cairo").ImageSurface(__import__("cairo").FORMAT_ARGB32, app.W, app.H)
def paint(): app.world.render(__import__("cairo").Context(surface))
paint()
ok(made and made[-1].message == guests.visits.msg.text and made[-1].above, "the message and answer box come up without a click")
ok(guests.input_rects() and guests.rects(), "he takes clicks and gets repainted")
ok(not guests.visits.opened and made[-1].left is None, "coming up by itself does not start the 5 minutes")
made[-1].typing(); frames(1); ok(guests.visits.opened and made[-1].left is not None, "typing does")
said = guests.visits.msg; made[-1].answer(G.SHORT_ANSWERS[0]); frames(3)
ok(guests.visits.msg is None and said.text is None and guests.cube is None and made[-1].gone, "a short answer sends: window shut, message wiped, visitor gone")
# not touched: it goes to the envelope
calm(); guests.source.visit(clock[0]); frames(3); box = made[-1]; frames(G.GREET_SECONDS + 3)
ok(box.gone and guests.visits.state == "envelope" and not guests.visits.opened, "ignored for 30 seconds: the box goes, the envelope stays")
guests.visits.drop("expired"); frames(3)
calm(); guests.source.visit(clock[0]); frames(3); box = made[-1]; box.closed(); frames(3)
ok(guests.visits.msg is None and guests.envelope() is None, "the user shuts the box: message and envelope gone")
guests.visits.drop("expired"); frames(3)
# the real box has the three short answers
real_window.show_all = lambda self: None
sent = []; w = real_window((0, 0), "t", "m", sent.append, lambda: None, lambda: None, above=(500, 600, 0, 0, 1280))
ok([b.get_label() for b in w.quick] == list(G.SHORT_ANSWERS) and w.entry.get_max_length() == 80, "it has the short answers and a box to type in")
w.quick[1].clicked(); ok(sent == ["اديني ١٠ دقايق"], "a short answer button sends it"); w.shut()
# meeting
calm(); brain.meeting_until = D.time.time() + 60; guests.source.visit(clock[0]); frames(3)
ok(guests.cube is None and guests.visits.state == "waiting", "no visitor during a meeting")
brain.meeting_until = 0; calm(); frames(3); ok(guests.cube is not None, "he comes after it")
frames(G.GREET_SECONDS + 3); calm(); frames(1); paint()
ok(guests.cube is None and guests.env_rect, "he leaves; the envelope stays by Cube")
ex = guests.env_rect; ok(guests.click(ex[0] + 5, ex[1] + 5) and made[-1].message, "the envelope opens it")
guests.close_window(); frames(1); ok(guests.visits.state == "closed", "shut by the program: the envelope stays")
guests.open_message(); made[-1].closed(); frames(3); ok(guests.visits.msg is None and guests.envelope() is None, "opened and then shut by the user: no envelope left")
# our message goes out
calm(); c.mode = "roam"; c.away = False; frames(1); calm(); guests.visits.send("إزيك يا ماجد", clock[0], "ماجد"); guests.start_trip(); frames(4)
ok(c.mode == "out" and c.trip, "Cube goes off with the message")
frames(5); ok(c.mode == "out", "and stays out until there is an answer")
frames(8); ok(not c.trip and c.mode in ("pop", "roam"), "he comes back with the reply")
frames(2); ok(c.bubble and c.bubble.get("buttons") and guests.visits.reply.text not in c.bubble["text"], "the reply waits for a click")
reply = guests.visits.reply; guests.press("guest:reply"); ok(made[-1].message == reply.text, "it opens")
made[-1].closed(); ok(guests.visits.reply is None and reply.text is None, "closing the window wipes it")
# a meeting is not the user closing it
calm(); c.mode = "roam"; frames(1); calm(); guests.visits.send("هاي", clock[0], "ماجد"); guests.start_trip(); frames(20)
reply = guests.visits.reply; guests.press("guest:reply"); brain.meeting_until = D.time.time() + 60; frames(2)
ok(made[-1].gone and guests.visits.reply is reply and reply.text, "a meeting shuts a reply without deleting it")
brain.meeting_until = 0; calm(); frames(3); guests.press("guest:reply"); ok(made[-1].message == reply.text, "and it opens again after")
made[-1].closed(); ok(reply.text is None, "then closing wipes it")
# a friend who writes again before the first is answered
b = Bench(); m = b.visit(); b.v.open(b.t); more = G.Message("ماجد", "وكمان حاجة", b.t); b.f.poll = lambda now, q=[("visit", more)]: [q.pop()] if q else []; b.run(2)
ok(b.v.msg is m and m.text.endswith("\nوكمان حاجة") and b.v.state == "open" and not b.v.queue and more.text is None, "a second message joins the one being read, at once")
b = Bench(); m = b.visit(); b.run(G.GREET_SECONDS + 2); more = G.Message("ماجد", "تاني", b.t); b.f.poll = lambda now, q=[("visit", more)]: [q.pop()] if q else []; b.run(1)
ok(b.v.state == "greeting" and "تاني" in m.text, "with the first still in its envelope, he comes back with both")
b = Bench(); b.v.sent_away, b.v.sent_to = True, "ماجد"; words = [[("reply", G.Message("ماجد", "الأول", b.t))], [("visit", G.Message("ماجد", "التاني", b.t))]]; b.f.poll = lambda now: words.pop(0) if words else []; b.run(3)
ok(b.v.msg is None and b.v.reply.text == "الأول\nالتاني", "an unread answer and a later message stay in order")
calm(); guests.source.visit(clock[0]); frames(3); box = made[-1]; box.touch(); guests.visits.join(G.Message(guests.visits.msg.name, "سطر تاني", clock[0])); frames(1)
ok(made[-1] is box and box.message.endswith("سطر تاني"), "and it shows in the box that is already open"); box.closed(); frames(3)
# Windows cuts the window to what is drawn: with our Cube away, the visitor must stay in
class Cut:
    def shape_combine_region(self, region, *_): r = region.get_extents(); self.box = (r.x, r.y, r.x + r.width, r.y + r.height)
cut = Cut(); calm(); guests.source.visit(clock[0]); frames(3); g = guests.cube; c.mode = "out"; app.last_shape = None; app.clip_window(cut); x0, y0, x1, y1 = g.bbox()
ok(cut.box[0] <= x0 and cut.box[2] >= x1 and cut.box[1] <= y0, "Windows: a visitor shows while our Cube is away")
guests.visits.state = "envelope"; guests.cube = None; app.last_shape = None; app.clip_window(cut); ex, ey, _l = guests.envelope()
ok(cut.box[0] <= ex and cut.box[2] >= ex + 52, "Windows: and so does an envelope")
guests.visits.drop("expired"); guests.visits.take_events(); app.last_shape = None; app.clip_window(cut); ok(cut.box == (0, 0, 1, 1), "Windows: nothing to show, nothing in the way of clicks"); c.mode = "roam"
# a hidden Cube still shows that a message or a reply is there
for hidden_is in ("visit", "reply"):
    calm(); c.mode = "out"; c.away = True; frames(1)
    if hidden_is == "visit": guests.source.visit(clock[0])
    else:
        guests.visits.send("إزيك", clock[0], "ماجد"); frames(200)
    c.away = True; c.mode = "out"; frames(3)
    env = guests.envelope(); ok(env is not None and guests.cube is None, "hidden: an envelope for a %s, and nobody walks on" % hidden_is)
    seen = len(made)
    if hidden_is == "visit": guests.open_message()
    else: guests.open_reply()
    frames(3); ok(len(made) == seen + 1 and not made[-1].gone, "hidden: a click opens the %s and it stays open" % hidden_is)
    made[-1].closed()
    if hidden_is == "visit": guests.visits.forget("ماجد")
    frames(3)
c.away = False; c.mode = "roam"

# reminders while he is away
calm(); c.mode = "roam"; frames(1); calm(); guests.visits.send("سلام", clock[0], "ماجد"); guests.start_trip(); frames(3)
brain.due["water"] = brain.now() - 1; frames(5)
ok(not c.trip and brain.active and brain.active["kind"] == "water", "a reminder brings him home and still happens")
brain.ack(quiet=True); calm(); c.mode = "roam"; frames(14)
ok(guests.visits.reply is not None, "the reply still arrives")
# who is there
guests.visits.forget("ماجد"); calm(); c.mode = "roam"; frames(1)
for n in ("منى", "علي"): guests.source.friends.add(n)
ok([guests.source.status(n) for n in ("ماجد", "منى", "علي")] == ["online", "busy", "offline"], "online, busy and offline")
guests.open_friends(); fw = guests.friends_win
for line in fw.rows.get_children():
    there = line.name == "ماجد"
    ok(line.face.get_sensitive() == there and line.send.get_sensitive() == there, "%s: Cube and send button %s" % (line.name, "enabled" if there else "disabled"))
ok(not guests.visits.send("هاي", clock[0], "منى") and not guests.visits.send("هاي", clock[0], "علي") and not guests.source.visit(clock[0], 0, "منى"), "nothing goes to or comes from someone busy or away")
guests.source.states["منى"] = "online"; fw.get_visible = lambda: True; fw.follow()
ok([l.send.get_sensitive() for l in fw.rows.get_children()] == [True, True, False], "the list follows when a friend comes back")
fw.destroy(); guests.source.friends.remove("منى"); guests.source.friends.remove("علي")
# becoming friends: our code
guests.visits.forget("ماجد"); calm(); c.mode = "roam"; frames(1); calm()
copied = []; guests.copy = copied.append
guests.open_friends(); guests.open_invite(); w1 = guests.invite_win; w1.copy_button.clicked()
ok(guests.friends_win is None, "the invite screen takes the list's place")
w1.destroy(); ok(guests.friends_win is not None and guests.invite_win is None, "closing it brings the list back")
guests.open_invite(); w1 = guests.invite_win; copied[:] = [G.pretty_code(w1.code)]
guests.open_invite(); w2 = guests.invite_win
ok(w1.code != w2.code and copied == [G.pretty_code(w1.code)], "a new code each time, and it can be copied")
before = guests.source.friends.names(); frames(10)
who = guests.requests[:]; ok(len(who) == 1 and guests.source.friends.names() == before and guests.invite_win is None, "someone used it: they wait for a yes")
ok(c.bubble and c.bubble.get("buttons"), "Cube says so")
line = [l for l in guests.friends_win.rows.get_children() if getattr(l, "request", None)][0]
line.no.clicked(); ok(not guests.requests and guests.source.friends.names() == before, "declined: not added")
ok(not (c.bubble and c.bubble.get("buttons")), "and the request bubble goes")
guests.open_invite(); frames(10); line = [l for l in guests.friends_win.rows.get_children() if getattr(l, "request", None)][0]
name = line.request; line.yes.clicked(); ok(name in guests.source.friends.names(), "approved: added")
# their code
calm(); guests.open_code(); cw = guests.code_win
ok(guests.friends_win is None, "so does the code screen")
cw.entry.set_text("nope"); cw.go.clicked(); ok(cw.note.get_text() == G.CODE_ERRORS["bad"] and not guests.source.coming, "a wrong code says why")
n = len(guests.source.friends.names()); cw.entry.set_text("WXYZ-2345"); cw.go.clicked()
ok(not cw.go.get_sensitive() and len(guests.source.friends.names()) == n, "a good code waits for the friend's yes")
frames(5); ok(len(guests.source.friends.names()) == n + 1 and guests.code_win is None, "then they are on the list")
ok(guests.redeem("WXYZ2345") == "used", "the same code cannot be used twice")
guests.friends_win.destroy(); guests.visits.forget("ماجد")
for other in guests.source.friends.names():
    if other != "ماجد": guests.remove_friend(other)
# X-O with a friend
m = G.Match("منى"); ok(not m.play("you", 0), "no moves before the friend accepts"); m.playing = True
ok(m.play("you", 0) and not m.play("you", 1) and not m.play("them", 0) and not m.play("them", 9) and not m.play("them", "4"), "turns are kept and bad moves refused")
for who, cell in (("them", 3), ("you", 1), ("them", 4), ("you", 2)): m.play(who, cell)
ok(m.result == "you" and m.line == (0, 1, 2) and m.score["you"] == 1 and not m.play("them", 5), "three in a row wins and ends the round")
m.new_round(); ok(m.turn == "them" and not any(m.board), "the other one starts the next round")
G.FriendXO.begin = lambda self: None; G.FriendXO.get_visible = lambda self: True
calm(); c.mode = "roam"; frames(1); calm(); guests.open_friends()
line = [l for l in guests.friends_win.rows.get_children() if getattr(l, "name", None) == "ماجد"][0]
ok(line.play.get_label() == "يلا نلعب" and line.play.get_sensitive(), "a friend who is there can be asked to play")
line.play.clicked(); ok(set(guests.games_win.games) == {"xo", "domino", "chess"} and not guests.match, "the play button asks which game"); guests.games_win.games["xo"].clicked(); ok(guests.games_win is None and guests.match and guests.game_win is None, "asking waits for a yes")
frames(4); w = guests.game_win; ok(w and guests.match.playing, "accepted: the board opens")
import types
def tap(cell): w.click(None, types.SimpleNamespace(x=(cell % 3 + .5) * w.S / 3, y=(cell // 3 + .5) * w.S / 3))
tap(4); ok(guests.match.board[4] == "X", "a click places X"); frames(3); ok(guests.match.board.count("O") == 1, "the friend answers")
for _ in range(6):
    if guests.match.result: break
    tap(guests.match.board.index("")); frames(3)
ok(guests.match.result in ("you", "them", "draw") and sum(guests.match.score.values()) == 1, "a round finishes and is counted")
w.restart(); ok(not guests.match.result and guests.match.turn == "them", "another round"); frames(3); ok(guests.match.board.count("O") == 1, "the friend starts it")
brain.meeting_until = D.time.time() + 60; frames(2); board = list(guests.match.board); ok(guests.match.board == board and guests.game_win is w, "a meeting keeps the game")
brain.meeting_until = 0; calm(); frames(2)
w.destroy(); ok(guests.match is None and guests.game_win is None and not guests.source.game, "closing the board ends the game")
# the menu
labels = [i[2] for i in app.menu_items() if i and len(i) > 2]
ok("قايمة الأصحاب" in labels and not any("الزيارات" in str(i) or "صاحبك" in str(i) for i in app.menu_items()), "one friends button, no visits section")
# the friends window
win_before = guests.window; guests.open_friends(); fw = guests.friends_win
ok(not hasattr(guests, "friend_entry") and guests.invite_button.get_label() == "ادعي صاحب" and guests.code_button.get_label() == "عندي كود", "the list offers invite and enter-code")
guests.add_friend("سارة"); guests.remove_friend("سارة"); ok(guests.source.friends.names() == ["ماجد"], "add and remove")
look = guests.source.friends.style("ماجد"); guests.open_friends()
def walk(w): return [w] + [d for c in (w.get_children() if hasattr(w, "get_children") else []) for d in walk(c)]
pictures = [w for w in walk(guests.friends_win) if getattr(w, "look", None)]
ok(len(pictures) == 1 and all(pictures[0].look[k] == v for k, v in look.items()), "the list shows each friend's own Cube")
ok(all(guests.make_cube(look).sprites.style[k] == v for k, v in pictures[0].look.items()), "and the visitor looks the same")
guests.friends_win.destroy()
# nothing about a message reaches a file
everything = b""
for root, _d, files in os.walk(os.environ["HOME"]):
    for f in files: everything += open(os.path.join(root, f), "rb").read()
ok(not any(t.encode() in everything for t in ("إزيك يا ماجد", G.FakeFriend.TEXTS[0], G.FakeFriend.REPLIES[1])), "no message text in any file")
print("\nFAILED:", ", ".join(bad) or "nothing")
sys.exit(1 if bad else 0)
