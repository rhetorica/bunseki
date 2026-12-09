"""Voice calls and following (viewers from 0.2.4): the commands against a fake viewer, how their events read and
which wake the watch, and what the daemon's rules make of them."""

from __future__ import annotations

import pytest

from bunseki.cli import main
from bunseki.cli.common import fmt_event
from bunseki.cli.hear import wake_worthy
from bunseki.policy import Caps, Ledger, Policy, ViewerState

IN = ViewerState(logged_in=True, notifications={})
ADA = "ada0ada0-0000-4000-8000-00000000ada0"
SESSION = "5e5510a0-0000-4000-8000-000000005e55"
RINGING = {"session_id": SESSION, "session_type": "p2p", "session_name": "Ada Test", "from_id": ADA,
           "from": "Ada Test", "voice": True, "dir": "in"}


def run(cfgpath, capsys, *args) -> tuple[int, str, str]:
    code = main(["--config", str(cfgpath), *args])
    out = capsys.readouterr()
    return code, out.out, out.err


@pytest.fixture
def w(world):
    v = world.viewer
    v.extra_ops = {"IbashoAgent": ["follow", "following", "stop", "friends"],
                   "IbashoIM": ["call", "answer", "hangUp", "calls"]}
    v.calls = {"voice": True, "mic": False, "ringing": []}
    v.handlers[("LLAgent", "getGroups")] = lambda d: {"groups": []}
    v.handlers[("IbashoAgent", "friends")] = lambda d: {"friends": []}
    v.handlers[("IbashoAgent", "people")] = lambda d: {"people": [
        {"id": ADA, "display_name": "Ada Test", "username": "ada.test", "dist": 3.0, "pos": [130, 128, 22]}]}
    v.handlers[("IbashoIM", "calls")] = lambda d: v.calls
    v.handlers[("IbashoObjects", "nearby")] = lambda d: {"objects": []}
    v.handlers[("IbashoObjects", "find")] = lambda d: {"ids": []}
    world.connect()
    return world


# ---------- following ----------

def test_follow_someone_near_by_name(w, capsys):
    w.viewer.handlers[("IbashoAgent", "follow")] = lambda d: {
        "following": True, "id": d["id"], "name": "Ada Test", "distance": d["distance"], "fly": d["fly"], "dist": 3.2}
    code, out, _ = run(w.cfg.path, capsys, "follow", "Ada", "--distance", "4", "--no-fly")
    assert code == 0 and "following Ada Test (ada0ada0), 3.2 m away; keeping within 4 m, on foot" in out
    assert w.viewer.sent("IbashoAgent", "follow")[0] | {"op": 0, "reply": 0, "reqid": 0} == \
        {"id": ADA, "distance": 4.0, "fly": False, "op": 0, "reply": 0, "reqid": 0}


def test_follow_alone_says_whom_and_stop_ends_it(w, capsys):
    w.viewer.handlers[("IbashoAgent", "following")] = lambda d: {
        "following": True, "id": ADA, "name": "Ada Test", "distance": 2.5, "fly": True, "state": "lost", "secs": 9}
    assert "following Ada Test (ada0ada0), out of view; keeping within 2.5 m (lost)" in run(
        w.cfg.path, capsys, "follow")[1]
    w.viewer.handlers[("IbashoAgent", "stop")] = lambda d: {
        "was_moving": False, "was_following": True, "pos": [1, 2, 3], "heading": 90}
    assert "stopped following; at [1, 2, 3]" in run(w.cfg.path, capsys, "follow", "--stop")[1]


def test_follow_someone_out_of_view_says_so(w, capsys):
    w.viewer.handlers[("IbashoAgent", "follow")] = lambda d: {"error": "not in view (not here, or too far to see)"}
    code, _, err = run(w.cfg.path, capsys, "follow", ADA)
    assert code == 1 and "isn't in view" in err and "`people`" in err


def test_an_older_viewer_has_no_follow_or_calls(world_connected, capsys):
    for cmd in (["follow", "Ada"], ["call", "Ada"], ["answer"], ["hangup"]):
        code, _, err = run(world_connected.cfg.path, capsys, *cmd)
        assert code == 1 and "needs Ibasho viewer 0.2.4 or later" in err


# ---------- calls ----------

