"""Persistent progress profile: mastery per topic + spaced repetition (Leitner boxes).

Stored as JSON in $GAL_TRAINER_HOME/profile.json (default ~/.gal_trainer/).
"""
from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

INTERVALS = [0, 1, 2, 4, 7, 14]  # days until the next review, per Leitner box
MASTERED = 0.75                  # mastery needed to call a topic "mastered"
MIN_ATTEMPTS = 3                 # ... and at least this many exercises
PREREQ_OK = 0.6                  # mastery of a prerequisite needed to move on
DEFAULT_EXAM_DATE = "2027-01-18"
PAST_WEIGHT = 2.0                # a real past exam counts like 2 ordinary results (exam format)
HISTORY_KEEP = 2000              # exercises kept in the history (used by sync merges)
SELF_GRADES = {"y": 1.0, "yes": 1.0, "s": 1.0, "si": 1.0, "sì": 1.0, "giusta": 1.0, "giusto": 1.0,
               "p": 0.5, "partly": 0.5, "parziale": 0.5, "in parte": 0.5, "sbagliata": 0.0, "sbagliato": 0.0,
               "n": 0.0, "no": 0.0}


def parse_grade(txt: str) -> float | None:
    """y / p / n, a fraction of 1 (0.7), a percentage (70%) or points (5/8) -> score in [0, 1]."""
    t = txt.strip().lower()
    if t in SELF_GRADES:
        return SELF_GRADES[t]
    try:
        if t.endswith("%"):
            v = float(t[:-1]) / 100
        elif "/" in t:
            a, b = t.split("/", 1)
            v = float(a) / float(b)
        else:
            v = float(t.replace(",", "."))
    except (ValueError, ZeroDivisionError):
        return None
    return v if 0.0 <= v <= 1.0 else None


def home_dir() -> Path:
    return Path(os.environ.get("GAL_TRAINER_HOME", Path.home() / ".gal_trainer"))


@dataclass
class TopicStats:
    mastery: float = 0.0
    attempts: int = 0
    correct: int = 0
    box: int = 0
    due: str | None = None       # ISO date of the next review
    last: str | None = None      # ISO datetime of the last exercise
    lesson_seen: bool = False

    @property
    def started(self) -> bool:
        return self.attempts > 0

    @property
    def mastered(self) -> bool:
        """High mastery, enough attempts, and the latest answer was not a failure (box 0)."""
        return self.mastery >= MASTERED and self.attempts >= MIN_ATTEMPTS and self.box >= 1

    def is_due(self, today: date) -> bool:
        return self.started and (self.due is None or date.fromisoformat(self.due) <= today)


def _apply(st: TopicStats, score: float, weight: float, now: datetime) -> None:
    """One exercise result → mastery (running mean, then moving average), Leitner box, due date."""
    st.attempts += 1
    if score >= 0.999:
        st.correct += 1
    alpha = max(0.25, 1.0 / st.attempts)
    if weight != 1.0:
        alpha = 1.0 - (1.0 - alpha) ** weight if alpha < 1.0 else 1.0
    st.mastery = round(st.mastery + alpha * (score - st.mastery), 4)
    if score >= 0.999:
        st.box = min(st.box + 1, len(INTERVALS) - 1)
    elif score < 0.5:
        st.box = 0
    st.due = (now.date() + timedelta(days=INTERVALS[st.box])).isoformat()
    st.last = now.isoformat(timespec="seconds")


def _hkey(e: dict) -> tuple:
    if e.get("id"):
        return ("id", e["id"])
    return (e.get("t"), e.get("topic"), e.get("kind"), e.get("score"), e.get("source"), e.get("weight", 1.0))


def _jkey(e: dict) -> str:
    return json.dumps(e, sort_keys=True, ensure_ascii=False)


