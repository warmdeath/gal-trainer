"""Guided path: lesson → series → spaced review; progress independent of mastery; sync."""
import json
import random
from datetime import date, timedelta

from gal import study
from gal.micro import BY_MICRO, MICROS
from gal.profile import Profile

D = date(2026, 12, 16)


def run_series(p, tid, score_of=lambda cur: 1.0, rng=None, limit=200):
    rng = rng or random.Random(0)
    n = 0
    while study.stage(p, tid) == "series" and n < limit:
        cur = study.series_current(p, tid, rng)
        r = study.series_answer(p, tid, score_of(cur), D, cur)
        n += 1
    return n, r


def test_starts_at_first_lesson_and_locks_the_rest():
    p = Profile()
    nxt = study.path_next(p, D)
    assert nxt["kind"] == "lesson" and nxt["topic"] == "vectors" and nxt["no"] == 1
    assert study.unlocked(p, "vectors")
    assert not study.unlocked(p, "determinant")
    assert study.unlocked(p, "conics")                    # extra topics are never locked
    study.open_anyway(p, "determinant")
    assert study.unlocked(p, "determinant")


def test_series_needs_level_right_answers_in_a_row():
    p = Profile()
    study.start_series(p, "systems", D)
    need = sum(m.level for m in MICROS["systems"])
    n, r = run_series(p, "systems")
    assert n == need and r["finished"] and study.stage(p, "systems") == "spaced"
    assert p.guided["systems"]["due"] == (D + timedelta(days=1)).isoformat()


def test_wrong_answer_resets_the_streak_and_interleaves():
    p = Profile()
    study.start_series(p, "systems", D)
    rng = random.Random(1)
    seen = []
    cur = study.series_current(p, "systems", rng)       # first: "scala" (level 2)
    seen.append(cur["micro"])
    study.series_answer(p, "systems", 1.0, D, cur)
    cur = study.series_current(p, "systems", rng)
    seen.append(cur["micro"])
    assert seen[0] != seen[1], "the next exercise is of another technique"
    study.series_answer(p, "systems", 1.0, D, cur)
    cur = study.series_current(p, "systems", rng)
    assert cur["micro"] == seen[0]
    r = study.series_answer(p, "systems", 0.0, D, cur)
    assert r["streak"] == 0 and not r["passed_micro"]
    assert p.guided["systems"]["series"]["streak"][seen[0]] == 0


def test_current_exercise_survives_a_reload():
    p = Profile()
    study.start_series(p, "rank", D)
    cur = study.series_current(p, "rank", random.Random(5))
    q = Profile.from_dict(json.loads(json.dumps(p.to_dict())))
    assert study.series_current(q, "rank", random.Random(99)) == cur
    assert study.build(cur).prompt == study.build(q.guided["rank"]["series"]["current"]).prompt


def test_stale_answer_not_credited():
    p = Profile()
    study.start_series(p, "rank", D)
    cur = study.series_current(p, "rank", random.Random(5))
    other = dict(cur, seed=cur["seed"] + 1)
    assert study.series_answer(p, "rank", 1.0, D, other).get("stale")
    assert p.guided["rank"]["series"]["tries"] == 0


def test_progress_never_depends_on_mastery():
    p = Profile()
    for _ in range(20):
        p.record("vectors", 1.0, "combo")
    assert p.stats("vectors").mastered
    assert study.stage(p, "vectors") == "lesson"
    assert study.path_next(p, D)["topic"] == "vectors"


def test_finishing_unlocks_next_and_resumes_there():
    p = Profile()
    study.start_series(p, "vectors", D)
    run_series(p, "vectors")
    assert study.unlocked(p, "lines_planes")
    nxt = study.path_next(p, D)
    assert nxt["kind"] == "lesson" and nxt["topic"] == "lines_planes"
    study.start_series(p, "matrices", D)       # resumes where the student was, even out of order
    assert study.path_next(p, D)["topic"] == "matrices"


