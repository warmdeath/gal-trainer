"""The browser version end to end, in headless Chromium (slow: opt in with GAL_E2E=1).

Needs node with Playwright and the Pyodide package: set GAL_PYODIDE_TARBALL to the npm
tarball (pyodide-<version>.tgz), or have it cached by an earlier `gal web`."""
import json
import os
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from gal import web
from gal.profile import Profile

pytestmark = pytest.mark.skipif(os.environ.get("GAL_E2E") != "1", reason="browser test: set GAL_E2E=1")


def test_site_in_a_real_browser(tmp_path, monkeypatch):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not found")
    tarball = os.environ.get("GAL_PYODIDE_TARBALL")
    if not tarball and not all((web.cache_dir() / n).exists() for n in web.PYODIDE_FILES):
        pytest.skip("no Pyodide: set GAL_PYODIDE_TARBALL")
    site = web.build(tmp_path / "site", Path(tarball) if tarball else None)
    import http.server
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    ppath = tmp_path / "terminal.json"
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), web.make_handler(site, ppath, port))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        env = dict(os.environ, SITE_URL=f"http://127.0.0.1:{port}/", OUT_DIR=str(tmp_path))
        if os.environ.get("PLAYWRIGHT"):
            env["PLAYWRIGHT"] = os.environ["PLAYWRIGHT"]
        out = subprocess.run([node, str(Path(__file__).parent / "e2e" / "web_smoke.js")], env=env,
                             capture_output=True, text=True, timeout=600)
    finally:
        srv.shutdown()
        srv.server_close()
    res = json.loads(out.stdout.strip().splitlines()[-1])
    assert "crash" not in res, res
    assert not res["fails"] and not res["errors"], res
    assert "/16" in res["paper"] or "/32" in res["paper"]
    assert res["mock"].endswith("/30") and "Niente di nuovo" in res["toast"]
    assert res["path"]["finished"] and "Rette e piani" in res["path"]["next"], res["path"]
    assert res["path"]["math_solve"] >= 3 and res["path"]["math_charpoly"] >= 1, res["path"]
    exported = json.loads(Path(res["file"]).read_text(encoding="utf-8"))
    assert exported["app"] == "gal-trainer" and len(exported["past_exams"]) == 1 and len(exported["exams"]) == 1
    terminal = Profile.load(ppath)                    # the browser's progress reached the terminal profile
    assert terminal.past_exams and terminal.exams and terminal.stats("determinant").attempts >= 1


def test_device_runtime_in_a_real_browser(tmp_path):
    """The claude.ai page: the student hands over the engine as the .tgz, a .tar or the files."""
    import gzip
    import io
    import tarfile
    node = shutil.which("node")
    if not node:
        pytest.skip("node not found")
    tarball = os.environ.get("GAL_PYODIDE_TARBALL")
    if not tarball and not all((web.cache_dir() / n).exists() for n in web.PYODIDE_FILES):
        pytest.skip("no Pyodide: set GAL_PYODIDE_TARBALL")
    site = web.build(tmp_path / "site", Path(tarball) if tarball else None, runtime="device")
    cache = web.cache_dir()
    picks = tmp_path / "picks"
    picks.mkdir()
    if tarball:
        tgz = Path(tarball).read_bytes()
    else:                                        # same contents, packed here
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w:gz") as tar:
            for n in web.PYODIDE_FILES:
                tar.add(cache / n, arcname="package/" + n)
        tgz = buf.getvalue()
    (picks / f"pyodide-{web.PYODIDE_VERSION}.tgz").write_bytes(tgz)
    (picks / f"pyodide-{web.PYODIDE_VERSION}.tar").write_bytes(gzip.decompress(tgz))
    for n in web.DEVICE_FILES:
        shutil.copyfile(cache / n, picks / n)
    lock_size = (cache / "pyodide-lock.json").stat().st_size
    (picks / "not-the-lock.json").write_bytes(b"x" * lock_size)        # right size, wrong contents
    p = lambda *names: [str(picks / n) for n in names]
    import http.server
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), web.make_handler(site, tmp_path / "t.json", port))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        env = dict(os.environ, SITE_URL=f"http://127.0.0.1:{port}/", CDN=web.PYODIDE_CDN, PYODIDE_DIR=str(cache),
                   KATEX_URL=web.KATEX_CDN, KATEX_FILE=str(web.fetch_katex()),
                   PICKS=json.dumps({"wrong": p("not-the-lock.json"),
                                     "tgz": p(f"pyodide-{web.PYODIDE_VERSION}.tgz"),
                                     "tar": p(f"pyodide-{web.PYODIDE_VERSION}.tar"),
                                     "two": p("pyodide.asm.wasm", "python_stdlib.zip"),
                                     "last": p("pyodide-lock.json")}))
        out = subprocess.run([node, str(Path(__file__).parent / "e2e" / "web_device.js")], env=env,
                             capture_output=True, text=True, timeout=900)
    finally:
        srv.shutdown()
        srv.server_close()
    res = json.loads(out.stdout.strip().splitlines()[-1])
    assert "crash" not in res, res
    assert not res["errors"] and not res["refused"], res
    assert "Non coincide" in res["wrong"] and "SHA-256" in res["wrong"]
    assert res["tgz"] and res["tar"] and res["files"]
    assert res["reload"] == {"works": True, "sawRuntime": False}
    assert "pyodide-lock.json" in res["partial"] and "pyodide.asm.wasm" not in res["partial"]
    assert res["cdn"] == 8                       # pyodide.js + pyodide.asm.js for each of the 4 boots
    assert res["katex"] == 4 and res["math"] >= 1, res      # KaTeX pinned from jsdelivr, formulas typeset


def test_gist_sync_between_two_browsers(tmp_path):
    """Two computers keep everything through a secret gist (GitHub faked)."""
    import functools
    import http.server
    import socket
    from .fake_github import FakeGitHub
    node = shutil.which("node")
    if not node:
        pytest.skip("node not found")
    tarball = os.environ.get("GAL_PYODIDE_TARBALL")
    if not tarball and not all((web.cache_dir() / n).exists() for n in web.PYODIDE_FILES):
        pytest.skip("no Pyodide: set GAL_PYODIDE_TARBALL")
    site = web.build(tmp_path / "site", Path(tarball) if tarball else None)
    with socket.socket() as s:                    # a plain static host: no terminal profile to share
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(site))
    handler.log_message = lambda *a: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with FakeGitHub() as gh:
            env = dict(os.environ, SITE_URL=f"http://127.0.0.1:{port}/", FAKE_GITHUB=gh.url)
            out = subprocess.run([node, str(Path(__file__).parent / "e2e" / "gist_sync.js")], env=env,
                                 capture_output=True, text=True, timeout=600)
            res = json.loads(out.stdout.strip().splitlines()[-1])
            assert "crash" not in res, res
            assert not res["errors"], res
            assert "token non valido" in res["bad"]
            assert res["b"] == 2 and res["a"] == 2, res
            assert "gist ✓" in res["label"]
            prof = gh.profile()
            assert len(prof["history"]) == 2 and len(gh.gists) == 1
            assert next(iter(gh.gists.values()))["public"] is False
    finally:
        srv.shutdown()
        srv.server_close()
