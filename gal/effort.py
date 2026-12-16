"""Realistic study-time estimates: how many hours are left, and do they fit before the exam?

Each topic of the programme is heavy (6 h), medium (4.5 h) or light (3 h): lesson and worked
examples (LESSON_SHARE of it) + the series and some free practice. A timed past paper is its
sitting time plus the correction with the solutions (1 h for an appello, 30 min for an itinere).
A spaced review is about REVIEW_HOURS (2–3 exercises).

`remaining(prof, today)` subtracts what the PROGRESS of the guided path says is done (study.stage
and the series' progress, never the mastery), adds the timed papers of the study plan not done
yet (or of the plan that would be built today, if there is none) and the reviews that will fall
before the exam, then spreads the total over the days left. These are estimates for planning:
when they do not fit, the answer lists ways to fit them, not a smaller goal.
"""
from __future__ import annotations

from datetime import date, timedelta

from .topics import BY_ID, TOPICS

HOURS = {"pesante": 6.0, "media": 4.5, "leggera": 3.0}
WEIGHT = {
    "vectors": "leggera", "lines_planes": "media", "matrices": "leggera", "systems": "pesante",
    "rank": "pesante", "inverse": "media", "determinant": "media", "vector_spaces": "leggera",
    "span_independence": "media", "bases": "media", "cart_param": "media", "sum_intersection": "pesante",
    "affine": "pesante", "linear_maps": "media", "rep_matrix": "pesante", "eigen": "pesante",
    "diagonalization": "pesante", "bilinear": "leggera", "scalar_products": "media",
    "orthogonality": "leggera", "gram_schmidt": "media", "projections": "pesante",
    "cross_distances": "media", "isometries": "leggera",
    "conics": "leggera", "ai": "leggera",                    # extra: outside the totals
}
WEIGHT_IT = {"pesante": "impegnativo", "media": "medio", "leggera": "leggero"}
LESSON_SHARE = 0.4      # part of a topic's hours that is the lesson with its worked examples
CORRECTION_HOURS = {"appello": 1.0, "itinere": 0.5}
REVIEW_HOURS = 0.25     # one spaced review of one topic

# levels of hours per day: (limit, verdict)
FIT = [(2.5, "ci stai con margine"), (4.5, "ci stai, con costanza"), (7.0, "ci stai solo con giornate piene")]

WAYS = [
    "Negli argomenti che conosci già usa «Lo so già»: salti la lezione e vai alla serie (−40% del tempo).",
    "Nella serie fermati appena superi le tecniche richieste: l'allenamento libero lo fai poi sui punti deboli.",
    "Dai priorità agli argomenti impegnativi che escono sempre nei temi (sistemi e Rouché-Capelli, "
    "diagonalizzazione, matrici rappresentative, proiezioni): sono la maggior parte dei punti.",
    "Blocchi da 50 minuti con 10 di pausa; lezione nuova al mattino, serie al pomeriggio, ripasso la sera.",
    "Usa i giorni liberi per due argomenti invece di uno, e tieni i temi a tempo nei giorni del piano.",
    "Dormi 7–8 ore: la memoria si consolida nel sonno, togliere ore al sonno rende meno quelle di studio.",
]


def topic_hours(tid: str) -> float:
    return HOURS[WEIGHT[tid]]


def topic_effort(tid: str) -> dict:
    h = topic_hours(tid)
    return {"weight": WEIGHT[tid], "weight_it": WEIGHT_IT[WEIGHT[tid]], "hours": h,
            "lesson_hours": round(h * LESSON_SHARE, 1), "practice_hours": round(h * (1 - LESSON_SHARE), 1)}


def topic_left(prof, tid: str) -> float:
    """Hours still needed for a topic, from its progress in the guided path."""
    from .study import series_progress, stage
    h = topic_hours(tid)
    st = stage(prof, tid)
    if st == "lesson":
        return h
    if st == "series":
        s = (prof.guided.get(tid) or {}).get("series") or {}
        return h * (1 - LESSON_SHARE) * (1 - series_progress(s, tid))
    return 0.0


def paper_hours(src) -> float:
    from .papers import paper_format, paper_minutes
    return round(paper_minutes(src) / 60 + CORRECTION_HOURS.get(paper_format(src), 1.0), 2)


