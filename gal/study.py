"""The guided path: lesson → series → spaced review, topic after topic in the notes' order.

Per topic of the programme (extra topics can be opened by choice):
- lesson: the topic's lesson and worked examples. "Ho finito la lezione" (or "Lo so già")
  starts the series.
- series: exercises by micro-topic (gal/micro.py). A micro-topic is passed after `level`
  (1–3, by difficulty) right answers IN A ROW (right = score ≥ PASS). After each answer the
  micro-topic goes to the back of the queue (interleaving: the next exercise is of another
  technique, when there is one) and gets a NEW exercise next time; a wrong answer resets its
  streak. The current exercise is stored as (micro, generator, seed), so it survives a reload
  and is the same exercise on the other device after a sync. When every micro-topic is passed
  the topic enters the spaced review and the next lesson unlocks.
- spaced: review sessions after REVIEW_DAYS[box] days (1, 3, 7, 14, 30, 60): 2 exercises per
  due topic (3 if only one is due) from its weakest micro-topics; an average ≥ PASS moves the
  box up, otherwise back to box 0 (tomorrow).

«Oggi» resumes where the student left: the topic touched last if it is not finished, else the
first unfinished topic; due reviews are offered first.

PROGRESS (this module) and MASTERY (padronanza, Profile.topics[...].mastery: moving average of
the results) are independent: a high mastery never moves the path forward, and the path never
reads the mastery. Series and review exercises still count towards the mastery, like any other.

State: Profile.guided = {topic id: record, "_current": topic id, "_review": today's session};
Profile.guided_t = when it last changed (sync merges: see merge_path).
"""
from __future__ import annotations

import random
from datetime import date, datetime, timedelta

from .micro import BY_MICRO, MICROS, make, micro_of
from .topics import BY_ID, TOPICS

PASS = 0.75
REVIEW_DAYS = [1, 3, 7, 14, 30, 60]
STAGES = ("lesson", "series", "spaced")
RANK = {s: k for k, s in enumerate(STAGES)}


def path_topics() -> list:
    """The programme in the notes' order (extra topics are outside the path)."""
    return [t for t in TOPICS if not t.extra]


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _touch(prof, rec: dict | None = None) -> None:
    t = _now()
    prof.guided_t = t
    if rec is not None:
        rec["t"] = t


def stage(prof, tid: str) -> str:
    rec = prof.guided.get(tid)
    return rec.get("stage", "lesson") if isinstance(rec, dict) else "lesson"


def _rec(prof, tid: str) -> dict:
    rec = prof.guided.get(tid)
    if not isinstance(rec, dict):
        rec = prof.guided[tid] = {"stage": "lesson"}
    return rec


def unlocked(prof, tid: str) -> bool:
    """A lesson opens once every earlier topic of the path has finished its series. A topic
    already started, opened on purpose («Apri comunque») or extra is always open."""
    rec = prof.guided.get(tid) or {}
    if stage(prof, tid) != "lesson" or rec.get("open") or BY_ID[tid].extra:
        return True
    for t in path_topics():
        if t.id == tid:
            return True
        if stage(prof, t.id) != "spaced":
            return False
    return True


def open_anyway(prof, tid: str) -> None:
    rec = _rec(prof, tid)
    rec["open"] = True
    prof.guided["_current"] = tid
    _touch(prof, rec)


def _series(rec: dict, tid: str) -> dict:
    s = rec.setdefault("series", {})
    s.setdefault("todo", [m.id for m in MICROS.get(tid, [])])
    s.setdefault("passed", [])
    s.setdefault("tries", 0)
    s.setdefault("streak", {})
    # micro-topics added to the app after the series started join it; "known" = the ones the
    # series has already seen, so the queue never gets a passed one back
    known = s.setdefault("known", s["todo"] + s["passed"])
    new = [m.id for m in MICROS.get(tid, []) if m.id not in known]
    if new:
        if rec.get("stage") == "series":
            s["todo"] += new
        known += new
    s["todo"] = [m for m in s["todo"] if m in BY_MICRO]          # a micro-topic removed from the app
    return s


def start_series(prof, tid: str, today: date) -> dict:
    """Lesson finished (or "I already know this topic"): the series starts."""
    if tid not in BY_ID:
        raise KeyError(tid)
    rec = _rec(prof, tid)
    if rec["stage"] == "lesson":
        rec["stage"] = "series"
        rec.setdefault("started", today.isoformat())
    _series(rec, tid)
    prof.guided["_current"] = tid
    prof.mark_lesson(tid)
    _touch(prof, rec)
    return rec


