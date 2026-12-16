"""JSON bridge between the browser version (web/, running this package in Pyodide) and the
trainer engine. The page calls `call(name, args_json)` and gets a JSON string back; every
answer is checked by the same Answer classes as the terminal, so both versions grade alike.

State lives in one Session: the profile (persisted by the page: localStorage or the
artifact's storage, and exported/imported as a .json file for the manual sync with the
terminal), the exercises being answered, the paper or mock exam being sat.

No UI library is imported here (rich / prompt_toolkit are not available in the browser).
"""
from __future__ import annotations

import json
import random
from datetime import date, datetime

from .core.fmt import reflow
from .core.parse import ParseError
from .exercise import (AffineAns, ChoiceAns, DiagonalizerAns, EquationsAns, Exercise, IntAns,
                       MatrixAns, MaybeMatrixAns, MultiChoiceAns, OpenAns, PolyAns, RealAns,
                       RealVectorAns, ScalarAns, ScalarSetAns, ScaledVectorsAns, SpanAns,
                       VectorAns, YesNoAns)
from .profile import MASTERED, PAST_WEIGHT, Profile, parse_grade
from .topics import BY_ID, TOPICS

ACTION_IT = {"learn": "impara", "practice": "esercizi", "review": "ripasso",
             "exam": "simulazione d'esame", "paper": "tema d'esame", "official": "materiale ufficiale"}
WEEKDAYS_IT = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
OFFICIAL_SHARE = 0.3


class ApiError(Exception):
    pass


# ------------------------------------------------------------------ answer widgets
def widget(a) -> dict:
    """How the page should let the student type this answer (it always ends up as the text
    syntax the parser reads, so the checking is the terminal's)."""
    from .bank.tasks import CharpolyMatrixAns, CompleteAns
    from .topics.ch2 import CompleteBasisAns
    if getattr(a, "self_assessed", False) or isinstance(a, OpenAns):
        return {"type": "open"}
    if isinstance(a, YesNoAns):
        return {"type": "yesno"}
    if isinstance(a, MultiChoiceAns):
        return {"type": "choice", "multi": True, "options": list(a.options)}
    if isinstance(a, ChoiceAns):
        return {"type": "choice", "multi": False, "options": list(a.options)}
    if isinstance(a, MaybeMatrixAns):          # the size must not give away "not defined"
        return {"type": "matrix", "rows": 2, "cols": 2, "resizable": True, "undefined": True}
    if isinstance(a, MatrixAns):
        return {"type": "matrix", "rows": a.M.m, "cols": a.M.n, "resizable": False}
    if isinstance(a, DiagonalizerAns):
        return {"type": "matrix", "rows": a.A.n, "cols": a.A.n, "resizable": False}
    if isinstance(a, CharpolyMatrixAns):
        return {"type": "matrix", "rows": a.p.degree, "cols": a.p.degree, "resizable": False}
    if isinstance(a, (VectorAns, RealVectorAns)):
        return {"type": "vector", "n": len(a.v)}
    if isinstance(a, CompleteBasisAns):
        return {"type": "vector", "n": len(a.vs[0])}
    if isinstance(a, CompleteAns):
        return {"type": "vectors", "n": a.n, "count": a.need, "none": False}
    if isinstance(a, SpanAns):
        return {"type": "vectors", "n": a.n, "count": None, "none": True}
    if isinstance(a, ScaledVectorsAns):
        return {"type": "vectors", "n": len(a.vs[0]) if a.vs else 1, "count": len(a.vs), "none": False}
    if isinstance(a, AffineAns):
        return {"type": "affine", "n": a.n, "none": True}
    if isinstance(a, EquationsAns):
        return {"type": "equations", "vars": list(a.names)}
    if isinstance(a, PolyAns):
        return {"type": "poly", "var": a.var}
    if isinstance(a, ScalarSetAns):
        return {"type": "set"}
    if isinstance(a, (IntAns, ScalarAns, RealAns)):
        return {"type": "number"}
    return {"type": "text"}


def part_payload(k: int, p) -> dict:
    return {"index": k, "label": p.label, "hint": p.answer.fmt_hint, "widget": widget(p.answer),
            "self_assessed": bool(getattr(p.answer, "self_assessed", False))}


def _check(a, text: str):
    """(Check, None) or (None, error message) — unreadable input is never counted as wrong."""
    try:
        return a.check(text), None
    except ParseError as e:
        return None, str(e)
    except (ValueError, ZeroDivisionError, ArithmeticError, IndexError, KeyError, TypeError) as e:
        return None, f"non riesco a leggerla ({e})"


def _topic_row(prof: Profile, t, today: date) -> dict:
    st = prof.stats(t.id)
    return {"id": t.id, "ref": t.ref, "title": t.title_it, "title_en": t.title, "chapter": t.chapter,
            "extra": t.extra, "mastery": st.mastery, "attempts": st.attempts, "correct": st.correct,
            "mastered": st.mastered, "started": st.started, "lesson_seen": st.lesson_seen,
            "due": st.due, "due_now": st.is_due(today), "stage": _stage(prof, t.id)}


def _stage(prof: Profile, tid: str) -> str:
    from .study import stage
    return stage(prof, tid)


class _Run:
    """An exercise being answered part by part (practice / official item)."""

    def __init__(self, ex: Exercise, topic: str, source: str, item_id: str | None = None):
        self.ex, self.topic, self.source, self.item_id = ex, topic, source, item_id
        self.results: list[dict | None] = [None] * len(ex.parts)
        self.finished: dict | None = None
        self.guided: dict | None = None     # {"kind": "series", "topic", "cur"} | {"kind": "review", "k", "cur"}


