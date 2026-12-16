# HANDOFF — gal-trainer

Where the project stands, what is next, and a prompt to start a new session from here.
Update it at the end of every working session (CLAUDE.md says so).

## Status (v1.1.0, December 2026)

| | |
|---|---|
| Version | **v1.1.0**: `gal --version`, footer of the web page |
| Branch | `claude/charming-bardeen-4tt7sp`. Only PR #1 (the first trainer) is merged into `main`; everything after it is on this branch |
| Tests | ~3020 in `pytest` (about a minute) + 3 Chromium E2E tests (`GAL_E2E=1`, see CLAUDE.md) |
| Web page | claude.ai artifact "GAL Trainer" (device runtime): https://claude.ai/artifact/1eiCwvzgKDnYpHZ4uihE8p, republished from `gal web --artifact --out DIR` (page.html + app.js + gal-bundle.js) |
| Exam | written exam assumed 18/01/2027 (`dataesame` changes it) |

What exists:
- **Engine and content**:
  - an exact engine (Fraction, Surd, parametric matrices);
  - 26 topics with lessons, 87 generators verified with sympy, and the likely-error
    diagnosis;
  - all the official material: 8 Fogli, 4 Quiz, 7 Esercitazioni linked;
  - 37 past papers with timed `paper` mode, graded /32;
  - a study plan up to the exam.
- **v1.1** (ideas from the Analisi 1 sister trainer, see REVIEW.md D36–D41):
  - the guided path `oggi`: lesson → series per micro-topic → spaced reviews;
  - hour estimates and an "it fits / it doesn't" verdict;
  - KaTeX formulas in the browser;
  - automatic sync through a secret GitHub gist;
  - one version everywhere, and this file.
- **Sync, four ways**:
  - `gal web` ↔ the terminal profile (same computer);
  - claude.ai cloud between devices (the artifact);
  - the gist (terminal and `gal web`, any computer);
  - export/import by hand.

  All of them merge, none overwrites (D31).

## The student

- Catching up on GAL (Politecnico di Milano) before the January 2027 written exam.
- Reads everything in Italian, with the English term in parentheses.
- Thinks well with analogies and metaphors: use them in explanations and design notes.
- Prefers ways to reach a goal over lowering it: when something does not fit (time, scope),
  propose how to make it fit, not a smaller target.
- Likes being asked clarifying questions when a request is ambiguous.

## Backlog (in order)

1. **Republish the claude.ai page** after every change to `gal/` or `gal/web/` (the bundle
   carries the version; an old page says it is out of date).
2. **Theory drill / oral**: cards for definitions and theorems (orlati, Steinitz, Grassmann,
   nullità+rango, Cauchy-Schwarz), with the same spaced reviews as the path (REVIEW ideas
   1 and 7).
3. **Step-level feedback**: the student types the echelon form or the eigenvalues before the
   final answer; the engine already has the step logs (REVIEW idea 2).
4. **Progressive hints**: reveal the solution one step at a time (REVIEW idea 3).
5. **Day planner ("Giornata")**: turn the daily hours into a timed agenda (pomodoro blocks
   of series, one paper, reviews). This was offered and not chosen in v1.1: ask first.
6. **Web Worker**: run Pyodide off the main thread, so the page never freezes on a slow
   phone during a long computation.
7. **Quadratic forms / quadrics** when the notes publish the chapter (replaces conics).
8. **New course PDFs**: `gal ingest`, then transcribe (CLAUDE.md, "Adding course
   material").

Not planned: checking proofs automatically (they stay self-assessed, D19).

## Prompt for a new session (paste as is)

```
You are continuing work on gal-trainer (repo warmdeath/gal-trainer, branch
claude/charming-bardeen-4tt7sp), a trainer for "Geometria e Algebra Lineare" at
Politecnico di Milano: a terminal app and the same Python package in the browser (Pyodide),
including a claude.ai page used from the phone.

Read first, in this order: HANDOFF.md (status, student, backlog), CLAUDE.md (architecture,
conventions, how to run and test), REVIEW.md (decisions D1..D41: do not undo one without
saying why). Note_GAL26.pdf is the source of truth for notation.

Rules: reply to me in Italian; everything the student reads is Italian with the English
term in parentheses; code, comments and tests stay in English. Exact arithmetic only, every
generator verified with sympy, run the full test suite before committing. Ask me questions
when something is ambiguous; I like analogies; if a goal looks too big, propose ways to
reach it instead of shrinking it. Bump the version (gal/__init__.py, pyproject.toml,
app.js APP_VERSION, this file) for a release, add new decisions to REVIEW.md as D42+, and
update HANDOFF.md at the end.

Start by telling me the current status in a few lines and proposing the next backlog item.
```
