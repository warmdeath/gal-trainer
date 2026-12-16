# Browser version and profile sync

Contents: Shape · The API boundary · Profile merge · Page and widgets · Hosting it on
claude.ai · Tests

Build this only after the terminal trainer is complete and green: the browser version is a
second front door to the same building, not a second building.

## Shape

- **Same package, run by Pyodide** (Python in WebAssembly). Do not port the engine to
  JavaScript: correctness lives in the Python engine and its tests.
- The bundle is a script `<pkg>-bundle.js` that sets `window.<PKG>_FILES = {path: source}`
  (Python files + bank TOML); the page writes them into Pyodide's file system and imports
  the API module. Leave out terminal-only modules (cli, ingest, the interactive chapters)
  and keep everything else importable without rich / prompt_toolkit. A test imports the
  bundle in a subprocess with those modules blocked.
- A course whose engine needs sympy at runtime (Analisi 1) needs Pyodide's sympy and
  mpmath packages too: easy on a static host (`pyodide.loadPackage`), but on claude.ai they
  must come from the device like the rest of the runtime (see below).
- `<short> web` builds the site and serves it on 127.0.0.1 with `/api/profile` (GET: the
  terminal profile; POST: merge the browser's profile into it). Check `Host` and `Origin`
  against 127.0.0.1/localhost so another website cannot reach it by DNS rebinding.

## The API boundary

One module (`webapi.py`), one entry point: `call(name, args_json) -> json`. JSON in, JSON
out, never an exception (errors come back as `{"error": ...}`; a traceback field for the
console). A `PUBLIC` set lists the callable functions. Every call that changes the profile
returns `changed: true` at the TOP level of the result (a flag nested inside a sub-object
was the bug that made the first version never save). Unreadable input is an error message,
never a wrong answer, as in the terminal. `widget(answer)` maps each Answer class to an
input widget description (matrix with size, vector, set of vectors, affine set, equations,
polynomial, choice, yes/no, open), so the page needs no knowledge of the maths.

## Profile merge

Sync is a **merge, never an overwrite**: export/import of a JSON file (terminal:
`sync esporta/importa`), the local server, and the cloud store all use the same
`Profile.merge(other)`.
- Give every history entry a random id; two equal results in the same second are two events.
- Replay (do not add) the other copy's entries that this copy lacks, in time order, through
  the same update as `record()`: mastery and Leitner boxes come out as if both devices'
  work had happened on one. Importing the same file twice changes nothing.
- Horizon rule: never replay entries older than the start of this copy's history; a history
  shortened to fit a size cap must not double count.
- Union exams, past papers and per-item progress by a stable key; for the exam date and the
  plan keep a timestamp and let the newest change win.
- Tests: idempotence, both directions, equal timestamps, shortened histories, garbage input.

## Page and widgets

- Mobile first: matrix grids of small inputs with +/− for rows and columns, a symbol
  keypad (−, /, √, parentheses), choices as large buttons, a sticky timer in paper mode,
  bottom tab bar on phones. Every widget has `get()` / `set(typed)` so tests can fill it
  with the answer's own `typed()` string.
- Save after every change: localStorage first, then the cloud document and/or the local
  server. Debounce, but never longer than a few seconds, and flush on `visibilitychange`
  (hidden) and `pagehide`: a debounce that restarts on every keystroke never fires for a
  student who keeps working.
- Paper mode: keep a draft in localStorage (a reload must not lose a sitting), validate
  each answer's syntax on blur (no feedback on correctness), guard the hand-in against a
  double submit.

## Hosting it on claude.ai (an Artifact page)

What the viewer allows, learnt by testing in the real viewer:
- Scripts only from a few CDNs (jsdelivr `/npm/`, cdnjs, unpkg...), pinned to an exact
  version at least two weeks old. Every other request to another host is blocked, including
  `fetch()` to those same CDNs. Pyodide loads `pyodide.asm.js` with `import()` (a script:
  allowed) but fetches the `.wasm`, the stdlib zip and the lock file (blocked).
- Files published with the page can be fetched by relative URL, but `.zip` is refused
  (415): wrap binary data in a script (`window.X = "<base64>"`) and serve it to Pyodide from
  memory by wrapping `window.fetch` (match the URL suffix; `application/wasm` for wasm).
- Do not publish files you did not write (Pyodide's binaries). The working pattern: the
  page loads `pyodide.js` from jsdelivr and asks the student, once per device, for the
  official npm tarball (link to the registry). Accept the `.tgz`, a `.tar` (some browsers
  strip the gzip layer) or the extracted files; check each needed file against SHA-256
  values written into the build (computed from a tarball whose npm `dist.integrity` the
  build verified); keep them in IndexedDB. Untar in JS: 512-byte headers, name 0–100,
  size octal 124–136, type 156, ustar prefix 345–500.
- No `alert` / `confirm` / `prompt`: build confirmations into the page. Downloads only
  through the `downloads` capability (`save({filename, data})`). Hash routes: ASCII letters,
  digits and hyphens only.
- Cloud sync between the student's devices: capabilities `{db: {}, user: {}}`, one document
  `data/users/<await user.id()>/profile`, at most 256 KiB serialized (measure the JSON of the
  whole document in UTF-8 bytes; the embedded profile string's quotes get escaped, so shorten
  the history until it fits). `onSnapshot` to merge other devices' saves; store a device id
  in the document and ignore your own echoes and `hasPendingWrites`.
- After publishing, one functional check: write a probe document shaped like the page's,
  read it back, delete it.

## Formulas (KaTeX) on a claude.ai page

- The viewer allows scripts from a few CDNs: load `katex.min.js` from jsdelivr with an exact
  version and an SRI hash; never publish the files yourself. In a self-hosted build, copy
  them from the npm tarball checked against npm's integrity.
- Use KaTeX's **MathML** output: no CSS or font files to load. Add a math font (Noto Sans
  Math from Google Fonts) or brackets around tall matrices don't stretch. MathML Core has
  no column lines, so draw the bar of an augmented matrix as an explicit `\vert` column.
- Turn LaTeX on in the engine only after KaTeX has loaded *and* after the session init
  (an init that resets the session also resets the flag). If the CDN fails, the text
  rendering is still correct.
- Test: render every formula of every generator and worked example with the real KaTeX
  in node (`throwOnError: true`), so a bad formula fails the suite.

## Gist sync (terminal + local page)

- One file in a secret gist. A sync is GET, then a merge, then a PATCH only if the
  canonical JSON (sorted keys) differs. Sort the merged history deterministically, e.g. by
  (time, id). Otherwise two equal profiles serialise differently and every sync uploads.
- Token: a fine-grained PAT with Gists read/write. Keep it in a 0600 file in the terminal
  and in localStorage in the browser; never put it in the profile.
- Tests use a fake GitHub server (with CORS for the browser). An autouse fixture points
  the config path and the API URL at temporary or dead ones, so no test can ever read the
  real token.

## Tests

- Unit: the API over every generator and every official item (`typed()` through the API
  is accepted), widgets' shapes, papers at full marks, the `changed` flag, merge.
- Build: bundle contents, excluded modules, bundled vs device runtime, integrity refusal
  (use a tiny fake tarball and monkeypatch the expected integrity).
- End to end (opt-in, slow): Playwright drives the real site in Chromium — one exercise
  per widget type, one official item of each kind, a timed paper with self-grading, a mock
  exam, export and re-import, the merge into the terminal profile. For the claude.ai
  variant route the CDN to local copies, refuse every other outside request, and check the
  .tgz, the .tar, the files in two goes, a wrong file, and a reload booting from IndexedDB.
