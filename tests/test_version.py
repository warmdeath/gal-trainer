"""One version number: the package, pyproject, the page (APP_VERSION) and the web build."""
import re
from pathlib import Path

import gal
from gal import web

ROOT = Path(__file__).resolve().parent.parent


def test_versions_agree():
    py = re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M)[1]
    js = re.search(r'const APP_VERSION = "([^"]+)"', (web.STATIC / "app.js").read_text(encoding="utf-8"))[1]
    assert gal.__version__ == py == js
    assert re.fullmatch(r"\d+\.\d+\.\d+", gal.__version__)


def test_handoff_names_the_version():
    """HANDOFF.md says which version it describes: bump both together."""
    text = (ROOT / "HANDOFF.md").read_text(encoding="utf-8")
    assert f"v{gal.__version__}" in text
