"""Browser version of the trainer: build the static site and serve it on this computer.

The site runs THIS package in the browser with Pyodide (Python compiled to WebAssembly), so
the exercises, the checking and the profile are exactly the terminal's. `build()` writes:

    index.html       the page wrapped in a full HTML document (for `gal web` / any host)
    page.html        the page content only (what the claude.ai Artifact tool publishes)
    app.js           the interface (static/app.js)
    gal-bundle.js    the package's Python files and bank data, as one script
    pyodide/         Pyodide's core files; its standard library as stdlib.js (base64)

`build(..., runtime="device")` makes the claude.ai page instead: no Pyodide files at all. The
loader scripts come from jsdelivr (scripts are what the artifact sandbox lets in) and the
binary part — WebAssembly, standard library, lock file — from the official npm tarball that
the student downloads once per device. The page accepts the .tgz, the .tar some browsers leave
after removing the gzip layer, or the extracted files, checks every file against the SHA-256
of the official one (written into the build) and keeps them in the browser (IndexedDB).

`serve()` serves that folder on 127.0.0.1 and adds /api/profile, so the page opened on the
same computer merges its progress with the terminal's profile (GET at start, POST on save).
Anywhere else the profile moves as a .json file: Profilo → Esporta / Importa in the page,
`sync esporta` / `sync importa` in the terminal.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import shutil
import tarfile
import urllib.request
from pathlib import Path

from .. import __version__

PYODIDE_VERSION = "0.29.5"
NPM_TARBALL = f"https://registry.npmjs.org/pyodide/-/pyodide-{PYODIDE_VERSION}.tgz"
# the registry's own integrity of that tarball (dist.integrity): the page checks the user's copy
PYODIDE_INTEGRITY = "sha512-TkYrUv9m8QmfImADKRmpwZulL48E0uUaBSO+dvRQKyAJc0qh9gu7jn8btyHPh3NZm1r2IH2YrJhIr7Q2B9urAw=="
PYODIDE_CDN = f"https://cdn.jsdelivr.net/npm/pyodide@{PYODIDE_VERSION}/"
PYODIDE_FILES = ["pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "pyodide-lock.json", "python_stdlib.zip"]
DEVICE_FILES = ["pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"]    # what the device supplies
# KaTeX typesets the formulas (MathML output: no fonts or stylesheet needed). The local site ships
# katex.min.js taken from the npm tarball (checked like Pyodide's); the claude.ai page loads the same
# file from jsdelivr, pinned, with Subresource Integrity. Without it the page shows the text formulas.
KATEX_VERSION = "0.19.1"
KATEX_TARBALL = f"https://registry.npmjs.org/katex/-/katex-{KATEX_VERSION}.tgz"
KATEX_INTEGRITY = "sha512-jG8uKntjSEcm2EpQOh0XturpPuuC9r3Sq5HLHdsFdWZT27E672SF19QEi+of0/YeOy15lDgRhKvr5614uRrEfA=="
KATEX_SRI = "sha384-a1WQdjRj162i159OYq041X6I4K8NenkrI09LlPmiHg0YOb7CR+wJOraXwK9abpnE"   # of dist/katex.min.js
KATEX_CDN = f"https://cdn.jsdelivr.net/npm/katex@{KATEX_VERSION}/dist/katex.min.js"
STATIC = Path(__file__).resolve().parent / "static"
PACKAGE = Path(__file__).resolve().parent.parent
# not needed in the browser (terminal UI, PDF ingestion, this builder)
EXCLUDE = {"cli.py", "__main__.py", "ai/chapter.py", "bank/ingest.py", "gist.py"}
EXCLUDE_DIRS = {"web", "__pycache__"}

SKELETON = ('<!doctype html><html lang="it"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<style>:root{color-scheme:light;padding-top:env(safe-area-inset-top,0px);'
            'padding-bottom:env(safe-area-inset-bottom,0px)}body{margin:0;font:14px system-ui,sans-serif}'
            'img{max-width:100%}[hidden]{display:none!important}</style></head><body>\n{page}\n</body></html>\n')


def cache_dir() -> Path:
    from ..profile import home_dir
    return home_dir() / f"pyodide-{PYODIDE_VERSION}"


def package_files() -> dict[str, str]:
    """{'gal/core/matrix.py': source, 'gal/bank/data/F01.toml': data, ...}"""
    out = {}
    for f in sorted(PACKAGE.rglob("*")):
        rel = f.relative_to(PACKAGE).as_posix()
        if not f.is_file() or set(f.relative_to(PACKAGE).parts[:-1]) & EXCLUDE_DIRS or rel in EXCLUDE:
            continue
        if f.suffix == ".py" or (f.suffix == ".toml" and rel.startswith("bank/data/")):
            out["gal/" + rel] = f.read_text(encoding="utf-8")
    return out


def integrity(data: bytes) -> str:
    """npm's dist.integrity of a tarball."""
    return "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode("ascii")


