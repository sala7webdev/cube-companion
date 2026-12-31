# -*- coding: utf-8 -*-
"""X-O and quick messages between two Cubes, through a relay on this computer (see test_relay.py). Its own file and its own
accounts: the relay allows each Cube 300 requests a minute, and a test uses them up fast."""
from two_cubes import *
import two_cubes
def turn(seconds=1.0): two_cubes.turn(ali, mona, seconds)
ali, mona = Person("ali"), Person("mona"); turn()
for p in (ali, mona): p.r.switch_on()
turn()
for p in (ali, mona): p.r.set_name(p.name)
turn(); ali.r.add(mona.name); turn(); mona.g.approve(ali.name); turn(); ok(ali.r.friends.names() == [mona.name], "two friends")
# every way into a game ends in the same game on both sides, one X and one O
def fresh():
    for p in (ali, mona):
        p.g.end_game(); p.g.challenge = None; p.g.close_ask(); p.app.world.brain.call = False
    turn()
    for p in (ali, mona): p.g.news = []; p.calm()
    turn()                                          # each hears that the other is free again
    for p in (ali, mona): p.calm()
def say_yes(p):
    if p.g.ask_win: p.g.ask_win.yes.clicked()
    elif p.g.asking(): p.g.press("guest:play")
    turn()
def both(what): ok(all(p.g.match and p.g.match.playing and p.g.game_win for p in (ali, mona)) and {ali.g.match.mine, mona.g.match.mine} == {"X", "O"} and {ali.g.match.turn, mona.g.match.turn} == {"you", "them"}, "X-O: " + what)
fresh(); ali.g.play_with(mona.name); mona.g.play_with(ali.name); turn(); both("both ask at the same moment")
fresh(); ali.g.play_with(mona.name); turn(); mona.g.play_with(ali.name); turn(); both("asked, then asking back is a yes")
fresh(); mona.app.world.brain.call = True; ali.g.play_with(mona.name); turn(); say_yes(mona); both("she is in a call")
fresh(); ali.app.world.brain.call = True; ali.r.set_mode("online"); ali.g.play_with(mona.name); turn(); say_yes(mona); both("he is in a call"); ali.r.set_mode("auto")
fresh(); mona.r.set_mode("online"); turn(); mona.c.mode = "out"; mona.c.away = True; ali.g.play_with(mona.name); turn(); say_yes(mona); both("her Cube is hidden"); mona.r.set_mode("auto")
fresh(); ali.g.play_with(mona.name); turn(); say_yes(mona); ali.g.match = None; w, ali.g.game_win = ali.g.game_win, None; w.destroy(); mona.g.move(0); ali.g.play_with(mona.name); turn(); say_yes(mona); both("his Cube was restarted, he asks again")
fresh(); ali.g.play_with(mona.name); turn(); ali.g.match.asked_at -= G.ASK_SECONDS + 1; turn(); ok(ali.g.match is None and mona.g.challenge is None, "X-O: a question nobody answers ends by itself")
fresh(); ali.g.play_with(mona.name); turn(); mona.g.press("guest:noplay"); turn(); ok(ali.g.match is None and mona.g.match is None and not mona.g.asking(), "X-O: a no ends it on both")
fresh(); ali.g.play_with(mona.name); turn(); say_yes(mona)
for p, cell in ((ali, 0), (mona, 3), (ali, 1), (mona, 4), (ali, 2)): p.g.move(cell); turn(.3)
ali.g.again(); mona.g.again(); turn(); ok(not any(ali.g.match.board) and {ali.g.match.turn, mona.g.match.turn} == {"you", "them"}, "X-O: both press another round, one round starts")
# two messages in a row, and the answer comes after both were seen
fresh(); ali.g.visits.send("واحد", time.time(), mona.name); turn(); frames(mona, 4); ali.g.visits.send("اتنين", time.time(), mona.name); turn()
ok(mona.g.visits.msg.text == "واحد\nاتنين" and boxes[-1].message == "واحد\nاتنين", "the second message is on her screen before she answers"); boxes[-1].answer("شفتهم"); turn(); frames(ali, 3)
ok(ali.g.visits.reply and ali.g.visits.reply.text == "شفتهم" and not mona.g.visits.queue, "then one answer comes back"); ali.g.visits.end_reply(); fresh()
print("\nFAILED:", ", ".join(bad) or "nothing"); sys.exit(1 if bad else 0)