# ------------------------------------------------------------------ session
class Session:
    def __init__(self, profile: Profile | None = None, seed: int | None = None):
        self.prof = profile or Profile()
        self.rng = random.Random(seed)
        self.today: date | None = None
        self.runs: dict[str, _Run] = {}
        self.counter = 0
        self.paper: dict | None = None
        self.mock: dict | None = None
        self.official_share = OFFICIAL_SHARE
        self.math = False      # the page typesets LaTeX (KaTeX loaded): formulas come as \( \) / \[ \]

    # ---------------------------------------------------------- helpers
    def day(self) -> date:
        return self.today or date.today()

    def bank(self):
        from .bank import get_bank
        return get_bank()

    def _token(self) -> str:
        self.counter += 1
        return f"x{self.counter}"

    def _run(self, token: str) -> _Run:
        run = self.runs.get(token)
        if run is None:
            raise ApiError("esercizio scaduto: generane uno nuovo")
        return run

    def _start(self, ex: Exercise, topic: str, source: str, item_id: str | None = None) -> dict:
        tok = self._token()
        self.runs[tok] = _Run(ex, topic, source, item_id)
        if len(self.runs) > 30:                      # keep memory small on phones
            for old in list(self.runs)[:-30]:
                del self.runs[old]
        t = BY_ID.get(topic)
        return {"token": tok, "topic": topic, "topic_title": t.title_it if t else topic,
                "kind": ex.kind, "item_id": item_id, "prompt": ex.prompt,
                "parts": [part_payload(k, p) for k, p in enumerate(ex.parts)]}

    # ---------------------------------------------------------- overview, topics, lessons
    def overview(self, args=None) -> dict:
        from .papers import due_session, next_session
        from .planner import advise
        today = self.day()
        adv = advise(self.prof, today)
        chapters: list[dict] = []
        for t in TOPICS:
            if not chapters or chapters[-1]["name"] != t.chapter:
                chapters.append({"name": t.chapter, "topics": []})
            chapters[-1]["topics"].append(_topic_row(self.prof, t, today))
        core = [t for t in TOPICS if not t.extra]
        due = due_session(self.prof.plan, today) if self.prof.plan else None
        nxt = next_session(self.prof.plan, today) if self.prof.plan and not due else None
        bank = self.bank()

        def sess(s):
            if not s:
                return None
            src = bank.sources.get(s["paper"])
            return {"date": s["date"], "paper": s["paper"], "title": src.title if src else s["paper"],
                    "today": s["date"] == today.isoformat()}
        ready = self.prof.readiness()
        return {"today": today.isoformat(), "exam_date": self.prof.exam_date,
                "days_to_exam": self.prof.days_to_exam(today),
                "advice": {"action": adv.action, "action_it": ACTION_IT.get(adv.action, adv.action),
                           "topic": adv.topic.id if adv.topic else None,
                           "topic_title": adv.topic.title_it if adv.topic else None,
                           "reason": adv.reason, "source": adv.source},
                "plan_due": sess(due), "plan_next": sess(nxt),
                "readiness": {"grade": ready[0], "n": ready[1]} if ready else None,
                "started": sum(1 for t in TOPICS if self.prof.stats(t.id).started),
                "mastered": sum(1 for t in core if self.prof.stats(t.id).mastered),
                "core": len(core), "chapters": chapters}

    def lesson(self, args) -> dict:
        t = BY_ID.get(args.get("topic", ""))
        if t is None:
            raise ApiError("argomento sconosciuto")
        examples = []
        for make in t.examples:
            ex = make()
            examples.append({"prompt": ex.prompt, "solution": list(ex.solution), "answer": ex.answer_text()})
        self.prof.mark_lesson(t.id)
        return {"id": t.id, "ref": t.ref, "title": t.title_it, "title_en": t.title, "chapter": t.chapter,
                "extra": t.extra, "prereqs": [{"id": p, "title": BY_ID[p].title_it} for p in t.prereqs if p in BY_ID],
                "sections": [{"head": h, "body": reflow(b)} for h, b in t.lesson],
                "examples": examples, "gens": [{"key": g.key, "title": g.title} for g in t.gens],
                "official": len(self.bank().by_topic(t.id)), "changed": True}

    # ---------------------------------------------------------- exercises
    def exercise(self, args) -> dict:
        t = BY_ID.get(args.get("topic", ""))
        if t is None:
            raise ApiError("argomento sconosciuto")
        gen = args.get("gen")
        if gen:
            g = t.gen(gen)
            ex = g(self.rng)
            ex.topic = t.id
            return self._start(ex, t.id, "practice")
        if args.get("mix", True) and self.official_share and self.rng.random() < self.official_share:
            item = self._unsolved_item(t.id)
            if item is not None:
                return self.item({"id": item})
        ex = t.random_exercise(self.rng)
        return self._start(ex, t.id, "practice")

    def _unsolved_item(self, topic: str) -> str | None:
        from .bank import TaskError, build
        items = [i for i in self.bank().by_topic(topic, auto_only=True) if not self.prof.item_done(i.id)]
        self.rng.shuffle(items)
        for it in items:
            try:
                build(it)
                return it.id
            except TaskError:
                continue
        return None

    def item(self, args) -> dict:
        from .bank import TaskError, build
        bank = self.bank()
        iid = args.get("id", "")
        it = bank.items.get(iid) or bank.items.get(iid.upper())
        if it is None:
            raise ApiError(f"nessun esercizio '{iid}'")
        try:
            ex = build(it)
        except TaskError as e:
            raise ApiError(f"{it.id}: non si può correggere in automatico ({e}); vedi il PDF")
        topic = it.topic if it.topic in BY_ID else TOPICS[0].id
        out = self._start(ex, topic, "bank", it.id)
        out["title"] = it.title()
        return out

    def answer(self, args) -> dict:
        run = self._run(args.get("token", ""))
        k = int(args.get("part", 0))
        if not 0 <= k < len(run.ex.parts):
            raise ApiError("parte inesistente")
        if run.results[k] is not None:
            return {"result": run.results[k], "already": True, "finish": run.finished}
        a = run.ex.parts[k].answer
        res, err = _check(a, str(args.get("text", "")))
        if err is not None:
            return {"parse_error": err, "hint": a.fmt_hint}
        run.results[k] = {"ok": res.ok, "score": 1.0 if res.ok else res.score, "msg": res.msg,
                          "given": str(args.get("text", ""))}
        return {"result": run.results[k], "finish": self._maybe_finish(run)}

    def skip(self, args) -> dict:
        run = self._run(args.get("token", ""))
        k = int(args.get("part", 0))
        if run.results[k] is None:
            p = run.ex.parts[k]
            run.results[k] = {"ok": False, "score": 0.0, "msg": f"saltata — risposta: {p.answer.show()}",
                              "given": None}
        return {"result": run.results[k], "finish": self._maybe_finish(run)}

    def reveal(self, args) -> dict:
        """Model answer of a self-assessed part (shown after the student wrote on paper)."""
        run = self._run(args.get("token", ""))
        p = run.ex.parts[int(args.get("part", 0))]
        return {"model": p.answer.show(), "solution": list(run.ex.solution)}

    def typed(self, args) -> dict:
        """A correct answer in the text syntax (used by the automated tests of the page)."""
        run = self._run(args.get("token", ""))
        return {"text": run.ex.parts[int(args.get("part", 0))].answer.typed()}

    def _maybe_finish(self, run: _Run) -> dict | None:
        if run.finished is not None or any(r is None for r in run.results):
            return run.finished
        score = sum(r["score"] for r in run.results) / len(run.results)
        self_assessed = all(getattr(p.answer, "self_assessed", False) for p in run.ex.parts)
        st = self.prof.record(run.topic, score, run.ex.kind, source=run.source)
        if run.item_id:
            self.prof.record_item(run.item_id, score)
        run.finished = {"score": round(score, 3), "solution": list(run.ex.solution),
                        "answer_text": run.ex.answer_text(), "self_assessed": self_assessed,
                        "open_solution": score < 0.999 and not self_assessed,
                        "mastery": st.mastery, "mastered": st.mastered,
                        "topic": run.topic, "topic_title": BY_ID[run.topic].title_it if run.topic in BY_ID else "",
                        "changed": True}
        if run.guided:
            run.finished["guided"] = self._guided_result(run.guided, score)
        return run.finished

    def _guided_result(self, g: dict, score: float) -> dict:
        from . import study
        from .micro import BY_MICRO
        today = self.day()
        if g["kind"] == "series":
            out = study.series_answer(self.prof, g["topic"], score, today, g["cur"])
            m = BY_MICRO.get(out.get("micro") or "")
            out.update(kind="series", topic=g["topic"], micro_title=m.title if m else "", right=score >= study.PASS)
            return out
        out = study.review_answer(self.prof, g["k"], score, today, g["cur"])
        out.update(kind="review", right=score >= study.PASS)
        return out

    def review(self, args=None) -> dict:
        today = self.day()
        due = sorted((t for t in TOPICS if self.prof.stats(t.id).is_due(today)),
                     key=lambda t: self.prof.stats(t.id).mastery)
        return {"topics": [{"id": t.id, "title": t.title_it, "mastery": self.prof.stats(t.id).mastery} for t in due]}

    def set_math(self, args) -> dict:
        """The page says whether it can typeset LaTeX; without KaTeX the formulas stay as text."""
        self.math = bool(args.get("on"))
        self.runs.clear()                  # exercises already built keep their old rendering: drop them
        return {"math": self.math}

    # ---------------------------------------------------------- guided path (gal/study.py)
    def today_path(self, args=None) -> dict:
        """«Oggi»: where to resume, today's reviews, and the path topic by topic (progress and
        mastery side by side, never mixed)."""
        from . import study
        today = self.day()
        sess = self.prof.guided.get("_review")
        active = None
        if isinstance(sess, dict) and sess.get("date") == today.isoformat() and study.review_next(sess) is not None:
            active = {"done": sum(1 for i in sess["items"] if i.get("score") is not None), "total": len(sess["items"])}
        nxt = study.path_next(self.prof, today)
        nxt["reviews"] = [{"id": t, "title": BY_ID[t].title_it} for t in nxt["reviews"]]
        from .effort import remaining
        return {"next": nxt, "review_active": active, "topics": study.overview(self.prof, today),
                "pass": study.PASS, "review_days": study.REVIEW_DAYS,
                "effort": remaining(self.prof, today, self.bank())}

    def path_topic(self, args) -> dict:
        from . import study
        tid = args.get("topic", "")
        if tid not in BY_ID:
            raise ApiError("argomento sconosciuto")
        row = next(r for r in study.overview(self.prof, self.day()) if r["topic"] == tid)
        from .effort import topic_effort, topic_left
        eff = dict(topic_effort(tid), left=round(topic_left(self.prof, tid), 1)) if not BY_ID[tid].extra else None
        return {**row, "micros": study.micro_rows(self.prof, tid), "effort": eff}

    def path_start(self, args) -> dict:
        """Lesson finished, or "Lo so già": the topic's series starts."""
        from . import study
        tid = args.get("topic", "")
        if tid not in BY_ID:
            raise ApiError("argomento sconosciuto")
        study.start_series(self.prof, tid, self.day())
        return {"topic": tid, "stage": study.stage(self.prof, tid), "changed": True}

    def path_open(self, args) -> dict:
        """«Apri comunque»: a lesson still locked by the path is opened on purpose."""
        from . import study
        tid = args.get("topic", "")
        if tid not in BY_ID:
            raise ApiError("argomento sconosciuto")
        study.open_anyway(self.prof, tid)
        return {"topic": tid, "changed": True}

    def series_next(self, args) -> dict:
        """The current exercise of a topic's series (the same one after a reload)."""
        from . import study
        from .micro import BY_MICRO, MICROS
        tid = args.get("topic", "")
        if tid not in BY_ID:
            raise ApiError("argomento sconosciuto")
        cur = study.series_current(self.prof, tid, self.rng)
        if cur is None:
            return {"stage": study.stage(self.prof, tid), "topic": tid}
        out = self._start(study.build(cur), tid, "series")
        self.runs[out["token"]].guided = {"kind": "series", "topic": tid, "cur": dict(cur)}
        s = self.prof.guided[tid]["series"]
        m = BY_MICRO[cur["micro"]]
        out["series"] = {"micro": m.id, "micro_title": m.title, "level": m.level,
                         "streak": min(s["streak"].get(m.id, 0), m.level), "progress": study.series_progress(s, tid),
                         "passed": len(s["passed"]), "total": len(MICROS.get(tid, []))}
        out["changed"] = True
        return out

    def review_next(self, args=None) -> dict:
        """The next exercise of today's spaced review ({"done": true} when there is none)."""
        from . import study
        from .micro import BY_MICRO
        sess = study.review_session(self.prof, self.day(), self.rng)
        k = study.review_next(sess) if sess else None
        if k is None:
            return {"done": True, "changed": bool(sess)}
        it = sess["items"][k]
        cur = {f: it[f] for f in ("micro", "gen", "seed")}
        out = self._start(study.build(cur), it["topic"], "review")
        self.runs[out["token"]].guided = {"kind": "review", "k": k, "cur": cur}
        out["review"] = {"pos": k + 1, "total": len(sess["items"]), "micro_title": BY_MICRO[it["micro"]].title,
                         "done": sum(1 for i in sess["items"] if i.get("score") is not None)}
        out["changed"] = True
        return out

    # ---------------------------------------------------------- official material
    def sources(self, args=None) -> dict:
        bank = self.bank()
        out = []
        order = {"sheet": 0, "quiz": 1, "esercitazione": 2}
        for src in sorted(bank.sources.values(), key=lambda s: (order.get(s.kind, 3), s.id)):
            if src.kind == "exam":
                continue
            row = {"id": src.id, "title": src.title, "kind": src.kind, "status": src.status, "note": src.note}
            if src.kind == "esercitazione":
                row["solutions"] = [{"pages": s["pages"], "items": s["items"]} for s in src.solutions]
                row["file"] = src.files[0]["path"] if src.files else ""
            else:
                row.update(items=len(src.items), auto=sum(i.auto for i in src.items),
                           done=sum(1 for i in src.items if self.prof.item_done(i.id)))
            out.append(row)
        return {"sources": out}

    def source(self, args) -> dict:
        bank = self.bank()
        src = bank.resolve_source(args.get("id", ""))
        if src is None:
            raise ApiError("fonte sconosciuta")
        items = []
        for it in src.items:
            st = self.prof.bank.get(it.id)
            text = " ".join(it.text.split())
            items.append({"id": it.id, "ref": it.ref, "topic": it.topic, "auto": it.auto,
                          "done": self.prof.item_done(it.id), "best": st["best"] if st else None,
                          "preview": text[:140] + ("…" if len(text) > 140 else ""), "exam": it.exam})
        return {"id": src.id, "title": src.title, "kind": src.kind, "note": src.note, "items": items,
                "todo": [i["id"] for i in items if not i["done"]]}

    def official(self, args) -> dict:
        t = BY_ID.get(args.get("topic", ""))
        if t is None:
            raise ApiError("argomento sconosciuto")
        items = self.bank().by_topic(t.id)
        todo = [i.id for i in items if not self.prof.item_done(i.id)] or [i.id for i in items]
        return {"topic": t.id, "title": t.title_it, "items": todo}

    def quiz_drill(self, args=None) -> dict:
        n = int((args or {}).get("n", 10))
        items = [i for i in self.bank().of_kind("quiz") if i.task == "mcq"]
        fresh = [i for i in items if not self.prof.item_done(i.id)]
        self.rng.shuffle(fresh)
        pick = fresh[:n]
        if len(pick) < n:
            rest = [i for i in items if i not in pick]
            self.rng.shuffle(rest)
            pick += rest[:n - len(pick)]
        return {"items": [i.id for i in pick]}

    def proofs(self, args=None) -> dict:
        items = [i for i in self.bank().items.values() if not i.auto]
        out = []
        for it in items:
            st = self.prof.bank.get(it.id)
            out.append({"id": it.id, "source": it.source.id, "ref": it.ref, "topic": it.topic,
                        "best": st["best"] if st else None, "preview": " ".join(it.text.split())[:100]})
        return {"items": out}

    # ---------------------------------------------------------- exam papers
    def papers(self, args=None) -> dict:
        from .papers import full_points, paper_format, paper_minutes, papers
        out = []
        for src in papers(self.bank()):
            rs = [e for e in self.prof.past_exams if e.get("paper_id") == src.id]
            best = max(rs, key=lambda e: e["grade"]) if rs else None
            out.append({"id": src.id, "title": src.title, "format": paper_format(src),
                        "minutes": paper_minutes(src), "points": full_points(src),
                        "lecturer": (src.paper or {}).get("lecturer", "?"), "date": src.date,
                        "questions": len(src.items), "auto": sum(1 for i in src.items if i.auto),
                        "best": f"{best['scaled']}/{best['scale']:g}" if best and "scaled" in best else None,
                        "planned": any(s["paper"] == src.id and not s.get("done") for s in self.prof.plan)})
        return {"papers": out}

    def exam_info(self, args=None) -> dict:
        from .papers import ORAL_NOTE, ORAL_THRESHOLD, RULES
        return {"lines": [
            RULES["appello"]["label"] + ".",
            "Test: contano solo le risposte scelte. Esercizi: contano il risultato E la correttezza e la "
            "chiarezza del ragionamento, quindi giustifica ogni passaggio (qui: su carta).",
            RULES["itinere"]["label"] + " (capitoli 1-3, facoltativa).",
            "Al primo appello invernale il voto dello scritto è max(PC, 2/3 (PI + PC)).",
            f"Prova teorica: servono ≥ {ORAL_THRESHOLD}/32 allo scritto. " + ORAL_NOTE,
            "Niente libri, appunti o dispositivi elettronici: esercitati sui temi allo stesso modo."]}

    def paper_start(self, args) -> dict:
        from .bank import TaskError, build
        from .papers import RULES, full_points, max_points, paper_format, paper_minutes
        bank = self.bank()
        sid = str(args.get("id") or "").upper()
        if not sid:
            from .papers import due_session, next_session
            s = due_session(self.prof.plan, self.day()) or next_session(self.prof.plan, self.day())
            if not s:
                raise ApiError("nessun piano: crea il piano o scegli un tema")
            sid = s["paper"]
        src = bank.sources.get(sid)
        if src is None or src.kind != "exam":
            raise ApiError(f"nessun tema d'esame '{sid}'")
        timed = bool(args.get("timed", True))
        fmt = paper_format(src)
        notes = []
        if (src.paper or {}).get("points_estimated"):
            notes.append("I punti degli esercizi non sono stampati su questo tema: sono divisi in parti uguali.")
        if (src.paper or {}).get("lecturer") not in (None, "Frapporti"):
            notes.append("Tema di un docente precedente: stessa struttura, a tempo con le regole di quest'anno; "
                         f"punteggio mostrato anche su {full_points(src):g}.")
        questions, built, last_key = [], {}, None
        for k, it in enumerate(src.items):
            q = {"index": k, "item_id": it.id, "ref": it.ref, "points": it.points or 0,
                 "section": it.section, "topic": it.topic}
            setup = ""
            if it.setup and it.exercise_key != last_key:
                setup = reflow(it.setup)
            last_key = it.exercise_key
            try:
                ex = build(it, with_setup=False)
            except TaskError as e:
                q.update(unavailable=str(e), setup=setup, prompt=reflow(it.text), parts=[])
                questions.append(q)
                continue
            built[k] = ex
            q.update(setup=setup, prompt=ex.prompt.split("\n", 1)[1] if "\n" in ex.prompt else ex.prompt,
                     parts=[part_payload(j, p) for j, p in enumerate(ex.parts)])
            questions.append(q)
        self.paper = {"src": src, "built": built, "timed": timed, "pending": None,
                      "started": datetime.now().isoformat(timespec="seconds")}
        return {"id": src.id, "title": src.title, "format": fmt, "rules": RULES[fmt]["label"],
                "minutes": paper_minutes(src), "timed": timed, "points": max_points(src),
                "full_points": full_points(src), "notes": notes, "questions": questions}

    def validate(self, args) -> dict:
        """Is this answer readable? (no correctness feedback: exam conditions)"""
        if args.get("mode") == "mock":
            if not self.mock:
                raise ApiError("nessuna simulazione in corso")
            ex = self.mock["exam"].items[int(args["q"])].exercise
        else:
            if not self.paper:
                raise ApiError("nessun tema in corso")
            ex = self.paper["built"].get(int(args["q"]))
            if ex is None:
                raise ApiError("domanda non disponibile")
        a = ex.parts[int(args.get("part", 0))].answer
        text = str(args.get("text", ""))
        if not text.strip():
            return {"ok": True, "blank": True}
        res, err = _check(a, text)
        return {"ok": err is None, "error": err, "hint": a.fmt_hint}

    def paper_submit(self, args) -> dict:
        from .papers import ItemScore, PaperResult
        if not self.paper:
            raise ApiError("nessun tema in corso")
        P = self.paper
        src = P["src"]
        answers = args.get("answers") or {}
        res = PaperResult(src)
        res.minutes_used = float(args.get("minutes_used", 0) or 0)
        open_parts = []
        for k, it in enumerate(src.items):
            sc = ItemScore(it)
            res.scores.append(sc)
            ex = P["built"].get(k)
            if ex is None:
                sc.note = "non disponibile"
                sc._parts = []
                continue
            given = answers.get(str(k)) or []
            fr = []
            for j, p in enumerate(ex.parts):
                txt = given[j] if j < len(given) else None
                if getattr(p.answer, "self_assessed", False):
                    fr.append(None)
                    sc.answered = True
                    open_parts.append({"q": k, "part": j, "item_id": it.id, "ref": it.ref,
                                       "text": reflow(it.text), "points": it.points or 0,
                                       "model": p.answer.show()})
                    continue
                if not txt or not str(txt).strip():
                    fr.append(0.0)
                    continue
                r, err = _check(p.answer, str(txt))
                if err is not None:
                    fr.append(0.0)
                    sc.note = "risposta illeggibile"
                    continue
                sc.answered = True
                fr.append(1.0 if r.ok else r.score)
            sc._parts = fr
            sc._given = given
        P["pending"] = res
        if open_parts:
            return {"open": open_parts}
        return self._paper_finish()

    def paper_grade(self, args) -> dict:
        if not self.paper or self.paper.get("pending") is None:
            raise ApiError("nessun tema da valutare")
        res = self.paper["pending"]
        for g in args.get("grades", []):
            v = parse_grade(str(g.get("grade", "")))
            if v is None:
                raise ApiError(f"voto non valido: {g.get('grade')!r} (s / p / n, 0.7, 70%, 3/4)")
            sc = res.scores[int(g["q"])]
            parts = sc._parts
            j = int(g.get("part", 0))
            if j < len(parts):
                parts[j] = v
        return self._paper_finish()

    def _paper_finish(self) -> dict:
        from .papers import full_points
        P = self.paper
        res, src = P["pending"], P["src"]
        rows = []
        for k, sc in enumerate(res.scores):
            fr = [0.0 if v is None else v for v in getattr(sc, "_parts", [])]
            ex = P["built"].get(k)
            nparts = len(ex.parts) if ex else 1
            sc.fraction = sum(fr) / nparts if fr else 0.0
            rows.append({"q": k, "ref": sc.item.ref, "topic": sc.item.topic, "points": sc.points,
                         "max": sc.item.points or 0, "note": sc.note or ("" if sc.answered else "in bianco"),
                         "given": getattr(sc, "_given", []), "answer": ex.answer_text() if ex else "",
                         "solution": list(ex.solution) if ex else []})
        exercises = [{"item": sc.item.id, "topics": [sc.item.topic] if sc.item.topic in BY_ID else [],
                      "got": sc.points, "max": float(sc.item.points or 0)}
                     for sc in res.scores if sc.item.points]
        self.prof.add_past_exam(src.title, exercises, grader="trainer + self", minutes=res.minutes_used,
                                paper_id=src.id, scaled=res.scaled, scale=full_points(src), timed=P["timed"])
        for sc in res.scores:
            if sc.answered:
                self.prof.record_item(sc.item.id, sc.fraction)
        for s in self.prof.plan:
            if s["paper"] == src.id and not s.get("done"):
                s["done"] = True
                s["result"] = f"{res.scaled}/{full_points(src):g}"
                break
        p1, m1 = res.section_points("I")
        p2, m2 = res.section_points("II")
        out = {"id": src.id, "title": src.title, "points": res.points, "max": res.max, "scaled": res.scaled,
               "full_points": full_points(src), "sections": {"I": [p1, m1], "II": [p2, m2]},
               "verdict": res.verdict(), "minutes_used": res.minutes_used, "timed": P["timed"],
               "rows": rows, "changed": True}
        self.paper = None
        return {"report": out}

    # ---------------------------------------------------------- mock exam
    def mock_start(self, args) -> dict:
        from .bank import past_exam_exercises
        from .exam import build_exam
        n = max(1, min(int(args.get("n", 6)), 12))
        minutes = args.get("minutes")
        studied = [t.id for t in TOPICS if self.prof.stats(t.id).started]
        pool = studied if args.get("only_started") and 4 <= len(studied) < len(TOPICS) - 2 else None
        exam = build_exam(self.rng, self.prof, n, int(minutes) if minutes else None, pool,
                          past=past_exam_exercises(self.bank(), pool))
        self.mock = {"exam": exam}
        qs = [{"index": k, "topic": it.exercise.topic,
               "topic_title": BY_ID[it.exercise.topic].title_it if it.exercise.topic in BY_ID else "",
               "prompt": it.exercise.prompt,
               "parts": [part_payload(j, p) for j, p in enumerate(it.exercise.parts)]}
              for k, it in enumerate(exam.items)]
        return {"minutes": exam.minutes, "n": len(exam.items), "questions": qs}

    def mock_submit(self, args) -> dict:
        if not self.mock:
            raise ApiError("nessuna simulazione in corso")
        exam = self.mock["exam"]
        answers = args.get("answers") or {}
        used = float(args.get("minutes_used", 0) or 0)
        rows = []
        for k, item in enumerate(exam.items):
            given = answers.get(str(k)) or []
            item.answers, item.scores, item.msgs = [], [], []
            for j, p in enumerate(item.exercise.parts):
                txt = given[j] if j < len(given) else None
                if not txt or not str(txt).strip():
                    item.answers.append(None)
                    item.scores.append(0.0)
                    item.msgs.append("in bianco")
                    continue
                r, err = _check(p.answer, str(txt))
                item.answers.append(str(txt))
                if err is not None:
                    item.scores.append(0.0)
                    item.msgs.append("illeggibile: " + err)
                    continue
                item.scores.append(1.0 if r.ok else r.score)
                item.msgs.append(r.msg)
            ex = item.exercise
            rows.append({"q": k, "topic": ex.topic, "topic_title": BY_ID[ex.topic].title_it if ex.topic in BY_ID else "",
                         "score": round(sum(item.scores), 2), "max": len(ex.parts),
                         "notes": "; ".join(m for m in item.msgs if m), "given": item.answers,
                         "answer": ex.answer_text(), "solution": list(ex.solution)})
        for item in exam.items:
            self.prof.record(item.exercise.topic, item.score, item.exercise.kind, source="exam")
            owners = item.exercise.data.get("part_items")
            if owners:
                per: dict[str, list[float]] = {}
                for k, iid in enumerate(owners):
                    per.setdefault(iid, []).append(item.scores[k] if k < len(item.scores) else 0.0)
                for iid, sc in per.items():
                    self.prof.record_item(iid, sum(sc) / len(sc))
        g = exam.grade30()
        self.prof.add_exam({"date": self.day().isoformat(), "n": len(exam.items), "grade": g,
                            "minutes_used": used, "topics": [i.exercise.topic for i in exam.items],
                            "scores": [round(i.score, 3) for i in exam.items]})
        self.mock = None
        verdict = "sufficiente (≥ 18/30)" if g >= 18 else "non ancora sufficiente (< 18/30)"
        return {"report": {"grade": g, "verdict": verdict, "minutes_used": used, "minutes": exam.minutes,
                           "rows": rows, "changed": True}}

    # ---------------------------------------------------------- plan, exam date, stats
    def plan(self, args=None) -> dict:
        from .effort import plan_entry_hours, remaining
        from .papers import make_plan, paper_format, paper_minutes
        args = args or {}
        bank = self.bank()
        today = self.day()
        msg = ""
        try:
            exam = date.fromisoformat(self.prof.exam_date)
        except ValueError:
            raise ApiError("imposta prima la data dell'esame")
        if args.get("rebuild") or (args.get("create") and not self.prof.plan):
            kept = [s for s in self.prof.plan if s.get("done")]
            done = self.prof.papers_done() | {s["paper"] for s in kept}
            fresh = make_plan(bank, today, exam, done)
            self.prof.plan = kept + fresh
            self.prof.plan_t = datetime.now().isoformat(timespec="seconds")
            msg = (f"Piano di studio: {len(fresh)} temi a tempo dal {today.isoformat()} all'esame del "
                   f"{exam.isoformat()} (due volte a settimana, a giorni alterni nelle ultime 2 settimane).")
        rows = []
        for s in self.prof.plan:
            d = date.fromisoformat(s["date"])
            src = bank.sources.get(s["paper"])
            status = ("fatto" if s.get("done") else "in ritardo" if d < today else "oggi" if d == today else "")
            rows.append({"date": s["date"], "weekday": WEEKDAYS_IT[d.weekday()], "paper": s["paper"],
                         "title": src.title if src else s["paper"],
                         "format": f"{paper_format(src)} {paper_minutes(src)}'" if src else "?",
                         "done": bool(s.get("done")), "result": s.get("result"), "status": status,
                         "hours": plan_entry_hours(bank, s)})
        return {"sessions": rows, "message": msg, "exam_date": self.prof.exam_date,
                "effort": remaining(self.prof, today, bank), "changed": bool(msg)}

    def set_exam_date(self, args) -> dict:
        iso = str(args.get("date", "")).strip()
        try:
            self.prof.set_exam_date(iso)
        except ValueError:
            raise ApiError("usa il formato AAAA-MM-GG")
        return {"exam_date": iso, "days_to_exam": self.prof.days_to_exam(self.day()), "changed": True}

    def stats(self, args=None) -> dict:
        started = [t for t in TOPICS if self.prof.stats(t.id).started]
        core = [t for t in TOPICS if not t.extra]
        total = sum(self.prof.stats(t.id).attempts for t in TOPICS)
        good = sum(self.prof.stats(t.id).correct for t in TOPICS)
        bank = self.bank()
        per = []
        for src in sorted(bank.sources.values(), key=lambda s: s.id):
            if src.items and src.kind in ("sheet", "quiz"):
                per.append({"id": src.id, "done": sum(1 for i in src.items if self.prof.item_done(i.id)),
                            "items": len(src.items)})
        ready = self.prof.readiness()
        weak = sorted(started, key=lambda t: self.prof.stats(t.id).mastery)[:5]
        return {"topics_started": len(started), "topics": len(TOPICS),
                "mastered": sum(1 for t in core if self.prof.stats(t.id).mastered), "core": len(core),
                "exercises": total, "correct": good,
                "official_done": sum(1 for i in bank.items if self.prof.item_done(i)),
                "official_total": len(bank.items), "per_source": per,
                "readiness": {"grade": ready[0], "n": ready[1]} if ready else None,
                "past_weight": PAST_WEIGHT, "mastered_at": MASTERED,
                "weak": [{"id": t.id, "title": t.title_it, "mastery": self.prof.stats(t.id).mastery} for t in weak],
                "exams": list(self.prof.exams[-10:]),
                "past": [{"index": k, "paper": e["paper"], "taken": e["taken"], "grader": e["grader"],
                          "points": e["points"], "max": e["max"], "grade": e["grade"],
                          "scaled": e.get("scaled"), "scale": e.get("scale")}
                         for k, e in enumerate(self.prof.past_exams)],
                "exam_date": self.prof.exam_date, "days_to_exam": self.prof.days_to_exam(self.day())}

    def past_add(self, args) -> dict:
        label = str(args.get("label", "")).strip()
        if not label:
            raise ApiError("dai un nome al tema (es. 'tema 07/02/2024')")
        taken = str(args.get("taken") or "").strip() or None
        if taken:
            try:
                date.fromisoformat(taken)
            except ValueError:
                raise ApiError("data: usa AAAA-MM-GG")
        exercises = []
        for k, e in enumerate(args.get("exercises") or [], 1):
            got, mx = _points(str(e.get("points", "")))
            topics = [t for t in e.get("topics", []) if t in BY_ID]
            exercises.append({"n": k, "topics": topics, "got": got, "max": mx})
        total = None if exercises else _points(str(args.get("total", "")))
        minutes = args.get("minutes")
        rec = self.prof.add_past_exam(label, exercises, taken=taken, grader=str(args.get("grader") or "self"),
                                      minutes=float(minutes) if minutes not in (None, "") else None, total=total)
        return {"record": rec, "changed": True}

    def past_remove(self, args) -> dict:
        k = int(args.get("index", -1))
        if not 0 <= k < len(self.prof.past_exams):
            raise ApiError("record inesistente")
        e = self.prof.past_exams.pop(k)
        return {"removed": e["paper"], "changed": True}

    # ---------------------------------------------------------- bonus: neural network
    def ai_demo(self, args=None) -> dict:
        from .ai.exact import exact_xor_network
        from .ai.nn import XOR_X, train_xor
        from .core.fmt import fs, fv
        rows = [{"x": fv(x), "z": fv(z), "h": fv(h), "y": fs(y), "xor": x[0] ^ x[1]}
                for x, z, h, y in exact_xor_network()]
        net, log = train_xor()
        preds = net.predict(XOR_X)
        return {"exact": rows, "log": [{"epoch": e, "loss": L} for e, L in log],
                "pred": [{"x": [XOR_X[0][j], XOR_X[1][j]], "p": p} for j, p in enumerate(preds)],
                "W1": [list(r) for r in net.W1]}

    # ---------------------------------------------------------- profile and manual sync
    def profile_json(self, args=None) -> dict:
        """For the page's own storage; `history` shortens the history (db documents ≤ 256 KiB)."""
        keep = int((args or {}).get("history", 0) or 0)
        return {"json": json.dumps(self.prof.to_dict(history_keep=keep), ensure_ascii=False)}

    def export_profile(self, args=None) -> dict:
        data = dict(self.prof.to_dict(), exported=datetime.now().isoformat(timespec="seconds"), app="gal-trainer")
        return {"json": json.dumps(data, indent=1, ensure_ascii=False),
                "filename": f"gal-profilo-{self.day().isoformat()}.json"}

    def import_profile(self, args) -> dict:
        try:
            other = Profile.from_dict(json.loads(str(args.get("json", ""))))
        except (ValueError, TypeError) as e:
            raise ApiError(f"file non valido: {e}")
        rep = self.prof.merge(other)
        return {"report": rep, "changed": any(bool(v) for v in rep.values())}

    def reset(self, args=None) -> dict:
        self.prof = Profile()
        self.runs.clear()
        self.paper = self.mock = None
        return {"ok": True, "changed": True}


