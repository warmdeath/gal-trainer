import pytest


@pytest.fixture(autouse=True)
def _no_real_gist(tmp_path, monkeypatch):
    """No test ever reads the user's gist token or talks to GitHub."""
    import gal.gist
    monkeypatch.setattr(gal.gist, "config_path", lambda: tmp_path / "gist-test.json")
    monkeypatch.setattr(gal.gist, "API", "http://127.0.0.1:9")
