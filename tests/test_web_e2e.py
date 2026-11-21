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
    exported = json.loads(Path(res["file"]).read_text(encoding="utf-8"))
    assert exported["app"] == "gal-trainer" and len(exported["past_exams"]) == 1 and len(exported["exams"]) == 1
    terminal = Profile.load(ppath)                    # the browser's progress reached the terminal profile
    assert terminal.past_exams and terminal.exams and terminal.stats("determinant").attempts >= 1