def test_spaced_review_boxes():
    p = Profile()
    study.start_series(p, "vectors", D)
    run_series(p, "vectors")
    rng = random.Random(3)
    day = D + timedelta(days=1)
    assert study.reviews_due(p, D) == [] and study.reviews_due(p, day) == ["vectors"]
    sess = study.review_session(p, day, rng)
    assert len(sess["items"]) == 3 and {i["micro"] for i in sess["items"]} <= {m.id for m in MICROS["vectors"]}
    assert study.review_session(p, day, rng) is sess        # same session until finished
    for k in range(3):
        r = study.review_answer(p, k, 1.0, day)
    assert r["done_topic"] and r["box"] == 1 and r["due"] == (day + timedelta(days=3)).isoformat()
    day2 = day + timedelta(days=3)
    sess = study.review_session(p, day2, rng)
    for k in range(3):
        r = study.review_answer(p, k, 0.0, day2)
    assert r["box"] == 0 and r["due"] == (day2 + timedelta(days=1)).isoformat()


def test_review_interleaves_two_topics():
    p = Profile()
    for tid in ("vectors", "lines_planes"):
        study.start_series(p, tid, D)
        run_series(p, tid)
    sess = study.review_session(p, D + timedelta(days=1), random.Random(0))
    assert sorted(i["topic"] for i in sess["items"]) == ["lines_planes"] * 2 + ["vectors"] * 2


def test_new_micro_topics_join_a_running_series(monkeypatch):
    p = Profile()
    study.start_series(p, "vectors", D)
    extra = study.MICROS["vectors"] + [BY_MICRO["matrices.prodotto"]]
    monkeypatch.setitem(study.MICROS, "vectors", extra)
    s = study._series(p.guided["vectors"], "vectors")
    assert "matrices.prodotto" in s["todo"]


# ------------------------------------------------------------------ sync
def test_merge_keeps_the_furthest_progress():
    a, b = Profile(), Profile()
    study.start_series(a, "vectors", D)
    run_series(a, "vectors")                       # spaced on a
    study.start_series(b, "vectors", D)            # only started on b
    study.start_series(b, "systems", D)
    cur = study.series_current(b, "systems", random.Random(0))
    study.series_answer(b, "systems", 1.0, D, cur)
    a.merge(b)
    assert study.stage(a, "vectors") == "spaced"
    assert study.stage(a, "systems") == "series"
    assert a.guided["systems"]["series"]["tries"] == 1
    rep = a.merge(Profile.from_dict(json.loads(json.dumps(a.to_dict()))))
    assert rep["percorso"] == 0, "idempotent"


def test_merge_unites_two_series():
    a, b = Profile(), Profile()
    for p in (a, b):
        study.start_series(p, "systems", D)
    # a passes "scala", b passes "meg"
    for p, mid in ((a, "systems.scala"), (b, "systems.meg")):
        s = p.guided["systems"]["series"]
        s["todo"].remove(mid)
        s["passed"].append(mid)
    b.guided_t = "2099-01-01T00:00:00"
    a.merge(b)
    assert study.stage(a, "systems") == "spaced", "every technique passed on one device or the other"


def test_merge_series_keeps_best_streak_and_review_with_more_answers():
    a, b = Profile(), Profile()
    for p in (a, b):
        study.start_series(p, "systems", D)
    a.guided["systems"]["series"]["streak"] = {"systems.meg": 2}
    b.guided["systems"]["series"]["streak"] = {"systems.meg": 1, "systems.scala": 1}
    a.merge(b)
    assert a.guided["systems"]["series"]["streak"] == {"systems.meg": 2, "systems.scala": 1}
    ra = {"date": "2026-12-17", "items": [{"topic": "vectors", "micro": "vectors.ab", "gen": "AB", "seed": 1, "score": None}]}
    rb = {"date": "2026-12-17", "items": [{"topic": "vectors", "micro": "vectors.ab", "gen": "AB", "seed": 1, "score": 1.0}]}
    a.guided["_review"], b.guided["_review"] = ra, rb
    a.merge(b)
    assert a.guided["_review"]["items"][0]["score"] == 1.0


def test_old_profiles_load_without_path():
    raw = Profile().to_dict()
    del raw["guided"], raw["guided_t"]
    p = Profile.from_dict(raw)
    assert p.guided == {} and study.path_next(p, D)["kind"] == "lesson"