def _points(txt: str) -> tuple[float, float]:
    t = txt.strip().replace(",", ".")
    try:
        if "/" in t:
            a, b = t.split("/", 1)
            got, mx = float(a), float(b)
        else:
            got, mx = float(t), 30.0
    except ValueError:
        raise ApiError(f"punti non validi: {txt!r} (scrivi ottenuti/max, es. 24/30)")
    if mx <= 0 or not 0 <= got <= mx:
        raise ApiError(f"punti non validi: {txt!r}")
    return got, mx


# ------------------------------------------------------------------ entry points for the page
SESSION: Session | None = None
PUBLIC = {"set_math", "today_path", "path_topic", "path_start", "path_open", "series_next", "review_next",
          "overview", "lesson", "exercise", "item", "answer", "skip", "reveal", "typed", "review",
          "sources", "source", "official", "quiz_drill", "proofs", "papers", "exam_info", "paper_start",
          "validate", "paper_submit", "paper_grade", "mock_start", "mock_submit", "plan", "set_exam_date",
          "stats", "past_add", "past_remove", "ai_demo", "profile_json", "export_profile",
          "import_profile", "reset"}


def init(profile_json: str | None = None, seed: int | None = None) -> str:
    """Start (or restart) the session with a saved profile; returns the overview as JSON."""
    global SESSION
    prof = Profile()
    warning = ""
    if not isinstance(profile_json, str):      # JS null/undefined arrive as jsnull/None
        profile_json = None
    if not isinstance(seed, int):
        seed = None
    if profile_json:
        try:
            prof = Profile.from_dict(json.loads(profile_json))
        except (ValueError, TypeError) as e:
            warning = f"profilo salvato illeggibile, ricomincio da zero ({e})"
    SESSION = Session(prof, seed)
    out = SESSION.overview()
    out["warning"] = warning
    return json.dumps(out, ensure_ascii=False)


def _changed(out) -> bool:
    return isinstance(out, dict) and bool(out.get("changed") or _changed(out.get("finish")) or _changed(out.get("report")))


def call(name: str, args_json: str = "{}") -> str:
    """Run one API function. Errors come back as {"error": message}, never as exceptions."""
    if SESSION is None:
        init()
    try:
        args = json.loads(args_json or "{}")
        if not isinstance(args, dict):
            raise ApiError("argomenti non validi")
        today = args.pop("_today", None)
        if today:
            try:
                SESSION.today = date.fromisoformat(today)
            except ValueError:
                pass
        if name not in PUBLIC:
            raise ApiError(f"funzione sconosciuta '{name}'")
        from .core.fmt import latex_mode
        with latex_mode(SESSION.math):
            out = getattr(SESSION, name)(args)
        if _changed(out):              # the page saves the profile whenever this flag is set
            out["changed"] = True
    except ApiError as e:
        out = {"error": str(e)}
    except Exception as e:     # a bug must not freeze the page: report it
        import traceback
        out = {"error": f"errore interno: {type(e).__name__}: {e}", "trace": traceback.format_exc()[-1500:]}
    return json.dumps(out, ensure_ascii=False, default=str)
