"""The JSON bridge used by the browser version (gal/webapi.py)."""
import json

import pytest

from gal import webapi as W
from gal.bank import get_bank
from gal.papers import full_points, papers
from gal.topics import TOPICS

WIDGETS = {"open", "yesno", "choice", "matrix", "vector", "vectors", "affine", "equations", "poly",
           "set", "number", "text"}


def call(name, **args):
    out = json.loads(W.call(name, json.dumps(args)))
    assert "trace" not in out, out.get("trace")
    return out


@pytest.fixture()
def fresh():
    W.init(None, seed=7)
    W.SESSION.official_share = 0
    return W.SESSION


def solve(r):
    """Answer every part of an exercise payload with its typed (correct) answer."""
    fin = None
    for p in r["parts"]:
        assert p["widget"]["type"] in WIDGETS
        t = call("typed", token=r["token"], part=p["index"])["text"]
        a = call("answer", token=r["token"], part=p["index"], text=t)
        assert "error" not in a and a["result"]["ok"], (r["topic"], r["kind"], p, t, a)
        fin = a["finish"]
    return fin


def test_every_generator_through_the_api(fresh):
    for t in TOPICS:
        for g in t.gens:
            for _ in range(3):
                r = call("exercise", topic=t.id, gen=g.key)
                fin = solve(r)
                assert fin and fin["score"] == 1.0, (t.id, g.key)
    assert fresh.prof.stats("determinant").attempts >= 3


def test_official_items_through_the_api(fresh):
    bank = get_bank()
    n = 0
    for iid, it in list(bank.items.items())[::7]:
        r = call("item", id=iid)
        if "error" in r:           # irrational parameters etc.: never for an auto item that builds
            continue
        fin = solve(r)
        assert fin["score"] == 1.0
        n += 1
    assert n > 50
    assert any(fresh.prof.item_done(i) for i in bank.items)


def test_parse_error_is_not_counted_and_skip(fresh):
    r = call("exercise", topic="determinant", gen="det")
    a = call("answer", token=r["token"], part=0, text="(((")
    assert "parse_error" in a and a["hint"]
    assert fresh.prof.stats("determinant").attempts == 0
    s = call("skip", token=r["token"], part=0)
    assert not s["result"]["ok"] and s["finish"]["score"] == 0.0 and s["finish"]["open_solution"]
    assert fresh.prof.stats("determinant").attempts == 1
    again = call("answer", token=r["token"], part=0, text="1")
    assert again["already"]
    assert "error" in call("answer", token="nope", part=0, text="1")
    assert "error" in call("does_not_exist")


def test_self_assessed_reveal_and_grade(fresh):
    it = next(i for i in get_bank().items.values() if i.task == "open")
    r = call("item", id=it.id)
    p = r["parts"][0]
    assert p["self_assessed"] and p["widget"]["type"] == "open"
    rev = call("reveal", token=r["token"], part=0)
    assert rev["model"]
    a = call("answer", token=r["token"], part=0, text="p")
    assert a["finish"]["score"] == 0.5 and a["finish"]["self_assessed"]


def test_widgets_shapes(fresh):
    r = call("exercise", topic="inverse", gen="inverse")
    w = r["parts"][0]["widget"]
    assert w["type"] == "matrix" and w["rows"] == w["cols"] and not w["resizable"]
    r = call("exercise", topic="matrices", gen="lincomb")
    assert r["parts"][0]["widget"]["type"] == "matrix"
    r = call("exercise", topic="systems", gen="solve")
    w = r["parts"][0]["widget"]
    assert w["type"] == "affine" and w["none"] and w["n"] >= 2
    r = call("exercise", topic="eigen", gen="charpoly")
    assert r["parts"][0]["widget"] == {"type": "poly", "var": "t"}
    # matexpr 'not defined': the grid size must not give the answer away
    it = next(i for i in get_bank().items.values() if i.task == "matexpr")
    r = call("item", id=it.id)
    assert all(p["widget"].get("undefined") and p["widget"]["rows"] == 2 for p in r["parts"])


def test_lessons_and_overview(fresh):
    for t in TOPICS:
        les = call("lesson", topic=t.id)
        assert les["sections"] and les["title"] == t.title_it
        for ex in les["examples"]:
            assert ex["prompt"] and ex["answer"]
    ov = call("overview", _today="2026-11-21")
    assert ov["today"] == "2026-11-21" and ov["days_to_exam"] == 58
    assert sum(len(c["topics"]) for c in ov["chapters"]) == len(TOPICS)
    assert ov["advice"]["action"] in W.ACTION_IT
    assert fresh.prof.stats("vectors").lesson_seen


