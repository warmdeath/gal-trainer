"""`gal web`: the static site builder and the local server (profile sync with the terminal)."""
import base64
import http.client
import io
import json
import socket
import tarfile
import threading

import pytest

from gal import web
from gal.profile import Profile


@pytest.fixture()
def fake_tarball(tmp_path):
    """A tiny stand-in for the pyodide npm package (the real one is ~10 MB)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data in [("pyodide.js", b"// js"), ("pyodide.asm.js", b"// asm"), ("pyodide.asm.wasm", b"\0asm"),
                           ("pyodide-lock.json", b"{}"), ("python_stdlib.zip", b"PK\x03\x04stdlib")]:
            info = tarfile.TarInfo("package/" + name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    p = tmp_path / "pyodide.tgz"
    p.write_bytes(buf.getvalue())
    return p


@pytest.fixture()
def site(tmp_path, fake_tarball, monkeypatch):
    monkeypatch.setenv("GAL_TRAINER_HOME", str(tmp_path / "home"))
    return web.build(tmp_path / "site", fake_tarball)


def test_build_outputs(site):
    index = (site / "index.html").read_text(encoding="utf-8")
    page = (site / "page.html").read_text(encoding="utf-8")
    assert index.startswith("<!doctype html>") and "<title>GAL Trainer</title>" in index
    assert not page.lstrip().startswith("<!doctype") and page.lstrip().startswith("<title>")
    assert '<script src="app.js"></script>' in page
    bundle = (site / "gal-bundle.js").read_text(encoding="utf-8")
    files = json.loads(bundle.split("window.GAL_FILES=", 1)[1].rstrip().rstrip(";"))
    assert "gal/webapi.py" in files and "gal/bank/data/F01.toml" in files and "gal/topics/ch1.py" in files
    assert not any(k.endswith(("cli.py", "ingest.py", "chapter.py")) or k.startswith("gal/web/") for k in files)
    std = (site / "pyodide" / "stdlib.js").read_text()
    assert base64.b64decode(std.split('"')[1]) == b"PK\x03\x04stdlib"
    assert (site / "pyodide" / "pyodide.asm.wasm").read_bytes() == b"\0asm"
    assert not (site / "pyodide" / "python_stdlib.zip").exists()       # artifact hosting serves no .zip


def test_bundle_runs_without_ui_libraries(site, tmp_path):
    """The bundled package imports with no rich / prompt_toolkit, as in the browser."""
    import subprocess
    import sys
    bundle = (site / "gal-bundle.js").read_text(encoding="utf-8")
    files = json.loads(bundle.split("window.GAL_FILES=", 1)[1].rstrip().rstrip(";"))
    root = tmp_path / "app"
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    code = ("import sys, json\n"
            "class B:\n"
            "    def find_spec(self, n, p=None, t=None):\n"
            "        if n.split('.')[0] in ('rich', 'prompt_toolkit', 'sympy'): raise ImportError(n)\n"
            "sys.meta_path.insert(0, B())\n"
            "from gal import webapi\n"
            "o = json.loads(webapi.init(''))\n"
            "r = json.loads(webapi.call('paper_start', json.dumps({'id': 'P2602AV1'})))\n"
            "print(o['advice']['action'], len(r['questions']))\n")
    out = subprocess.run([sys.executable, "-I", "-c", code], cwd=root, capture_output=True, text=True,
                         env={"PYTHONPATH": str(root), "GAL_TRAINER_HOME": str(tmp_path / "h")})
    assert out.returncode == 0, out.stderr
    assert out.stdout.split() == ["learn", "20"]


def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture()
def server(site, tmp_path):
    import http.server
    port = _free_port()
    ppath = tmp_path / "terminal.json"
    p = Profile(path=ppath)
    p.record("rank", 1.0)
    p.save()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), web.make_handler(site, ppath, port))
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    yield port, ppath
    srv.shutdown()
    srv.server_close()


def _req(port, method, path, body=None, host=None, origin=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    headers = {"Host": host or f"127.0.0.1:{port}"}
    if origin:
        headers["Origin"] = origin
    if body is not None:
        headers["Content-Type"] = "application/json"
    c.request(method, path, body=body, headers=headers)
    r = c.getresponse()
    data = r.read()
    return r.status, r.getheader("Content-Type"), data


def test_server_static_files_and_mime(server):
    port, _ = server
    st, ct, data = _req(port, "GET", "/")
    assert st == 200 and b"GAL Trainer" in data
    st, ct, _ = _req(port, "GET", "/pyodide/pyodide.asm.wasm")
    assert st == 200 and ct == "application/wasm"
    st, ct, _ = _req(port, "GET", "/app.js")
    assert st == 200 and ct.startswith("text/javascript")


def test_server_profile_sync(server):
    port, ppath = server
    st, _, data = _req(port, "GET", "/api/profile")
    assert st == 200 and json.loads(data)["topics"]["rank"]["attempts"] == 1
    browser = Profile()
    browser.record("eigen", 1.0)
    st, _, data = _req(port, "POST", "/api/profile", json.dumps(browser.to_dict()))
    out = json.loads(data)
    assert st == 200 and out["browser_missing"]          # the terminal had 'rank', the browser did not
    disk = Profile.load(ppath)
    assert disk.stats("eigen").attempts == 1 and disk.stats("rank").attempts == 1
    merged = Profile.from_dict(json.loads(out["json"]))
    st, _, data = _req(port, "POST", "/api/profile", json.dumps(merged.to_dict()))
    assert not json.loads(data)["browser_missing"]       # nothing left to bring back: no ping-pong
    assert Profile.load(ppath).stats("eigen").attempts == 1
    st, _, _ = _req(port, "POST", "/api/profile", "{broken")
    assert st == 400


def test_server_refuses_other_hosts_and_origins(server):
    port, _ = server
    assert _req(port, "GET", "/api/profile", host="evil.example:80")[0] == 403
    assert _req(port, "POST", "/api/profile", "{}", origin="http://evil.example")[0] == 403
    assert _req(port, "GET", "/api/profile", host=f"localhost:{port}")[0] == 200


def test_cli_routes_gal_web(monkeypatch):
    called = {}
    monkeypatch.setattr("gal.web.main", lambda argv: called.setdefault("argv", argv) and 0)
    from gal.cli import main
    main(["web", "--build-only", "--no-open"])
    assert called["argv"] == ["--build-only", "--no-open"]
