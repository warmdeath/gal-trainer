/* GAL Trainer — browser interface.
   The engine is the Python package itself, run by Pyodide; every call goes through
   gal/webapi.py (JSON in, JSON out), so the checking is the terminal's.
   Storage: this browser (localStorage), plus — when available — the claude.ai document store
   (synced between your devices) or the terminal's profile (`gal web` on this computer).
   The .json export/import moves the profile anywhere else. */
"use strict";
(() => {
  const PYO = "pyodide/";
  const APP_VERSION = "1.1.0";       // = gal.__version__ (tests/test_version.py); shown in the footer
  const LS_PROFILE = "gal-profile-v1", LS_DRAFT = "gal-paper-draft-v1", LS_DEVICE = "gal-device-v1";
  const PARAMS = ["t", "s", "u", "v", "w", "r"];

  // ------------------------------------------------------------ small helpers
  const $ = (sel, root = document) => root.querySelector(sel);
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); return true; } catch { return false; } },
    del(k) { try { localStorage.removeItem(k); } catch { /* blocked */ } },
  };
  function h(tag, props, ...kids) {
    const el = document.createElement(tag);
    if (props) for (const [k, v] of Object.entries(props)) {
      if (v == null || v === false) continue;
      if (k === "class") el.className = v;
      else if (k === "text") el.textContent = v;
      else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
      else if (k === "value" || k === "checked" || k === "disabled" || k === "spellcheck") el[k] = v;
      else el.setAttribute(k, v === true ? "" : String(v));
    }
    for (const kid of kids.flat(Infinity)) {
      if (kid == null || kid === false) continue;
      el.append(kid instanceof Node ? kid : String(kid));
    }
    return el;
  }
  const add = (el, ...kids) => el.append(...kids.flat().filter((k) => k != null && k !== false));   // like append, skipping empty slots
  const pct = (x) => Math.round((x || 0) * 100);
  const pad = (n) => String(n).padStart(2, "0");
  const localISO = (d = new Date()) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const parseISO = (iso) => { const [y, m, d] = String(iso).split("-").map(Number); return new Date(y, (m || 1) - 1, d || 1); };
  const itDate = (iso, opts = { day: "numeric", month: "short", year: "numeric" }) => {
    try { return parseISO(iso).toLocaleDateString("it-IT", opts); } catch { return iso; }
  };
  const mmss = (ms) => { const s = Math.max(0, Math.round(ms / 1000)); return `${pad(Math.floor(s / 60))}:${pad(s % 60)}`; };
  const nextFrame = () => new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0)));
  function bar(x, ok) { return h("div", { class: "bar" + (ok ? " ok" : ""), role: "img", "aria-label": `${pct(x)}%` }, h("i", { style: `width:${pct(x)}%` })); }
  function splitTop(s, seps) {
    const out = []; let depth = 0, cur = "";
    for (const ch of String(s)) {
      if ("([{".includes(ch)) depth++;
      if (")]}".includes(ch)) depth--;
      if (depth === 0 && seps.includes(ch)) { out.push(cur); cur = ""; } else cur += ch;
    }
    out.push(cur);
    return out.map((x) => x.trim()).filter((x) => x !== "");
  }
  const unwrap = (s) => String(s).trim().replace(/^[([]\s*/, "").replace(/\s*[)\]]$/, "");

  let toastTimer = null;
  function toast(msg, bad) {
    const t = $("#toast");
    t.textContent = msg; t.className = bad ? "bad" : ""; t.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.hidden = true; }, bad ? 6000 : 3200);
  }

  // ------------------------------------------------------------ text with matrices
  const ART = /[⎡⎢⎣⎤⎥⎦⎧⎨⎩⎪]/;
  const isMath = (l) => ART.test(l) || /^ {3,}\S/.test(l);
  const ascii = (l) => l.replace(/[⎡⎢⎣]/g, "[").replace(/[⎤⎥⎦]/g, "]").replace(/⎧/g, "/").replace(/⎨/g, "{").replace(/⎩/g, "\\").replace(/⎪/g, "|");
  // formulas: the engine sends LaTeX between \( \) and \[ \] once KaTeX is loaded (set_math)
  const TEX = /\\\((.+?)\\\)|\\\[(.+?)\\\]/g;
  const hasTex = (l) => /\\[(\[]/.test(l);
  function texEl(src, display) {
    const el = h(display ? "div" : "span", { class: display ? "tex block" : "tex" });
    try { window.katex.render(src, el, { output: "mathml", displayMode: display, throwOnError: true, strict: "ignore" }); }
    catch { el.replaceChildren(h("code", { text: src })); }
    return el;
  }
  function texLine(line, tag = "p") {          // one line: text and \( \) / \[ \] segments
    const t = line.trim();
    const whole = /^\\\[(.+)\\\]$/.exec(t);
    if (whole && !t.slice(2, -2).includes("\\]")) return texEl(whole[1], true);
    const el = h(tag, { class: "texline" });
    let last = 0;
    for (const m of t.matchAll(TEX)) {
      if (m.index > last) el.append(t.slice(last, m.index));
      el.append(texEl(m[1] ?? m[2], m[2] != null));
      last = m.index + m[0].length;
    }
    if (last < t.length) el.append(t.slice(last));
    return el;
  }
  function inline(text) {                      // a short message (feedback): text with formulas
    const s = String(text ?? "");
    if (!window.katex || !hasTex(s)) return s;
    return s.split("\n").filter((l) => l.trim()).map((l) => texLine(l, "span"));
  }
  function rich(text) {
    const box = h("div", { class: "prose" });
    const lines = String(text ?? "").split("\n");
    for (let i = 0; i < lines.length;) {
      if (window.katex && hasTex(lines[i])) { box.append(texLine(lines[i++])); continue; }
      if (isMath(lines[i])) {
        const block = [];
        while (i < lines.length && isMath(lines[i])) block.push(ascii(lines[i++]));
        box.append(h("pre", { class: "math", tabindex: "0" }, block.join("\n")));
      } else if (!lines[i].trim()) { i++; }
      else box.append(h("p", { text: lines[i++] }));
    }
    return box;
  }
  function steps(list) { return h("div", { class: "steps" }, (list || []).filter((s) => String(s).trim()).map((s) => h("div", { class: "step" }, rich(s)))); }

  // ------------------------------------------------------------ engine
  let pycall = null;
  let ov = null;               // last overview
  function api(name, args = {}) {
    const res = JSON.parse(pycall(name, JSON.stringify({ ...args, _today: localISO() })));
    if (res && res.trace) console.error(res.trace);
    if (res && res.changed) scheduleSave();
    return res;
  }
  async function call(name, args = {}, label) {
    const b = $("#busy");
    b.textContent = label || "calcolo…"; b.hidden = false;
    await nextFrame();
    try { return api(name, args); } finally { b.hidden = true; }
  }
  function loadScript(src, integrity) {
    return new Promise((ok, fail) => {
      const s = document.createElement("script");
      if (integrity) { s.integrity = integrity; s.crossOrigin = "anonymous"; }
      s.src = src; s.onload = ok; s.onerror = () => fail(new Error("non riesco a caricare " + src));
      document.head.append(s);
    });
  }
  function bootStep(n) {
    document.querySelectorAll("#bootsteps li").forEach((li) => {
      const k = Number(li.dataset.step);
      li.className = k < n ? "done" : k === n ? "on" : "";
    });
  }
  // Pyodide asks for its binary files with fetch(): answer from memory when we hold them
  function serveFromMemory(files) {
    const realFetch = window.fetch.bind(window);
    const types = { wasm: "application/wasm", json: "application/json", zip: "application/zip" };
    window.fetch = (input, init) => {
      const u = String(input && input.url ? input.url : input).split("?")[0];
      for (const [name, bytes] of Object.entries(files)) {
        if (u.endsWith("/" + name)) {
          return Promise.resolve(new Response(bytes, { status: 200, headers: { "Content-Type": types[name.split(".").pop()] || "application/octet-stream" } }));
        }
      }
      return realFetch(input, init);
    };
  }
  const b64bytes = (s) => { const raw = atob(s || ""); const out = new Uint8Array(raw.length); for (let i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i); return out; };

  // ---- the claude.ai page: Pyodide's binary part comes from the student's own device
  const idb = {
    open() {
      return new Promise((ok, no) => {
        const r = indexedDB.open("gal-runtime", 1);
        r.onupgradeneeded = () => r.result.createObjectStore("files");
        r.onsuccess = () => ok(r.result);
        r.onerror = () => no(r.error);
      });
    },
    async get(key) {
      try {
        const db = await idb.open();
        return await new Promise((ok) => { const q = db.transaction("files").objectStore("files").get(key); q.onsuccess = () => ok(q.result || null); q.onerror = () => ok(null); });
      } catch { return null; }
    },
    async put(key, val) {
      try {
        const db = await idb.open();
        await new Promise((ok, no) => { const tx = db.transaction("files", "readwrite"); tx.objectStore("files").put(val, key); tx.oncomplete = ok; tx.onerror = () => no(tx.error); });
        return true;
      } catch { return false; }
    },
  };
  const hex = (u8) => Array.from(u8, (x) => x.toString(16).padStart(2, "0")).join("");
  const sha256 = async (u8) => hex(new Uint8Array(await crypto.subtle.digest("SHA-256", u8)));
  const mb = (n) => (n / 1048576).toLocaleString("it-IT", { maximumFractionDigits: 1 }) + " MB";
  function untar(tar) {                 // {path: bytes} of the regular files of a tar archive
    const dec = new TextDecoder();
    const str = (a, b) => dec.decode(tar.subarray(a, b)).split("\0")[0];
    const out = {};
    for (let off = 0; off + 512 <= tar.length;) {
      const name = str(off, off + 100);
      if (!name) break;
      const size = parseInt(str(off + 124, off + 136).trim() || "0", 8) || 0;
      const prefix = str(off + 257, off + 262) === "ustar" ? str(off + 345, off + 500) : "";
      const kind = tar[off + 156];
      const start = off + 512;
      if (kind === 0x30 || kind === 0) out[(prefix ? prefix + "/" : "") + name] = tar.slice(start, start + size);
      off = start + Math.ceil(size / 512) * 512;
    }
    return out;
  }
  async function gunzip(u8) {
    const stream = new Blob([u8]).stream().pipeThrough(new DecompressionStream("gzip"));
    return new Uint8Array(await new Response(stream).arrayBuffer());
  }
  // whatever the student hands us: the .tgz as downloaded, the .tar some browsers leave after
  // removing the gzip layer, or the files themselves (the "package" folder unpacked by the system)
  async function piecesOf(file) {
    const u8 = new Uint8Array(await file.arrayBuffer());
    let tar = null;
    if (u8[0] === 0x1f && u8[1] === 0x8b) { try { tar = await gunzip(u8); } catch { tar = null; } }
    else if (u8.length > 262 && new TextDecoder().decode(u8.subarray(257, 262)) === "ustar") tar = u8;
    return tar ? Object.values(untar(tar)) : [u8];
  }
  async function deviceRuntime(RT) {
    const key = "pyodide-" + RT.version, want = RT.files || {};
    const names = Object.keys(want);
    const kept = await idb.get(key);
    if (kept && kept.integrity === RT.integrity && names.every((n) => kept[n])) {
      return Object.fromEntries(names.map((n) => [n, new Uint8Array(kept[n])]));
    }
    const total = names.reduce((t, n) => t + want[n].size, 0);
    return await new Promise((resolve) => {
      const found = {};
      const status = h("p", { class: "fb", hidden: true, role: "status" });
      const list = h("ul", { class: "files" });
      const file = h("input", { type: "file", multiple: true, hidden: true, "aria-label": "file del motore Python" });
      const paint = () => {
        list.replaceChildren(...names.map((n) => h("li", { class: found[n] ? "ok" : "" },
          h("span", { class: "mono", text: n }), h("span", { class: "small muted", text: found[n] ? " ✓ verificato" : " " + mb(want[n].size) }))));
      };
      const take = async (files) => {
        files = Array.from(files || []);
        if (!files.length) return;
        status.hidden = false; status.className = "fb"; status.textContent = "Controllo…";
        let rejected = 0;
        try {
          for (const f of files) {
            for (const piece of await piecesOf(f)) {
              const name = names.find((n) => !found[n] && want[n].size === piece.length);
              if (!name) continue;
              if (await sha256(piece) === want[name].sha256) found[name] = piece; else rejected++;
            }
          }
        } catch (e) { rejected++; console.error(e); }
        paint();
        const missing = names.filter((n) => !found[n]);
        if (missing.length) {
          status.className = "fb bad";
          const got = Object.keys(found).length;
          status.textContent = !got && rejected ? `Non coincide con il pacchetto ufficiale (impronta SHA-256 diversa): serve pyodide-${RT.version}.tgz scaricato dal link qui sopra, o i file estratti da lì.`
            : !got ? `Non ho trovato il motore in quello che hai scelto: serve pyodide-${RT.version}.tgz (o i file estratti da lì).`
            : (rejected ? "Ho scartato i file che non coincidono con quelli ufficiali. " : "") + "Manca ancora: " + missing.join(", ") + ".";
          return;
        }
        const keptOk = await idb.put(key, { integrity: RT.integrity, ...Object.fromEntries(names.map((n) => [n, found[n].buffer])) });
        status.className = "fb ok";
        status.textContent = keptOk ? "Fatto: resta in questo browser, dalla prossima volta parte da solo." :
          "Fatto. Questo browser però non lo conserva (navigazione privata?): la prossima volta ti chiederò di nuovo il file.";
        resolve(found);
      };
      file.addEventListener("change", () => take(file.files));
      paint();
      const card = h("section", { class: "card", id: "runtime" },
        h("p", { class: "eyebrow", text: "Solo la prima volta, su questo dispositivo" }),
        h("h2", { text: "Manca il motore Python" }),
        h("p", { text: "Gli esercizi si correggono con Python che gira qui nel browser (Pyodide, WebAssembly). Questa pagina non può scaricarne da sola la parte binaria: scaricala tu dal registro ufficiale e dammela qui. Niente account, niente installazione, e il file non lascia il tuo dispositivo." }),
        h("ol", { class: "stack" },
          h("li", null, h("a", { class: "btn ghost", href: RT.tarball, target: "_blank", rel: "noopener", text: `1 · Scarica pyodide-${RT.version}.tgz` }),
            h("span", { class: "small muted", text: " dal registro npm (5,6 MB)" })),
          h("li", null, h("button", { class: "btn", type: "button", text: "2 · Seleziona il file scaricato", onclick: () => file.click() }), file)),
        h("p", { class: "small muted", text: `Se il sistema l'ha già estratto in una cartella «package», seleziona da lì questi tre file (anche insieme, ${mb(total)} in tutto). Puoi anche trascinarli qui sopra.` }),
        list,
        h("p", { class: "small muted", text: "Ogni file è confrontato con l'impronta (SHA-256) di quello ufficiale: se non coincide lo rifiuto. Poi resta salvato in questo browser (IndexedDB)." }),
        status);
      card.addEventListener("dragover", (e) => e.preventDefault());
      card.addEventListener("drop", (e) => { e.preventDefault(); take(e.dataTransfer && e.dataTransfer.files); });
      $("#boot").append(card);
    });
  }

  async function boot() {
    try {
      bootStep(1);
      await loadScript("gal-bundle.js");
      const RT = window.GAL_RUNTIME || { mode: "bundled" };
      RUNTIME = RT;
      const katexReady = RT.katex ? loadScript(RT.katex.src, RT.katex.integrity).then(() => !!window.katex, () => false) : Promise.resolve(false);
      let base;
      bootStep(2);
      if (RT.mode === "device") {
        serveFromMemory(await deviceRuntime(RT));
        const rc = $("#runtime");
        if (rc) setTimeout(() => rc.remove(), 1500);
        base = RT.cdn;
      } else {
        await loadScript(PYO + "stdlib.js");
        serveFromMemory({ "python_stdlib.zip": b64bytes(window.__GAL_STDLIB_B64) });
        window.__GAL_STDLIB_B64 = null;
        base = new URL(PYO, document.baseURI).href;
      }
      await loadScript(base + "pyodide.js");
      const py = await window.loadPyodide({ indexURL: base, stdLibURL: base + "python_stdlib.zip", lockFileURL: base + "pyodide-lock.json" });
      bootStep(3);
      const root = "/home/pyodide/app/";
      for (const [path, text] of Object.entries(window.GAL_FILES || {})) {
        py.FS.mkdirTree(root + path.split("/").slice(0, -1).join("/"));
        py.FS.writeFile(root + path, text);
      }
      window.GAL_FILES = null;
      py.runPython(`import sys\nsys.path.insert(0, ${JSON.stringify(root)})\nimport gal.webapi`);
      const mod = py.pyimport("gal.webapi");
      pycall = mod.call;
      bootStep(4);
      ov = JSON.parse(mod.init(store.get(LS_PROFILE) || ""));
      if (ov.warning) toast(ov.warning, true);
      // formulas typeset by KaTeX when it arrives within a few seconds; otherwise they stay as text
      if (await Promise.race([katexReady, new Promise((ok) => setTimeout(() => ok(false), 8000))])) api("set_math", { on: true });
      bootStep(5);
      $("#tabs").hidden = false;
      window.addEventListener("hashchange", route);
      route();
      connectSinks();
      if (gist.enabled()) gist.run();
      window.GAL = { api, ready: true, fillPart, go: (hash) => go(hash), build: window.GAL_BUILD, version: APP_VERSION };   // used by the automated tests
      const foot = $("#foot");
      if (foot) foot.textContent = `GAL Trainer v${APP_VERSION} · build ${window.GAL_BUILD || "?"} · Pyodide ${window.GAL_PYODIDE || ""}`;
      if (window.GAL_VERSION && window.GAL_VERSION !== APP_VERSION) toast(`La pagina (v${APP_VERSION}) e il motore (v${window.GAL_VERSION}) non coincidono: ricarica la pagina.`, true);
    } catch (e) {
      const err = $("#booterr");
      if (err) { err.hidden = false; err.textContent = "Il motore non è partito: " + (e && e.message || e) + ". Ricarica la pagina; se succede ancora, usa la versione da terminale."; }
      console.error(e);
    }
  }

  // ------------------------------------------------------------ sync between computers: a secret GitHub gist
  // One file in a secret gist, shared with the terminal (`sync gist`). Every sync downloads it, MERGES it into
  // this browser's profile (Profile.merge, as for the .json file) and uploads the result only if it differs:
  // two computers used offline both keep everything. At start, a few seconds after every save, or by hand
  // (Profilo). Not on the claude.ai page: its sandbox cannot reach api.github.com (and syncs through claude.ai).
  // The token (fine-grained, «Gists: read and write» only) stays in this browser's localStorage.
  let RUNTIME = null;
  const GIST = { file: "gal-profile.json", api: "https://api.github.com", token: "gal-gist-token", id: "gal-gist-id", state: "gal-gist-state" };
  function canonicalJSON(v) {
    if (Array.isArray(v)) return "[" + v.map(canonicalJSON).join(",") + "]";
    if (v && typeof v === "object") return "{" + Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canonicalJSON(v[k])).join(",") + "}";
    return JSON.stringify(v === undefined ? null : v);
  }
  const gist = {
    timer: null, chain: Promise.resolve(),
    available() { return !RUNTIME || RUNTIME.mode !== "device"; },
    enabled() { return this.available() && !!store.get(GIST.token); },
    status() { try { return JSON.parse(store.get(GIST.state) || "null"); } catch { return null; } },
    setStatus(ok, msg) { store.set(GIST.state, JSON.stringify({ ok, msg, at: new Date().toISOString() })); storeLabel(); return { ok, msg }; },
    async gh(path, opts = {}) {
      let r;
      try {
        r = await fetch(GIST.api + path, { ...opts, cache: "no-store", headers: { Authorization: "Bearer " + store.get(GIST.token), Accept: "application/vnd.github+json",
          "X-GitHub-Api-Version": "2022-11-28", ...(opts.body ? { "Content-Type": "application/json" } : {}) } });
      } catch { throw new Error("offline o GitHub non raggiungibile"); }
      if (!r.ok) {
        const why = r.status === 401 ? "token non valido o scaduto" : r.status === 403 || r.status === 429 ? "accesso negato (manca il permesso «Gists» o troppe richieste)"
          : r.status === 404 ? "gist non trovato" : "errore GitHub " + r.status;
        throw Object.assign(new Error(why), { status: r.status });
      }
      return r.json();
    },
    async find() {
      const known = store.get(GIST.id);
      if (known) return known;
      for (let page = 1; page <= 5; page++) {
        const list = await this.gh(`/gists?per_page=100&page=${page}`);
        const g = list.find((x) => x.files && x.files[GIST.file]);
        if (g) { store.set(GIST.id, g.id); return g.id; }
        if (list.length < 100) break;
      }
      return null;
    },
    async read(id) {
      const g = await this.gh(`/gists/${id}`);
      const f = g.files && g.files[GIST.file];
      if (!f) return null;
      let text = f.content;
      if (f.truncated && f.raw_url) text = await (await fetch(f.raw_url)).text();    // over 1 MB
      return text || null;
    },
    run() {
      const one = () => (navigator.locks ? navigator.locks.request("gal-gist-sync", () => this._run()) : this._run());
      const job = this.chain.then(one);
      this.chain = job.catch(() => {});
      return job;
    },
    async _run() {
      if (!this.enabled() || !pycall) return null;
      try {
        let id = await this.find(), remote = null;
        if (id) {
          try { remote = await this.read(id); } catch (e) {
            if (e.status !== 404) throw e;
            store.del(GIST.id); id = await this.find(); remote = id ? await this.read(id) : null;
          }
        }
        if (remote) mergeIn(remote, "gist");
        const local = api("profile_json").json;
        const body = (method) => ({ method, body: JSON.stringify(method === "POST"
          ? { description: "GAL trainer — profilo (sync tra dispositivi)", public: false, files: { [GIST.file]: { content: local } } }
          : { files: { [GIST.file]: { content: local } } }) });
        let up = false;
        if (!id) { const g = await this.gh("/gists", body("POST")); store.set(GIST.id, g.id); up = true; }
        else if (!remote || canonicalJSON(JSON.parse(remote)) !== canonicalJSON(JSON.parse(local))) { await this.gh(`/gists/${id}`, body("PATCH")); up = true; }
        return this.setStatus(true, up ? "caricato" : "aggiornato");
      } catch (e) {
        return this.setStatus(false, e.message || String(e));
      }
    },
    schedule() {
      if (!this.enabled()) return;
      clearTimeout(this.timer);
      this.timer = setTimeout(() => this.run(), 5000);
    },
  };

  // ------------------------------------------------------------ storage: this browser, cloud, terminal
  const sinks = { db: null, server: false, local: true, unsub: null, warned: false };
  // db errors after which this page load stops using the cloud; any other code is transient
  const DB_FATAL = new Set(["invalid_argument", "transform_error", "revoked", "not_granted", "capability_disabled", "capability_removed"]);
  const device = store.get(LS_DEVICE) || (() => { const d = Math.random().toString(36).slice(2, 10); store.set(LS_DEVICE, d); return d; })();
  let saveTimer = null, saving = false, again = false, pendingSince = 0;
  function scheduleSave() {            // after a pause, but never later than 3 s from the first change
    clearTimeout(saveTimer);
    if (!pendingSince) pendingSince = Date.now();
    saveTimer = setTimeout(() => { pendingSince = 0; saveNow(); }, Math.max(0, Math.min(600, 3000 - (Date.now() - pendingSince))));
  }
  const flush = () => { if (pendingSince || saveTimer) { clearTimeout(saveTimer); pendingSince = 0; saveNow(); } };
  document.addEventListener("visibilitychange", () => { if (document.visibilityState === "hidden") flush(); });
  window.addEventListener("pagehide", flush);
  function storeLabel() {
    const parts = [sinks.local ? "salvato qui" : "non salvato"];
    if (sinks.db) parts.push("cloud ✓");
    if (sinks.server) parts.push("terminale ✓");
    if (gist.enabled()) { const g = gist.status(); parts.push(g ? (g.ok ? "gist ✓" : "gist ⚠") : "gist…"); }
    $("#store").textContent = parts.join(" · ");
  }
  async function saveNow() {
    saveTimer = null;
    if (!pycall) return;
    if (saving) { again = true; return; }
    saving = true;
    try {
      const full = api("profile_json").json;
      sinks.local = store.set(LS_PROFILE, full);
      if (sinks.db) {
        // a cloud document holds at most 256 KiB once serialized: shorten the history if needed
        let doc = null;
        for (const keep of [null, 700, 300, 100]) {
          const json = keep == null ? full : api("profile_json", { history: keep }).json;
          doc = { json, saved: new Date().toISOString(), device, app: "gal-trainer" };
          if (new TextEncoder().encode(JSON.stringify(doc)).length < 250000) break;
        }
        try { await sinks.db.set(doc); }
        catch (e) {
          const code = e && e.code;
          if (code === "quota_exceeded") {
            if (!sinks.warned) { sinks.warned = true; toast("Lo spazio nel cloud di questa pagina è pieno: i progressi restano in questo browser. Esporta il profilo per sicurezza.", true); }
          } else if (DB_FATAL.has(code)) { sinks.db = null; }
        }
      }
      if (sinks.server) {
        try {
          const r = await fetch("api/profile", { method: "POST", headers: { "Content-Type": "application/json" }, body: full });
          if (r.ok) { const j = await r.json(); if (j.browser_missing) mergeIn(j.json, "terminale"); }
        } catch { /* server stopped: keep local */ }
      }
    } finally {
      saving = false;
      storeLabel();
      gist.schedule();
      if (again) { again = false; scheduleSave(); }
    }
  }
  function mergeIn(json, from) {
    if (!json) return;
    const r = api("import_profile", { json });
    if (r.error) return;
    if (r.changed) {
      toast(`Progressi uniti da ${from}.`);
      ov = api("overview");
      const v = currentView();
      if (["oggi", "argomenti", "profilo", "temi"].includes(v)) route();
    }
  }
  async function connectSinks() {
    storeLabel();
    if (/^(localhost|127\.0\.0\.1)$/.test(location.hostname)) {
      try {
        const r = await fetch("api/profile", { cache: "no-store" });
        if (r.ok && (r.headers.get("content-type") || "").includes("json")) {
          sinks.server = true;
          mergeIn(await r.text(), "terminale");
          document.addEventListener("visibilitychange", async () => {
            if (document.visibilityState !== "visible" || !sinks.server) return;
            try { const q = await fetch("api/profile", { cache: "no-store" }); if (q.ok) mergeIn(await q.text(), "terminale"); } catch { /* offline */ }
          });
          scheduleSave();
        }
      } catch { /* plain static hosting */ }
    }
    if (window.claude && typeof window.claude.use === "function") {
      try {
        const [db, user] = await Promise.all([window.claude.use("db"), window.claude.use("user")]);
        const id = user ? await user.id() : null;
        if (db && id) {
          const ref = db.doc(`data/users/${id}/profile`);
          sinks.db = ref;
          let retried = false;
          const listen = () => {
            sinks.unsub = ref.onSnapshot((snap) => {
              if (!snap.exists || snap.metadata.hasPendingWrites) return;
              const d = snap.data() || {};
              if (d.device !== device) mergeIn(d.json, "un altro dispositivo");
            }, (e) => {
              if (e && e.code === "unavailable" && !retried) { retried = true; setTimeout(listen, 2000 + Math.random() * 3000); return; }
              sinks.db = null; storeLabel();
            });
          };
          listen();
          scheduleSave();
        }
      } catch { sinks.db = null; }
      storeLabel();
    }
  }

  // ------------------------------------------------------------ routing
  function currentView() { return (location.hash || "#oggi").slice(1).split("-")[0] || "oggi"; }
  function setTab(name) {
    document.querySelectorAll("#tabs a").forEach((a) => {
      if (a.dataset.tab === name) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
  }
  function show(...nodes) {
    const v = $("#view");
    v.replaceChildren(...nodes);
    window.scrollTo(0, 0);
  }
  let exam = null;           // running paper / mock exam
  function route() {
    if (!pycall) return;
    if (exam) { renderExam(); return; }
    document.body.classList.remove("exam-mode");
    const hash = (location.hash || "#oggi").slice(1);
    const [name, ...rest] = hash.split("-");
    const arg = rest.join("-");
    const tab = { t: "argomenti", f: "ufficiali", tema: "temi" }[name] || name;
    setTab(tab);
    if (name === "argomenti") return viewTopics();
    if (name === "t" && arg) return viewTopic(arg.replace(/-/g, "_"));
    if (name === "ufficiali") return viewSources();
    if (name === "f" && arg) return viewSource(arg);
    if (name === "temi") return viewPapers();
    if (name === "profilo") return viewProfile();
    return viewHome();
  }
  const go = (hash) => { if (location.hash === "#" + hash) route(); else location.hash = hash; };
  const topicHash = (id) => "t-" + id.replace(/_/g, "-");

  // ------------------------------------------------------------ home
  function viewHome() {
    ov = api("overview");
    const a = ov.advice;
    const nodes = [];
    const days = ov.days_to_exam;
    nodes.push(h("section", { class: "stack" },
      h("p", { class: "eyebrow", text: "Esame scritto · " + itDate(ov.exam_date, { weekday: "long", day: "numeric", month: "long", year: "numeric" }) }),
      days != null && days >= 0
        ? h("div", { class: "countdown" }, h("b", { text: String(days) }), h("span", { class: "muted", text: days === 1 ? "giorno all'esame" : "giorni all'esame" }))
        : h("h1", { text: "Allenamento" })));
    const draft = loadDraft();
    if (draft) {
      const late = draft.timed && Date.now() > draft.deadline;
      nodes.push(h("div", { class: "card" },
        h("p", { class: "eyebrow", text: "Tema in corso" }), h("h2", { text: draft.title }),
        h("p", { class: "muted", text: late ? "Il tempo è scaduto mentre eri via: consegna le risposte salvate." : (draft.timed ? `Restano ${mmss(draft.deadline - Date.now())}.` : "Senza tempo.") }),
        h("div", { class: "row" }, h("button", { class: "btn", text: late ? "Consegna" : "Riprendi", onclick: () => resumePaper(draft) }),
          h("button", { class: "btn quiet", text: "Abbandona", onclick: () => { store.del(LS_DRAFT); route(); } }))));
    }
    nodes.push(...pathCards());
    if (ov.plan_due) {
      nodes.push(h("div", { class: "card" },
        h("p", { class: "eyebrow", text: ov.plan_due.today ? "Piano di studio · oggi" : `Piano di studio · dal ${itDate(ov.plan_due.date)}` }),
        h("h2", { text: ov.plan_due.title }),
        h("p", { class: "muted", text: "Tema a tempo in condizioni d'esame: niente appunti, timer attivo." }),
        h("div", { class: "row" }, h("button", { class: "btn", text: "Apri il tema", onclick: () => paperIntro(ov.plan_due.paper) }))));
    }
    nodes.push(h("div", { class: "card flat" },
      h("p", { class: "eyebrow", text: "Fuori dal percorso · " + a.action_it }),
      a.topic_title ? h("h2", { text: a.topic_title }) : null,
      h("p", { text: a.reason }),
      h("div", { class: "row" }, h("button", { class: "btn ghost", text: "Via", onclick: () => followAdvice(a) }),
        h("a", { class: "btn quiet", href: "#argomenti", text: "Scegli tu" }))));
    nodes.push(h("div", { class: "stats" },
      stat(`${ov.mastered}/${ov.core}`, "argomenti padroneggiati"),
      stat(`${ov.started}`, "argomenti iniziati"),
      stat(ov.readiness ? `${ov.readiness.grade}/30` : "—", ov.readiness ? `preparazione (ultimi ${ov.readiness.n})` : "preparazione: fai un tema"),
      stat(ov.plan_next ? itDate(ov.plan_next.date, { day: "numeric", month: "short" }) : "—", ov.plan_next ? "prossimo tema a tempo" : "nessun tema in piano")));
    nodes.push(h("div", { class: "row" },
      h("button", { class: "btn ghost", text: "Simulazione d'esame", onclick: () => mockSetup() }),
      h("button", { class: "btn ghost", text: "Allenamento quiz", onclick: () => quizDrill() }),
      h("a", { class: "btn ghost", href: "#ufficiali", text: "Esercizi ufficiali" })));
    nodes.push(h("div", { class: "card flat" }, h("h3", { text: "Capitoli" }),
      h("div", { class: "list" }, ov.chapters.map((c) => {
        const ts = c.topics.filter((t) => !t.extra);
        const m = ts.length ? ts.reduce((s, t) => s + t.mastery, 0) / ts.length : 0;
        return h("a", { class: "item", href: "#argomenti" }, h("span", { class: "t", text: c.name }),
          h("span", { class: "m" }, bar(m), h("span", { class: "num small", text: pct(m) + "%" })));
      }))));
    show(...nodes);
  }
  // ------------------------------------------------------------ guided path: «Oggi» resumes where you were
  const hrs = (x) => String(Math.round(x * 10) / 10).replace(".", ",");
  function effortCard(e, open) {
    if (!e) return null;
    const parts = `argomenti ${hrs(e.topics)} h (${e.topics_left} da finire) · ${e.n_papers} temi a tempo ${hrs(e.papers)} h` +
      (e.papers_hypothetical ? " (del piano che verrebbe creato oggi)" : "") + ` · ripassi ${hrs(e.reviews)} h`;
    return h("details", { class: "card flat effort", open: !!open },
      h("summary", null, h("span", { class: "eyebrow", text: "Tempo che serve (stima)" }), h("br"),
        h("b", { text: e.per_day != null ? `${hrs(e.per_day)} h al giorno` : `${hrs(e.total)} h` }),
        h("span", { class: "muted", text: " — " + e.verdict })),
      h("p", { class: "small", text: e.summary }), h("p", { class: "small muted", text: parts }),
      e.ways.length ? h("div", { class: "stack" }, h("p", { class: "plabel", text: "Per farcela" }),
        h("ul", { class: "small" }, e.ways.map((w) => h("li", { text: w })))) : null,
      h("p", { class: "small muted", text: "Le ore seguono il progresso del percorso (lezioni e serie finite), non la padronanza." }));
  }
  function pathCards() {
    const tp = api("today_path");
    if (tp.error) return [];
    const n = tp.next, out = [];
    if (tp.review_active || n.reviews.length) {
      const what = tp.review_active ? `${tp.review_active.done}/${tp.review_active.total} esercizi fatti` : n.reviews.map((r) => r.title).join(", ");
      out.push(h("div", { class: "card" },
        h("p", { class: "eyebrow", text: "Ripasso a intervalli (spaced review) · oggi" }),
        h("h2", { text: tp.review_active ? "Ripasso in corso" : (n.reviews.length === 1 ? "1 argomento da ripassare" : `${n.reviews.length} argomenti da ripassare`) }),
        h("p", { class: "muted", text: what }),
        h("p", { class: "small muted", text: "Pochi esercizi mescolati dalle tecniche più deboli. Se va bene il prossimo ripasso si allontana (1, 3, 7, 14, 30, 60 giorni), altrimenti torna domani." }),
        h("div", { class: "row" }, h("button", { class: "btn", text: tp.review_active ? "Riprendi il ripasso" : "Inizia il ripasso", onclick: () => reviewRun() }))));
    }
    if (n.kind === "done") {
      out.push(h("div", { class: "card" }, h("p", { class: "eyebrow", text: "Il tuo percorso" }),
        h("h2", { text: "Percorso completato" }),
        h("p", { class: "muted", text: "Hai finito la serie di ogni argomento del programma: restano i ripassi, i temi d'esame e il materiale ufficiale." })));
      out.push(effortCard(tp.effort, false));
      return out;
    }
    const eyebrow = `Il tuo percorso · argomento ${n.no}/${n.of} · ${n.ref}`;
    if (n.kind === "lesson") {
      out.push(h("div", { class: "card" }, h("p", { class: "eyebrow", text: eyebrow + " · lezione" }),
        h("h2", { text: n.title }),
        h("p", { class: "muted", text: "Leggi la lezione e gli esempi svolti, poi parte la serie di esercizi per tecnica (micro-argomento)." }),
        h("div", { class: "row" }, h("button", { class: "btn", text: "Apri la lezione", onclick: () => go(topicHash(n.topic)) }),
          h("button", { class: "btn quiet", text: "Lo so già: vai alla serie", onclick: () => startSeries(n.topic) }))));
    } else {
      out.push(h("div", { class: "card" }, h("p", { class: "eyebrow", text: eyebrow + " · serie di esercizi" }),
        h("h2", { text: n.title }),
        h("div", { class: "row" }, bar(n.progress), h("span", { class: "num small", text: `${n.passed}/${n.total} tecniche superate` })),
        h("p", { class: "small muted", text: "Ogni tecnica chiede 1–3 risposte giuste di fila, secondo la difficoltà; le tecniche si alternano e una risposta sbagliata azzera la sua serie." }),
        h("div", { class: "row" }, h("button", { class: "btn", text: "Continua la serie", onclick: () => seriesRun(n.topic) }),
          h("a", { class: "btn quiet", href: "#" + topicHash(n.topic), text: "Rivedi la lezione" }))));
    }
    out.push(effortCard(tp.effort, tp.effort && tp.effort.fits === false));
    return out;
  }
  async function startSeries(topic) {
    const r = await call("path_start", { topic });
    if (r.error) return toast(r.error, true);
    seriesRun(topic);
  }
  async function seriesRun(topic) {
    session = { series: topic, back: "oggi", title: "Serie" };
    const ex = await call("series_next", { topic });
    if (ex.error) return toast(ex.error, true);
    if (!ex.token) { toast(ex.stage === "spaced" ? "Serie completata: l'argomento è in ripasso." : "Prima la lezione."); return go("oggi"); }
    showExercise(ex);
  }
  async function reviewRun() {
    session = { review: true, back: "oggi", title: "Ripasso" };
    const ex = await call("review_next", {});
    if (ex.error) return toast(ex.error, true);
    if (ex.done) { toast("Ripasso di oggi finito."); return go("oggi"); }
    showExercise(ex);
  }
  function guidedNote(g) {
    if (!g || g.stale) return null;
    if (g.kind === "series") {
      let t;
      if (g.finished) t = `Serie completata! L'argomento entra nel ripasso a intervalli: il primo è il ${itDate(g.due)}, e si apre la lezione successiva.`;
      else if (g.passed_micro) t = `Tecnica superata ✓ — ${g.micro_title}.`;
      else if (g.right) t = `Giusta: ${g.streak}/${g.need} di fila per «${g.micro_title}». La ritroverai più avanti nella serie.`;
      else t = `Per «${g.micro_title}» la serie di risposte giuste riparte da zero: tornerà un esercizio nuovo di questa tecnica.`;
      return h("div", { class: "stack" }, h("p", { class: "fb " + (g.right ? "ok" : "warn"), text: t }),
        h("div", { class: "row" }, bar(g.progress, g.finished), h("span", { class: "num small", text: `serie ${pct(g.progress)}%` })));
    }
    if (g.done_topic) {
      const t = g.avg >= 0.75 ? `Ripasso riuscito (${pct(g.avg)}%): il prossimo è il ${itDate(g.due)}.` : `Ripasso da rifare (${pct(g.avg)}%): torna domani.`;
      return h("p", { class: "fb " + (g.avg >= 0.75 ? "ok" : "warn"), text: t });
    }
    return h("p", { class: "small muted", text: g.left ? `Restano ${g.left} esercizi nel ripasso di oggi.` : "" });
  }
  function stat(big, small) { return h("div", { class: "stat" }, h("b", { text: big }), h("span", { text: small })); }
  function followAdvice(a) {
    if (a.action === "paper") return paperIntro(a.source);
    if (a.action === "official") return go("f-" + a.source);
    if (a.action === "exam") return mockSetup();
    if (a.action === "learn" && a.topic) return go(topicHash(a.topic));
    if (a.topic) return practice(a.topic);
    go("argomenti");
  }

  // ------------------------------------------------------------ topics
  function statusChip(t) {
    if (t.stage === "series") return h("span", { class: "chip", text: "serie" });
    if (t.mastered) return h("span", { class: "chip ok", text: "✓" });
    if (t.due_now) return h("span", { class: "chip warn", text: "ripasso" });
    if (!t.started) return h("span", { class: "chip plain", text: "nuovo" });
    return null;
  }
  function viewTopics() {
    ov = api("overview");
    show(h("h1", { text: "Argomenti" }),
      h("p", { class: "muted", text: "Nell'ordine delle dispense (Note_GAL26). Tocca un argomento per la lezione e gli esercizi." }),
      ...ov.chapters.map((c) => h("section", { class: "card flat" }, h("h3", { text: c.name }),
        h("div", { class: "list" }, c.topics.map((t) => h("a", { class: "item", href: "#" + topicHash(t.id) },
          h("span", { class: "t" }, h("span", { class: "muted num", text: t.ref + "  " }), t.title),
          h("span", { class: "m" }, statusChip(t), bar(t.mastery, t.mastered), h("span", { class: "num small", text: pct(t.mastery) + "%" })),
          h("span", { class: "s", text: t.title_en + (t.attempts ? ` · ${t.attempts} esercizi` : "") })))))));
  }
  function pathCard(id) {
    const pt = api("path_topic", { topic: id });
    if (pt.error) return { card: null, locked: false };
    if (!pt.unlocked) {
      return { locked: true, card: h("section", { class: "card" }, h("p", { class: "eyebrow", text: "Percorso guidato" }),
        h("h2", { text: "Lezione ancora chiusa" }),
        h("p", { class: "muted", text: "Si apre quando hai finito la serie di esercizi degli argomenti precedenti: così ogni lezione poggia su qualcosa di già allenato." }),
        h("div", { class: "row" }, h("button", { class: "btn", text: "Vai a dove eri", onclick: () => go("oggi") }),
          h("button", { class: "btn quiet", text: "Apri comunque", onclick: async () => { await call("path_open", { topic: id }); route(); } }))) };
    }
    const micros = h("div", { class: "list" }, pt.micros.map((m) => h("div", { class: "item" },
      h("span", { class: "t", text: m.title }),
      h("span", { class: "m" }, m.passed ? h("span", { class: "chip ok", text: "✓" }) : h("span", { class: "chip plain num", text: `${m.streak}/${m.level} di fila` })))));
    let head, actions;
    if (pt.stage === "lesson") {
      head = "Leggi la lezione e gli esempi, poi parte la serie di esercizi per tecnica.";
      actions = h("div", { class: "row" }, h("button", { class: "btn quiet", text: "Lo so già: vai alla serie", onclick: () => startSeries(id) }));
    } else if (pt.stage === "series") {
      head = `Serie in corso: ${pt.passed}/${pt.total} tecniche superate.`;
      actions = h("div", { class: "row" }, bar(pt.progress), h("button", { class: "btn", text: "Continua la serie", onclick: () => seriesRun(id) }));
    } else {
      head = `In ripasso a intervalli: ${pt.reviews} ripassi fatti, il prossimo ${pt.due_now ? "è oggi" : "il " + itDate(pt.due)}.`;
      actions = pt.due_now ? h("div", { class: "row" }, h("button", { class: "btn", text: "Ripassa ora", onclick: () => reviewRun() })) : null;
    }
    const ef = pt.effort ? h("p", { class: "small muted", text: `Argomento ${pt.effort.weight_it}: circa ${hrs(pt.effort.hours)} h (lezione ${hrs(pt.effort.lesson_hours)} h, serie ed esercizi ${hrs(pt.effort.practice_hours)} h)` + (pt.stage === "spaced" ? "." : ` · restano ${hrs(pt.effort.left)} h.`) }) : null;
    return { locked: false, stage: pt.stage, card: h("section", { class: "card flat" },
      h("p", { class: "eyebrow", text: "Percorso guidato · progresso (separato dalla padronanza)" }), h("p", { text: head }), ef, actions, micros) };
  }
  function viewTopic(id) {
    const pc = pathCard(id);
    if (pc.locked) {
      return show(h("button", { class: "back", text: "← Argomenti", onclick: () => go("argomenti") }), pc.card);
    }
    const les = api("lesson", { topic: id });
    if (les.error) { toast(les.error, true); return go("argomenti"); }
    ov = api("overview");
    const row = ov.chapters.flatMap((c) => c.topics).find((t) => t.id === id) || {};
    const nodes = [h("button", { class: "back", text: "← Argomenti", onclick: () => go("argomenti") }),
      h("section", { class: "stack" },
        h("p", { class: "eyebrow", text: `${les.ref} · ${les.chapter}` }),
        h("h1", { text: les.title }), h("p", { class: "muted", text: les.title_en }),
        h("div", { class: "row" }, bar(row.mastery, row.mastered), h("span", { class: "num small", text: `padronanza ${pct(row.mastery)}% · ${row.attempts || 0} esercizi` }), statusChip(row)),
        les.extra ? h("p", { class: "fb warn", text: "Argomento extra: non ancora nelle dispense ufficiali." }) : null,
        les.prereqs.length ? h("p", { class: "small muted" }, "Prerequisiti: ", les.prereqs.map((p, i) => [i ? ", " : "", h("a", { href: "#" + topicHash(p.id), text: p.title })])) : null,
        h("div", { class: "row" }, h("button", { class: "btn", text: "Esercitati", onclick: () => practice(id) }),
          les.official ? h("button", { class: "btn ghost", text: `Esercizi ufficiali (${les.official})`, onclick: () => officialTopic(id) }) : null))];
    if (pc.card) nodes.push(pc.card);
    nodes.push(h("section", { class: "card" }, h("h2", { text: "Lezione" }),
      les.sections.map((s, i) => h("details", { class: "lesson", open: i === 0 }, h("summary", { text: s.head }), rich(s.body)))));
    if (les.examples.length) {
      nodes.push(h("section", { class: "card" }, h("h2", { text: "Esempi svolti" }),
        les.examples.map((ex, i) => h("div", { class: "stack" }, h("p", { class: "eyebrow", text: `Esempio ${i + 1}` }),
          h("div", { class: "prompt sheet" }, rich(ex.prompt)),
          h("details", null, h("summary", { text: "Soluzione" }), steps(ex.solution), h("p", { class: "plabel", text: "Risposta" }), rich(ex.answer))))));
    }
    nodes.push(h("section", { class: "card flat gens" }, h("h3", { text: "Tipi di esercizio" }),
      h("div", { class: "list" }, les.gens.map((g) => h("button", { class: "item", onclick: () => practice(id, g.key) },
        h("span", { class: "t", text: g.title }), h("span", { class: "m" }, h("span", { class: "chip plain", text: "prova" })))))));
    if (pc.stage === "lesson") {
      nodes.push(h("section", { class: "card" }, h("h3", { text: "Finito di leggere?" }),
        h("p", { class: "muted", text: "La serie di esercizi parte da qui: una tecnica alla volta, mescolate." }),
        h("div", { class: "row" }, h("button", { class: "btn", text: "Ho finito la lezione: inizia la serie", onclick: () => startSeries(id) }))));
    }
    if (id === "ai") nodes.push(aiDemoCard());
    show(...nodes);
  }
  function aiDemoCard() {
    const out = h("div", { class: "stack" });
    return h("section", { class: "card" }, h("h2", { text: "La rete XOR, dal vivo" }),
      h("p", { class: "muted", text: "Una rete 2-4-1 addestrata con la discesa del gradiente, con le formule della lezione (prodotti di matrici e trasposte)." }),
      h("button", { class: "btn ghost", text: "Addestra la rete", onclick: async (e) => {
        e.target.disabled = true;
        const d = await call("ai_demo", {}, "addestramento…");
        const max = Math.max(...d.log.map((x) => x.loss));
        const W = 300, H = 70, pts = d.log.map((x, i) => `${(i / Math.max(1, d.log.length - 1)) * W},${H - 4 - (x.loss / max) * (H - 10)}`).join(" ");
        const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("class", "spark"); svg.setAttribute("role", "img"); svg.setAttribute("aria-label", "la perdita scende durante l'addestramento");
        const pl = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
        pl.setAttribute("points", pts); pl.setAttribute("fill", "none"); pl.setAttribute("stroke", "var(--blue)"); pl.setAttribute("stroke-width", "2");
        svg.append(pl);
        out.replaceChildren(
          h("table", null, h("thead", null, h("tr", null, h("th", { text: "x" }), h("th", { text: "W1x + b1" }), h("th", { text: "h" }), h("th", { text: "y" }), h("th", { text: "XOR" }))),
            h("tbody", null, d.exact.map((r) => h("tr", null, h("td", { text: r.x }), h("td", { text: r.z }), h("td", { text: r.h }), h("td", { text: r.y }), h("td", { text: String(r.xor) }))))),
          svg, h("p", { class: "small muted num", text: `loss: ${d.log[0].loss.toFixed(4)} → ${d.log[d.log.length - 1].loss.toFixed(5)}` }),
          h("p", { class: "num", text: "Previsioni apprese: " + d.pred.map((p) => `(${p.x.join(",")}) → ${p.p.toFixed(3)}`).join("   ") }));
      } }), out);
  }

  // ------------------------------------------------------------ answer widgets
  function box(label, wide) {
    return h("input", { class: "box" + (wide ? " wide" : ""), type: "text", inputmode: "text", autocomplete: "off", autocapitalize: "off", autocorrect: "off", spellcheck: false, "aria-label": label });
  }
  function insertAt(input, s) {
    const a = input.selectionStart ?? input.value.length, b = input.selectionEnd ?? a;
    input.value = input.value.slice(0, a) + s + input.value.slice(b);
    const p = a + s.length;
    input.focus();
    try { input.setSelectionRange(p, p); } catch { /* not a text input */ }
    input.dispatchEvent(new Event("input", { bubbles: true }));
  }
  function keypad(root, keys) {
    let last = null;
    root.addEventListener("focusin", (e) => { if (e.target.matches("input.box")) last = e.target; });
    return h("div", { class: "keypad", role: "group", "aria-label": "simboli" }, keys.map(([label, ins]) =>
      h("button", { type: "button", class: "key", text: label, "aria-label": "inserisci " + ins, onpointerdown: (e) => e.preventDefault(),
        onclick: () => { const t = last || root.querySelector("input.box"); if (t && !t.disabled) insertAt(t, ins); } })));
  }
  const NUM_KEYS = [["−", "-"], ["/", "/"], ["√", "sqrt("], ["(", "("], [")", ")"]];
  function vecRow(n, labelPrefix) {
    const boxes = Array.from({ length: n }, (_, i) => box(`${labelPrefix} componente ${i + 1}`));
    const el = h("div", { class: "vec" }, h("span", { class: "paren", text: "(" }), boxes.flatMap((b, i) => i ? [h("span", { class: "sep", text: "," }), b] : [b]), h("span", { class: "paren", text: ")" }));
    return {
      el, boxes,
      get() { const v = boxes.map((b) => b.value.trim().replace(/\s+/g, "")); if (v.every((x) => !x)) return { empty: true }; if (v.some((x) => !x)) return { missing: "completa tutte le componenti" }; return { text: "(" + v.join(", ") + ")" }; },
      set(t) { const v = splitTop(unwrap(t), ","); boxes.forEach((b, i) => { b.value = v[i] ?? ""; }); },
    };
  }
  /* A widget: {el, get() -> {text} | {missing} | {empty}, set(text), disable()} */
  function makeWidget(part, mode) {
    const w = part.widget || { type: "text" };
    const root = h("div", { class: "stack" });
    const inputs = () => root.querySelectorAll("input, button, textarea, select");
    const disable = () => inputs().forEach((x) => { x.disabled = true; });
    const api0 = { el: root, disable };
    switch (w.type) {
      case "number": case "poly": case "set": case "text": {
        const inp = box(part.label, true);
        inp.placeholder = { number: "es. -3/2 oppure 2*sqrt(3)", poly: `es. ${w.var || "t"}^2 - 3${w.var || "t"} + 2`, set: "es. -1, 2  (oppure nessuno)", text: "" }[w.type];
        root.append(inp);
        const keys = w.type === "poly" ? [[w.var || "t", w.var || "t"], ["^", "^"], ...NUM_KEYS.slice(0, 2), ["(", "("], [")", ")"]]
          : w.type === "set" ? [[",", ", "], ...NUM_KEYS] : NUM_KEYS;
        if (w.type !== "text") root.append(keypad(root, keys));
        let none = null;
        if (w.type === "set") {
          none = h("input", { type: "checkbox" });
          root.append(h("label", { class: "check" }, none, "nessuno (insieme vuoto)"));
          none.addEventListener("change", () => { inp.disabled = none.checked; });
        }
        return { ...api0,
          get() { if (none && none.checked) return { text: "nessuno" }; const t = inp.value.trim(); return t ? { text: t } : { empty: true }; },
          set(t) { if (none && /^nessun|^none/i.test(t)) { none.checked = true; inp.disabled = true; } else inp.value = t || ""; } };
      }
      case "vector": {
        const v = vecRow(w.n, part.label);
        root.append(h("div", { class: "scroll-x" }, v.el), keypad(root, NUM_KEYS));
        return { ...api0, get: v.get, set: v.set };
      }
      case "matrix": {
        let rows = w.rows, cols = w.cols, undefinedOn = false, grid = [];
        const holder = h("div", { class: "scroll-x" });
        const draw = (keep) => {
          const old = keep ? grid.map((r) => r.map((b) => b.value)) : [];
          grid = Array.from({ length: rows }, (_, i) => Array.from({ length: cols }, (_, j) => { const b = box(`riga ${i + 1}, colonna ${j + 1}`); b.value = old[i]?.[j] ?? ""; return b; }));
          const m = h("div", { class: "mat", style: `grid-template-columns: repeat(${cols}, auto)` }, grid.flat());
          holder.replaceChildren(m);
          if (sizeLbl) sizeLbl.textContent = `${rows} × ${cols}`;
        };
        let sizeLbl = null;
        root.append(holder);
        if (w.resizable) {
          sizeLbl = h("span", { class: "num small muted" });
          const step = (dr, dc) => { rows = Math.min(6, Math.max(1, rows + dr)); cols = Math.min(6, Math.max(1, cols + dc)); draw(true); };
          root.append(h("div", { class: "row" }, h("span", { class: "small", text: "righe" }),
            h("button", { type: "button", class: "btn quiet sm", text: "−", "aria-label": "una riga in meno", onclick: () => step(-1, 0) }),
            h("button", { type: "button", class: "btn quiet sm", text: "+", "aria-label": "una riga in più", onclick: () => step(1, 0) }),
            h("span", { class: "small", text: "colonne" }),
            h("button", { type: "button", class: "btn quiet sm", text: "−", "aria-label": "una colonna in meno", onclick: () => step(0, -1) }),
            h("button", { type: "button", class: "btn quiet sm", text: "+", "aria-label": "una colonna in più", onclick: () => step(0, 1) }), sizeLbl));
        }
        draw(false);
        let undefBox = null;
        if (w.undefined) {
          undefBox = h("input", { type: "checkbox" });
          undefBox.addEventListener("change", () => { undefinedOn = undefBox.checked; holder.style.opacity = undefinedOn ? ".35" : "1"; });
          root.append(h("label", { class: "check" }, undefBox, "non definita (operazione impossibile)"));
        }
        root.append(keypad(root, NUM_KEYS));
        return { ...api0,
          get() {
            if (undefinedOn) return { text: "non definita" };
            const v = grid.map((r) => r.map((b) => b.value.trim().replace(/\s+/g, "")));
            if (v.flat().every((x) => !x)) return { empty: true };
            if (v.flat().some((x) => !x)) return { missing: "completa tutte le caselle della matrice" };
            return { text: v.map((r) => r.join(" ")).join("; ") };
          },
          set(t) {
            if (/^non\s+defin|^not\s+defined|^n\.d\./i.test(String(t).trim())) { if (undefBox) { undefBox.checked = true; undefBox.dispatchEvent(new Event("change")); } return; }
            const r = String(t).split(";").map((x) => x.trim()).filter(Boolean).map((x) => x.split(/\s+/));
            if (w.resizable && r.length) { rows = r.length; cols = Math.max(...r.map((x) => x.length)); draw(false); }
            grid.forEach((row, i) => row.forEach((b, j) => { b.value = r[i]?.[j] ?? ""; }));
          } };
      }
      case "vectors": {
        const list = h("div", { class: "stack" });
        const rows = [];
        const add = (focus) => { const v = vecRow(w.n, `vettore ${rows.length + 1},`); const holder = h("div", { class: "row" }, h("span", { class: "num small muted", text: `v${rows.length + 1}` }), h("div", { class: "scroll-x" }, v.el)); rows.push({ ...v, holder }); list.append(holder); if (focus) v.boxes[0].focus(); };
        const del = () => { if (rows.length > 1) rows.pop().holder.remove(); };
        const count = w.count || 1;
        for (let i = 0; i < count; i++) add(false);
        root.append(list);
        if (!w.count) root.append(h("div", { class: "row" }, h("button", { type: "button", class: "btn quiet sm", text: "+ vettore", onclick: () => add(true) }), h("button", { type: "button", class: "btn quiet sm", text: "− vettore", onclick: del })));
        let none = null;
        if (w.none) { none = h("input", { type: "checkbox" }); none.addEventListener("change", () => { list.style.opacity = none.checked ? ".35" : "1"; }); root.append(h("label", { class: "check" }, none, "nessuno (lo spazio è {0})")); }
        root.append(keypad(root, NUM_KEYS));
        return { ...api0,
          get() {
            if (none && none.checked) return { text: "nessuno" };
            const got = rows.map((r) => r.get());
            if (got.some((g) => g.missing)) return { missing: "completa tutte le componenti dei vettori" };
            const texts = got.filter((g) => g.text).map((g) => g.text);
            return texts.length ? { text: texts.join("; ") } : { empty: true };
          },
          set(t) {
            if (none && /^nessun|^none/i.test(String(t).trim())) { none.checked = true; none.dispatchEvent(new Event("change")); return; }
            const vs = splitTop(t, ";");
            while (rows.length < vs.length) add(false);
            rows.forEach((r, i) => r.set(vs[i] || ""));
          } };
      }
      case "affine": {
        const point = vecRow(w.n, "punto,");
        const dirs = [];
        const dirList = h("div", { class: "stack" });
        const addDir = () => { const k = dirs.length; const v = vecRow(w.n, `direzione ${k + 1},`); const holder = h("div", { class: "row" }, h("span", { class: "num", text: `+ ${PARAMS[k] || "p" + k}` }), h("div", { class: "scroll-x" }, v.el)); dirs.push({ ...v, holder }); dirList.append(holder); };
        const delDir = () => { if (dirs.length) dirs.pop().holder.remove(); };
        const body = h("div", { class: "stack" }, h("div", { class: "row" }, h("span", { class: "small muted", text: "punto" }), h("div", { class: "scroll-x" }, point.el)), dirList,
          h("div", { class: "row" }, h("button", { type: "button", class: "btn quiet sm", text: "+ direzione", onclick: addDir }), h("button", { type: "button", class: "btn quiet sm", text: "− direzione", onclick: delDir })));
        const none = h("input", { type: "checkbox" });
        none.addEventListener("change", () => { body.style.opacity = none.checked ? ".35" : "1"; });
        root.append(body, h("label", { class: "check" }, none, "nessuna soluzione (insieme vuoto)"), keypad(root, NUM_KEYS));
        return { ...api0,
          get() {
            if (none.checked) return { text: "nessuna" };
            const p = point.get();
            const ds = dirs.map((d) => d.get());
            if (p.missing) return { missing: "completa il punto (la soluzione particolare)" };
            if (ds.some((d) => d.missing)) return { missing: "completa le direzioni (o toglile)" };
            const dt = ds.filter((d) => d.text).map((d, i) => `${PARAMS[i]}${d.text}`);
            if (p.empty && !dt.length) return { missing: "scrivi il punto (la soluzione particolare)" };
            return { text: [p.empty ? null : p.text, ...dt].filter(Boolean).join(" + ") };   // empty point = origin
          },
          set(t) {
            const s = String(t).trim();
            if (/^nessun|^none/i.test(s)) { none.checked = true; none.dispatchEvent(new Event("change")); return; }
            const terms = splitTop(s, "+");
            const named = terms.filter((x) => /^[A-Za-z]/.test(x)).map((x) => x.replace(/^[A-Za-z]\w*\s*\*?\s*/, ""));
            point.set(terms.find((x) => !/^[A-Za-z]/.test(x)) || "");
            while (dirs.length < named.length) addDir();
            dirs.forEach((d, i) => d.set(named[i] || ""));
          } };
      }
      case "equations": {
        const list = h("div", { class: "stack" });
        const lines = [];
        const add = () => { const b = box(`equazione ${lines.length + 1}`, true); b.placeholder = "es. " + (w.vars || ["x", "y", "z"]).slice(0, 2).join(" + ") + " = 1"; lines.push(b); list.append(b); };
        add();
        root.append(list, h("div", { class: "row" }, h("button", { type: "button", class: "btn quiet sm", text: "+ equazione", onclick: () => { add(); lines[lines.length - 1].focus(); } }),
          h("button", { type: "button", class: "btn quiet sm", text: "− equazione", onclick: () => { if (lines.length > 1) lines.pop().remove(); } })),
        keypad(root, [...(w.vars || []).map((v) => [v, v]), ["=", " = "], ...NUM_KEYS.slice(0, 2)]));
        return { ...api0,
          get() { const v = lines.map((b) => b.value.trim()).filter(Boolean); return v.length ? { text: v.join("; ") } : { empty: true }; },
          set(t) { const v = splitTop(t, ";"); while (lines.length < v.length) add(); lines.forEach((b, i) => { b.value = v[i] || ""; }); } };
      }
      case "choice": {
        const name = "c" + Math.random().toString(36).slice(2, 8);
        const opts = w.options.map((o, i) => {
          const inp = h("input", { type: w.multi ? "checkbox" : "radio", name, value: String.fromCharCode(97 + i), "aria-label": "opzione " + String.fromCharCode(97 + i) });
          const lab = h("label", { class: "opt" }, inp, h("div", { class: "stack" }, h("b", { text: String.fromCharCode(97 + i) + ")" }), rich(o)));
          inp.addEventListener("change", () => root.querySelectorAll(".opt").forEach((l) => l.classList.toggle("sel", l.querySelector("input").checked)));
          return { inp, lab };
        });
        if (w.multi) root.append(h("p", { class: "hint", text: part.hint }));
        root.append(...opts.map((o) => o.lab));
        return { ...api0,
          get() { const v = opts.filter((o) => o.inp.checked).map((o) => o.inp.value); return v.length ? { text: v.join(" ") } : { empty: true }; },
          set(t) { const ls = String(t).toLowerCase().match(/[a-z]/g) || []; opts.forEach((o) => { o.inp.checked = ls.includes(o.inp.value); o.inp.dispatchEvent(new Event("change")); }); } };
      }
      case "yesno": {
        let val = null;
        const yes = h("button", { type: "button", text: "Sì", "aria-pressed": "false" }), no = h("button", { type: "button", text: "No", "aria-pressed": "false" });
        const pick = (v) => { val = v; yes.setAttribute("aria-pressed", String(v === "sì")); no.setAttribute("aria-pressed", String(v === "no")); };
        yes.addEventListener("click", () => pick("sì")); no.addEventListener("click", () => pick("no"));
        root.append(h("div", { class: "seg", role: "group", "aria-label": part.label }, yes, no));
        return { ...api0, get: () => (val ? { text: val } : { empty: true }), set: (t) => pick(/^(s|y)/i.test(String(t).trim()) ? "sì" : "no") };
      }
      case "open": {
        const ta = h("textarea", { class: "box", "aria-label": "appunti", placeholder: mode === "exam" ? "Scrivila su carta (qui puoi prendere appunti): la valuterai alla consegna con la risposta modello." : "Scrivila su carta o qui sotto; poi confrontala con la risposta modello." });
        root.append(ta);
        return { ...api0, get: () => ({ text: ta.value.trim() || "(su carta)" }), set: (t) => { ta.value = t && t !== "(su carta)" ? t : ""; } };
      }
      default: {
        const inp = box(part.label, true);
        root.append(inp);
        return { ...api0, get: () => (inp.value.trim() ? { text: inp.value.trim() } : { empty: true }), set: (t) => { inp.value = t || ""; } };
      }
    }
  }
  const widgets = new WeakMap();      // part element -> widget (tests fill parts through it)
  function fillPart(index, text) {        // test hook: type an answer into part `index` of the current view
    const el = document.querySelectorAll("[data-part]")[index];
    const w = el && widgets.get(el);
    if (w) w.set(text);
    return !!w;
  }

  // ------------------------------------------------------------ exercises
  let session = null;                 // {queue, pos, title, back, topic, gen}
  async function practice(topic, gen) {
    session = { topic, gen, title: null, back: topicHash(topic) };
    const ex = await call("exercise", { topic, gen });
    if (ex.error) return toast(ex.error, true);
    showExercise(ex);
  }
  async function runQueue(items, title, back) {
    if (!items.length) return toast("Qui non c'è niente da fare.");
    session = { queue: items, pos: 0, title, back };
    nextInQueue();
  }
  async function nextInQueue() {
    while (session.pos < session.queue.length) {
      const ex = await call("item", { id: session.queue[session.pos] });
      if (!ex.error) return showExercise(ex);
      toast(ex.error, true);
      session.pos++;
    }
    toast("Fatto! Sequenza completata.");
    go(session.back || "ufficiali");
  }
  function showExercise(ex) {
    document.body.classList.remove("exam-mode");
    if (window.GAL) window.GAL.current = ex;
    const s = session || {};
    const head = h("div", { class: "row between" },
      h("button", { class: "back", text: "← Indietro", onclick: () => go(s.back || "oggi") }),
      s.queue ? h("span", { class: "chip plain num", text: `${s.pos + 1}/${s.queue.length}` })
        : ex.series ? h("span", { class: "chip plain num", text: `di fila ${ex.series.streak}/${ex.series.level}` })
        : ex.review ? h("span", { class: "chip plain num", text: `${ex.review.done + 1}/${ex.review.total}` })
        : h("span", { class: "chip plain", text: ex.kind.replace(/^bank:/, "ufficiale · ") }));
    const card = h("section", { class: "card" },
      h("p", { class: "eyebrow", text: (s.title ? s.title + " · " : "") + ex.topic_title + (ex.series ? " · " + ex.series.micro_title : ex.review ? " · " + ex.review.micro_title : "") }),
      h("div", { class: "prompt sheet" }, rich(ex.prompt)));
    const result = h("div", { class: "stack" });
    const parts = ex.parts.map((p) => partCard(ex, p, result));
    card.append(...parts);
    show(head, card, result);
  }
  function partCard(ex, p, result) {
    const many = ex.parts.length > 1 || p.label.toLowerCase() !== "risposta";
    const el = h("div", { class: "part", "data-part": String(p.index) });
    const w = makeWidget(p, "practice");
    widgets.set(el, w);
    const fb = h("div", { class: "stack" });
    const hint = h("p", { class: "hint", text: "Formato: " + p.hint, hidden: true });
    const finish = (r) => { if (r && r.finish) showFinish(ex, r.finish, result); };
    const answer = async (text) => {
      const r = await call("answer", { token: ex.token, part: p.index, text });
      if (r.error) return toast(r.error, true);
      if (r.parse_error) { fb.replaceChildren(h("p", { class: "fb warn", text: `Non riesco a leggerla: ${r.parse_error}. Formato: ${r.hint}` })); return; }
      w.disable(); actions.remove();
      const res = r.result;
      fb.replaceChildren(h("div", { class: "fb " + (res.ok ? "ok" : "bad") }, inline(res.ok ? "✓ Giusto" + (res.msg ? " — " + res.msg : "") : (res.score > 0 ? `In parte (${pct(res.score)}%)` : "✗ Non è corretto") + (res.msg ? ". " + res.msg : ""))));
      finish(r);
    };
    let actions;
    if (p.self_assessed) {
      const model = h("div", { class: "stack" });
      actions = h("div", { class: "row" }, h("button", { class: "btn ghost", text: "Mostra la risposta modello", onclick: async (e) => {
        const r = await call("reveal", { token: ex.token, part: p.index });
        e.target.remove();
        model.replaceChildren(h("p", { class: "plabel", text: "Risposta modello" }), h("div", { class: "step" }, rich(r.model)),
          h("p", { class: "small", text: "Com'era la tua?" }),
          h("div", { class: "row" }, [["Giusta", "s"], ["In parte", "p"], ["Sbagliata", "n"]].map(([lab, g]) => h("button", { class: "btn quiet", text: lab, onclick: () => { model.querySelectorAll("button").forEach((b) => { b.disabled = true; }); answer(g); } }))));
      } }));
      add(el, many ? h("p", { class: "plabel", text: p.label }) : null, w.el, actions, model, fb);
      return el;
    }
    actions = h("div", { class: "row" },
      h("button", { class: "btn", text: "Controlla", onclick: () => {
        const g = w.get();
        if (g.missing) return fb.replaceChildren(h("p", { class: "fb warn", text: g.missing }));
        if (g.empty) return fb.replaceChildren(h("p", { class: "fb warn", text: "Scrivi una risposta (oppure Salta per vedere la soluzione)." }));
        answer(g.text);
      } }),
      h("button", { class: "btn quiet", text: "Salta", onclick: async () => {
        const r = await call("skip", { token: ex.token, part: p.index });
        w.disable(); actions.remove();
        fb.replaceChildren(h("div", { class: "fb bad" }, inline(r.result.msg)));
        finish(r);
      } }),
      h("button", { class: "btn quiet sm", text: "?", "aria-label": "formato della risposta", onclick: () => { hint.hidden = !hint.hidden; } }));
    add(el, many ? h("p", { class: "plabel", text: p.label }) : null, w.el, hint, actions, fb);
    el.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.matches("input.box")) { e.preventDefault(); actions.querySelector(".btn").click(); } });
    return el;
  }
  function showFinish(ex, f, result) {
    const s = session || {};
    const good = f.score >= 0.999;
    const g = f.guided;
    const guidedEnd = g && ((g.kind === "series" && g.finished) || (g.kind === "review" && !g.left));
    const nextBtn = h("button", { class: "btn", text: guidedEnd ? "Torna a Oggi" : s.queue ? (s.pos + 1 < s.queue.length ? "Prossimo" : "Fine") : "Prossimo esercizio", onclick: () => {
      if (guidedEnd) go("oggi");
      else if (s.series) seriesRun(s.series);
      else if (s.review) reviewRun();
      else if (s.queue) { s.pos++; nextInQueue(); } else practice(s.topic || ex.topic, s.gen);
    } });
    result.replaceChildren(h("section", { class: "card" },
      h("div", { class: "row between" }, h("h2", { text: f.self_assessed ? "Autovalutazione registrata" : good ? "Tutto giusto" : `Punteggio ${pct(f.score)}%` }),
        h("span", { class: "chip " + (good ? "ok" : f.score > 0 ? "warn" : "bad"), text: pct(f.score) + "%" })),
      guidedNote(g),
      h("div", { class: "row" }, h("span", { class: "small", text: f.topic_title }), bar(f.mastery, f.mastered), h("span", { class: "num small", text: `padronanza ${pct(f.mastery)}%` + (f.mastered ? " · ✓ padroneggiato" : "") })),
      f.self_assessed ? null : h("details", { open: f.open_solution }, h("summary", { text: "Soluzione passo per passo" }), steps(f.solution)),
      f.self_assessed ? null : h("div", { class: "stack" }, h("p", { class: "plabel", text: "Risposta corretta" }), rich(f.answer_text)),
      h("div", { class: "row" }, nextBtn, h("button", { class: "btn quiet", text: "Torna", onclick: () => go(s.back || "oggi") }))));
    result.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ------------------------------------------------------------ official material
  function viewSources() {
    const r = api("sources");
    const sheets = r.sources.filter((s) => s.kind !== "esercitazione");
    const ese = r.sources.filter((s) => s.kind === "esercitazione");
    show(h("h1", { text: "Materiale ufficiale" }),
      h("p", { class: "muted", text: "Fogli di esercizi, quiz e soluzioni scritte a mano del corso, corretti automaticamente dove possibile; dimostrazioni e domande aperte sono autovalutate con la risposta modello." }),
      h("div", { class: "row" }, h("button", { class: "btn", text: "Allenamento quiz (10 domande)", onclick: () => quizDrill() })),
      h("section", { class: "card flat" }, h("h3", { text: "Fogli e quiz" }),
        h("div", { class: "list" }, sheets.map((s) => h("a", { class: "item", href: "#f-" + s.id },
          h("span", { class: "t", text: s.title }),
          h("span", { class: "m" }, bar(s.items ? s.done / s.items : 0, s.items && s.done === s.items), h("span", { class: "num small", text: `${s.done}/${s.items}` })),
          h("span", { class: "s", text: `${s.auto} corretti in automatico` + (s.status === "skeleton" ? " · da trascrivere" : "") }))))),
      ese.length ? h("section", { class: "card flat" }, h("h3", { text: "Esercitazioni (scritte a mano)" }),
        h("p", { class: "small muted", text: "Collegate pagina per pagina agli esercizi dei fogli che risolvono: le trovi indicate nella soluzione di ogni esercizio." }),
        h("div", { class: "list" }, ese.map((s) => h("div", { class: "item" }, h("span", { class: "t", text: s.title }),
          h("span", { class: "m" }, h("span", { class: "chip plain", text: `${s.solutions.length} pagine collegate` })))))) : null);
  }
  function viewSource(id) {
    const s = api("source", { id });
    if (s.error) { toast(s.error, true); return go("ufficiali"); }
    show(h("button", { class: "back", text: "← Materiale ufficiale", onclick: () => go("ufficiali") }),
      h("h1", { text: s.title }), s.note ? h("p", { class: "muted", text: s.note }) : null,
      h("div", { class: "row" }, h("button", { class: "btn", text: s.todo.length ? `Svolgi in ordine (${s.todo.length} da fare)` : "Rifai tutto", disabled: !s.items.length,
        onclick: () => runQueue(s.todo.length ? s.todo : s.items.map((i) => i.id), s.title, "f-" + s.id) })),
      h("section", { class: "card flat" }, h("div", { class: "list" }, s.items.map((it) => h("button", { class: "item", onclick: () => runQueue([it.id], s.title, "f-" + s.id) },
        h("span", { class: "t", text: it.ref }),
        h("span", { class: "m" }, it.done ? h("span", { class: "chip ok", text: "✓" }) : it.best != null ? h("span", { class: "chip warn num", text: pct(it.best) + "%" }) : h("span", { class: "chip plain", text: it.auto ? "da fare" : "autovalutato" })),
        h("span", { class: "s", text: it.preview }))))));
  }
  async function quizDrill() { const r = await call("quiz_drill", { n: 10 }); runQueue(r.items || [], "Allenamento quiz", "ufficiali"); }
  async function officialTopic(id) { const r = await call("official", { topic: id }); runQueue(r.items || [], "Esercizi ufficiali", topicHash(id)); }

  // ------------------------------------------------------------ papers, plan, mock exams
  function viewPapers() {
    const pl = api("plan");
    const ps = api("papers").papers || [];
    const info = api("exam_info").lines || [];
    const planCard = h("section", { class: "card" }, h("h2", { text: "Piano di studio" }));
    if (pl.error) planCard.append(h("p", { class: "fb warn", text: pl.error }));
    else if (!pl.sessions.length) {
      planCard.append(h("p", { class: "muted", text: `Temi d'esame a tempo fino all'esame del ${itDate(pl.exam_date)}: due a settimana, poi a giorni alterni nelle ultime due settimane. Prima le prove in itinere da 60 minuti, alla fine gli appelli di quest'anno come prove generali.` }),
        h("div", { class: "row" }, h("button", { class: "btn", text: "Crea il piano", onclick: async () => { const r = await call("plan", { create: true }); if (r.message) toast(r.message); viewPapers(); } })));
    } else {
      planCard.append(h("div", { class: "scroll-x" }, h("table", null,
        h("thead", null, h("tr", null, h("th", { text: "data" }), h("th", { text: "tema" }), h("th", { text: "formato" }), h("th", { text: "ore" }), h("th", { text: "stato" }))),
        h("tbody", null, pl.sessions.map((s) => h("tr", null,
          h("td", { class: "num", text: `${s.weekday} ${itDate(s.date, { day: "numeric", month: "short" })}` }),
          h("td", null, s.done ? h("span", { text: s.title }) : h("a", { href: "#tema", text: s.title, onclick: (e) => { e.preventDefault(); paperIntro(s.paper); } })),
          h("td", { class: "small", text: s.format }),
          h("td", { class: "small num", text: s.hours ? "≈" + hrs(s.hours) : "" }),
          h("td", null, s.done ? h("span", { class: "chip ok num", text: "✓ " + (s.result || "") }) : s.status === "in ritardo" ? h("span", { class: "chip bad", text: "in ritardo" }) : s.status === "oggi" ? h("span", { class: "chip warn", text: "oggi" }) : null)))))),
      effortCard(pl.effort, false),
      h("div", { class: "row" }, h("button", { class: "btn quiet sm", text: "Ricalcola dal giorno di oggi", onclick: async () => { const r = await call("plan", { rebuild: true }); if (r.message) toast(r.message); viewPapers(); } })));
    }
    show(h("h1", { text: "Temi d'esame" }),
      h("p", { class: "muted", text: "Temi veri degli anni passati, con le regole vere: tempo, punteggio /32 (appello) o /16 (itinere), nessun riscontro fino alla consegna." }),
      planCard,
      h("section", { class: "card" }, h("h2", { text: "Simulazione d'esame" }),
        h("p", { class: "muted", text: "Esercizi generati sugli argomenti del programma (più deboli più probabili), a tempo, voto in trentesimi." }),
        h("div", { class: "row" }, h("button", { class: "btn ghost", text: "Prepara una simulazione", onclick: () => mockSetup() }))),
      h("section", { class: "card flat" }, h("h3", { text: `Tutti i temi (${ps.length})` }),
        h("div", { class: "list" }, ps.map((p) => h("button", { class: "item", onclick: () => paperIntro(p.id) },
          h("span", { class: "t", text: p.title }),
          h("span", { class: "m" }, p.best ? h("span", { class: "chip ok num", text: p.best }) : null, h("span", { class: "chip plain", text: `${p.format} ${p.minutes}'` })),
          h("span", { class: "s", text: `${p.questions} domande · ${p.auto} corrette in automatico · docente: ${p.lecturer}` + (p.planned ? " · nel piano" : "") }))))),
      h("section", { class: "card flat" }, h("h3", { text: "Regole dell'esame" }), info.map((l) => h("p", { class: "small", text: l }))));
  }
  function paperIntro(id) {
    const list = api("papers").papers || [];
    const p = list.find((x) => x.id === id);
    if (!p) return toast("Tema non trovato.", true);
    const timed = h("input", { type: "checkbox", checked: true });
    document.body.classList.remove("exam-mode");
    setTab("temi");
    show(h("button", { class: "back", text: "← Temi", onclick: () => go("temi") }),
      h("section", { class: "card" }, h("p", { class: "eyebrow", text: `${p.format} · ${p.minutes} minuti · ${p.points} punti` }), h("h1", { text: p.title }),
        h("p", { text: "Come all'esame vero: nessun riscontro fino alla consegna, niente appunti. Dimostrazioni e spiegazioni vanno scritte su carta: le valuterai alla fine con la risposta modello." }),
        h("p", { class: "small muted", text: `${p.questions} domande · docente: ${p.lecturer}` + (p.best ? ` · tuo migliore: ${p.best}` : "") }),
        h("label", { class: "check" }, timed, `A tempo (${p.minutes} minuti)`),
        h("div", { class: "row" }, h("button", { class: "btn", text: "Inizia", onclick: () => startPaper(id, timed.checked) }))));
  }
  async function startPaper(id, timed, restore) {
    const d = await call("paper_start", { id, timed }, "preparo il tema…");
    if (d.error) return toast(d.error, true);
    exam = { kind: "paper", data: d, q: 0, answers: {}, timed, deadline: timed ? Date.now() + d.minutes * 60000 : null, startedAt: Date.now(), widgets: {} };
    if (restore) { exam.answers = restore.answers || {}; exam.deadline = restore.deadline; exam.startedAt = restore.startedAt; }
    saveDraft();
    renderExam();          // an expired restored paper is handed in by the clock at once
  }
  function resumePaper(dr) { startPaper(dr.id, dr.timed, dr); }
  function saveDraft() {
    if (!exam || exam.kind !== "paper") return;
    store.set(LS_DRAFT, JSON.stringify({ id: exam.data.id, title: exam.data.title, timed: exam.timed, deadline: exam.deadline, startedAt: exam.startedAt, answers: exam.answers }));
  }
  function loadDraft() { try { const d = JSON.parse(store.get(LS_DRAFT) || "null"); return d && d.id ? d : null; } catch { return null; } }
  function mockSetup() {
    document.body.classList.remove("exam-mode");
    setTab("temi");
    const n = h("select", { "aria-label": "numero di esercizi" }, [4, 6, 8, 10].map((k) => h("option", { value: String(k), text: `${k} esercizi`, selected: k === 6 })));
    const only = h("input", { type: "checkbox" });
    show(h("button", { class: "back", text: "← Temi", onclick: () => go("temi") }),
      h("section", { class: "card" }, h("p", { class: "eyebrow", text: "Simulazione d'esame" }), h("h1", { text: "Esercizi a tempo, voto in trentesimi" }),
        h("p", { class: "muted", text: "10 minuti per esercizio. Uno degli esercizi può venire da un tema d'esame vero dei fogli." }),
        h("div", { class: "row" }, n, h("label", { class: "check" }, only, "solo argomenti già iniziati")),
        h("div", { class: "row" }, h("button", { class: "btn", text: "Inizia", onclick: async () => {
          const k = Number(n.value);
          const d = await call("mock_start", { n: k, minutes: 10 * k, only_started: only.checked }, "preparo gli esercizi…");
          if (d.error) return toast(d.error, true);
          exam = { kind: "mock", data: { title: "Simulazione d'esame", minutes: d.minutes, questions: d.questions }, q: 0, answers: {}, timed: true, deadline: Date.now() + d.minutes * 60000, startedAt: Date.now(), widgets: {} };
          renderExam();
        } }))));
  }
  let tick = null;
  function collect() {
    if (!exam) return;
    const q = exam.data.questions[exam.q];
    const ws = exam.widgets[exam.q] || [];
    if (!q || !ws.length) return;
    exam.answers[String(q.index)] = ws.map((w) => { const g = w.get(); return g.text && g.text !== "(su carta)" ? g.text : null; });
    saveDraft();
  }
  function renderExam() {
    document.body.classList.add("exam-mode");
    const d = exam.data, qs = d.questions;
    const clock = h("span", { class: "clock", "aria-live": "off" });
    const update = () => {
      if (!exam) return clearInterval(tick);
      if (!exam.timed) { clock.textContent = "senza tempo"; return; }
      const left = exam.deadline - Date.now();
      clock.textContent = mmss(left);
      clock.classList.toggle("low", left < 5 * 60000);
      if (left <= 0) { clearInterval(tick); toast("⏰ Tempo scaduto! Penne giù."); submitExam(true); }
    };
    clearInterval(tick);
    tick = setInterval(update, 1000);
    update();
    const confirmBox = h("div", { hidden: true });
    const bar0 = h("div", { class: "timer" }, h("span", { class: "grow small", text: d.title }), clock,
      h("button", { class: "btn sm", text: "Consegna", onclick: () => {
        collect();
        const blank = qs.filter((q) => (q.parts || []).length && !(exam.answers[String(q.index)] || []).some((x) => x)).length;
        confirmBox.hidden = false;
        confirmBox.replaceChildren(h("div", { class: "confirm" }, h("p", { text: `Consegnare adesso?${blank ? ` ${blank} domande senza risposta.` : ""}${exam.timed ? ` Restano ${mmss(exam.deadline - Date.now())}.` : ""}` }),
          h("div", { class: "row" }, h("button", { class: "btn danger", text: "Consegna", onclick: () => submitExam(false) }), h("button", { class: "btn quiet", text: "Continua", onclick: () => { confirmBox.hidden = true; } }))));
      } }));
    const nav = h("div", { class: "qnav", role: "navigation", "aria-label": "domande" }, qs.map((q, i) => h("button", {
      type: "button", text: String(i + 1), class: (exam.answers[String(q.index)] || []).some((x) => x) ? "done" : "", "aria-current": i === exam.q ? "true" : "false",
      "aria-label": `domanda ${i + 1}`, onclick: () => { collect(); exam.q = i; renderExam(); } })));
    const q = qs[exam.q];
    const card = h("section", { class: "card" });
    const sec = q.section === "I" ? "Parte I · test" : q.section === "II" ? "Parte II · esercizi" : exam.kind === "mock" ? q.topic_title : "";
    card.append(h("div", { class: "row between" }, h("p", { class: "eyebrow", text: [sec, q.ref].filter(Boolean).join(" · ") }),
      q.points ? h("span", { class: "chip plain num", text: `${q.points} pt` }) : null));
    if (q.setup) card.append(h("div", { class: "prompt sheet" }, rich(q.setup)));
    card.append(h("div", { class: "prompt sheet" }, rich(q.prompt)));
    exam.widgets[exam.q] = [];
    if (q.unavailable) card.append(h("p", { class: "fb warn", text: "Questa domanda non si può correggere qui: " + q.unavailable }));
    const given = exam.answers[String(q.index)] || [];
    (q.parts || []).forEach((p, j) => {
      const el = h("div", { class: "part", "data-part": String(j) });
      const w = makeWidget(p, "exam");
      widgets.set(el, w);
      exam.widgets[exam.q].push(w);
      if (given[j]) w.set(given[j]);
      const msg = h("div");
      if (!p.self_assessed) {
        el.addEventListener("focusout", () => setTimeout(() => {
          if (!exam || exam.q !== qs.indexOf(q)) return;
          const g = w.get();
          if (g.text) { const v = api("validate", { mode: exam.kind, q: q.index, part: j, text: g.text }); msg.replaceChildren(v.ok ? "" : h("p", { class: "fb warn", text: "Non riesco a leggerla: " + v.error })); }
          else if (g.missing) msg.replaceChildren(h("p", { class: "fb warn", text: g.missing }));
          collect();
        }, 0));
        el.addEventListener("change", () => collect());
        el.addEventListener("click", () => setTimeout(collect, 0));
      }
      add(el, (q.parts.length > 1 || p.label.toLowerCase() !== "risposta") ? h("p", { class: "plabel", text: p.label }) : null, w.el,
        h("p", { class: "hint", text: p.self_assessed ? "Autovalutata alla consegna." : "Formato: " + p.hint }), msg);
      card.append(el);
    });
    const move = h("div", { class: "row between" },
      h("button", { class: "btn quiet", text: "← Precedente", disabled: exam.q === 0, onclick: () => { collect(); exam.q--; renderExam(); } }),
      h("button", { class: "btn", text: exam.q === qs.length - 1 ? "Rivedi e consegna" : "Successiva →", onclick: () => {
        collect();
        if (exam.q < qs.length - 1) { exam.q++; renderExam(); } else bar0.querySelector(".btn").click();
      } }));
    show(bar0, confirmBox, nav, card, move);
  }
  async function submitExam(auto) {
    if (!exam || exam.submitting) return;
    exam.submitting = true;
    collect();
    clearInterval(tick);
    const minutes = Math.round((Date.now() - exam.startedAt) / 6000) / 10;
    if (exam.kind === "mock") {
      const r = await call("mock_submit", { answers: exam.answers, minutes_used: minutes }, "correggo…");
      exam = null;
      document.body.classList.remove("exam-mode");
      if (r.error) { toast(r.error, true); return go("temi"); }
      return showMockReport(r.report);
    }
    const r = await call("paper_submit", { answers: exam.answers, minutes_used: minutes }, "correggo…");
    const title = exam.data.title;
    exam = null;
    store.del(LS_DRAFT);
    document.body.classList.remove("exam-mode");
    if (r.error) { toast(r.error, true); return go("temi"); }
    if (r.open) return selfGrade(r.open, title, auto);
    showPaperReport(r.report);
  }
  function selfGrade(open, title, auto) {
    setTab("temi");
    const grades = new Map();
    const done = h("button", { class: "btn", text: "Calcola il voto", disabled: true, onclick: async () => {
      const r = await call("paper_grade", { grades: open.map((o) => ({ q: o.q, part: o.part, grade: grades.get(o.q + ":" + o.part) })) }, "calcolo il voto…");
      if (r.error) return toast(r.error, true);
      showPaperReport(r.report);
    } });
    show(h("section", { class: "stack" }, h("p", { class: "eyebrow", text: title }), h("h1", { text: "Autovalutazione" }),
      h("p", { class: "muted", text: (auto ? "Tempo scaduto. " : "") + "Valuta quello che hai scritto su carta confrontandolo con la risposta modello. Sii severo come chi corregge: anche la chiarezza conta." })),
    ...open.map((o) => {
      const key = o.q + ":" + o.part;
      const custom = box("punti ottenuti", false);
      custom.placeholder = "es. 3/4";
      const btns = [["Giusta", "s"], ["In parte", "p"], ["Sbagliata", "n"]].map(([lab, g]) => h("button", { class: "btn quiet sm", text: lab, onclick: (e) => {
        grades.set(key, g); e.target.parentNode.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b === e.target)));
        e.target.parentNode.querySelectorAll("button").forEach((b) => { b.className = "btn sm " + (b === e.target ? "" : "quiet"); });
        done.disabled = grades.size < open.length;
      } }));
      custom.addEventListener("input", () => { if (custom.value.trim()) grades.set(key, custom.value.trim()); else grades.delete(key); done.disabled = grades.size < open.length; });
      return h("section", { class: "card" }, h("div", { class: "row between" }, h("p", { class: "eyebrow", text: o.ref }), h("span", { class: "chip plain num", text: `${o.points} pt` })),
        h("div", { class: "prompt sheet" }, rich(o.text)), h("details", { open: true }, h("summary", { text: "Risposta modello" }), h("div", { class: "step" }, rich(o.model))),
        h("div", { class: "row" }, btns, custom));
    }), h("div", { class: "row" }, done));
  }
  function reviewRow(r) {
    return h("details", null, h("summary", { text: "Rivedi" }),
      h("p", { class: "plabel", text: "Le tue risposte" }), h("p", { class: "num", text: (r.given || []).map((x) => x || "(in bianco)").join("  ·  ") || "(in bianco)" }),
      h("p", { class: "plabel", text: "Risposta corretta" }), rich(r.answer || "—"), steps(r.solution));
  }
  function showPaperReport(rep) {
    setTab("temi");
    ov = api("overview");
    show(h("button", { class: "back", text: "← Temi", onclick: () => go("temi") }),
      h("section", { class: "card" }, h("p", { class: "eyebrow", text: rep.title }),
        h("div", { class: "row" }, h("span", { class: "big", text: `${rep.scaled}/${rep.full_points}` }), h("span", { class: "muted num", text: `${rep.points}/${rep.max} punti` })),
        h("p", { text: rep.verdict }),
        rep.sections.I[1] ? h("p", { class: "num", text: `Parte I (test): ${rep.sections.I[0]}/${rep.sections.I[1]} · Parte II (esercizi): ${rep.sections.II[0]}/${rep.sections.II[1]}` }) : null,
        h("p", { class: "small muted", text: `Tempo usato: ${rep.minutes_used} min` + (rep.timed ? "" : " (senza tempo)") + ". Registrato come tema passato (peso 2× sulla padronanza)." })),
      h("section", { class: "card flat" }, h("h3", { text: "Domanda per domanda" }),
        h("div", { class: "list" }, rep.rows.map((r) => h("div", { class: "item" }, h("span", { class: "t", text: r.ref }),
          h("span", { class: "m" }, h("span", { class: "chip num " + (r.points >= r.max && r.max ? "ok" : r.points > 0 ? "warn" : "bad"), text: `${r.points}/${r.max}` })),
          h("span", { class: "s" }, r.note ? r.note + " · " : "", reviewRow(r)))))));
  }
  function showMockReport(rep) {
    setTab("temi");
    show(h("button", { class: "back", text: "← Temi", onclick: () => go("temi") }),
      h("section", { class: "card" }, h("p", { class: "eyebrow", text: "Simulazione d'esame" }),
        h("span", { class: "big", text: `${rep.grade}/30` }), h("p", { text: rep.verdict }),
        h("p", { class: "small muted", text: `Tempo usato: ${rep.minutes_used} min su ${rep.minutes}.` })),
      h("section", { class: "card flat" }, h("div", { class: "list" }, rep.rows.map((r, i) => h("div", { class: "item" },
        h("span", { class: "t", text: `${i + 1}. ${r.topic_title}` }),
        h("span", { class: "m" }, h("span", { class: "chip num " + (r.score >= r.max ? "ok" : r.score > 0 ? "warn" : "bad"), text: `${r.score}/${r.max}` })),
        h("span", { class: "s" }, r.notes ? r.notes + " · " : "", reviewRow(r)))))));
  }

  // ------------------------------------------------------------ profile, sync
  function gistCard() {
    if (!gist.available()) {
      return h("section", { class: "card flat" }, h("h3", { text: "Sync tra computer (gist GitHub)" }),
        h("p", { class: "small muted", text: "Su questa pagina claude.ai i progressi passano già fra i tuoi dispositivi dal tuo spazio claude.ai. Il gist si usa con 'gal web' sul computer e con il terminale." }));
    }
    const out = h("div", { class: "stack" });
    const st = gist.status();
    const tok = h("input", { class: "box wide", type: "password", autocomplete: "off", placeholder: "github_pat_…", "aria-label": "token GitHub" });
    const sync = async (btn) => {
      btn.disabled = true;
      const r = await gist.run();
      btn.disabled = false;
      if (r) toast(r.ok ? "Sync col gist: " + r.msg + "." : "Sync col gist non riuscito: " + r.msg, !r.ok);
      route();
    };
    if (gist.enabled()) {
      out.append(h("p", { class: "small " + (st && !st.ok ? "fb warn" : "muted"), text: st ? (st.ok ? `Ultimo sync: ${new Date(st.at).toLocaleString("it-IT")} (${st.msg}).` : `Ultimo sync non riuscito: ${st.msg}.`) : "Non ancora sincronizzato." }),
        h("div", { class: "row" }, h("button", { class: "btn", text: "Sincronizza ora", onclick: (e) => sync(e.target) }),
          h("button", { class: "btn quiet", text: "Scollega", onclick: () => { store.del(GIST.token); store.del(GIST.id); store.del(GIST.state); storeLabel(); route(); } })));
    } else {
      out.append(h("ol", { class: "small" },
        h("li", { text: "Su github.com: Settings → Developer settings → Fine-grained tokens → Generate new token, con il solo permesso Account permissions → Gists: Read and write." }),
        h("li", { text: "Incollalo qui (resta solo in questo browser). Nel terminale: sync gist token <TOKEN>." })),
        h("div", { class: "row" }, tok, h("button", { class: "btn", text: "Collega", onclick: (e) => {
          const t = tok.value.trim();
          if (!t || /\s/.test(t)) return toast("Incolla il token GitHub.", true);
          store.set(GIST.token, t); store.del(GIST.id); store.del(GIST.state);
          sync(e.target);
        } })));
    }
    return h("section", { class: "card" }, h("h2", { text: "Sync tra computer (gist GitHub)" }),
      h("p", { class: "muted", text: "Un file in un gist segreto del tuo GitHub tiene i progressi in comune fra i tuoi computer (pagina di 'gal web' e terminale). Ogni sync scarica, unisce e ricarica: nessuna copia sovrascrive l'altra." }), out);
  }
  function viewProfile() {
    const st = api("stats");
    const dateIn = h("input", { type: "date", class: "box wide", value: st.exam_date, "aria-label": "data dell'esame", style: "max-width: 14em" });
    const fileIn = h("input", { type: "file", accept: ".json,application/json", hidden: true });
    const paste = h("textarea", { class: "box", placeholder: "…oppure incolla qui il contenuto del file .json", "aria-label": "profilo da importare" });
    fileIn.addEventListener("change", () => {
      const f = fileIn.files && fileIn.files[0];
      if (!f) return;
      const rd = new FileReader();
      rd.onload = () => importText(String(rd.result || ""));
      rd.readAsText(f);
      fileIn.value = "";
    });
    const dangerBox = h("div");
    const pastForm = pastFormCard();
    show(h("h1", { text: "Profilo" }),
      h("section", { class: "card" }, h("h2", { text: "Data dell'esame" }),
        h("div", { class: "row" }, dateIn, h("button", { class: "btn", text: "Salva", onclick: () => {
          const r = api("set_exam_date", { date: dateIn.value });
          if (r.error) return toast(r.error, true);
          toast(`Data dell'esame: ${itDate(r.exam_date)} (${r.days_to_exam} giorni). Ricalcola il piano nella sezione Temi.`);
        } }))),
      h("section", { class: "card" }, h("h2", { text: "Progressi" }),
        h("div", { class: "stats" }, stat(`${st.mastered}/${st.core}`, "padroneggiati"), stat(String(st.exercises), "esercizi svolti"),
          stat(st.exercises ? pct(st.correct / st.exercises) + "%" : "—", "completamente giusti"),
          stat(`${st.official_done}/${st.official_total}`, "esercizi ufficiali"),
          stat(st.readiness ? `${st.readiness.grade}/30` : "—", "preparazione")),
        st.weak.length ? h("p", { class: "small" }, "Più deboli: ", st.weak.map((w, i) => [i ? ", " : "", h("a", { href: "#" + topicHash(w.id), text: `${w.title} (${pct(w.mastery)}%)` })])) : null,
        st.per_source.length ? h("p", { class: "small muted num", text: st.per_source.map((s) => `${s.id} ${s.done}/${s.items}`).join(" · ") }) : null),
      h("section", { class: "card" }, h("h2", { text: "Sincronizza con il terminale" }),
        h("p", { class: "muted", text: "I progressi restano in questo browser" + (sinks.db ? " e nel tuo spazio claude.ai (sincronizzato fra i tuoi dispositivi)" : "") + (sinks.server ? " e nel profilo del terminale su questo computer" : "") + ". Per portarli altrove usa il file .json: l'unione tiene il meglio delle due copie e non conta mai due volte lo stesso esercizio." }),
        h("p", { class: "small muted", text: "Nel terminale: sync esporta  /  sync importa <file>." }),
        h("div", { class: "row" }, h("button", { class: "btn", text: "Esporta profilo (.json)", onclick: exportProfile }),
          h("button", { class: "btn ghost", text: "Importa profilo…", onclick: () => fileIn.click() }), fileIn),
        paste, h("div", { class: "row" }, h("button", { class: "btn quiet sm", text: "Importa il testo incollato", onclick: () => importText(paste.value) }))),
      gistCard(),
      pastForm,
      st.exams.length ? h("section", { class: "card flat" }, h("h3", { text: "Simulazioni d'esame" }), h("div", { class: "scroll-x" }, h("table", null,
        h("thead", null, h("tr", null, h("th", { text: "data" }), h("th", { class: "num", text: "esercizi" }), h("th", { class: "num", text: "voto" }), h("th", { class: "num", text: "minuti" }))),
        h("tbody", null, st.exams.slice().reverse().map((e) => h("tr", null, h("td", { text: itDate(e.date) }), h("td", { class: "num", text: String(e.n) }), h("td", { class: "num", text: `${e.grade}/30` }), h("td", { class: "num", text: String(e.minutes_used ?? "") }))))))) : null,
      h("section", { class: "card flat" }, h("h3", { text: "Ricomincia da zero" }), h("p", { class: "small muted", text: "Cancella tutti i progressi da questo browser" + (sinks.db ? " e dal tuo spazio claude.ai" : "") + ". Esporta prima il profilo se vuoi tenerne una copia." }),
        dangerBox, h("div", { class: "row" }, h("button", { class: "btn quiet", text: "Cancella i progressi…", onclick: () => {
          dangerBox.replaceChildren(h("div", { class: "confirm" }, h("p", { text: "Sicuro? Non si può annullare." }), h("div", { class: "row" },
            h("button", { class: "btn danger", text: "Cancella tutto", onclick: () => { api("reset"); store.del(LS_DRAFT); toast("Progressi cancellati."); viewProfile(); } }),
            h("button", { class: "btn quiet", text: "Annulla", onclick: () => dangerBox.replaceChildren() }))));
        } }))),
      h("p", { class: "small muted", text: `GAL Trainer v${APP_VERSION} · motore: Pyodide ${window.GAL_PYODIDE || ""} · build ${window.GAL_BUILD || ""}` }));
  }
  function importText(text) {
    if (!text.trim()) return toast("Niente da importare.", true);
    const r = api("import_profile", { json: text });
    if (r.error) return toast(r.error, true);
    const ch = Object.entries(r.report).filter(([, v]) => v).map(([k, v]) => `${k}: ${v}`).join(", ");
    toast(ch ? "Profilo unito — " + ch + "." : "Niente di nuovo: avevi già tutto.");
    viewProfile();
  }
  async function exportProfile() {
    const r = api("export_profile");
    let downloads = null;
    if (window.claude && typeof window.claude.use === "function") {
      try { downloads = await window.claude.use("downloads"); } catch { downloads = null; }
    }
    if (downloads) {
      try { await downloads.save({ filename: r.filename, data: r.json }); toast("Profilo esportato."); return; }
      catch (e) { if (e && e.code === "declined") return; }
    }
    try {
      const url = URL.createObjectURL(new Blob([r.json], { type: "application/json" }));
      const a = h("a", { href: url, download: r.filename, hidden: true });
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 4000);
    } catch { /* blocked */ }
    try { await navigator.clipboard.writeText(r.json); toast("Profilo copiato anche negli appunti: incollalo in un file .json se il download non parte."); }
    catch { /* clipboard refused */ }
  }
  function pastFormCard() {
    const label = box("nome del tema", true); label.placeholder = "es. tema 07/02/2024";
    const taken = h("input", { type: "date", class: "box wide", "aria-label": "data in cui l'hai svolto", style: "max-width: 14em", value: localISO() });
    const total = box("punteggio", false); total.placeholder = "24/30";
    const grader = box("corretto da", false); grader.placeholder = "self";
    const st = api("stats");
    const list = h("div", { class: "list" }, st.past.map((e) => h("div", { class: "item" }, h("span", { class: "t", text: e.paper }),
      h("span", { class: "m" }, h("span", { class: "chip num", text: e.scaled != null ? `${e.scaled}/${e.scale}` : `${e.grade}/30` }),
        h("button", { class: "btn quiet sm", text: "Elimina", onclick: (ev) => {
          if (ev.target.dataset.armed !== "1") { ev.target.dataset.armed = "1"; ev.target.textContent = "Conferma"; ev.target.className = "btn danger sm"; return; }
          const r = api("past_remove", { index: e.index }); if (r.error) toast(r.error, true); else { toast(`Eliminato “${r.removed}”.`); viewProfile(); } } })),
      h("span", { class: "s num", text: `${itDate(e.taken)} · ${e.points}/${e.max} punti · ${e.grader}` }))));
    return h("section", { class: "card" }, h("h2", { text: "Temi d'esame registrati" }),
      h("p", { class: "muted", text: `I temi svolti qui e quelli fatti su carta: contano ${st.past_weight}× nella preparazione. Per registrarne uno fatto su carta scrivi nome, data e punteggio; per aggiornare anche la padronanza per argomento usa il terminale (passati aggiungi), che chiede i punti esercizio per esercizio.` }),
      st.past.length ? list : null,
      h("div", { class: "stack" }, label, h("div", { class: "row" }, taken, total, grader),
        h("div", { class: "row" }, h("button", { class: "btn ghost", text: "Registra", onclick: () => {
          const r = api("past_add", { label: label.value, taken: taken.value, total: total.value, grader: grader.value || "self" });
          if (r.error) return toast(r.error, true);
          toast(`Registrato: ${r.record.grade}/30.`);
          viewProfile();
        } }))));
  }

  // ------------------------------------------------------------ start
  document.addEventListener("DOMContentLoaded", () => { if (!pycall) boot(); });
  if (document.readyState !== "loading") boot();
})();