def test_official_lists(fresh):
    src = call("sources")["sources"]
    assert any(s["id"] == "F01" for s in src) and any(s["kind"] == "esercitazione" for s in src)
    s = call("source", id="foglio 2")
    assert s["id"] == "F02" and s["items"] and s["todo"]
    assert call("official", topic="rank")["items"]
    q = call("quiz_drill", n=5)["items"]
    assert len(q) == 5
    assert call("proofs")["items"]
    assert "error" in call("source", id="X99")


def _paper_answers(p):
    answers, grades = {}, []
    for q in p["questions"]:
        if q.get("unavailable"):
            continue
        texts = []
        for part in q["parts"]:
            ex = W.SESSION.paper["built"][q["index"]]
            texts.append(None if part["self_assessed"] else ex.parts[part["index"]].answer.typed())
            if part["self_assessed"]:
                grades.append({"q": q["index"], "part": part["index"], "grade": "s"})
        answers[str(q["index"])] = texts
    return answers, grades


@pytest.mark.parametrize("sid", ["P2602AV1", "P2610IV1", "P2511I1V1", "P2209A"])
def test_paper_full_marks(fresh, sid):
    p = call("paper_start", id=sid, timed=True)
    assert p["questions"] and p["minutes"] in (60, 105)
    answers, grades = _paper_answers(p)
    sub = call("paper_submit", answers=answers, minutes_used=42)
    if "open" in sub:
        assert grades and len(sub["open"]) == len(grades)
        sub = call("paper_grade", grades=grades)
    rep = sub["report"]
    src = get_bank().sources[sid]
    assert rep["scaled"] == full_points(src) and rep["points"] == rep["max"]
    assert fresh.prof.past_exams[-1]["paper_id"] == sid
    assert "error" in call("paper_submit", answers={})        # no paper running any more


def test_paper_blank_and_validate(fresh):
    p = call("paper_start", id="P2602AV1", timed=False)
    q = next(q for q in p["questions"] if q["parts"] and not q["parts"][0]["self_assessed"]
             and q["parts"][0]["widget"]["type"] == "matrix")
    v = call("validate", q=q["index"], part=0, text="1 2; 3")
    assert not v["ok"] and v["error"]
    assert call("validate", q=q["index"], part=0, text="")["blank"]
    sub = call("paper_submit", answers={}, minutes_used=1)
    if "open" in sub:
        sub = call("paper_grade", grades=[{"q": o["q"], "part": o["part"], "grade": "n"} for o in sub["open"]])
    assert sub["report"]["points"] == 0
    assert "error" in call("paper_grade", grades=[{"q": 0, "part": 0, "grade": "s"}])


def test_paper_bad_grade_rejected(fresh):
    sid = next(s.id for s in papers(get_bank()) if any(i.task == "open" for i in s.items))
    call("paper_start", id=sid)
    sub = call("paper_submit", answers={}, minutes_used=3)
    assert sub["open"]
    bad = call("paper_grade", grades=[{"q": sub["open"][0]["q"], "part": 0, "grade": "forse"}])
    assert "error" in bad


def test_mock_exam(fresh):
    m = call("mock_start", n=4, minutes=20)
    assert m["n"] == 4 and m["minutes"] == 20
    answers = {str(q["index"]): [W.SESSION.mock["exam"].items[q["index"]].exercise.parts[p["index"]].answer.typed()
                                 for p in q["parts"]] for q in m["questions"]}
    rep = call("mock_submit", answers=answers, minutes_used=12)["report"]
    assert rep["grade"] == 30.0 and fresh.prof.exams[-1]["grade"] == 30.0
    m = call("mock_start", n=2)
    rep = call("mock_submit", answers={}, minutes_used=1)["report"]
    assert rep["grade"] == 0.0 and "non ancora" in rep["verdict"]


def test_plan_exam_date_stats_past(fresh):
    assert "error" in call("set_exam_date", date="18/01/2027")
    assert call("set_exam_date", date="2027-01-18")["exam_date"] == "2027-01-18"
    pl = call("plan", create=True, _today="2026-11-21")
    assert pl["sessions"] and pl["message"]
    assert pl["sessions"][0]["weekday"] in W.WEEKDAYS_IT
    assert call("plan", _today="2026-11-21")["sessions"] == pl["sessions"]
    ov = call("overview", _today=pl["sessions"][0]["date"])
    assert ov["plan_due"] and ov["plan_due"]["today"]
    assert ov["advice"]["action"] == "paper"
    rec = call("past_add", label="tema 07/02/2024", taken="2026-11-20", total="24/30")["record"]
    assert rec["grade"] == 24.0
    call("past_add", label="tema 2", exercises=[{"topics": ["rank"], "points": "5/8"}, {"topics": ["eigen"], "points": "2/6"}])
    st = call("stats")
    assert len(st["past"]) == 2 and st["readiness"]
    assert "error" in call("past_add", label="x", total="40/30")
    assert call("past_remove", index=0)["removed"] == "tema 07/02/2024"
    assert "error" in call("past_remove", index=9)


