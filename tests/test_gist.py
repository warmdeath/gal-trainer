"""Sync between computers through a secret gist (terminal side), against a fake GitHub."""
import io
import os
import random
import stat

import pytest
from rich.console import Console

import gal.gist as G
from gal.cli import App
from gal.profile import Profile

from .fake_github import FakeGitHub


@pytest.fixture()
def gh(monkeypatch):
    with FakeGitHub() as f:
        monkeypatch.setattr(G, "API", f.url)
        yield f


def computer(tmp_path, name, monkeypatch):
    """Switch the token file to computer `name` (each computer has its own)."""
    monkeypatch.setattr(G, "config_path", lambda: tmp_path / name / "gist.json")


def test_token_file_is_private(tmp_path, monkeypatch):
    computer(tmp_path, "a", monkeypatch)
    G.set_token("tok-ok")
    mode = stat.S_IMODE(os.stat(G.config_path()).st_mode)
    assert mode == 0o600 and G.enabled()
    G.forget()
    assert not G.enabled()
    with pytest.raises(G.GistError):
        G.set_token("two words")


def test_two_computers_keep_everything(gh, tmp_path, monkeypatch):
    a, b = Profile(), Profile()
    a.record("determinant", 1.0, "det")
    b.record("rank", 0.5, "rank")
    computer(tmp_path, "a", monkeypatch)
    G.set_token("tok-ok")
    r = G.sync(a)
    assert r["created"] and r["report"] is None
    g = next(iter(gh.gists.values()))
    assert g["public"] is False and "gal-profile.json" in g["files"]
    computer(tmp_path, "b", monkeypatch)
    G.set_token("tok-ok")
    r = G.sync(b)                                  # finds the gist, merges, uploads the union
    assert not r["created"] and r["uploaded"] and r["report"]["esercizi aggiunti"] == 1
    assert b.stats("determinant").attempts == 1 and b.stats("rank").attempts == 1
    computer(tmp_path, "a", monkeypatch)
    r = G.sync(a)
    assert a.stats("rank").attempts == 1 and a.stats("determinant").attempts == 1
    assert not r["uploaded"], "nothing new: no upload"
    n = len(gh.calls)
    G.sync(a)
    assert ("PATCH", "/gists/g1") not in gh.calls[n:]
    assert len(gh.profile()["history"]) == 2


def test_bad_token_and_offline(gh, tmp_path, monkeypatch):
    computer(tmp_path, "a", monkeypatch)
    G.set_token("wrong")
    p = Profile()
    p.record("vectors", 1.0, "combo")
    with pytest.raises(G.GistError, match="token non valido"):
        G.sync(p)
    monkeypatch.setattr(G, "API", "http://127.0.0.1:9")
    with pytest.raises(G.GistError, match="offline"):
        G.sync(p)
    assert p.stats("vectors").attempts == 1


def test_deleted_gist_is_recreated(gh, tmp_path, monkeypatch):
    computer(tmp_path, "a", monkeypatch)
    G.set_token("tok-ok")
    G.sync(Profile())
    gh.gists.clear()
    r = G.sync(Profile())
    assert r["created"] and len(gh.gists) == 1


def test_cli_commands_and_auto_sync(gh, tmp_path, monkeypatch):
    computer(tmp_path, "a", monkeypatch)
    buf = io.StringIO()
    answers = iter(["sync gist", "sync gist token tok-ok", "quit"])
    app = App(Profile.load(tmp_path / "p.json"), console=Console(file=buf, width=120, color_system=None),
              ask=lambda label: next(answers, "quit"), rng=random.Random(0))
    app.run()
    out = buf.getvalue()
    assert "Fine-grained" in out                      # help before a token is set
    assert "creato il gist segreto" in out
    assert "☁ gist sincronizzato" in out              # automatic sync at exit
    assert gh.gists
