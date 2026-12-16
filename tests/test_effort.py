"""Study-time estimates follow the guided path's progress, never the mastery."""
import random
from datetime import date

from gal import effort, study
from gal.bank import get_bank
from gal.profile import Profile
from gal.topics import TOPICS

D = date(2026, 12, 16)


def test_every_topic_has_a_weight():
    assert effort.check_weights() == []


def test_fresh_profile_totals():
    p = Profile()
    p.set_exam_date("2027-01-18")
    r = effort.remaining(p, D, get_bank())
    core = [t for t in TOPICS if not t.extra]
    assert r["topics"] == sum(effort.topic_hours(t.id) for t in core) == r["topics_total"]
    assert r["topics_left"] == len(core)
    assert r["papers_hypothetical"] and r["n_papers"] > 0 and r["papers"] > 0
    assert r["days"] == 33 and r["per_day"] == round(r["total"] / 33, 1)
    assert r["total"] == round(r["topics"] + r["papers"] + r["reviews"], 1)
    assert "ore al giorno" in r["summary"]


def test_mastery_does_not_change_the_hours():
    p = Profile()
    before = effort.remaining(p, D, get_bank())["topics"]
    for _ in range(30):
        p.record("systems", 1.0, "solve")
    assert effort.remaining(p, D, get_bank())["topics"] == before


def test_progress_lowers_the_hours():
    p = Profile()
    h = effort.topic_hours("systems")
    assert effort.topic_left(p, "systems") == h
    study.start_series(p, "systems", D)
    assert effort.topic_left(p, "systems") == h * (1 - effort.LESSON_SHARE)
    rng = random.Random(0)
    while study.stage(p, "systems") == "series":
        cur = study.series_current(p, "systems", rng)
        study.series_answer(p, "systems", 1.0, D, cur)
    assert effort.topic_left(p, "systems") == 0


def test_plan_papers_and_paper_hours():
    bank = get_bank()
    p = Profile()
    src = next(s for s in bank.sources.values() if s.kind == "exam" and (s.paper or {}).get("format") == "itinere")
    assert effort.paper_hours(src) == 1.5
    p.plan = [{"date": "2027-01-10", "paper": src.id}, {"date": "2026-12-20", "paper": src.id, "done": True}]
    r = effort.remaining(p, D, bank)
    assert r["n_papers"] == 1 and r["papers"] == 1.5 and not r["papers_hypothetical"]


def test_verdicts_and_ways_to_fit():
    p = Profile()
    p.set_exam_date("2026-12-26")                  # 10 days: does not fit
    r = effort.remaining(p, D, get_bank())
    assert r["fits"] is False and r["verdict"] == "così non ci stai" and r["ways"]
    p.set_exam_date("2027-09-01")
    r = effort.remaining(p, D, get_bank())
    assert r["fits"] and r["verdict"] == "ci stai con margine" and not r["ways"]