def fetch_pyodide(tarball: Path | None = None) -> Path:
    """Pyodide's core files in the local cache (downloaded once from the npm registry and
    checked against the registry's integrity)."""
    cache = cache_dir()
    if all((cache / n).exists() for n in PYODIDE_FILES):
        return cache
    if tarball is None:
        print(f"Scarico Pyodide {PYODIDE_VERSION} (circa 6 MB, solo la prima volta)…")
        with urllib.request.urlopen(NPM_TARBALL, timeout=120) as r:
            data = r.read()
    else:
        data = Path(tarball).read_bytes()
    if integrity(data) != PYODIDE_INTEGRITY:
        raise RuntimeError(f"il pacchetto non è pyodide-{PYODIDE_VERSION}.tgz del registro npm "
                           "(impronta SHA-512 diversa)")
    cache.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for name in PYODIDE_FILES:
            (cache / name).write_bytes(tar.extractfile(tar.getmember("package/" + name)).read())
    return cache


def sri(data: bytes) -> str:
    return "sha384-" + base64.b64encode(hashlib.sha384(data).digest()).decode("ascii")


def fetch_katex(tarball: Path | None = None) -> Path:
    """dist/katex.min.js in the local cache (from the npm registry, checked twice: the tarball's
    integrity and the file's SRI hash that the claude.ai page also uses)."""
    from ..profile import home_dir
    path = home_dir() / f"katex-{KATEX_VERSION}" / "katex.min.js"
    if path.exists() and sri(path.read_bytes()) == KATEX_SRI:
        return path
    tarball = tarball or (Path(os.environ["GAL_KATEX_TARBALL"]) if os.environ.get("GAL_KATEX_TARBALL") else None)
    if tarball is None:
        with urllib.request.urlopen(KATEX_TARBALL, timeout=60) as r:
            data = r.read()
    else:
        data = Path(tarball).read_bytes()
    if integrity(data) != KATEX_INTEGRITY:
        raise RuntimeError(f"il pacchetto non è katex-{KATEX_VERSION}.tgz del registro npm")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        js = tar.extractfile(tar.getmember("package/dist/katex.min.js")).read()
    if sri(js) != KATEX_SRI:
        raise RuntimeError("katex.min.js non coincide con l'impronta attesa")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(js)
    return path


def build(out: Path, tarball: Path | None = None, runtime: str = "bundled") -> Path:
    """runtime 'bundled': Pyodide's files are part of the site (gal web, any static host);
    'device': the claude.ai page, Pyodide comes from jsdelivr + the student's npm tarball."""
    if runtime not in ("bundled", "device"):
        raise ValueError(runtime)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    src = fetch_pyodide(tarball)
    if runtime == "bundled":
        (out / "pyodide").mkdir(exist_ok=True)
        for name in PYODIDE_FILES:
            if name == "python_stdlib.zip":         # artifact hosting serves no .zip: a script instead
                blob = (src / name).read_bytes()
                (out / "pyodide" / "stdlib.js").write_text(
                    'window.__GAL_STDLIB_B64="' + base64.b64encode(blob).decode("ascii") + '";\n', encoding="ascii")
            else:
                shutil.copyfile(src / name, out / "pyodide" / name)
        rt = {"mode": "bundled", "version": PYODIDE_VERSION}
        try:
            shutil.copyfile(fetch_katex(), out / "katex.min.js")
            rt["katex"] = {"src": "katex.min.js"}
        except Exception as e:                       # offline: formulas stay as text
            print(f"KaTeX non disponibile ({e}): le formule restano in forma testuale.")
    else:
        rt = {"mode": "device", "version": PYODIDE_VERSION, "cdn": PYODIDE_CDN,
              "tarball": NPM_TARBALL, "integrity": PYODIDE_INTEGRITY,
              "files": {n: {"sha256": hashlib.sha256((src / n).read_bytes()).hexdigest(),
                            "size": (src / n).stat().st_size} for n in DEVICE_FILES},
              "katex": {"src": KATEX_CDN, "integrity": KATEX_SRI}}
    files = package_files()
    digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:12]
    (out / "gal-bundle.js").write_text(
        "window.GAL_BUILD=" + json.dumps(digest) + ";\nwindow.GAL_VERSION=" + json.dumps(__version__) +
        ";\nwindow.GAL_PYODIDE=" + json.dumps(PYODIDE_VERSION) +
        ";\nwindow.GAL_RUNTIME=" + json.dumps(rt) +
        ";\nwindow.GAL_FILES=" + json.dumps(files, ensure_ascii=False) + ";\n", encoding="utf-8")
    shutil.copyfile(STATIC / "app.js", out / "app.js")
    page = (STATIC / "page.html").read_text(encoding="utf-8")
    (out / "page.html").write_text(page, encoding="utf-8")
    (out / "index.html").write_text(SKELETON.replace("{page}", page), encoding="utf-8")
    return out


