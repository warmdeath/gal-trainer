"""Browser version of the trainer: build the static site and serve it on this computer.

The site runs THIS package in the browser with Pyodide (Python compiled to WebAssembly), so
the exercises, the checking and the profile are exactly the terminal's. `build()` writes:

    index.html       the page wrapped in a full HTML document (for `gal web` / any host)
    page.html        the page content only (what the claude.ai Artifact tool publishes)
    app.js           the interface (static/app.js)
    gal-bundle.js    the package's Python files and bank data, as one script
    pyodide/         Pyodide's core files; its standard library as stdlib.js (base64), because
                     artifact hosting serves no .zip files (the page hands it to Pyodide itself)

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
import shutil
import tarfile
import urllib.request
from pathlib import Path

PYODIDE_VERSION = "0.29.5"
NPM_TARBALL = f"https://registry.npmjs.org/pyodide/-/pyodide-{PYODIDE_VERSION}.tgz"
PYODIDE_FILES = ["pyodide.js", "pyodide.asm.js", "pyodide.asm.wasm", "pyodide-lock.json"]
STATIC = Path(__file__).resolve().parent / "static"
PACKAGE = Path(__file__).resolve().parent.parent
# not needed in the browser (terminal UI, PDF ingestion, this builder)
EXCLUDE = {"cli.py", "__main__.py", "ai/chapter.py", "bank/ingest.py"}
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


def fetch_pyodide(tarball: Path | None = None) -> Path:
    """Pyodide's core files in the local cache (downloaded once from the npm registry)."""
    cache = cache_dir()
    if all((cache / n).exists() for n in PYODIDE_FILES + ["stdlib.js"]):
        return cache
    cache.mkdir(parents=True, exist_ok=True)
    if tarball is None:
        print(f"Scarico Pyodide {PYODIDE_VERSION} (circa 10 MB, solo la prima volta)…")
        with urllib.request.urlopen(NPM_TARBALL, timeout=120) as r:
            data = r.read()
    else:
        data = Path(tarball).read_bytes()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        for name in PYODIDE_FILES + ["python_stdlib.zip"]:
            member = tar.getmember("package/" + name)
            blob = tar.extractfile(member).read()
            if name == "python_stdlib.zip":
                (cache / "stdlib.js").write_text(
                    'window.__GAL_STDLIB_B64="' + base64.b64encode(blob).decode("ascii") + '";\n', encoding="ascii")
            else:
                (cache / name).write_bytes(blob)
    return cache


def build(out: Path, tarball: Path | None = None) -> Path:
    out = Path(out)
    (out / "pyodide").mkdir(parents=True, exist_ok=True)
    src = fetch_pyodide(tarball)
    for name in PYODIDE_FILES + ["stdlib.js"]:
        shutil.copyfile(src / name, out / "pyodide" / name)
    files = package_files()
    digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:12]
    (out / "gal-bundle.js").write_text(
        "window.GAL_BUILD=" + json.dumps(digest) + ";\nwindow.GAL_PYODIDE=" + json.dumps(PYODIDE_VERSION) +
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
    ap.add_argument("--no-open", action="store_true", help="non aprire il browser")
    ap.add_argument("--pyodide-tarball", default=None, help="pacchetto npm di Pyodide già scaricato (.tgz)")
    ap.add_argument("--profile", default=None, help="profilo del terminale da sincronizzare")
    ns = ap.parse_args(argv)
    from ..profile import home_dir
    out = Path(ns.out) if ns.out else home_dir() / "web"
    build(out, Path(ns.pyodide_tarball) if ns.pyodide_tarball else None)
    if ns.build_only:
        print(f"Sito costruito in {out.resolve()}")
        return 0
    serve(out, ns.port, not ns.no_open, Path(ns.profile) if ns.profile else None)
    return 0