def test_call_alone_shows_the_call_im_in_and_whats_ringing(w, capsys):
    assert "not in a call (nearby voice)" in run(w.cfg.path, capsys, "call")[1]
    w.viewer.calls = {"voice": True, "mic": True, "ringing": [dict(RINGING, secs=12.0)],
                      "current": {"session_id": SESSION, "session_type": "group", "session_name": "Builders",
                                  "state": "connected", "dir": "out"}}
    out = run(w.cfg.path, capsys, "call")[1]
    assert "call[group 'Builders' s:5e5510a0] connected" in out
    assert "ringing: Ada Test (ada0ada0) is calling" in out and "(12 s ago)" in out
    assert "the microphone is open" in out
    w.viewer.calls = {"voice": False, "mic": False, "ringing": []}
    assert "voice chat is off in the viewer" in run(w.cfg.path, capsys, "call")[1]


def test_answer_takes_the_one_ringing_call_or_declines_it(w, capsys):
    code, _, err = run(w.cfg.path, capsys, "answer")
    assert code == 1 and "no call is ringing" in err
    w.viewer.calls = {"voice": True, "mic": False, "ringing": [dict(RINGING, secs=3.0)]}
    w.viewer.handlers[("IbashoIM", "answer")] = lambda d: {"session_id": d["session_id"], "accepted": d["accept"]}
    assert "answered Ada Test (ada0ada0)'s call s:5e5510a0" in run(w.cfg.path, capsys, "answer")[1]
    assert "declined the call from Ada Test" in run(w.cfg.path, capsys, "answer", "ada", "--decline")[1]
    assert [(a["session_id"], a["accept"]) for a in w.viewer.sent("IbashoIM", "answer")] == \
        [(SESSION, True), (SESSION, False)]


def test_answer_asks_which_when_two_ring(w, capsys):
    other = dict(RINGING, session_id="77777777-0000-4000-8000-000000000077", session_type="conference",
                 session_name="Friends", secs=1.0)
    w.viewer.calls = {"voice": True, "mic": False, "ringing": [dict(RINGING, secs=3.0), other]}
    code, _, err = run(w.cfg.path, capsys, "answer")
    assert code == 1 and "more than one call is ringing" in err and "s:77777777" in err
    w.viewer.handlers[("IbashoIM", "answer")] = lambda d: {"session_id": d["session_id"], "accepted": True}
    assert run(w.cfg.path, capsys, "answer", "s:7777")[0] == 0
    assert w.viewer.sent("IbashoIM", "answer")[0]["session_id"] == other["session_id"]


def test_calling_someone_says_whether_it_started(w, capsys):
    def start(d):
        w.viewer.emit("IbashoEvents", {"event": "call", "state": "calling", "session_id": SESSION,
                                       "session_type": "p2p", "session_name": "Ada Test", "dir": "out"})
        return {"session_id": SESSION}
    w.viewer.handlers[("IbashoIM", "call")] = start
    code, out, _ = run(w.cfg.path, capsys, "call", "Ada")
    assert code == 0 and "calling avatar 'Someone' s:5e5510a0" in out and "My microphone is off" in out
    assert w.viewer.sent("IbashoIM", "call")[0]["to"] == ADA

    def fails(d):
        for state, extra in (("calling", {}), ("ended", {"reason": "failed"})):
            w.viewer.emit("IbashoEvents", {"event": "call", "state": state, "session_id": SESSION,
                                           "session_type": "p2p", "session_name": "Ada Test", "dir": "out", **extra})
        return {"session_id": SESSION}
    w.viewer.handlers[("IbashoIM", "call")] = fails
    code, _, err = run(w.cfg.path, capsys, "call", "Ada")
    assert code == 1 and "didn't start (failed)" in err


def test_calling_with_voice_off_says_whose_it_is_to_turn_on(w, capsys):
    w.viewer.handlers[("IbashoIM", "call")] = lambda d: {"error": "voice chat is off"}
    code, _, err = run(w.cfg.path, capsys, "call", "Ada")
    assert code == 1 and "the person running Bunseki turns it on" in err


def test_hangup(w, capsys):
    w.viewer.handlers[("IbashoIM", "hangUp")] = lambda d: {"session_id": SESSION, "was_in_call": True}
    assert "left the call s:5e5510a0" in run(w.cfg.path, capsys, "hangup")[1]