# ------------------------------------------------------------------ local server
def make_handler(dist: Path, profile_path: Path | None, port: int):
    import http.server

    from ..profile import Profile, home_dir

    ppath = profile_path or home_dir() / "profile.json"
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(http.server.SimpleHTTPRequestHandler):
        extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                          ".wasm": "application/wasm", ".js": "text/javascript; charset=utf-8",
                          ".json": "application/json"}

        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(dist), **kw)

        def log_message(self, fmt, *args):      # quiet
            pass

        def _local(self) -> bool:                # no DNS-rebinding access to the profile
            if self.headers.get("Host", "") not in allowed_hosts:
                return False
            origin = self.headers.get("Origin")
            return origin is None or origin in {f"http://{h}" for h in allowed_hosts}

        def _json(self, code: int, obj) -> None:
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path.split("?")[0] == "/api/profile":
                if not self._local():
                    return self._json(403, {"error": "solo da questo computer"})
                return self._json(200, Profile.load(ppath).to_dict())
            return super().do_GET()

        def do_POST(self):
            if self.path.split("?")[0] != "/api/profile":
                return self._json(404, {"error": "not found"})
            if not self._local():
                return self._json(403, {"error": "solo da questo computer"})
            try:
                n = int(self.headers.get("Content-Length", "0"))
                incoming = Profile.from_dict(json.loads(self.rfile.read(n).decode("utf-8")))
            except (ValueError, TypeError) as e:
                return self._json(400, {"error": f"profilo non valido: {e}"})
            disk = Profile.load(ppath)
            before = Profile.from_dict(disk.to_dict())
            disk.merge(incoming)
            disk.save()
            # does the browser lack something the terminal had? then it should import the result
            probe = Profile.from_dict(incoming.to_dict())
            missing = any(bool(v) for v in probe.merge(before).values())
            return self._json(200, {"json": json.dumps(disk.to_dict(), ensure_ascii=False),
                                    "browser_missing": missing})

    return Handler


def serve(dist: Path, port: int = 8765, open_browser: bool = True, profile_path: Path | None = None) -> None:
    import http.server
    import webbrowser
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), make_handler(dist, profile_path, port))
    url = f"http://127.0.0.1:{port}/"
    print(f"GAL trainer nel browser: {url}\n"
          "I progressi si uniscono automaticamente al profilo del terminale. Ctrl+C per chiudere.")
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="gal web", description="Versione browser del GAL trainer (Pyodide).")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--out", default=None, help="cartella del sito costruito (default: dentro ~/.gal_trainer)")
    ap.add_argument("--build-only", action="store_true", help="costruisci il sito senza avviare il server")
    ap.add_argument("--artifact", action="store_true",
                    help="variante per la pagina claude.ai: senza i file di Pyodide (li fornisce il dispositivo)")
    ap.add_argument("--no-open", action="store_true", help="non aprire il browser")
    ap.add_argument("--pyodide-tarball", default=None, help="pacchetto npm di Pyodide già scaricato (.tgz)")
    ap.add_argument("--profile", default=None, help="profilo del terminale da sincronizzare")
    ns = ap.parse_args(argv)
    from ..profile import home_dir
    out = Path(ns.out) if ns.out else home_dir() / "web"
    build(out, Path(ns.pyodide_tarball) if ns.pyodide_tarball else None,
          runtime="device" if ns.artifact else "bundled")
    if ns.build_only or ns.artifact:
        print(f"Sito costruito in {out.resolve()}")
        return 0
    serve(out, ns.port, not ns.no_open, Path(ns.profile) if ns.profile else None)
    return 0
