"""Manual sync between the terminal and the browser version: Profile.merge + 'sync' command."""
import io
import json
from datetime import datetime, timedelta

from rich.console import Console

from gal.cli import App
from gal.profile import Profile

T0 = datetime(2026, 11, 1, 10, 0, 0)


def at(h):
    return T0 + timedelta(hours=h)


def copy(p: Profile) -> Profile:
    return Profile.from_dict(json.loads(json.dumps(p.to_dict())))


def test_roundtrip_dict():
    p = Profile()
    p.record("rank", 1.0, now=at(0))
    p.record_item("F01-E1a", 1.0, now=at(0))
    q = copy(p)
    assert q.to_dict() == p.to_dict()


def test_merge_is_idempotent_and_no_double_counting():
    p = Profile()
    for h, s in enumerate([1, 0, 1, 1]):
        p.record("rank", s, now=at(h))
    q = copy(p)
    rep = p.merge(q)
    assert p.topics["rank"].attempts == 4 and len(p.history) == 4
    assert not any(rep.values())
    p.merge(copy(p))
    assert p.topics["rank"].attempts == 4


def test_merge_keeps_work_done_on_both_devices():
    base = Profile()
    base.record("rank", 1.0, now=at(0))
    pc, phone = copy(base), copy(base)
    pc.record("rank", 1.0, now=at(1))            # terminal
    pc.record("determinant", 0.0, now=at(2))
    phone.record("rank", 0.0, now=at(3))         # browser, later
    phone.record("eigen", 1.0, now=at(4))
    pc.merge(phone)
    st = pc.topics["rank"]
    assert st.attempts == 3 and st.correct == 2   # 1 shared + 1 per device
    assert {"rank", "determinant", "eigen"} <= set(pc.topics)
    assert len(pc.history) == 5
    # the same result whichever side imports
    phone2 = copy(phone)
    phone2.merge(copy(pc))
    assert phone2.topics["rank"].attempts == 3


def test_merge_official_items_exams_and_past_papers():
    a, b = Profile(), Profile()
    a.record_item("F02-E1", 0.5, now=at(0))
    b.record_item("F02-E1", 1.0, now=at(1))
    b.record_item("Q01-D3", 1.0, now=at(1))
    a.add_exam({"date": "2026-11-01", "n": 6, "grade": 20.0})
    b.add_exam({"date": "2026-11-02", "n": 6, "grade": 24.0})
    b.add_past_exam("P2602AV1", [], total=(25, 32), now=at(2))
    a.merge(b)
    assert a.item_done("F02-E1") and a.item_done("Q01-D3")
    assert [e["grade"] for e in a.exams] == [20.0, 24.0]
    assert len(a.past_exams) == 1
    a.merge(copy(b))
    assert len(a.exams) == 2 and len(a.past_exams) == 1


def test_merge_plan_and_exam_date():
    a, b = Profile(), Profile()
    a.plan = [{"date": "2026-11-04", "paper": "P2511I1V1", "done": False},
              {"date": "2026-11-07", "paper": "P2601I2V1", "done": False}]
    a.plan_t = "2026-11-01T09:00:00"
    b.plan = [dict(s) for s in a.plan]
    b.plan_t = a.plan_t
    b.plan[0].update(done=True, result="12/16")
    b.set_exam_date("2027-02-10", now=at(5))
    a.merge(b)
    assert a.plan[0]["done"] and a.plan[0]["result"] == "12/16" and not a.plan[1]["done"]
    assert a.exam_date == "2027-02-10"
    a.set_exam_date("2027-01-20", now=at(9))     # a newer choice wins over the older one
    a.merge(b)
    assert a.exam_date == "2027-01-20"


def test_from_dict_rejects_garbage():
    import pytest
    with pytest.raises(ValueError):
        Profile.from_dict(["not", "a", "profile"])


def test_sync_commands(tmp_path):
    p = Profile(path=tmp_path / "profile.json")
    p.record("rank", 1.0, now=at(0))
    buf = io.StringIO()
    app = App(p, console=Console(file=buf, width=120), ask=lambda _: "quit")
    out = tmp_path / "export.json"
    app.command(f"sync esporta {out}")
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["app"] == "gal-trainer" and "rank" in data["topics"]
    other = Profile.from_dict(data)
    other.record("eigen", 1.0, now=at(3))
    (tmp_path / "phone.json").write_text(json.dumps(other.to_dict()), encoding="utf-8")
    app.command(f"sync importa {tmp_path / 'phone.json'}")
    assert "eigen" in p.topics and p.topics["rank"].attempts == 1
    assert "unito" in buf.getvalue()
    app.command("sync importa /nonexistent.json")
    assert "Non riesco" in buf.getvalue()


def test_merge_with_shortened_history_never_double_counts():
    a = Profile()
    for h in range(10):
        a.record("rank", 1.0, now=at(h))
    short = Profile.from_dict(a.to_dict(history_keep=3))     # e.g. the browser's db copy
    assert len(short.history) == 3 and short.topics["rank"].attempts == 10
    short.record("rank", 0.0, now=at(20))                    # one more on that device
    short.merge(copy(a))          # the full copy's old entries are already in short's statistics
    assert short.topics["rank"].attempts == 11
    a.merge(copy(short))          # and the other way round: only the new exercise is replayed
    assert a.topics["rank"].attempts == 11


def test_merge_base_without_history_replays_only_newer():
    a = Profile()
    a.record("rank", 1.0, now=at(0))
    a.record("rank", 1.0, now=at(1))
    b = copy(a)
    b.history = []                                           # statistics without their history
    b.topics["rank"].last = at(5).isoformat(timespec="seconds")
    a2 = copy(a)
    a2.record("rank", 0.0, now=at(9))
    b.merge(a2)
    assert b.topics["rank"].attempts == 3


def test_equal_results_in_the_same_second_are_two_events():
    a = Profile()
    a.record("rank", 0.0, now=at(0))
    a.record("rank", 0.0, now=at(0))             # e.g. two exercises of one mock exam
    b = Profile()
    b.record("eigen", 1.0, now=at(1))
    b.merge(copy(a))
    assert b.topics["rank"].attempts == 2 and len(b.history) == 3
    b.merge(copy(a))
    assert b.topics["rank"].attempts == 2