def test_answering_says_so_when_the_viewers_microphone_is_open(w, capsys):
    w.viewer.calls = {"voice": True, "mic": True, "ringing": [dict(RINGING, secs=3.0)]}
    w.viewer.handlers[("IbashoIM", "answer")] = lambda d: {"session_id": d["session_id"], "accepted": True}
    out = run(w.cfg.path, capsys, "answer")[1]
    assert "microphone is open" in out and "My microphone is off" not in out


# ---------- the events ----------

def ev(kind, **data):
    return {"kind": kind, "seq": 1, "t": 0, "data": data}


def test_call_events_read_plainly_and_wake_when_they_should():
    ringing = ev("call", state="ringing", **RINGING)
    assert fmt_event(None, ringing) == ("call[p2p s:5e5510a0] ringing: Ada Test (ada0ada0) is calling; `answer` "
                                        "takes it, `answer --decline` doesn't")
    group = ev("call", state="ringing", **dict(RINGING, session_type="group", session_name="Builders"))
    assert "call[group 'Builders' s:5e5510a0] ringing: Ada Test (ada0ada0) started a voice call" in fmt_event(None, group)
    missed = ev("call", state="ended", reason="missed", **RINGING)
    assert fmt_event(None, missed) == "call[p2p s:5e5510a0] ended (missed: it rang out and was declined)"
    mine = ev("call", state="ended", reason="hung up", mine=True, session_id=SESSION, session_type="p2p")
    assert fmt_event(None, mine) == "call[p2p s:5e5510a0] ended (hung up, by me)"
    calling = ev("call", state="calling", session_id=SESSION, session_type="p2p", session_name="Ada", dir="out")
    assert wake_worthy(ringing, None) and wake_worthy(group, None) and wake_worthy(missed, None)
    assert wake_worthy(ev("call", state="connected", session_id=SESSION), None)
    assert not wake_worthy(mine, None) and not wake_worthy(calling, None)


def test_follow_events_read_plainly_and_wake_when_they_should():
    lost = ev("follow", state="lost", id=ADA, name="Ada Test", looking_for=120, secs=30)
    assert fmt_event(None, lost).startswith("follow: Ada Test (ada0ada0) is out of view")
    stuck = ev("follow", state="ended", reason="stuck", id=ADA, name="Ada Test", secs=41.0, dist=14.2,
               pos=[10.04, 20.0, 30.0])
    assert fmt_event(None, stuck) == "follow ended (stuck) after 41s: Ada Test (ada0ada0), 14 m away at [10.0, 20.0, 30.0]"
    assert wake_worthy(lost, None) and wake_worthy(stuck, None)
    assert wake_worthy(ev("follow", state="ended", reason="lost", id=ADA), None)
    for quiet in (ev("follow", state="found", id=ADA), ev("follow", state="ended", reason="stop", id=ADA),
                  ev("follow", state="ended", reason="replaced", id=ADA), ev("follow", state="ended", reason="sat", id=ADA)):
        assert not wake_worthy(quiet, None)


def test_the_daemon_files_call_and_follow_events_under_their_own_kinds(w):
    w.emit("IbashoEvents", {"event": "call", "state": "ringing", **RINGING})
    w.emit("IbashoEvents", {"event": "follow", "state": "lost", "id": ADA})
    w.until(lambda: len(w.api.events(0, kinds=["call", "follow"])) == 2)


# ---------- the rules ----------

def test_calls_and_follow_pass_and_starting_a_call_counts_as_a_message(tmp_path):
    p = Policy(Caps(messages_per_day=2), Ledger(tmp_path / "ledger.json"))
    for pump, op in (("IbashoAgent", "follow"), ("IbashoAgent", "following"), ("IbashoIM", "answer"),
                     ("IbashoIM", "hangUp"), ("IbashoIM", "calls")):
        v = p.check(pump, {"op": op}, IN)
        assert v.ok and v.messages == 0, (pump, op)
    v = p.check("IbashoIM", {"op": "call", "to": ADA}, IN)
    assert v.ok and v.messages == 1
    p.sent(v)
    p.sent(p.check("IbashoIM", {"op": "call", "to": ADA}, IN))
    v = p.check("IbashoIM", {"op": "call", "to": ADA}, IN)
    assert not v.ok and v.status == 429 and v.rule == "messages"
    # the microphone isn't the agent's to open
    assert not p.check("LLViewerControl", {"op": "set", "key": "IbashoCallMic", "value": True}, IN).ok
