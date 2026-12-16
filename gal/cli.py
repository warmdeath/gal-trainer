"""Terminal UI (rich for output, prompt_toolkit for input).

All I/O goes through App.ask / App.out so the whole UI is testable with scripted input.
"""
from __future__ import annotations

import argparse
import random
import sys
import time
from datetime import date, datetime
from typing import Callable

from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

from .core.fmt import reflow  # noqa: F401  (re-exported for tests/chapters)
from .core.parse import ParseError
from .exam import Exam, build_exam
from .exercise import ChoiceAns, Exercise
from .planner import advise
from .profile import PAST_WEIGHT, parse_grade, MASTERED, Profile, home_dir
from .topics import BY_ID, TOPICS, Topic

QUIT = {"q", "quit", "exit", "menu", "back", ":q", "esci", "fine", "basta"}
SKIP = {"skip", "s?", "pass", "salta", "soluzione"}
HINT = {"?", "hint", "help", "format", "aiuto", "formato"}
YES_WORDS = {"y", "yes", "s", "si", "sì"}
NO_WORDS = {"n", "no"}
OFFICIAL_SHARE = 0.3   # in 'practice', share of exercises taken from the official sheets (if unsolved ones exist)

BANNER = """\
GAL trainer {version} — Geometria e Algebra Lineare (Politecnico di Milano)
Dispense del corso: Note_GAL26.pdf. Aritmetica esatta: scrivi frazioni come -3/2, radici come sqrt(2).
Scrivi 'oggi' per riprendere il percorso da dove eri, 'aiuto' per tutti i comandi."""

HELP = """\
Comandi (tra parentesi il nome inglese, che funziona ugualmente)
  oggi (today)             riprendi il percorso guidato da dove eri: ripasso del giorno, poi
                           lezione → serie di esercizi per tecnica → ripasso a 1/3/7/14/30/60 giorni
  percorso (path)          il percorso argomento per argomento: progresso e, a parte, padronanza
  serie <arg> (series)     la serie di esercizi di un argomento ('lo so già': salta la lezione)
  prossimo (next)          il trainer sceglie cosa studiare (ripasso a intervalli + ordine del corso)
  argomenti (topics)       tutti gli argomenti con la tua padronanza (mastery)
  impara <arg> (learn)     lezione + esempi svolti, poi esercizi
  esercizi <arg> (practice)  esercizi casuali illimitati ('q' per smettere)     (alias: p)
  ripasso (review)         esercitati sugli argomenti da ripassare oggi
  esame [n] [minuti] (exam)  simulazione d'esame a tempo con n esercizi (default 6, 10 min l'uno)
  statistiche (stats)      progressi, storico degli esami, giorni all'esame
  dataesame AAAA-MM-GG (examdate)  imposta la data del tuo esame
  ia (ai)                  capitolo bonus: perché serve all'IA (una piccola rete neurale)
  sync esporta [file] / sync importa <file>   sincronizza i progressi con la versione browser
  sync gist [token <T> | scollega]   sync automatico tra computer con un gist segreto di GitHub
  (dalla shell) gal web    apre la versione browser su questo computer, con i progressi in comune
  reset                    cancella i tuoi progressi
  esci (quit)
<arg> può essere il suo numero in 'argomenti', il suo id (es. det, rank) o un prefisso dell'id.

Materiale ufficiale del corso (Fogli, Quiz, Esercitazioni)
  fogli (sheets)           i fogli/quiz ufficiali con i tuoi progressi   (alias: material)
  foglio <n> (sheet)       svolgi il Foglio di esercizi n in ordine (salta quelli già giusti)
  quiz [n]                 allenamento di teoria: 10 domande di quiz a caso, oppure il Quiz n in ordine
  ufficiali <arg> (official)  gli esercizi ufficiali di un argomento
  item <id>                un esercizio ufficiale, es. item F02-E4a
  ingest [--rehash]        aggiungi PDF appena scaricati (metti le cartelle accanto a Note_GAL26.pdf)
  dimostrazioni [foglio] (proofs)  le dimostrazioni / domande aperte (autovalutate), con i tuoi voti
  voto <id> <s|p|n> (grade)  inserisci i voti delle dimostrazioni fatte su carta, es. voto F07-E13 F07-E14 s F05-E2 p
                           (anche 0.7, 70%, 3/4; id senza voto: mostrati uno alla volta con la risposta modello)

Temi d'esame veri (past papers), in condizioni d'esame
  temi (papers)            tutti i temi trascritti, formato, il tuo miglior punteggio
  tema [id] (paper)        svolgi un tema con le regole vere: timer, /32 (appello) o /16 (itinere);
                           senza id: quello previsto dal tuo piano.  'tema P2602AV1 libero' = senza tempo
  piano (plan)             il tuo piano di studio: temi a tempo due volte a settimana, a giorni alterni
                           nelle ultime 2 settimane prima dell'esame.  'piano ricalcola' dopo aver cambiato la data
  regole (examinfo)        le regole dell'esame (Informazioni sull'esame)

Esami veri fatti su carta fuori dal trainer (corretti da te o da un altro agente; peso 2×)
  passati (past)           i temi passati che hai registrato + preparazione all'esame
  passati aggiungi (past add)   registrane uno, esercizio per esercizio (argomenti + punti) o solo il totale
  passati aggiungi <nome> 24/30   forma rapida: solo il totale (non aggiorna la padronanza degli argomenti)
  passati rm <n>           cancella il record n (la padronanza già aggiornata resta)

Mentre rispondi
  ?        mostra il formato di risposta atteso      salta   mostra la soluzione (conta come sbagliata)
  q        smetti di esercitarti
Formati di risposta: numero 3/4, radice 2*sqrt(3)/3, vettore (1, -2, 0), matrice 1 2; 3 4,
più vettori (1,0,1); (0,1,1), parametrica (1,0,0) + t(1,1,0) + s(0,0,1), 'nessuno'/'nessuna',
equazioni x - 2z = 0; y + w = 1, polinomio t^3 - 4t^2 + 5t - 2, sì/no, lettera a/b/c."""

GIST_HELP = """\
Sync tra computer con un gist segreto di GitHub (anche con la pagina di 'gal web'):
  1. su github.com: Settings → Developer settings → Fine-grained tokens → Generate new token,
     con il solo permesso Account permissions → Gists: Read and write;
  2. qui: sync gist token <TOKEN>  (resta in ~/.gal_trainer/gist.json, leggibile solo da te);
  3. sync gist  sincronizza ora; poi avviene da solo all'avvio e all'uscita del trainer.
Ogni sync scarica il gist, lo UNISCE ai progressi di qui e ricarica il risultato: non si perde niente.
  sync gist scollega   dimentica il token."""

ALIASES = {"det": "determinant", "inv": "inverse", "gs": "gram_schmidt", "diag": "diagonalization",
           "proj": "projections", "grassmann": "sum_intersection", "maps": "linear_maps",
           "eig": "eigen", "vec": "vectors", "sys": "systems", "rep": "rep_matrix"}


def resolve_topic(arg: str) -> Topic | None:
    a = arg.strip().lower()
    if not a:
        return None
    if a.isdigit() and 1 <= int(a) <= len(TOPICS):
        return TOPICS[int(a) - 1]
    if a in BY_ID:
        return BY_ID[a]
    if a in ALIASES:
        return BY_ID[ALIASES[a]]
    matches = [t for t in TOPICS if t.id.startswith(a)] or [t for t in TOPICS if a in t.id or a in t.title.lower()
                                                           or a in t.title_it.lower()]
    return matches[0] if len(matches) >= 1 else None


ACTION_IT = {"learn": "impara", "practice": "esercizi", "review": "ripasso", "exam": "simulazione d'esame",
             "paper": "tema d'esame", "official": "materiale ufficiale"}


def bar(x: float, width: int = 10) -> str:
    k = round(max(0.0, min(1.0, x)) * width)
    return "█" * k + "·" * (width - k)