def _reviews_until(due: date | None, box: int, exam: date) -> int:
    """How many reviews fall before the exam if each one goes well (box up every time)."""
    from .study import REVIEW_DAYS
    n = 0
    while due is not None and due < exam and n < 50:
        n += 1
        box = min(box + 1, len(REVIEW_DAYS) - 1)
        due = due + timedelta(days=REVIEW_DAYS[box])
    return n


def _paper_sessions(prof, bank, today: date, exam: date) -> tuple[list[dict], bool]:
    """The timed papers still to sit: the plan's, or those of the plan that would be built today."""
    if prof.plan:
        return [s for s in prof.plan if not s.get("done")], False
    from .papers import make_plan
    try:
        return make_plan(bank, today, exam, prof.papers_done()), True
    except Exception:
        return [], True


def _fmt(h: float) -> str:
    return f"{h:.1f}".replace(".", ",").replace(",0", "")


def remaining(prof, today: date, bank=None) -> dict:
    """Hours left by part, hours per day needed until the exam and the verdict."""
    from .study import stage
    try:
        exam = date.fromisoformat(prof.exam_date)
    except ValueError:
        exam = None
    core = [t for t in TOPICS if not t.extra]
    topics = round(sum(topic_left(prof, t.id) for t in core), 1)
    total_topics = sum(topic_hours(t.id) for t in core)
    todo = [t.id for t in core if stage(prof, t.id) != "spaced"]
    papers, n_papers, hypothetical = 0.0, 0, False
    reviews = 0.0
    if exam is not None:
        if bank is None:
            from .bank import get_bank
            bank = get_bank()
        sessions, hypothetical = _paper_sessions(prof, bank, today, exam)
        for s in sessions:
            src = bank.sources.get(s["paper"])
            if src is not None:
                papers += paper_hours(src)
                n_papers += 1
        n_rev = 0
        for t in core:
            rec = prof.guided.get(t.id) or {}
            if rec.get("stage") == "spaced":
                due = date.fromisoformat(rec["due"]) if rec.get("due") else None
                n_rev += _reviews_until(max(due, today) if due else None, rec.get("box", 0), exam)
            else:                         # assume the series ends soon: reviews from tomorrow
                n_rev += _reviews_until(today + timedelta(days=1), 0, exam)
        reviews = n_rev * REVIEW_HOURS
    total = round(topics + papers + reviews, 1)
    days = (exam - today).days if exam else None
    per_day = round(total / days, 1) if days and days > 0 else None
    if per_day is None:
        verdict, fits = ("l'esame è oggi o è passato" if days is not None else "imposta la data dell'esame"), None
    else:
        verdict = next((v for lim, v in FIT if per_day <= lim), "così non ci stai")
        fits = per_day <= FIT[-1][0]
    lesson_saving = round(sum(topic_hours(t) * LESSON_SHARE for t in todo if stage(prof, t) == "lesson"), 1)
    return {"topics": topics, "topics_total": total_topics, "topics_left": len(todo),
            "papers": round(papers, 1), "n_papers": n_papers, "papers_hypothetical": hypothetical,
            "reviews": round(reviews, 1), "total": total, "days": days, "per_day": per_day,
            "verdict": verdict, "fits": fits, "lesson_saving": lesson_saving,
            "ways": WAYS if fits is False or (per_day or 0) > FIT[1][0] else [],
            "summary": summary_line(total, days, per_day, verdict)}


def summary_line(total, days, per_day, verdict) -> str:
    if per_day is None:
        return f"Restano circa {_fmt(total)} ore di studio: {verdict}."
    return (f"Restano circa {_fmt(total)} ore di studio in {days} giorni: {_fmt(per_day)} ore al giorno — "
            f"{verdict}.")


def plan_entry_hours(bank, s: dict) -> float | None:
    src = bank.sources.get(s["paper"])
    return paper_hours(src) if src is not None else None


def check_weights() -> list[str]:
    """Topics without a weight (a new topic must be given one)."""
    return [t.id for t in TOPICS if t.id not in WEIGHT] + [k for k in WEIGHT if k not in BY_ID]
