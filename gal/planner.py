"""`next`: what should the student practise now?

Priority:
 1. spaced review: a started topic that is due and still weak (lowest mastery first);
 2. a mastered topic whose review is overdue by >= OVERDUE_DAYS days;
 3. the first topic in course order that is not mastered — but if one of its prerequisites
    is shaky, go back to the weakest such prerequisite first;
 4. a due review of a mastered topic;
 0. a timed past paper of the study plan that is due (`plan`) comes first;
 5. everything mastered: the official sheets/quizzes not yet solved, then a timed mock exam.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .profile import MASTERED, PREREQ_OK, Profile
from .topics import BY_ID, TOPICS, Topic

OVERDUE_DAYS = 2


@dataclass
class Advice:
    action: str            # "paper" | "learn" | "practice" | "review" | "official" | "exam"
    topic: Topic | None
    reason: str
    source: str | None = None   # "official": the sheet/quiz; "paper": the exam paper


def _weak_prereq(t: Topic, prof: Profile, seen=None) -> Topic | None:
    """Deepest prerequisite (in course order) with mastery below PREREQ_OK."""
    seen = seen or set()
    for pid in t.prereqs:
        if pid in seen:
            continue
        seen.add(pid)
        p = BY_ID[pid]
        deeper = _weak_prereq(p, prof, seen)
        if deeper:
            return deeper
        if prof.stats(pid).mastery < PREREQ_OK:
            return p
    return None


def advise(prof: Profile, today: date | None = None, include_extra: bool = False) -> Advice:
    today = today or date.today()
    if prof.plan:
        from .papers import due_session
        s = due_session(prof.plan, today)
        if s:
            when = "oggi" if s["date"] == today.isoformat() else f"dal {s['date']}"
            return Advice("paper", None, f"Il tuo piano di studio prevede un tema d'esame a tempo {when}: {s['paper']}. "
                                         "Condizioni d'esame reali: niente appunti, timer attivo.", source=s["paper"])
    core = [t for t in TOPICS if include_extra or not t.extra]
    due_weak = [t for t in core if prof.stats(t.id).is_due(today) and not prof.stats(t.id).mastered]
    if due_weak:
        t = min(due_weak, key=lambda t: (prof.stats(t.id).mastery, TOPICS.index(t)))
        st = prof.stats(t.id)
        return Advice("review", t, f"Ripasso a intervalli (spaced repetition): '{t.title}' è da ripassare e la tua padronanza (mastery) è "
                                   f"{st.mastery:.0%} (serve {MASTERED:.0%}).")
    overdue = [t for t in core if prof.stats(t.id).mastered and prof.stats(t.id).due
               and (today - date.fromisoformat(prof.stats(t.id).due)).days >= OVERDUE_DAYS]
    if overdue:
        t = min(overdue, key=lambda t: prof.stats(t.id).due)
        return Advice("review", t, f"'{t.title}' era padroneggiato, ma il ripasso è scaduto dal "
                                   f"{prof.stats(t.id).due}: rinfrescalo prima che svanisca.")
    for t in core:
        st = prof.stats(t.id)
        if st.mastered:
            continue
        weak = _weak_prereq(t, prof)
        if weak is not None:
            ws = prof.stats(weak.id)
            act = "learn" if not ws.started else "practice"
            return Advice(act, weak, f"'{t.title}' si basa su '{weak.title}', dove la tua padronanza è "
                                     f"{ws.mastery:.0%}: rinforzalo prima.")
        if not st.started:
            return Advice("learn", t, f"Prossimo argomento nuovo nell'ordine del corso ({t.ref}).")
        return Advice("practice", t, f"Continua ad allenarti: padronanza {st.mastery:.0%} "
                                     f"dopo {st.attempts} esercizi.")
    due = [t for t in core if prof.stats(t.id).is_due(today)]
    if due:
        t = min(due, key=lambda t: prof.stats(t.id).mastery)
        return Advice("review", t, "Tutto padroneggiato; questo argomento è da ripassare.")
    official = _unsolved_official(prof)
    if official:
        sid, title, n = official
        return Advice("official", None, f"Tutti gli argomenti sono padroneggiati: ora il materiale ufficiale. In {title} restano "
                                        f"{n} esercizi che non hai ancora risolto.", source=sid)
    return Advice("exam", None, "Tutto padroneggiato e niente da ripassare: è il momento di una simulazione d'esame a tempo!")


def _unsolved_official(prof: Profile):
    """(source id, title, #unsolved) of the first sheet/quiz with unsolved items, or None."""
    try:
        from .bank import get_bank
        bank = get_bank()
    except Exception:
        return None
    for src in sorted(bank.sources.values(), key=lambda s: ({"sheet": 0, "quiz": 1}.get(s.kind, 9), s.id)):
        if src.kind not in ("sheet", "quiz"):
            continue
        todo = [i for i in src.items if not prof.item_done(i.id)]
        if todo:
            return src.id, src.title, len(todo)
    return None