@dataclass
class Profile:
    topics: dict[str, TopicStats] = field(default_factory=dict)
    exams: list[dict] = field(default_factory=list)
    history: list[dict] = field(default_factory=list)
    exam_date: str = DEFAULT_EXAM_DATE
    bank: dict[str, dict] = field(default_factory=dict)   # official items: {id: {attempts, best, last}}
    past_exams: list[dict] = field(default_factory=list)  # real past papers, graded by hand
    plan: list[dict] = field(default_factory=list)        # scheduled timed papers [{date, paper, done}]
    exam_date_t: str = ""      # when exam_date was last set (ISO datetime), for sync merges
    plan_t: str = ""           # when the plan was last (re)built
    guided: dict = field(default_factory=dict)            # guided path (gal/study.py): progress, not mastery
    guided_t: str = ""         # when the guided path last changed
    path: Path | None = None

    # ------------------------------------------------------------ persistence
    @staticmethod
    def load(path: Path | None = None) -> "Profile":
        path = path or home_dir() / "profile.json"
        if not path.exists():
            return Profile(path=path)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            backup = path.with_suffix(".corrupt.json")
            path.replace(backup)
            return Profile(path=path)
        p = Profile.from_dict(raw)
        p.path = path
        return p

    @staticmethod
    def from_dict(raw: dict) -> "Profile":
        """Build a profile from its JSON form (a saved profile or a sync export)."""
        if not isinstance(raw, dict) or not isinstance(raw.get("topics", {}), dict):
            raise ValueError("non è un profilo del GAL trainer")
        fields = set(TopicStats.__dataclass_fields__)
        p = Profile()
        p.topics = {k: TopicStats(**{f: x for f, x in v.items() if f in fields})
                    for k, v in raw.get("topics", {}).items()}
        p.exams = list(raw.get("exams", []))
        p.history = list(raw.get("history", []))
        p.exam_date = raw.get("exam_date", DEFAULT_EXAM_DATE)
        p.bank = dict(raw.get("bank", {}))
        p.past_exams = list(raw.get("past_exams", []))
        p.plan = list(raw.get("plan", []))
        p.exam_date_t = raw.get("exam_date_t", "")
        p.plan_t = raw.get("plan_t", "")
        p.guided = dict(raw.get("guided", {})) if isinstance(raw.get("guided", {}), dict) else {}
        p.guided_t = raw.get("guided_t", "")
        return p

    def to_dict(self, history_keep: int = 0) -> dict:
        """JSON form. `history_keep` shortens the history (the browser keeps a copy small enough
        for its document store); merges stay correct on shortened histories (see merge)."""
        keep = history_keep or HISTORY_KEEP
        return {"version": 1, "topics": {k: asdict(v) for k, v in self.topics.items()},
                "exams": self.exams, "history": self.history[-keep:], "exam_date": self.exam_date,
                "bank": self.bank, "past_exams": self.past_exams, "plan": self.plan,
                "exam_date_t": self.exam_date_t, "plan_t": self.plan_t,
                "guided": self.guided, "guided_t": self.guided_t}

    def save(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = self.to_dict()
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".profile", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        os.replace(tmp, self.path)

    # ------------------------------------------------------------ updates
    def stats(self, topic_id: str) -> TopicStats:
        if topic_id not in self.topics:
            self.topics[topic_id] = TopicStats()
        return self.topics[topic_id]

    def record(self, topic_id: str, score: float, kind: str = "", now: datetime | None = None,
               source: str = "practice", weight: float = 1.0) -> TopicStats:
        """Register one exercise with score in [0, 1]. `weight` w > 1 moves mastery as much as
        w identical results would (alpha_w = 1 - (1 - alpha)^w), but counts as one attempt."""
        now = now or datetime.now()
        score = max(0.0, min(1.0, float(score)))
        st = self.stats(topic_id)
        _apply(st, score, weight, now)
        entry = {"t": st.last, "topic": topic_id, "kind": kind, "score": round(score, 3), "source": source,
                 "id": os.urandom(5).hex()}          # tells apart two equal results in the same second
        if weight != 1.0:
            entry["weight"] = weight
        self.history.append(entry)
        return st

    def record_item(self, item_id: str, score: float, now: datetime | None = None) -> dict:
        """Progress on one official exercise (also counted in the topic's mastery by the caller)."""
        now = now or datetime.now()
        st = self.bank.setdefault(item_id, {"attempts": 0, "best": 0.0, "last": None})
        st["attempts"] += 1
        st["best"] = round(max(st["best"], float(score)), 3)
        st["last"] = now.isoformat(timespec="seconds")
        return st

    def item_done(self, item_id: str) -> bool:
        return self.bank.get(item_id, {}).get("best", 0.0) >= 0.999

    def mark_lesson(self, topic_id: str) -> None:
        self.stats(topic_id).lesson_seen = True

    def add_exam(self, result: dict) -> None:
        self.exams.append(result)

    def add_past_exam(self, paper: str, exercises: list[dict], taken: str | None = None,
                      grader: str = "self", minutes: float | None = None, total: tuple | None = None,
                      now: datetime | None = None, **extra) -> dict:
        """A real past paper done and graded outside the trainer (by the student or another agent).
        exercises: [{"topics": [ids], "got": float, "max": float}] (may be empty if only the total
        is known: total = (got, max)). Each exercise feeds the mastery of its topics with weight
        PAST_WEIGHT, because past papers show the real exam format."""
        now = now or datetime.now()
        got = sum(e["got"] for e in exercises) if exercises else float(total[0])
        mx = sum(e["max"] for e in exercises) if exercises else float(total[1])
        if mx <= 0 or not 0 <= got <= mx:
            raise ValueError("i punti devono soddisfare 0 <= ottenuti <= max, con max > 0")
        rec = {"paper": paper, "taken": taken or now.date().isoformat(), "grader": grader,
               "points": round(got, 2), "max": round(mx, 2), "grade": round(30 * got / mx, 1),
               "exercises": exercises, "recorded": now.isoformat(timespec="seconds")}
        if minutes is not None:
            rec["minutes_used"] = minutes
        rec.update(extra)
        for e in exercises:
            for tid in e.get("topics", []):
                self.record(tid, e["got"] / e["max"], "past-exam", now=now, source="past-exam",
                            weight=PAST_WEIGHT)
        self.past_exams.append(rec)
        return rec

    def papers_done(self) -> set[str]:
        return {e["paper_id"] for e in self.past_exams if e.get("paper_id")}

    def readiness(self, last: int = 5) -> tuple[float, int] | None:
        """Weighted mean grade /30 of the latest `last` exam results: mock exams weight 1, real
        past papers PAST_WEIGHT. Returns (grade, number of results used) or None."""
        res = [(e.get("date", ""), float(e["grade"]), 1.0) for e in self.exams if "grade" in e]
        res += [(e.get("taken", ""), float(e["grade"]), PAST_WEIGHT) for e in self.past_exams]
        res = sorted(res, key=lambda r: r[0])[-last:]
        if not res:
            return None
        w = sum(r[2] for r in res)
        return round(sum(r[1] * r[2] for r in res) / w, 1), len(res)

    def set_exam_date(self, iso: str, now: datetime | None = None) -> None:
        date.fromisoformat(iso)
        self.exam_date = iso
        self.exam_date_t = (now or datetime.now()).isoformat(timespec="seconds")

    # ------------------------------------------------------------ manual sync (terminal ⇄ browser)
    def merge(self, other: "Profile") -> dict:
        """Merge another copy of the profile into this one, keeping the best of both and never
        counting an exercise twice. Returns a short report {what: count}.

        • topics: start from the copy used more recently (later `last`) and replay on it the
          exercises that only the other copy's history contains;
        • official items: best score = max, attempts = max, last = latest;
        • history, mock exams, past papers: union without duplicates;
        • plan: the more recently built plan, plus every session done on either side;
        • exam date: the one set most recently;
        • guided path: progress only moves forward (study.merge_path)."""
        rep = {"argomenti aggiornati": 0, "esercizi aggiunti": 0, "esercizi ufficiali": 0,
               "simulazioni": 0, "temi passati": 0, "sessioni del piano": 0, "percorso": 0}
        mine_keys = {_hkey(e) for e in self.history}
        theirs_keys = {_hkey(e) for e in other.history}
        # a history only reaches back so far (it is shortened when saved): an older entry missing
        # from it may already be inside that copy's statistics, so it is never replayed there
        mine_from = min((e.get("t") or "" for e in self.history), default="")
        theirs_from = min((e.get("t") or "" for e in other.history), default="")
        for tid in sorted(set(self.topics) | set(other.topics)):
            a, b = self.topics.get(tid), other.topics.get(tid)
            if b is None:
                continue
            if a is None:
                self.topics[tid] = TopicStats(**asdict(b))
                rep["argomenti aggiornati"] += 1
                continue
            # base = the more recent copy; replay the other copy's exclusive entries on it
            base_is_mine = (a.last or "") >= (b.last or "")
            base = TopicStats(**asdict(a if base_is_mine else b))
            src, known = (other.history, mine_keys) if base_is_mine else (self.history, theirs_keys)
            horizon = (mine_from if base_is_mine else theirs_from) or (base.last or "")
            extra = sorted((e for e in src if e.get("topic") == tid and _hkey(e) not in known
                            and (e.get("t") or "") >= horizon),
                           key=lambda e: e.get("t") or "")
            last = base.last
            for e in extra:
                try:
                    when = datetime.fromisoformat(e["t"])
                except (KeyError, TypeError, ValueError):
                    when = datetime.now()
                _apply(base, float(e.get("score", 0.0)), float(e.get("weight", 1.0)), when)
            if extra and last and (base.last or "") < last:      # replayed older entries: keep the latest time
                base.last = last
            base.lesson_seen = a.lesson_seen or b.lesson_seen
            if asdict(base) != asdict(a):
                rep["argomenti aggiornati"] += 1
            self.topics[tid] = base
        hist = {_hkey(e): e for e in self.history}
        for e in other.history:
            if _hkey(e) not in hist:
                hist[_hkey(e)] = e
                rep["esercizi aggiunti"] += 1
        self.history = sorted(hist.values(), key=lambda e: (e.get("t") or "", e.get("id") or ""))
        for iid, b in other.bank.items():
            a = self.bank.get(iid)
            if a is None:
                self.bank[iid] = dict(b)
                rep["esercizi ufficiali"] += 1
                continue
            new = {"attempts": max(a.get("attempts", 0), b.get("attempts", 0)),
                   "best": max(a.get("best", 0.0), b.get("best", 0.0)),
                   "last": max(a.get("last") or "", b.get("last") or "") or None}
            if new != {k: a.get(k) for k in new}:
                rep["esercizi ufficiali"] += 1
            self.bank[iid] = new
        for attr, what in (("exams", "simulazioni"), ("past_exams", "temi passati")):
            mine = getattr(self, attr)
            seen = {_jkey(e) for e in mine}
            for e in getattr(other, attr):
                if _jkey(e) not in seen:
                    mine.append(e)
                    seen.add(_jkey(e))
                    rep[what] += 1
            mine.sort(key=lambda e: e.get("recorded") or e.get("taken") or e.get("date") or "")
        rep["sessioni del piano"] = self._merge_plan(other)
        from .study import merge_path
        rep["percorso"] = merge_path(self.guided, other.guided, self.guided_t, other.guided_t)
        self.guided_t = max(self.guided_t, other.guided_t)
        if other.exam_date_t > self.exam_date_t or (not self.exam_date_t and not other.exam_date_t
                                                     and self.exam_date == DEFAULT_EXAM_DATE):
            if other.exam_date != self.exam_date:
                rep["data dell'esame"] = other.exam_date
            self.exam_date, self.exam_date_t = other.exam_date, max(self.exam_date_t, other.exam_date_t)
        return rep

    def _merge_plan(self, other: "Profile") -> int:
        if not other.plan:
            return 0
        if not self.plan or other.plan_t > self.plan_t:
            base, extra = [dict(s) for s in other.plan], self.plan
            self.plan_t = other.plan_t
        else:
            base, extra = [dict(s) for s in self.plan], other.plan
        changed = 0 if base == self.plan else len(base)
        by_paper = {s["paper"]: s for s in base}
        for s in extra:
            if not s.get("done"):
                continue
            t = by_paper.get(s["paper"])
            if t is None:
                base.append(dict(s))
                changed += 1
            elif not t.get("done"):
                t.update(done=True, result=s.get("result", t.get("result")), date=s.get("date", t["date"]))
                changed += 1
        base.sort(key=lambda s: s["date"])
        self.plan = base
        return changed

    def days_to_exam(self, today: date | None = None) -> int | None:
        try:
            return (date.fromisoformat(self.exam_date) - (today or date.today())).days
        except ValueError:
            return None