class App:
    def __init__(self, profile: Profile, console: Console | None = None,
                 ask: Callable[[str], str] | None = None, rng: random.Random | None = None,
                 clock: Callable[[], float] = time.monotonic):
        self.prof = profile
        self.con = console or Console(highlight=False)
        self._ask = ask
        self.rng = rng or random.Random()
        self.clock = clock
        self._session = None
        self.toolbar: Callable[[], str] | None = None
        self.official_share = OFFICIAL_SHARE

    # ------------------------------------------------------------ I/O
    def out(self, s="", style: str | None = None) -> None:
        if isinstance(s, str):
            self.con.print(Text(s, style=style or ""))
        else:
            self.con.print(s)

    def ask(self, label: str) -> str:
        if self._ask is not None:
            return self._ask(label)
        if self._session is None and sys.stdin.isatty():
            from prompt_toolkit import PromptSession
            from prompt_toolkit.history import FileHistory
            home_dir().mkdir(parents=True, exist_ok=True)
            self._session = PromptSession(history=FileHistory(str(home_dir() / "history.txt")))
        if self._session is None:
            try:
                return input(label)
            except EOFError:
                return "quit"
        try:
            tb = self.toolbar
            return self._session.prompt(label, bottom_toolbar=tb, refresh_interval=1.0 if tb else 0)
        except (EOFError, KeyboardInterrupt):
            return "quit"

    # ------------------------------------------------------------ main loop
    def run(self) -> None:
        from . import __version__
        self.out(Panel(Text(BANNER.replace("{version}", "v" + __version__)), title="GAL trainer", border_style="cyan"))
        days = self.prof.days_to_exam()
        if days is not None and days >= 0:
            self.out(f"{days} giorni al tuo esame ({self.prof.exam_date}).  Cambiala con: dataesame AAAA-MM-GG",
                     "dim")
        self.material_notice()
        self.plan_notice()
        self.gist_auto()
        while True:
            line = self.ask("\ngal> ").strip()
            if not line:
                continue
            if not self.command(line):
                break
        self.gist_auto()
        self.out("Arrivederci! Progressi salvati.", "cyan")

    def gist_auto(self) -> None:
        """With a gist token set: sync at start and at exit, one quiet line."""
        from . import gist
        if not gist.enabled():
            return
        try:
            r = gist.sync(self.prof)
            self.prof.save()
            got = sum(int(v) for v in (r["report"] or {}).values() if isinstance(v, int))
            self.out("☁ gist sincronizzato" + (f": {got} novità dagli altri dispositivi" if got else "")
                     + (", caricato" if r["uploaded"] else ""), "dim")
        except gist.GistError as e:
            self.out(f"☁ sync del gist non riuscito: {e} (i progressi restano qui)", "yellow")

    def command(self, line: str) -> bool:
        """Execute one command; False means quit."""
        cmd, _, arg = line.partition(" ")
        cmd = cmd.lower()
        if cmd in ("quit", "exit", "q", "esci", "fine"):
            return False
        if cmd in ("help", "h", "?", "aiuto", "comandi"):
            self.out(HELP)
        elif cmd in ("oggi", "today"):
            self.today()
        elif cmd in ("percorso", "path"):
            self.show_path()
        elif cmd in ("serie", "series"):
            t = self._topic_arg(arg)
            if t:
                from . import study
                if study.stage(self.prof, t.id) == "lesson":
                    study.start_series(self.prof, t.id, date.today())
                    self.prof.save()
                self.series(t)
        elif cmd in ("topics", "list", "ls", "argomenti"):
            self.show_topics()
        elif cmd in ("learn", "lesson", "l", "impara", "lezione"):
            t = self._topic_arg(arg)
            if t:
                self.learn(t)
        elif cmd in ("practice", "p", "train", "esercizi", "allenati"):
            t = self._topic_arg(arg)
            if t:
                self.practice(t)
        elif cmd in ("next", "prossimo", "avanti"):
            self.next()
        elif cmd in ("review", "ripasso", "ripassa"):
            self.review()
        elif cmd in ("exam", "esame", "simulazione"):
            nums = [int(x) for x in arg.split() if x.isdigit()]
            n = nums[0] if nums else 6
            minutes = nums[1] if len(nums) > 1 else None
            self.exam(max(1, min(n, 12)), minutes)
        elif cmd in ("stats", "progress", "statistiche", "progressi"):
            self.show_stats()
        elif cmd in ("examdate", "dataesame", "data"):
            try:
                self.prof.set_exam_date(arg.strip())
                self.prof.save()
                self.out(f"Data dell'esame impostata al {arg.strip()}.")
            except ValueError:
                self.out("Usa il formato AAAA-MM-GG, es. dataesame 2027-01-18", "red")
        elif cmd in ("ai", "ia"):
            from .ai.chapter import run_chapter
            run_chapter(self)
        elif cmd in ("sheets", "material", "bank", "fogli"):
            self.show_sources()
        elif cmd in ("sheet", "foglio", "source"):
            self.work_source(arg, default_prefix="F")
        elif cmd == "quiz":
            if arg.strip():
                self.work_source(arg, default_prefix="Q")
            else:
                self.quiz_drill()
        elif cmd in ("official", "ufficiali"):
            t = self._topic_arg(arg)
            if t:
                self.official(t)
        elif cmd == "item":
            self.do_item_id(arg.strip())
        elif cmd in ("papers", "temi", "esami"):
            self.show_papers()
        elif cmd in ("paper", "tema", "appello"):
            self.paper_command(arg)
        elif cmd in ("plan", "piano", "schedule", "calendario"):
            self.plan_command(arg)
        elif cmd in ("examinfo", "regole", "rules"):
            self.show_exam_info()
        elif cmd in ("past", "pastexam", "passati"):
            self.past_command(arg)
        elif cmd in ("grade", "voto"):
            self.grade_items(arg)
        elif cmd in ("proofs", "dimostrazioni"):
            self.show_proofs(arg)
        elif cmd == "ingest":
            self.run_ingest(rehash="--rehash" in arg)
        elif cmd == "sync":
            self.sync_command(arg)
        elif cmd in ("web", "browser"):
            self.out("La versione browser si avvia dalla shell: gal web  (apre il browser e unisce i "
                     "progressi a questo profilo).", "yellow")
        elif cmd == "reset":
            if self.ask("Cancellare TUTTI i progressi? scrivi 'sì' per confermare: ").strip().lower() in ("yes", "sì", "si"):
                path = self.prof.path
                self.prof.__init__(path=path)
                self.prof.save()
                self.out("Progressi azzerati.")
        else:
            t = resolve_topic(line)
            if t:
                self.practice(t)
            else:
                self.out(f"Comando sconosciuto '{cmd}'. Scrivi 'aiuto'.", "red")
        return True

    def _topic_arg(self, arg: str) -> Topic | None:
        if not arg.strip():
            self.out("Quale argomento? es. 'esercizi det' — vedi 'argomenti'.", "yellow")
            return None
        t = resolve_topic(arg)
        if t is None:
            self.out(f"Nessun argomento corrisponde a '{arg}'. Vedi 'argomenti'.", "red")
        return t

    # ------------------------------------------------------------ views
    def show_topics(self) -> None:
        wide = self.con.width >= 110
        tab = Table(title="Argomenti (ordine di Note_GAL26.pdf)", show_lines=False, pad_edge=False)
        tab.add_column("#", justify="right")
        tab.add_column("id", no_wrap=True)
        tab.add_column("argomento")
        tab.add_column("padronanza", no_wrap=True)
        tab.add_column("fatti", justify="right")
        tab.add_column("ripasso", no_wrap=True)
        today = date.today()
        chapter = None
        for i, t in enumerate(TOPICS, 1):
            if t.chapter != chapter:
                chapter = t.chapter
                tab.add_row("", "", Text(t.chapter, style="bold cyan"), "", "", "")
            st = self.prof.stats(t.id)
            due = "" if not st.started else ("ora" if st.is_due(today) else st.due or "")
            mark = " ✓" if st.mastered else ""
            title = Text(f"{t.ref} {t.title_it}", style="bold")
            if wide:
                title.append(f" ({t.title})", style="dim")
            tab.add_row(str(i), t.id, title, f"{bar(st.mastery, 8)} {st.mastery:4.0%}{mark}", str(st.attempts), due)
        self.out(tab)

    def show_stats(self) -> None:
        started = [t for t in TOPICS if self.prof.stats(t.id).started]
        mastered = [t for t in TOPICS if self.prof.stats(t.id).mastered]
        core = [t for t in TOPICS if not t.extra]
        days = self.prof.days_to_exam()
        lines = [f"Argomenti iniziati: {len(started)}/{len(TOPICS)},  padroneggiati: {len(mastered)}/{len(core)} argomenti del programma."]
        if days is not None:
            lines.append(f"Data dell'esame {self.prof.exam_date}: mancano {days} giorni.")
            left = [t for t in core if not self.prof.stats(t.id).mastered]
            if days > 0 and left:
                lines.append(f"Ritmo: circa {len(left) / max(days, 1):.1f} argomenti al giorno per padroneggiare il resto.")
        total = sum(self.prof.stats(t.id).attempts for t in TOPICS)
        good = sum(self.prof.stats(t.id).correct for t in TOPICS)
        if total:
            lines.append(f"Esercizi: {total}, completamente giusti: {good} ({good / total:.0%}).")
        try:
            bank = self._bank()
        except Exception:
            bank = None
        if bank and bank.items:
            done = sum(1 for i in bank.items if self.prof.item_done(i))
            tried = sum(1 for i in bank.items if i in self.prof.bank)
            per = []
            for src in sorted(bank.sources.values(), key=lambda s: s.id):
                if src.items and src.kind in ("sheet", "quiz"):
                    per.append(f"{src.id} {sum(1 for i in src.items if self.prof.item_done(i.id))}/{len(src.items)}")
            lines.append(f"Esercizi ufficiali: {done}/{len(bank.items)} risolti ({tried} tentati).  " + "  ".join(per))
        ready = self.prof.readiness()
        if ready:
            g, k = ready
            lines.append(f"Preparazione all'esame: {g}/30 (media pesata delle tue ultime {k} simulazioni/temi passati; "
                         f"i temi veri contano {PAST_WEIGHT:g}×).")
        weak = sorted((t for t in started), key=lambda t: self.prof.stats(t.id).mastery)[:5]
        if weak:
            lines.append("Più deboli: " + ", ".join(f"{t.id} ({self.prof.stats(t.id).mastery:.0%})" for t in weak))
        self.out(Panel(Text("\n".join(lines)), title="Progressi", border_style="green"))
        if self.prof.exams:
            tab = Table(title="Simulazioni d'esame")
            for c in ("data", "esercizi", "voto /30", "minuti usati"):
                tab.add_column(c)
            for e in self.prof.exams[-10:]:
                tab.add_row(e.get("date", ""), str(e.get("n", "")), str(e.get("grade", "")), str(e.get("minutes_used", "")))
            self.out(tab)
        if self.prof.past_exams:
            self._past_table()

    # ------------------------------------------------------------ learning
    def learn(self, t: Topic) -> None:
        self.out(Rule(f"{t.ref}  {t.title_it}  ({t.title})"))
        if t.extra:
            self.out("(Argomento extra: non ancora nelle dispense ufficiali.)", "yellow")
        for k, (head, body) in enumerate(t.lesson):
            self.out(Panel(Text(reflow(body)), title=head, border_style="blue"))
            if k < len(t.lesson) - 1 and self._pause():
                return
        for k, make in enumerate(t.examples, 1):
            if self._pause("Invio: esempio svolto, q: esci "):
                return
            ex = make()
            self.out(Panel(Text(ex.prompt + self._choices(ex)), title=f"Esempio svolto {k}", border_style="magenta"))
            self.out(Panel(Text("\n".join(ex.solution) + "\n\nRisposta: " + ex.answer_text()),
                           title="Soluzione", border_style="green"))
        self.prof.mark_lesson(t.id)
        self.prof.save()
        from . import study
        if study.stage(self.prof, t.id) == "lesson":
            if self.ask("Hai finito la lezione: iniziare la serie di esercizi del percorso? [S/n] ").strip().lower() \
                    not in NO_WORDS | QUIT:
                study.start_series(self.prof, t.id, date.today())
                self.prof.save()
                self.series(t)
            return
        if self.ask("Iniziare gli esercizi su questo argomento? [S/n] ").strip().lower() not in NO_WORDS | QUIT:
            self.practice(t)

    # ------------------------------------------------------------ guided path (gal/study.py)
    def today(self) -> None:
        """«Oggi»: today's spaced review first, then the path from where the student left."""
        from . import study
        from .effort import remaining
        d = date.today()
        self.out(remaining(self.prof, d, self._bank())["summary"] + "  (dettagli: 'percorso')", "dim")
        nxt = study.path_next(self.prof, d)
        sess = self.prof.guided.get("_review")
        active = isinstance(sess, dict) and sess.get("date") == d.isoformat() and study.review_next(sess) is not None
        if nxt["reviews"] or active:
            names = ", ".join(BY_ID[t].title_it for t in nxt["reviews"]) or "in corso"
            self.out(Panel(Text(f"Da ripassare oggi: {names}.\nPochi esercizi mescolati dalle tecniche più deboli: "
                                "se vanno bene il prossimo ripasso si allontana (1, 3, 7, 14, 30, 60 giorni), "
                                "altrimenti torna domani."), title="Ripasso a intervalli (spaced review)",
                           border_style="cyan"))
            if self.ask("Iniziare il ripasso? [S/n] ").strip().lower() in NO_WORDS | QUIT:
                return
            if not self.path_review():
                return
            nxt = study.path_next(self.prof, d)
        if nxt["kind"] == "done":
            self.out("Percorso completato: hai finito la serie di ogni argomento. Restano i ripassi, i temi "
                     "d'esame ('piano') e il materiale ufficiale ('fogli').", "green")
            return
        t = BY_ID[nxt["topic"]]
        head = f"Argomento {nxt['no']}/{nxt['of']} · {t.ref} {t.title_it}"
        if nxt["kind"] == "lesson":
            self.out(Panel(Text("Prima la lezione con gli esempi svolti, poi la serie di esercizi per tecnica "
                                "(micro-argomento)."), title=head + " · lezione", border_style="cyan"))
            a = self.ask("Invio: apri la lezione · 'so': lo so già, vai alla serie · q: esci ").strip().lower()
            if a in QUIT:
                return
            if a in ("so", "lo so", "lo so già", "skip", "salta"):
                study.start_series(self.prof, t.id, d)
                self.prof.save()
                self.series(t)
            else:
                self.learn(t)
            return
        self.out(Panel(Text(f"{bar(nxt['progress'])} {nxt['passed']}/{nxt['total']} tecniche superate.\n"
                            "Ogni tecnica chiede 1–3 risposte giuste di fila, secondo la difficoltà; le tecniche "
                            "si alternano e una risposta sbagliata azzera la sua serie."),
                       title=head + " · serie di esercizi", border_style="cyan"))
        self.series(t)

    def series(self, t: Topic) -> None:
        from . import study
        from .micro import BY_MICRO
        d = date.today()
        n = 0
        while study.stage(self.prof, t.id) == "series":
            cur = study.series_current(self.prof, t.id, self.rng)
            m = BY_MICRO[cur["micro"]]
            s = self.prof.guided[t.id]["series"]
            n += 1
            self.out(f"Serie · {m.title} · di fila {min(s['streak'].get(m.id, 0), m.level)}/{m.level}", "dim")
            score = self.solve_exercise(study.build(cur), t, number=n)
            if score is None:
                self.prof.save()
                return
            r = study.series_answer(self.prof, t.id, score, d, cur)
            self.prof.save()
            if r.get("finished"):
                self.out(f"Serie completata! '{t.title_it}' entra nel ripasso a intervalli (primo ripasso il "
                         f"{r['due']}) e si apre l'argomento successivo: scrivi 'oggi'.", "green")
                return
            if r.get("passed_micro"):
                self.out(f"Tecnica superata ✓ — {m.title}.", "green")
            elif score >= study.PASS:
                self.out(f"Giusta: {r['streak']}/{r['need']} di fila per '{m.title}'.", "cyan")
            else:
                self.out(f"Per '{m.title}' la serie riparte da zero: tornerà un esercizio nuovo.", "yellow")
            self.out(f"Serie {bar(r['progress'])} {r['progress']:.0%}", "cyan")
            if self.ask("Invio: prossimo esercizio della serie, q: esci ").strip().lower() in QUIT:
                return

    def path_review(self) -> bool:
        """Today's review session; False if the student quit."""
        from . import study
        d = date.today()
        sess = study.review_session(self.prof, d, self.rng)
        self.prof.save()
        while sess is not None:
            k = study.review_next(sess)
            if k is None:
                self.out("Ripasso di oggi finito.", "green")
                return True
            it = sess["items"][k]
            cur = {f: it[f] for f in ("micro", "gen", "seed")}
            t = BY_ID[it["topic"]]
            score = self.solve_exercise(study.build(cur), t, number=k + 1)
            if score is None:
                return False
            r = study.review_answer(self.prof, k, score, d, cur)
            self.prof.save()
            if r.get("done_topic"):
                if r["avg"] >= study.PASS:
                    self.out(f"Ripasso di '{t.title_it}' riuscito ({r['avg']:.0%}): il prossimo è il {r['due']}.", "green")
                else:
                    self.out(f"Ripasso di '{t.title_it}' da rifare ({r['avg']:.0%}): torna domani.", "yellow")
        return True

    def show_path(self) -> None:
        from . import study
        tab = Table(title="Percorso guidato: progresso (lezione → serie → ripasso) e, a parte, padronanza")
        for c in ("#", "argomento", "fase", "serie", "prossimo ripasso", "padronanza"):
            tab.add_column(c, no_wrap=c != "argomento")
        names = {"lesson": "lezione", "series": "serie", "spaced": "ripasso"}
        nxt = study.path_next(self.prof, date.today())
        for k, r in enumerate(study.overview(self.prof, date.today()), 1):
            fase = names[r["stage"]] if r["unlocked"] else "chiusa"
            if r["topic"] == nxt.get("topic"):
                fase = "▶ " + fase
            serie = f"{r['passed']}/{r['total']}" if r["stage"] != "lesson" else ""
            due = (r["due"] or "") + (" (oggi)" if r["due_now"] else "")
            tab.add_row(str(k), f"{r['ref']} {r['title']}" + (" (extra)" if r["extra"] else ""), fase, serie, due,
                        f"{bar(r['mastery'], 8)} {r['mastery']:4.0%}")
        self.out(tab)
        self.out("Il progresso avanza solo finendo lezioni e serie; la padronanza misura come vanno gli esercizi.", "dim")
        from .effort import remaining
        self.show_effort(remaining(self.prof, date.today(), self._bank()))

    def show_effort(self, r: dict) -> None:
        """Hours left (from progress), hours per day until the exam, and ways to fit them."""
        from .effort import _fmt
        paper = f"{r['n_papers']} temi a tempo" + (" (del piano che verrebbe creato oggi)" if r["papers_hypothetical"] else "")
        lines = [r["summary"],
                 f"  argomenti: {_fmt(r['topics'])} h ({r['topics_left']} da finire)  ·  {paper}: {_fmt(r['papers'])} h"
                 f"  ·  ripassi a intervalli: {_fmt(r['reviews'])} h"]
        if r["ways"]:
            lines.append("Per farcela:")
            lines += [f"  • {w}" for w in r["ways"]]
        self.out(Panel(Text("\n".join(lines)), title="Tempo che serve (stima)", border_style="green" if r["fits"] else "yellow"))

    def _pause(self, label="Invio: continua, q: esci ") -> bool:
        return self.ask(label).strip().lower() in QUIT

    @staticmethod
    def _choices(ex: Exercise) -> str:
        # choice options are already rendered in prompts; nothing to add
        return ""

    def next(self) -> None:
        adv = advise(self.prof)
        days = self.prof.days_to_exam()
        tail = f"  ({days} giorni all'esame)" if days is not None and days >= 0 else ""
        self.out(Panel(Text(adv.reason + tail), title=f"Prossimo: {ACTION_IT.get(adv.action, adv.action)}" +
                       (f" — {adv.topic.title_it}" if adv.topic else ""), border_style="cyan"))
        if self.ask("Via? [S/n] ").strip().lower() in NO_WORDS | QUIT:
            return
        if adv.action == "exam":
            self.exam(6, None)
        elif adv.action == "paper":
            self.paper_command(adv.source or "")
        elif adv.action == "official":
            self.work_source(adv.source or "")
        elif adv.action == "learn":
            self.learn(adv.topic)
        else:
            self.practice(adv.topic)

    def review(self) -> None:
        today = date.today()
        due = [t for t in TOPICS if self.prof.stats(t.id).is_due(today)]
        if not due:
            self.out("Oggi non c'è niente da ripassare. Prova 'prossimo'.")
            return
        due.sort(key=lambda t: self.prof.stats(t.id).mastery)
        self.out("Da ripassare oggi: " + ", ".join(t.id for t in due))
        for t in due:
            ex = t.random_exercise(self.rng)
            res = self.solve_exercise(ex, t)
            if res is None:
                return

    # ------------------------------------------------------------ exercises
    def practice(self, t: Topic) -> None:
        st = self.prof.stats(t.id)
        if not st.lesson_seen and not st.started:
            self.out(f"Consiglio: 'impara {t.id}' mostra prima la lezione.", "dim")
        self.out(Rule(f"Esercizi: {t.title_it} ({t.ref}) — 'q' per smettere"))
        n = 0
        while True:
            ex = None
            if self.official_share and self.rng.random() < self.official_share:
                ex = self._official_exercise(t)
            if ex is None:
                ex = t.random_exercise(self.rng)
            n += 1
            res = self.solve_exercise(ex, t, number=n)
            if res is None:
                break
            st = self.prof.stats(t.id)
            self.out(f"Padronanza {bar(st.mastery)} {st.mastery:.0%}" + ("  ✓ padroneggiato!" if st.mastered else ""), "cyan")
            if self.ask("Invio: prossimo esercizio, q: esci ").strip().lower() in QUIT:
                break

    def solve_exercise(self, ex: Exercise, t: Topic, number: int | None = None) -> float | None:
        """Ask every part; returns the score in [0,1], or None if the student quit."""
        title = f"Esercizio {number}" if number else "Esercizio"
        self.out(Panel(Text(ex.prompt), title=f"{title} · {t.id} · {ex.kind}", border_style="magenta"))
        scores, wrong_msgs = [], []
        for part in ex.parts:
            label = (part.label + ": ") if len(ex.parts) > 1 or part.label != "Risposta" else "> "
            if getattr(part.answer, "self_assessed", False):
                if self.ask("Risolvilo su carta (o scrivi la tua risposta), poi premi Invio per vedere la risposta modello ") \
                        .strip().lower() in QUIT:
                    return None
                self.out(Panel(Text(part.answer.show() + ("\n\n" + "\n".join(ex.solution) if ex.solution else "")),
                               title="Risposta modello", border_style="green"))
                label = "Era giusta? s = sì, p = in parte, n = no: "
            while True:
                txt = self.ask(label).strip()
                low = txt.lower()
                if low in QUIT:
                    return None
                if low in HINT:
                    self.out("Formato: " + part.answer.fmt_hint, "yellow")
                    continue
                if low in SKIP:
                    scores.append(0.0)
                    wrong_msgs.append(f"{part.label}: saltata — risposta {part.answer.show()}")
                    break
                try:
                    res = part.answer.check(txt)
                except ParseError as e:
                    self.out(f"Non riesco a leggerla: {e}. Formato: {part.answer.fmt_hint}  (scrivi ? per aiuto)", "yellow")
                    continue
                if res.ok:
                    self.out("✓ giusto" + (f" — {res.msg}" if res.msg else ""), "green")
                    scores.append(1.0)
                else:
                    self.out("✗ non è corretto." + (f" Errore probabile: {res.msg}" if res.msg else ""), "red")
                    scores.append(res.score)
                    wrong_msgs.append(f"{part.label}: {res.msg}" if res.msg else part.label)
                break
        score = sum(scores) / len(scores)
        self_assessed = all(getattr(p.answer, "self_assessed", False) for p in ex.parts)
        if score < 0.999 and not self_assessed:
            body = "\n".join(ex.solution) + "\n\nRisposta corretta:\n" + ex.answer_text()
            self.out(Panel(Text(body), title="Soluzione passo per passo", border_style="yellow"))
        self.prof.record(t.id, score, ex.kind, source="bank" if "item_id" in ex.data else "practice")
        if "item_id" in ex.data:
            self.prof.record_item(ex.data["item_id"], score)
        self.prof.save()
        return score

    # ------------------------------------------------------------ official material (bank)
    def _bank(self):
        from .bank import get_bank
        return get_bank()

    def material_notice(self) -> None:
        """Tell the student when new PDFs have been dropped in but not ingested yet."""
        try:
            from .bank.ingest import pending
            new = pending()
        except Exception:  # never block the trainer because of the material folders
            return
        if new:
            names = ", ".join(p.name for p in new[:4]) + (" ..." if len(new) > 4 else "")
            self.out(Panel(Text(f"Trovato nuovo materiale del corso ({len(new)} PDF): {names}\n"
                                "Scrivi 'ingest' per aggiungerlo alla banca degli esercizi."),
                           title="Nuovo materiale", border_style="yellow"))

    def run_ingest(self, rehash: bool = False) -> None:
        from .bank import reload_bank
        from .bank.ingest import ingest
        try:
            rep = ingest(rehash=rehash)
        except Exception as e:
            self.out(f"Ingest non riuscito: {e}", "red")
            return
        self.out(Panel(Text(rep.text()), title="Ingest", border_style="cyan"))
        reload_bank()

    def show_sources(self) -> None:
        bank = self._bank()
        tab = Table(title="Materiale ufficiale del corso")
        for c in ("id", "titolo", "esercizi", "corretti in automatico", "fatti ✓", "stato"):
            tab.add_column(c)
        for src in sorted(bank.sources.values(), key=lambda s: ({"sheet": 0, "quiz": 1, "esercitazione": 2}.get(s.kind, 3), s.id)):
            if src.kind == "esercitazione":
                linked = sum(len(s["items"]) for s in src.solutions)
                tab.add_row(src.id, src.title, "—", "—", "—", f"a mano, {linked} soluzioni collegate")
                continue
            done = sum(1 for i in src.items if self.prof.item_done(i.id))
            tab.add_row(src.id, src.title, str(len(src.items)), str(sum(i.auto for i in src.items)),
                        f"{done}/{len(src.items)}", src.status)
        self.out(tab)
        self.out("Svolgine uno con: foglio 2  ·  quiz 3  ·  quiz (teoria a caso)  ·  ufficiali <argomento>", "dim")

    def _official_exercise(self, t: Topic):
        """A not-yet-solved auto-checked official item of topic t, or None."""
        from .bank import TaskError, build
        items = [i for i in self._bank().by_topic(t.id, auto_only=True) if not self.prof.item_done(i.id)]
        self.rng.shuffle(items)
        for it in items:
            try:
                return build(it)
            except TaskError:
                continue
        return None

    def _do_items(self, items, title: str) -> None:
        from .bank import TaskError, build
        if not items:
            self.out("Qui non c'è niente da fare.", "yellow")
            return
        self.out(Rule(f"{title} — {len(items)} esercizi, 'q' per smettere"))
        for k, it in enumerate(items, 1):
            try:
                ex = build(it)
            except TaskError as e:
                self.out(f"{it.id}: non si può correggere in automatico ({e}); vedi il PDF.", "yellow")
                continue
            topic = BY_ID.get(it.topic) or TOPICS[0]
            if self.solve_exercise(ex, topic, number=k) is None:
                return
            if k < len(items) and self.ask("Invio: prossimo, q: esci ").strip().lower() in QUIT:
                return
        self.out("Fatto!", "green")

    def work_source(self, arg: str, default_prefix: str = "F") -> None:
        bank = self._bank()
        ref = arg.strip()
        src = bank.resolve_source(ref) or (bank.resolve_source(default_prefix + ref) if ref.isdigit() else None)
        if src is None:
            self.out(f"Nessuna fonte '{ref}'. Vedi 'fogli'.", "red")
            return
        if src.kind == "esercitazione":
            lines = [f"{src.title}: soluzioni scritte a mano — apri {src.files[0]['path'] if src.files else ''}"]
            for s in src.solutions:
                lines.append(f"  p. {', '.join(map(str, s['pages']))}: {', '.join(s['items'])}")
            self.out(Panel(Text("\n".join(lines)), title=src.id))
            return
        todo = [i for i in src.items if not self.prof.item_done(i.id)]
        if not todo:
            if self.ask(f"Hai già risolto tutto {src.title}. Rifare tutto? [s/N] ").strip().lower() not in YES_WORDS:
                return
            todo = list(src.items)
        self._do_items(todo, src.title)

    def quiz_drill(self, n: int = 10) -> None:
        items = [i for i in self._bank().of_kind("quiz") if i.task == "mcq"]
        fresh = [i for i in items if not self.prof.item_done(i.id)]
        self.rng.shuffle(fresh)
        pick = fresh[:n]
        if len(pick) < n:
            rest = [i for i in items if i not in pick]
            self.rng.shuffle(rest)
            pick += rest[:n - len(pick)]
        self._do_items(pick, "Allenamento quiz (domande a scelta multipla ufficiali)")

    def official(self, t: Topic) -> None:
        items = self._bank().by_topic(t.id)
        todo = [i for i in items if not self.prof.item_done(i.id)] or items
        self._do_items(todo, f"Esercizi ufficiali: {t.title_it}")

    def do_item_id(self, iid: str) -> None:
        bank = self._bank()
        it = bank.items.get(iid) or bank.items.get(iid.upper())
        if it is None:
            self.out(f"Nessun esercizio '{iid}'.", "red")
            return
        self._do_items([it], it.title())

    def _past_exam_exercises(self, pool):
        """Past-exam exercises of the official sheets, as chained multi-part exercises."""
        from .bank import past_exam_exercises
        return past_exam_exercises(self._bank(), pool)

    # ------------------------------------------------------------ exam papers
    def show_exam_info(self) -> None:
        from .papers import ORAL_NOTE, ORAL_THRESHOLD, RULES
        body = "\n".join([
            RULES["appello"]["label"] + ".",
            "  Test: contano solo le risposte scelte. Esercizi: contano il risultato E la correttezza e la",
            "  chiarezza del ragionamento, quindi giustifica ogni passaggio (in questo trainer: su carta).",
            RULES["itinere"]["label"] + " (capitoli 1-3, facoltativa).",
            "  Al primo appello invernale il voto dello scritto è max(PC, 2/3 (PI + PC)).",
            f"Prova teorica: servono ≥ {ORAL_THRESHOLD}/32 allo scritto. " + ORAL_NOTE,
            "Niente libri, appunti o dispositivi elettronici: esercitati sui temi allo stesso modo."])
        self.out(Panel(Text(body), title="L'esame di GAL (A.A. 2026/27)", border_style="magenta"))

    def _paper_best(self, sid: str):
        rs = [e for e in self.prof.past_exams if e.get("paper_id") == sid]
        return max(rs, key=lambda e: e["grade"]) if rs else None

    def show_papers(self) -> None:
        from .papers import full_points, paper_format, paper_minutes, papers
        ps = papers(self._bank())
        if not ps:
            self.out("Nessun tema d'esame ancora trascritto.", "yellow")
            return
        tab = Table(title="Temi d'esame (past papers)")
        for c in ("id", "tema", "formato", "docente", "corretti in automatico", "tuo migliore"):
            tab.add_column(c)
        for src in ps:
            b = self._paper_best(src.id)
            auto = sum(1 for i in src.items if i.auto)
            tab.add_row(src.id, src.title, f"{paper_format(src)} {paper_minutes(src)}'",
                        (src.paper or {}).get("lecturer", "?"), f"{auto}/{len(src.items)}",
                        f"{b['scaled']}/{b['scale']:g}" if b and "scaled" in b else "—")
        self.out(tab)
        self.out("Svolgine uno con: tema <id>   (oppure solo 'tema' per quello previsto dal tuo piano)")

    def paper_command(self, arg: str) -> None:
        from .papers import due_session, next_session
        words = arg.split()
        timed = not ({"untimed", "libero", "senzatempo"} & {w.lower() for w in words})
        words = [w for w in words if w.lower() not in ("untimed", "libero", "senzatempo")]
        bank = self._bank()
        if not words:
            today = date.today()
            s = due_session(self.prof.plan, today) or next_session(self.prof.plan, today)
            if not s:
                self.out("Ancora nessun piano: scrivi 'piano' per crearne uno, oppure 'temi' e 'tema <id>'.", "yellow")
                return
            sid = s["paper"]
        else:
            sid = words[0].upper()
        src = bank.sources.get(sid)
        if src is None or src.kind != "exam":
            self.out(f"Nessun tema d'esame '{sid}'. Scrivi 'temi' per l'elenco.", "red")
            return
        self.run_paper(src, timed=timed)

    def run_paper(self, src, timed: bool = True):
        from .bank import TaskError, build
        from .papers import (ItemScore, PaperResult, RULES, full_points, max_points, paper_format,
                             paper_minutes)
        fmt = paper_format(src)
        minutes = paper_minutes(src)
        note = []
        if (src.paper or {}).get("points_estimated"):
            note.append("I punti degli esercizi non sono stampati su questo tema: sono divisi in parti uguali.")
        if (src.paper or {}).get("lecturer") not in (None, "Frapporti"):
            note.append("Tema di un docente precedente: stessa struttura, a tempo con le regole di quest'anno; "
                        f"punteggio mostrato anche su {full_points(src):g}.")
        self.out(Panel(Text(f"{src.title}\n{RULES[fmt]['label']}\n"
                            f"Questo tema: {len(src.items)} domande, {max_points(src):g} punti" +
                            (f", {minutes} minuti." if timed else ", senza tempo.") + "\n" +
                            "\n".join(note) + ("\n" if note else "") +
                            "Come all'esame vero: nessun riscontro fino alla fine, niente appunti. Dimostrazioni e "
                            "spiegazioni: scrivile su carta, le valuti alla fine confrontandole con la "
                            "risposta modello.\nScrivi 'salta' per lasciare una risposta in bianco, 'q' per consegnare."),
                       title="Tema d'esame", border_style="red"))
        if self.ask("Premi Invio per iniziare" + (" (parte il tempo) " if timed else " ")).strip().lower() in QUIT:
            return None
        t0 = self.clock()
        deadline = t0 + minutes * 60

        def remaining():
            return deadline - self.clock()

        def expired():
            return timed and remaining() <= 0
        if timed:
            self.toolbar = lambda: f" {src.id} · tempo rimasto: {_mmss(remaining())} "
        res = PaperResult(src)
        built = {}
        open_items = []
        handed_in = False
        last_setup_key = None
        try:
            for it in src.items:
                sc = ItemScore(it)
                res.scores.append(sc)
                if handed_in or expired():
                    sc.note = "non raggiunta"
                    continue
                try:
                    ex = build(it, with_setup=False)
                except TaskError as e:
                    sc.note = f"non disponibile: {e}"
                    continue
                built[it.id] = ex
                if it.setup and it.exercise_key != last_setup_key:
                    self.out(Panel(Text(reflow(it.setup)), title=f"{it.ref.split(' ')[0]} {it.exercise_key.split('-E')[-1]}"
                                   if it.section == "II" else it.ref, border_style="red"))
                last_setup_key = it.exercise_key
                left = f" · {_mmss(remaining())} rimasti" if timed else ""
                self.out(Panel(Text(ex.prompt.split("\n", 1)[1] if "\n" in ex.prompt else ex.prompt),
                               title=f"{it.ref} · {it.points:g} pt{left}", border_style="red"))
                fr = []
                for part in ex.parts:
                    if getattr(part.answer, "self_assessed", False):
                        txt = self.ask("Scrivila su carta; Invio quando hai finito (q = consegna): ").strip()
                        if txt.lower() in QUIT:
                            handed_in = True
                        open_items.append((it, part))
                        sc.answered = True
                        fr.append(None)
                        if handed_in:
                            break
                        continue
                    label = (part.label + ": ") if len(ex.parts) > 1 or part.label != "Risposta" else "> "
                    while True:
                        if expired():
                            break
                        txt = self.ask(label).strip()
                        if txt.lower() in QUIT:
                            handed_in = True
                            break
                        if txt.lower() in SKIP or not txt:
                            fr.append(0.0)
                            break
                        if txt.lower() in HINT:
                            self.out("Formato: " + part.answer.fmt_hint, "yellow")
                            continue
                        try:
                            r = part.answer.check(txt)
                        except ParseError as err:
                            self.out(f"Non riesco a leggerla: {err}", "yellow")
                            continue
                        if expired():
                            self.out("⏰ Tempo scaduto — questa risposta è arrivata troppo tardi.", "red")
                            break
                        sc.answered = True
                        fr.append(1.0 if r.ok else r.score)
                        break
                    if handed_in or expired():
                        break
                sc._parts = fr
                if expired() and not handed_in:
                    self.out("⏰ Tempo scaduto! Penne giù.", "red")
                    handed_in = True
        finally:
            self.toolbar = None
        used = round((self.clock() - t0) / 60, 1)
        # ---- self-grading of proofs / explanations
        if open_items:
            self.out(Panel(Text("Ora valuta quello che hai scritto, confrontandolo con la risposta modello: s = giusto, p = in parte, "
                                "n = sbagliato (oppure 0.7, 70%, 3/4). Sii severo come chi corregge: la chiarezza conta."),
                           title="Autovalutazione", border_style="yellow"))
        for it, part in open_items:
            self.out(Panel(Text(f"{it.ref}: {it.text}\n\nRisposta modello:\n{part.answer.show()}"),
                           title=f"{it.ref} · {it.points:g} pt", border_style="green"))
            while True:
                g = parse_grade(self.ask("Il tuo voto: "))
                if g is not None:
                    break
                self.out("Scrivi s, p, n, un numero fra 0 e 1, una percentuale o dei punti come 3/4.", "yellow")
            sc = next(x for x in res.scores if x.item is it)
            sc._parts = [g if v is None else v for v in getattr(sc, "_parts", [])] or [g]
        for sc in res.scores:
            fr = [v for v in getattr(sc, "_parts", []) if v is not None]
            nparts = len(built[sc.item.id].parts) if sc.item.id in built else 1
            sc.fraction = sum(fr) / nparts if fr else 0.0
        res.minutes_used = used
        self._paper_report(res, timed)
        return res

    def _paper_report(self, res, timed: bool) -> None:
        from .papers import full_points, paper_format
        src = res.source
        tab = Table(title=f"{src.title}: {res.points:g}/{res.max:g} punti")
        for c in ("domanda", "argomento", "punti", "note"):
            tab.add_column(c)
        for sc in res.scores:
            ex_note = sc.note or ("" if sc.answered else "in bianco")
            tab.add_row(sc.item.ref, sc.item.topic, f"{sc.points:g}/{sc.item.points:g}", ex_note)
        self.out(tab)
        p1, m1 = res.section_points("I")
        p2, m2 = res.section_points("II")
        lines = []
        if m1:
            lines.append(f"Parte I (test): {p1:g}/{m1:g}   Parte II (esercizi): {p2:g}/{m2:g}")
        if res.max != full_points(src):
            lines.append(f"Riportato alla scala piena del tema: {res.scaled}/{full_points(src):g}")
        lines.append(res.verdict())
        lines.append(f"Tempo usato: {res.minutes_used} min" + ("" if timed else " (senza tempo)"))
        self.out(Panel(Text("\n".join(lines)), title="Risultato", border_style="bold"))
        exercises = [{"item": sc.item.id, "topics": [sc.item.topic] if sc.item.topic in BY_ID else [],
                      "got": sc.points, "max": float(sc.item.points or 0)}
                     for sc in res.scores if sc.item.points]
        self.prof.add_past_exam(src.title, exercises, grader="trainer + self", minutes=res.minutes_used,
                                paper_id=src.id, scaled=res.scaled, scale=full_points(src), timed=timed)
        for sc in res.scores:
            if sc.answered:
                self.prof.record_item(sc.item.id, sc.fraction)
        for s in self.prof.plan:
            if s["paper"] == src.id and not s.get("done"):
                s["done"] = True
                s["result"] = f"{res.scaled}/{full_points(src):g}"
                break
        self.prof.save()

    # ------------------------------------------------------------ study plan
    def plan_notice(self) -> None:
        from .papers import due_session, next_session
        if not self.prof.plan:
            return
        today = date.today()
        s = due_session(self.prof.plan, today)
        if s:
            self.out(Panel(Text(f"Tema a tempo previsto {'oggi' if s['date'] == today.isoformat() else 'dal ' + s['date']}: "
                                f"{s['paper']}. Scrivi 'tema' per svolgerlo (condizioni d'esame)."),
                           title="Piano di studio", border_style="red"))
            return
        s = next_session(self.prof.plan, today)
        if s:
            self.out(f"Prossimo tema a tempo: {s['paper']} il {s['date']}.", "dim")

    def plan_command(self, arg: str) -> None:
        from .papers import make_plan, paper_format, paper_minutes
        bank = self._bank()
        try:
            exam = date.fromisoformat(self.prof.exam_date)
        except ValueError:
            self.out("Prima imposta la data dell'esame: dataesame AAAA-MM-GG", "red")
            return
        today = date.today()
        if arg.strip().lower() in ("rebuild", "reset", "new", "ricalcola", "nuovo") or not self.prof.plan:
            kept = [s for s in self.prof.plan if s.get("done")]
            done = self.prof.papers_done() | {s["paper"] for s in kept}
            fresh = make_plan(bank, today, exam, done)
            self.prof.plan = kept + fresh
            self.prof.plan_t = datetime.now().isoformat(timespec="seconds")
            self.prof.save()
            self.out(f"Piano di studio: {len(fresh)} temi a tempo dal {today.isoformat()} all'esame del {exam.isoformat()}"
                     " (due volte a settimana, a giorni alterni nelle ultime 2 settimane; prima i temi di itinere da 60 minuti, "
                     "gli appelli del docente di quest'anno come prove generali finali).", "green")
        tab = Table(title="Piano di studio: temi d'esame a tempo")
        from .effort import _fmt, plan_entry_hours, remaining
        for c in ("data", "giorno", "tema", "formato", "ore", "stato"):
            tab.add_column(c)
        for s in self.prof.plan:
            d = date.fromisoformat(s["date"])
            src = bank.sources.get(s["paper"])
            fmt = f"{paper_format(src)} {paper_minutes(src)}'" if src else "?"
            title = src.title if src else s["paper"]
            if s.get("done"):
                st = "✓ " + s.get("result", "fatto")
            elif d < today:
                st = "in ritardo"
            elif d == today:
                st = "OGGI"
            else:
                st = ""
            hrs = plan_entry_hours(bank, s)
            tab.add_row(s["date"], WEEKDAYS_IT[d.weekday()], f"{s['paper']}  {title}", fmt,
                        "≈" + _fmt(hrs) if hrs else "", st)
        self.out(tab)
        self.show_effort(remaining(self.prof, today, bank))
        self.out("'tema' svolge il prossimo. Hai saltato un giorno? Resta da fare finché non lo fai; "
                 "'piano ricalcola' ridistribuisce i temi rimasti a partire da oggi.")

    # ------------------------------------------------------------ manual sync with the browser version
    def sync_command(self, arg: str) -> None:
        """sync esporta [file]  /  sync importa <file>: the profile travels as a JSON file."""
        import json
        from pathlib import Path
        words = arg.split(maxsplit=1)
        sub = words[0].lower() if words else ""
        target = words[1].strip().strip('"') if len(words) > 1 else ""
        if sub == "gist":
            self.gist_command(target)
        elif sub in ("esporta", "export", "salva"):
            path = Path(target or f"gal-profilo-{date.today().isoformat()}.json").expanduser()
            data = dict(self.prof.to_dict(), exported=datetime.now().isoformat(timespec="seconds"),
                        app="gal-trainer")
            path.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
            self.out(f"Profilo esportato in {path.resolve()}.\n"
                     "Nella versione browser: Profilo → Importa, e scegli questo file.", "green")
        elif sub in ("importa", "import", "carica") and target:
            from .profile import Profile
            path = Path(target).expanduser()
            try:
                other = Profile.from_dict(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError) as e:
                self.out(f"Non riesco a importare {path}: {e}", "red")
                return
            rep = self.prof.merge(other)
            self.prof.save()
            changes = ", ".join(f"{k}: {v}" for k, v in rep.items() if v) or "niente di nuovo"
            self.out(f"Profilo unito (merge) da {path.name} — {changes}.", "green")
        else:
            self.out("Uso: sync esporta [file.json]  ·  sync importa <file.json>  ·  sync gist [token <TOKEN> | scollega]\n"
                     "Esporta qui e importa nel browser (o viceversa): l'unione tiene il meglio dei due "
                     "senza contare due volte lo stesso esercizio.", "yellow")

    def gist_command(self, arg: str) -> None:
        """sync gist: sync now · sync gist token <TOKEN>: connect · sync gist scollega: forget the token."""
        from . import gist
        words = arg.split()
        sub = words[0].lower() if words else ""
        if sub == "token":
            tok = words[1] if len(words) > 1 else self.ask("Token GitHub (permesso «Gists: read and write»): ").strip()
            try:
                gist.set_token(tok)
            except gist.GistError as e:
                self.out(str(e), "red")
                return
            self.out(f"Token salvato in {gist.config_path()} (leggibile solo da te).", "green")
        elif sub in ("scollega", "disconnetti", "off", "logout"):
            gist.forget()
            self.out("Token dimenticato: questo computer non sincronizza più col gist (il gist resta su GitHub).")
            return
        elif sub and sub not in ("ora", "now", "sync"):
            self.out(GIST_HELP, "yellow")
            return
        if not gist.enabled():
            self.out(GIST_HELP, "yellow")
            return
        try:
            r = gist.sync(self.prof)
        except gist.GistError as e:
            self.out(f"Sync non riuscito: {e}. I progressi restano su questo computer.", "red")
            return
        self.prof.save()
        rep = r["report"] or {}
        changes = ", ".join(f"{k}: {v}" for k, v in rep.items() if v) or "niente di nuovo"
        what = "creato il gist segreto e caricato il profilo" if r["created"] else \
            ("caricato il profilo unito" if r["uploaded"] else "il gist era già aggiornato")
        self.out(f"☁ Sync col gist: dagli altri dispositivi {changes}; {what}.", "green")

    # ------------------------------------------------------------ self-graded proofs
    def _match_items(self, ref: str):
        """Exact item id, or every item whose id starts with it (F07-E13 -> F07-E13a, F07-E13b)."""
        bank = self._bank()
        r = ref.strip().upper()
        if r in bank.items:
            return [bank.items[r]]
        return [i for k, i in bank.items.items() if k.upper().startswith(r) and
                (len(k) == len(r) or not k[len(r)].isdigit())]

    def _record_grade(self, item, score: float) -> None:
        self.prof.record(item.topic, score, f"bank:{item.task}", source="self-grade")
        self.prof.record_item(item.id, score)

    def grade_items(self, arg: str) -> None:
        toks = arg.replace(",", " ").split()
        if not toks:
            self.out("Uso: voto F07-E13 F07-E14 s F05-E2 p   (voti: s / p / n, 0.7, 70%, 3/4). "
                     "'dimostrazioni' elenca gli id.", "yellow")
            return
        pending, done, unknown = [], [], []
        for tok in toks:
            items = self._match_items(tok) if "-" in tok else []
            g = None if items else parse_grade(tok)
            if items:
                pending += items
            elif g is not None and pending:
                for it in pending:
                    self._record_grade(it, g)
                    done.append((it, g))
                pending = []
            else:
                unknown.append(tok)
        for it in pending:   # no grade given: show the exercise and the model answer, then ask
            ex = None
            try:
                from .bank import build
                ex = build(it)
            except Exception:
                pass
            body = (ex.prompt if ex else it.text)
            model = "\n".join(p.answer.show() for p in ex.parts) if ex else ""
            self.out(Panel(Text(body), title=it.title(), border_style="cyan"))
            if model:
                self.out(Panel(Text(model), title="Risposta modello", border_style="green"))
            while True:
                txt = self.ask("Il tuo voto (s / p / n, oppure 0.7, 70%, 3/4; q = esci): ").strip()
                if txt.lower() in QUIT:
                    pending = []
                    break
                g = parse_grade(txt)
                if g is not None:
                    self._record_grade(it, g)
                    done.append((it, g))
                    break
                self.out("Scrivi s, p, n, un numero fra 0 e 1, una percentuale o dei punti come 3/4.", "yellow")
            if not pending:
                break
        if unknown:
            self.out("Non capito (esercizio inesistente, o voto senza esercizio prima): " + ", ".join(unknown), "red")
        if done:
            self.prof.save()
            self.out("Registrato: " + ", ".join(f"{it.id} {g:.0%}" for it, g in done), "green")

    def show_proofs(self, arg: str) -> None:
        bank = self._bank()
        src = bank.resolve_source(arg if not arg.strip().isdigit() else "F" + arg.strip()) if arg.strip() else None
        if arg.strip() and src is None:
            self.out(f"Nessun foglio/quiz '{arg.strip()}'. Scrivi 'fogli' per l'elenco.", "red")
            return
        items = [i for i in (src.items if src else bank.items.values()) if not i.auto]
        tab = Table(title="Dimostrazioni e domande aperte (autovalutate)" + (f" — {src.title}" if src else ""))
        for c in ("id", "argomento", "domanda", "tuo migliore"):
            tab.add_column(c)
        for it in items:
            st = self.prof.bank.get(it.id)
            best = f"{st['best']:.0%}" if st else "—"
            q = " ".join(it.text.split())
            tab.add_row(it.id, it.topic, q[:60] + ("…" if len(q) > 60 else ""), best)
        self.out(tab)
        self.out("Valuta quelle fatte su carta con: voto <id> [<id> ...] <s|p|n>  "
                 "(oppure 'voto <id>' per vedere prima la risposta modello).")

    # ------------------------------------------------------------ real past exams
    def _past_table(self) -> None:
        tab = Table(title=f"Esami veri passati (peso {PAST_WEIGHT:g}×)")
        for c in ("#", "tema", "svolto", "corretto da", "punti", "voto /30", "esercizi"):
            tab.add_column(c)
        for k, e in enumerate(self.prof.past_exams, 1):
            exs = "; ".join(f"{'+'.join(x.get('topics', [])) or '?'} {x['got']:g}/{x['max']:g}" for x in e["exercises"])
            tab.add_row(str(k), e["paper"], e["taken"], e["grader"], f"{e['points']:g}/{e['max']:g}",
                        str(e["grade"]), exs or "(solo il totale)")
        self.out(tab)

    def past_command(self, arg: str) -> None:
        words = arg.split()
        sub = words[0].lower() if words else ""
        if sub in ("", "list", "ls", "lista"):
            if not self.prof.past_exams:
                self.out("Ancora nessun esame passato registrato. Dopo aver svolto e corretto un tema vero su carta, "
                         "scrivi 'passati aggiungi'.")
            else:
                self._past_table()
                ready = self.prof.readiness()
                if ready:
                    self.out(f"Preparazione all'esame: {ready[0]}/30 sulle tue ultime {ready[1]} simulazioni/temi passati.", "bold")
        elif sub in ("add", "new", "aggiungi", "nuovo"):
            rest = words[1:]
            if len(rest) >= 2 and self._points(rest[-1]):
                got, mx = self._points(rest[-1])
                self._save_past(" ".join(rest[:-1]), [], total=(got, mx))
            else:
                self._past_interactive(" ".join(rest))
        elif sub in ("rm", "del", "delete", "elimina", "cancella") and len(words) == 2 and words[1].isdigit():
            k = int(words[1])
            if 1 <= k <= len(self.prof.past_exams):
                e = self.prof.past_exams.pop(k - 1)
                self.prof.save()
                self.out(f"Eliminato '{e['paper']}'. (La padronanza degli argomenti già aggiornata resta.)")
            else:
                self.out(f"Nessun record {k}: scrivi 'passati' per l'elenco.", "red")
        else:
            self.out("Uso: passati | passati aggiungi | passati aggiungi <nome> 24/30 | passati rm <n>", "yellow")

    @staticmethod
    def _points(txt: str):
        """'24/30' or '24' (out of 30) -> (24.0, 30.0); None if not points."""
        t = txt.strip().replace(",", ".")
        try:
            if "/" in t:
                a, b = t.split("/", 1)
                got, mx = float(a), float(b)
            else:
                got, mx = float(t), 30.0
        except ValueError:
            return None
        return (got, mx) if mx > 0 and 0 <= got <= mx else None

    def _ask_quit(self, label: str):
        txt = self.ask(label).strip()
        return None if txt.lower() in QUIT else txt

    def _past_interactive(self, label: str) -> None:
        self.out(Panel(Text("Registra un esame vero che hai svolto su carta (q a qualsiasi domanda annulla).\n"
                            "Per ogni esercizio dai i suoi argomenti e i tuoi punti: ogni esercizio aggiorna poi "
                            f"la padronanza dei suoi argomenti con peso {PAST_WEIGHT:g}×, perché i temi passati "
                            "mostrano il formato vero dell'esame."), title="Esame passato", border_style="magenta"))
        if not label:
            label = self._ask_quit("Quale tema? (es. 'tema 07/02/2024' o un id come X01): ")
            if not label:
                return
        taken = self._ask_quit(f"Data in cui l'hai svolto [{date.today().isoformat()}]: ")
        if taken is None:
            return
        if taken:
            try:
                date.fromisoformat(taken)
            except ValueError:
                self.out("Usa AAAA-MM-GG; uso la data di oggi.", "yellow")
                taken = ""
        grader = self._ask_quit("Corretto da [self] (self / agent / un nome): ")
        if grader is None:
            return
        minutes = self._ask_quit("Minuti usati (Invio per saltare): ")
        if minutes is None:
            return
        try:
            minutes_v = float(minutes) if minutes else None
        except ValueError:
            minutes_v = None
        n = self._ask_quit("Numero di esercizi (Invio = solo il voto totale): ")
        if n is None:
            return
        exercises = []
        if n.isdigit() and int(n) > 0:
            for k in range(1, int(n) + 1):
                while True:
                    tt = self._ask_quit(f"Esercizio {k} — argomenti (es. systems, rank; Invio = non so): ")
                    if tt is None:
                        return
                    topics, bad = [], []
                    for w in [w for w in tt.replace(";", ",").split(",") if w.strip()]:
                        t = resolve_topic(w)
                        (topics.append(t.id) if t else bad.append(w.strip()))
                    if not bad:
                        break
                    self.out(f"Argomenti sconosciuti: {', '.join(bad)}. Scrivi 'argomenti' dopo per gli id; riprova.", "yellow")
                while True:
                    pts = self._ask_quit(f"Esercizio {k} — punti (ottenuti/max, es. 5/8): ")
                    if pts is None:
                        return
                    pm = self._points(pts) if "/" in pts else None
                    if pm:
                        break
                    self.out("Scrivilo come ottenuti/max, es. 5/8 oppure 4.5/6.", "yellow")
                exercises.append({"n": k, "topics": topics, "got": pm[0], "max": pm[1]})
            self._save_past(label, exercises, taken=taken or None, grader=grader or "self", minutes=minutes_v)
        else:
            while True:
                tot = self._ask_quit("Totale (es. 24/30, oppure 27/33): ")
                if tot is None:
                    return
                pm = self._points(tot)
                if pm:
                    break
                self.out("Scrivilo come ottenuti/max, es. 24/30.", "yellow")
            self._save_past(label, [], taken=taken or None, grader=grader or "self", minutes=minutes_v, total=pm)

    def _save_past(self, label, exercises, taken=None, grader="self", minutes=None, total=None) -> None:
        rec = self.prof.add_past_exam(label, exercises, taken=taken, grader=grader, minutes=minutes, total=total)
        self.prof.save()
        verdict = "sufficiente (≥ 18/30)" if rec["grade"] >= 18 else "non ancora sufficiente (< 18/30)"
        msg = f"Registrato '{rec['paper']}': {rec['points']:g}/{rec['max']:g} = {rec['grade']}/30, {verdict}."
        if exercises:
            weak = [e for e in exercises if e["got"] / e["max"] < 0.5 and e["topics"]]
            if weak:
                msg += "\nDa ripassare per primi: " + ", ".join("+".join(e["topics"]) for e in weak)
        else:
            msg += "\n(Solo il totale: padronanza degli argomenti invariata. Usa 'passati aggiungi' senza il totale per dare gli argomenti di ogni esercizio.)"
        self.out(msg, "bold")

    # ------------------------------------------------------------ exam
    def exam(self, n: int = 6, minutes: int | None = None) -> None:
        studied = [t.id for t in TOPICS if self.prof.stats(t.id).started]
        pool = None
        if len(studied) >= 4 and len(studied) < len(TOPICS) - 2:
            if self.ask("Solo gli argomenti che hai già iniziato? [S/n] ").strip().lower() not in NO_WORDS:
                pool = studied
        ex = build_exam(self.rng, self.prof, n, minutes, pool, past=self._past_exam_exercises(pool))
        self.out(Panel(Text(f"{n} esercizi, {ex.minutes} minuti. Nessun riscontro fino alla fine.\n"
                            "Scrivi 'salta' per lasciare una risposta in bianco, 'q' per consegnare prima."),
                       title="Simulazione d'esame", border_style="red"))
        if self.ask("Premi Invio per far partire il tempo ").strip().lower() in QUIT:
            return
        ex.start()
        t0 = self.clock()
        self.toolbar = lambda: f" Tempo rimasto: {_mmss(ex.remaining())} "
        handed_in = False
        try:
            for k, item in enumerate(ex.items, 1):
                if ex.expired() or handed_in:
                    break
                e = item.exercise
                self.out(Panel(Text(e.prompt), title=f"Esame {k}/{n} · {_mmss(ex.remaining())} rimasti",
                               border_style="red"))
                for part in e.parts:
                    label = (part.label + ": ") if len(e.parts) > 1 or part.label != "Risposta" else "> "
                    while True:
                        if ex.expired():
                            self.out("⏰ Tempo scaduto!", "red")
                            break
                        txt = self.ask(label).strip()
                        if txt.lower() in QUIT:
                            handed_in = True
                            break
                        if txt.lower() in SKIP or not txt:
                            item.answers.append(None)
                            item.scores.append(0.0)
                            item.msgs.append("in bianco")
                            break
                        if txt.lower() in HINT:
                            self.out("Formato: " + part.answer.fmt_hint, "yellow")
                            continue
                        try:
                            res = part.answer.check(txt)
                        except ParseError as err:
                            self.out(f"Non riesco a leggerla: {err}", "yellow")
                            continue
                        if ex.expired():
                            self.out("⏰ Tempo scaduto — questa risposta è arrivata troppo tardi.", "red")
                            break
                        item.answers.append(txt)
                        item.scores.append(res.score if not res.ok else 1.0)
                        item.msgs.append(res.msg)
                        break
                    if handed_in or ex.expired():
                        break
        finally:
            self.toolbar = None
        used = round((self.clock() - t0) / 60, 1)
        self._exam_report(ex, used)

    def _exam_report(self, ex: Exam, used: float) -> None:
        tab = Table(title=f"Risultato della simulazione: {ex.grade30()}/30")
        for c in ("#", "argomento", "punteggio", "note"):
            tab.add_column(c)
        for k, item in enumerate(ex.items, 1):
            n = len(item.exercise.parts)
            sc = sum(item.scores)
            note = "; ".join(m for m in item.msgs if m) if item.msgs else "non raggiunto"
            tab.add_row(str(k), BY_ID[item.exercise.topic].title_it, f"{sc:.1f}/{n}", note[:80])
        self.out(tab)
        verdict = ("sufficiente (≥ 18/30)" if ex.grade30() >= 18 else "non ancora sufficiente (< 18/30)")
        self.out(f"Tempo usato: {used} min su {ex.minutes}. Esito: {verdict}.", "bold")
        for item in ex.items:
            self.prof.record(item.exercise.topic, item.score, item.exercise.kind, source="exam")
            owners = item.exercise.data.get("part_items")
            if owners:   # a past-exam exercise: credit each official sub-item it chains
                per: dict[str, list[float]] = {}
                for k, iid in enumerate(owners):
                    per.setdefault(iid, []).append(item.scores[k] if k < len(item.scores) else 0.0)
                for iid, sc in per.items():
                    self.prof.record_item(iid, sum(sc) / len(sc))
        self.prof.add_exam({"date": date.today().isoformat(), "n": len(ex.items), "grade": ex.grade30(),
                            "minutes_used": used,
                            "topics": [i.exercise.topic for i in ex.items],
                            "scores": [round(i.score, 3) for i in ex.items]})
        self.prof.save()
        while True:
            a = self.ask("Rivedi una soluzione: numero (Invio per finire) ").strip()
            if not a or a.lower() in QUIT:
                break
            if a.isdigit() and 1 <= int(a) <= len(ex.items):
                e = ex.items[int(a) - 1].exercise
                given = ex.items[int(a) - 1].answers
                self.out(Panel(Text(e.prompt), title=f"Esercizio {a}"))
                self.out(Panel(Text("\n".join(e.solution) + "\n\nRisposta corretta:\n" + e.answer_text() +
                                    "\n\nLe tue risposte: " + ", ".join(x or "(in bianco)" for x in given)),
                               title="Soluzione", border_style="green"))


WEEKDAYS_IT = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]


def _mmss(sec: float) -> str:
    sec = max(0, int(sec))
    return f"{sec // 60:02d}:{sec % 60:02d}"


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if args and args[0] == "web":            # browser version: build the site and serve it locally
        from .web import main as web_main
        return web_main(args[1:])
    ap = argparse.ArgumentParser(prog="gal", description="GAL trainer (Politecnico di Milano)")
    ap.add_argument("command", nargs="*", help="comando facoltativo da eseguire subito, es. 'prossimo' o 'esercizi det'")
    ap.add_argument("--seed", type=int, default=None, help="seme casuale (esercizi riproducibili)")
    ap.add_argument("--profile", default=None, help="percorso del profilo JSON")
    from . import __version__
    ap.add_argument("--version", action="version", version=f"gal-trainer {__version__}")
    ns = ap.parse_args(argv)
    from pathlib import Path
    prof = Profile.load(Path(ns.profile) if ns.profile else None)
    app = App(prof, rng=random.Random(ns.seed))
    try:
        if ns.command:
            app.command(" ".join(ns.command))
        else:
            app.run()
    except KeyboardInterrupt:
        pass
    finally:
        prof.save()
    return 0