def series_current(prof, tid: str, rng: random.Random) -> dict | None:
    """The current exercise of the series as {"micro", "gen", "seed"} (created if missing);
    None if the topic is not in the series stage."""
    rec = prof.guided.get(tid)
    if not rec or rec.get("stage") != "series":
        return None
    s = _series(rec, tid)
    if not s.get("current") and s["todo"]:
        mid = s["todo"][0]
        seed = rng.randrange(10 ** 9)
        gen, _ = make(mid, seed)
        s["current"] = {"micro": mid, "gen": gen, "seed": seed}
        _touch(prof, rec)
    prof.guided["_current"] = tid
    return s.get("current")


def build(cur: dict):
    """The Exercise of a stored {"micro", "gen", "seed"}."""
    return make(cur["micro"], int(cur["seed"]), cur.get("gen"))[1]


def series_answer(prof, tid: str, score: float, today: date, cur: dict | None = None) -> dict:
    """Result of the current exercise of the series. `cur` = the exercise answered: if the series
    has moved on meanwhile (answered on another device and merged), nothing is credited.
    Returns {"micro", "streak", "need", "passed_micro", "finished", "progress"}."""
    rec = prof.guided.get(tid)
    if not rec or rec.get("stage") != "series":
        return {"finished": stage(prof, tid) == "spaced", "stale": True}
    s = _series(rec, tid)
    if cur is not None and s.get("current") != cur:
        return {"finished": False, "stale": True, "progress": series_progress(s, tid)}
    mid = (s.pop("current", None) or {}).get("micro")
    s["tries"] += 1
    out = {"micro": mid, "passed_micro": False, "finished": False}
    if mid in s["todo"]:
        s["todo"].remove(mid)
        streak = s["streak"]
        streak[mid] = streak.get(mid, 0) + 1 if float(score) >= PASS else 0
        need = BY_MICRO[mid].level
        out.update(streak=streak[mid], need=need)
        if streak[mid] >= need:
            s["passed"].append(mid)
            out["passed_micro"] = True
        else:
            s["todo"].append(mid)          # a new exercise of the same micro-topic, later
    if not s["todo"]:
        rec.update({"stage": "spaced", "box": 0, "reviews": 0, "finished": today.isoformat(),
                    "due": (today + timedelta(days=REVIEW_DAYS[0])).isoformat()})
        out["finished"] = True
        out["due"] = rec["due"]
    out["progress"] = series_progress(s, tid)
    _touch(prof, rec)
    return out


def series_progress(s: dict, tid: str) -> float:
    """Share of the right-in-a-row answers the series needs that are already done."""
    ms = MICROS.get(tid, [])
    need = sum(m.level for m in ms)
    passed, streak = set(s.get("passed", [])), s.get("streak", {})
    done = sum(m.level if m.id in passed else min(streak.get(m.id, 0), m.level) for m in ms)
    return round(done / need, 3) if need else 1.0


# ------------------------------------------------------------------ spaced review
def reviews_due(prof, today: date) -> list[str]:
    d = today.isoformat()
    return [t.id for t in TOPICS
            if (r := prof.guided.get(t.id)) and r.get("stage") == "spaced" and r.get("due") and r["due"] <= d]


def _last_scores(prof) -> dict:
    """micro id -> (last score, last time), from the exercise history."""
    last: dict = {}
    for e in prof.history:
        mid = micro_of(e.get("topic", ""), e.get("kind", ""))
        if mid:
            last[mid] = (float(e.get("score", 0.0)), e.get("t") or "")
    return last


def review_session(prof, today: date, rng: random.Random) -> dict | None:
    """Today's review session (kept in the profile until it is finished): the due topics,
    interleaved, 2 exercises each (3 if only one topic), from the micro-topics with the
    weakest / oldest results. None when nothing is due."""
    cur = prof.guided.get("_review")
    if isinstance(cur, dict) and cur.get("date") == today.isoformat() and not _review_done(cur):
        return cur
    due = reviews_due(prof, today)
    if not due:
        return None
    last = _last_scores(prof)
    items = []
    k = 3 if len(due) == 1 else 2
    for tid in due:
        ms = sorted(MICROS.get(tid, []), key=lambda m: (last.get(m.id, (0.0, ""))[0] >= PASS,
                                                        last.get(m.id, (0.0, ""))[1], rng.random()))
        for j in range(k):
            m = ms[j % len(ms)]
            seed = rng.randrange(10 ** 9)
            gen, _ = make(m.id, seed)
            items.append({"topic": tid, "micro": m.id, "gen": gen, "seed": seed, "score": None})
    rng.shuffle(items)
    sess = {"date": today.isoformat(), "items": items}
    prof.guided["_review"] = sess
    _touch(prof)
    return sess