def test_export_import_merge(fresh):
    r = call("exercise", topic="rank", gen="rank")
    solve(r)
    exp = call("export_profile", _today="2026-11-21")
    assert exp["filename"] == "gal-profilo-2026-11-21.json"
    data = json.loads(exp["json"])
    assert data["app"] == "gal-trainer" and data["topics"]["rank"]["attempts"] == 1
    # another device did one more exercise on another topic
    W.init(None, seed=3)
    W.SESSION.official_share = 0
    r = call("exercise", topic="eigen", gen="charpoly")
    solve(r)
    rep = call("import_profile", json=exp["json"])["report"]
    assert rep["argomenti aggiornati"] >= 1
    prof = W.SESSION.prof
    assert prof.stats("rank").attempts == 1 and prof.stats("eigen").attempts == 1
    call("import_profile", json=exp["json"])           # importing twice changes nothing
    assert prof.stats("rank").attempts == 1
    assert "error" in call("import_profile", json="{not json")
    saved = call("profile_json")["json"]
    out = json.loads(W.init(saved))
    assert not out["warning"] and W.SESSION.prof.stats("eigen").attempts == 1
    assert json.loads(W.init("garbage"))["warning"]
    call("reset")
    assert not W.SESSION.prof.topics


def test_ai_demo_and_exam_info(fresh):
    d = call("ai_demo")
    assert [r["y"] for r in d["exact"]] == ["0", "1", "1", "0"]
    assert d["log"][-1]["loss"] < d["log"][0]["loss"]
    assert [round(x["p"]) for x in d["pred"]] == [0, 1, 1, 0]
    assert any("32" in line for line in call("exam_info")["lines"])


def test_changed_flag_reaches_the_top(fresh):
    """The page saves the profile when a response says `changed` at its top level."""
    r = call("exercise", topic="rank", gen="rank")
    t = call("typed", token=r["token"], part=0)["text"]
    assert call("answer", token=r["token"], part=0, text=t)["changed"]
    r = call("exercise", topic="rank", gen="rank")
    assert call("skip", token=r["token"], part=0)["changed"]
    assert not call("exercise", topic="rank", gen="rank").get("changed")
    assert not call("overview").get("changed")
    call("paper_start", id="P2610IV1")
    assert call("paper_submit", answers={}, minutes_used=1)["changed"]
    call("mock_start", n=1)
    assert call("mock_submit", answers={})["changed"]


def test_guided_path_series_and_review(fresh):
    from datetime import date
    fresh.today = date(2026, 12, 16)
    tp = call("today_path")
    assert tp["next"]["kind"] == "lesson" and tp["next"]["topic"] == "vectors"
    assert call("path_topic", topic="determinant")["unlocked"] is False
    assert call("path_open", topic="determinant")["changed"]
    assert call("path_start", topic="vectors")["stage"] == "series"
    ex = call("series_next", topic="vectors")
    again = call("series_next", topic="vectors")
    assert again["prompt"] == ex["prompt"], "the current exercise stays until answered"
    fin = None
    for _ in range(20):
        r = call("series_next", topic="vectors")
        if "token" not in r:
            break
        fin = solve(r)
        assert fin["guided"]["kind"] == "series" and fin["changed"]
    assert fin["guided"]["finished"] and r["stage"] == "spaced"
    assert call("today_path")["next"]["topic"] == "lines_planes"
    fresh.today = date(2026, 12, 17)
    assert [x["id"] for x in call("today_path")["next"]["reviews"]] == ["vectors"]
    n = 0
    while True:
        r = call("review_next")
        if r.get("done"):
            break
        fin = solve(r)
        n += 1
    assert n == 3 and fin["guided"]["done_topic"] and fin["guided"]["box"] == 1
    row = call("path_topic", topic="vectors")
    assert row["stage"] == "spaced" and row["reviews"] == 1 and all(m["passed"] for m in row["micros"])
    exported = call("export_profile")["json"]
    assert json.loads(exported)["guided"]["vectors"]["box"] == 1