def _review_done(sess: dict) -> bool:
    return all(it.get("score") is not None for it in sess.get("items", []))


def review_next(sess: dict) -> int | None:
    for k, it in enumerate(sess.get("items", [])):
        if it.get("score") is None:
            return k
    return None


def review_answer(prof, k: int, score: float, today: date, cur: dict | None = None) -> dict:
    """Score of item k of today's session; when all the items of a topic are answered, its
    average moves the topic's review box. Returns {"topic", "done_topic", "box", "due", "left"}."""
    sess = prof.guided.get("_review")
    if not isinstance(sess, dict) or not 0 <= k < len(sess.get("items", [])):
        return {"stale": True}
    it = sess["items"][k]
    if cur is not None and any(it.get(f) != cur.get(f) for f in ("micro", "gen", "seed")):
        return {"stale": True}
    if it.get("score") is not None:
        return {"stale": True}
    it["score"] = round(float(score), 3)
    tid = it["topic"]
    mine = [x for x in sess["items"] if x["topic"] == tid]
    out = {"topic": tid, "done_topic": False, "left": sum(1 for x in sess["items"] if x.get("score") is None)}
    if all(x.get("score") is not None for x in mine):
        avg = sum(x["score"] for x in mine) / len(mine)
        rec = review_result(prof, tid, avg, today)
        out.update(done_topic=True, avg=round(avg, 3), box=rec.get("box"), due=rec.get("due"))
    _touch(prof)
    return out


def review_result(prof, tid: str, score: float, today: date) -> dict:
    """Average of a topic's review exercises → next review (box up if ≥ PASS, else tomorrow)."""
    rec = _rec(prof, tid)
    if rec.get("stage") != "spaced":
        return rec
    box = rec.get("box", 0)
    box = min(box + 1, len(REVIEW_DAYS) - 1) if float(score) >= PASS else 0
    rec.update({"box": box, "reviews": rec.get("reviews", 0) + 1, "last": today.isoformat(),
                "due": (today + timedelta(days=REVIEW_DAYS[box])).isoformat()})
    _touch(prof, rec)
    return rec


# ------------------------------------------------------------------ where to resume, overview
def path_next(prof, today: date) -> dict:
    """Where «Oggi» resumes: the topic touched last if unfinished, else the first unfinished
    one of the path. {"kind": "lesson"|"series"|"done", ...}."""
    order = [t.id for t in path_topics()]
    cur = prof.guided.get("_current")
    if cur in BY_ID and BY_ID[cur].extra and stage(prof, cur) != "spaced":
        order = order + [cur]                    # an extra topic opened on purpose
    if cur not in order or stage(prof, cur) == "spaced":
        cur = next((t for t in order if stage(prof, t) != "spaced"), None)
    reviews = reviews_due(prof, today)
    if cur is None:
        return {"kind": "done", "reviews": reviews}
    t = BY_ID[cur]
    base = {"topic": cur, "title": t.title_it, "ref": t.ref, "extra": t.extra, "reviews": reviews,
            "no": order.index(cur) + 1, "of": len(path_topics())}
    if stage(prof, cur) == "lesson":
        return {"kind": "lesson", **base}
    s = _series(prof.guided[cur], cur)
    return {"kind": "series", "passed": len(s["passed"]), "total": len(MICROS.get(cur, [])),
            "progress": series_progress(s, cur), **base}


def overview(prof, today: date) -> list[dict]:
    """Per topic: PROGRESS (stage, series, review) and, separately, MASTERY (padronanza)."""
    out = []
    d = today.isoformat()
    for t in TOPICS:
        st = stage(prof, t.id)
        rec = prof.guided.get(t.id) or {}
        s = rec.get("series") or {}
        ts = prof.stats(t.id) if t.id in prof.topics else None
        out.append({"topic": t.id, "title": t.title_it, "ref": t.ref, "extra": t.extra, "stage": st,
                    "unlocked": unlocked(prof, t.id),
                    "passed": len(s.get("passed", [])), "total": len(MICROS.get(t.id, [])),
                    "progress": series_progress(s, t.id) if st == "series" else (1.0 if st == "spaced" else 0.0),
                    "due": rec.get("due"), "due_now": st == "spaced" and bool(rec.get("due")) and rec["due"] <= d,
                    "box": rec.get("box"), "reviews": rec.get("reviews", 0),
                    "mastery": ts.mastery if ts else 0.0, "attempts": ts.attempts if ts else 0})
    return out


def micro_rows(prof, tid: str) -> list[dict]:
    """The micro-topics of a topic with their state in the series."""
    rec = prof.guided.get(tid) or {}
    s = rec.get("series") or {}
    passed, streak = set(s.get("passed", [])), s.get("streak", {})
    done = stage(prof, tid) == "spaced"
    return [{"id": m.id, "title": m.title, "level": m.level, "streak": min(streak.get(m.id, 0), m.level),
             "passed": done or m.id in passed} for m in MICROS.get(tid, [])]


# ------------------------------------------------------------------ sync
def _answered(sess) -> int:
    return sum(1 for it in (sess or {}).get("items", []) if it.get("score") is not None)


def merge_path(mine: dict, theirs: dict, mine_t: str, theirs_t: str) -> int:
    """Merge another copy's path into `mine` (in place); returns how many records changed.
    Progress only moves forward: the further stage wins; two series are united (micro-topics
    passed on either device stay passed, best streaks kept); two reviews keep the copy with
    more review sessions (then the later one)."""
    changed = 0
    for tid, b in theirs.items():
        if tid.startswith("_") or not isinstance(b, dict):
            continue
        a = mine.get(tid)
        if not isinstance(a, dict):
            mine[tid] = _copy(b)
            changed += 1
            continue
        new = _merge_rec(a, b)
        if new != a:
            mine[tid] = new
            changed += 1
    newer = theirs_t > mine_t
    if newer and theirs.get("_current") and theirs.get("_current") != mine.get("_current"):
        mine["_current"] = theirs["_current"]
    ra, rb = mine.get("_review"), theirs.get("_review")
    if isinstance(rb, dict) and rb != ra:
        if not isinstance(ra, dict) or rb.get("date", "") > ra.get("date", "") or (
                rb.get("date") == ra.get("date") and (_answered(rb), newer) > (_answered(ra), False)):
            mine["_review"] = _copy(rb)
            changed += 1
    return changed


def _copy(x):
    import copy
    return copy.deepcopy(x)


def _merge_rec(a: dict, b: dict) -> dict:
    sa, sb = a.get("stage", "lesson"), b.get("stage", "lesson")
    if RANK.get(sb, 0) != RANK.get(sa, 0):
        win = _copy(b if RANK.get(sb, 0) > RANK.get(sa, 0) else a)
        win["open"] = bool(a.get("open") or b.get("open")) or None
        if win["open"] is None:
            del win["open"]
        return win
    later = b if (b.get("t") or "") > (a.get("t") or "") else a
    out = _copy(later)
    if a.get("open") or b.get("open"):
        out["open"] = True
    if sa == "series":
        x, y = a.get("series") or {}, b.get("series") or {}
        passed = list(dict.fromkeys((x.get("passed") or []) + (y.get("passed") or [])))
        known = list(dict.fromkeys((x.get("known") or []) + (y.get("known") or [])))
        first = (later.get("series") or {}).get("todo") or []
        other = (y if later is a else x).get("todo") or []
        todo = [m for m in dict.fromkeys(first + other) if m not in passed]
        streak = {m: max((x.get("streak") or {}).get(m, 0), (y.get("streak") or {}).get(m, 0))
                  for m in set(x.get("streak") or {}) | set(y.get("streak") or {}) if m not in passed}
        s = {"todo": todo, "passed": passed, "known": known, "streak": streak,
             "tries": max(x.get("tries", 0), y.get("tries", 0))}
        cur = (later.get("series") or {}).get("current")
        if cur and cur.get("micro") in todo:
            s["current"] = cur
        out["series"] = s
        if not todo and known:                  # every micro-topic passed between the two copies
            fin = max(a.get("t") or "", b.get("t") or "")[:10] or date.today().isoformat()
            out.update({"stage": "spaced", "box": 0, "reviews": 0, "finished": fin,
                        "due": (date.fromisoformat(fin) + timedelta(days=REVIEW_DAYS[0])).isoformat()})
    elif sa == "spaced":
        ka = (a.get("reviews", 0), a.get("last") or "", a.get("t") or "")
        kb = (b.get("reviews", 0), b.get("last") or "", b.get("t") or "")
        out = _copy(b if kb > ka else a)
        if a.get("open") or b.get("open"):
            out["open"] = True
    return out
