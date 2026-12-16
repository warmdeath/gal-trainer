"""Sync between computers through ONE file in a secret GitHub gist (terminal side; the browser's
twin is in web/static/app.js, same file name, same merge).

The profile is never overwritten blindly: a sync downloads the gist, MERGES it into the local
profile (Profile.merge: union of the history, progress that only moves forward, ...) and uploads
the result only if it differs from what is in the gist. Two computers used offline both keep
everything, like two notebooks copied into one register that never loses a line.

The token (a fine-grained GitHub token with the single permission «Gists: read and write») is
kept in $GAL_TRAINER_HOME/gist.json, readable only by the user (chmod 600), with the gist's id.
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

from .profile import Profile, home_dir

API = os.environ.get("GAL_GIST_API", "https://api.github.com")
FILE = "gal-profile.json"
DESCRIPTION = "GAL trainer — profilo (sync tra dispositivi)"


class GistError(Exception):
    pass


def config_path() -> Path:
    return home_dir() / "gist.json"


def load_config() -> dict:
    try:
        return json.loads(config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_config(cfg: dict) -> None:
    p = config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(cfg, f)
    os.chmod(p, 0o600)


def set_token(token: str) -> None:
    token = token.strip()
    if not token or any(c.isspace() for c in token):
        raise GistError("token vuoto o non valido")
    save_config({"token": token})          # a new token: look the gist up again


def forget() -> None:
    try:
        config_path().unlink()
    except FileNotFoundError:
        pass


def enabled() -> bool:
    return bool(load_config().get("token"))


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _gh(path: str, token: str, method: str = "GET", body: dict | None = None, timeout: float = 15) -> dict:
    req = urllib.request.Request(API + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {token}",
                                          "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28",
                                          "User-Agent": "gal-trainer",
                                          **({"Content-Type": "application/json"} if body is not None else {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        why = {401: "token non valido o scaduto",
               403: "accesso negato (manca il permesso «Gists» o troppe richieste)",
               404: "gist non trovato", 429: "troppe richieste: riprova fra un po'"}.get(e.code, f"errore GitHub {e.code}")
        raise GistError(why) from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise GistError("offline o GitHub non raggiungibile") from None


def _find(token: str, cfg: dict) -> str | None:
    if cfg.get("gist_id"):
        return cfg["gist_id"]
    for page in range(1, 6):
        lst = _gh(f"/gists?per_page=100&page={page}", token)
        for g in lst if isinstance(lst, list) else []:
            if FILE in (g.get("files") or {}):
                return g["id"]
        if not isinstance(lst, list) or len(lst) < 100:
            break
    return None


def _read(token: str, gid: str) -> dict | None:
    g = _gh(f"/gists/{gid}", token)
    f = (g.get("files") or {}).get(FILE)
    if not f:
        return None
    text = f.get("content") or ""
    if f.get("truncated") and f.get("raw_url"):          # files over 1 MB
        with urllib.request.urlopen(urllib.request.Request(f["raw_url"], headers={"User-Agent": "gal-trainer"}),
                                    timeout=30) as r:
            text = r.read().decode("utf-8")
    return json.loads(text or "{}")


def sync(prof: Profile) -> dict:
    """Pull + merge + push. Returns {"report": merge report or None, "uploaded": bool, "created": bool}.
    Raises GistError (in Italian) on failure; the local profile is then unchanged."""
    cfg = load_config()
    token = cfg.get("token")
    if not token:
        raise GistError("nessun token: 'sync gist token <TOKEN>'")
    gid = _find(token, cfg)
    remote = None
    if gid:
        try:
            remote = _read(token, gid)
        except GistError as e:
            if "non trovato" not in str(e):
                raise
            cfg.pop("gist_id", None)                     # the remembered gist was deleted
            gid = _find(token, cfg)
            remote = _read(token, gid) if gid else None
    report = None
    if remote:
        try:
            other = Profile.from_dict(remote)
        except ValueError as e:
            raise GistError(f"il file nel gist non è un profilo valido ({e})") from None
        report = prof.merge(other)
    merged = prof.to_dict()
    created = uploaded = False
    if not gid:
        g = _gh("/gists", token, "POST", {"description": DESCRIPTION, "public": False,
                                           "files": {FILE: {"content": json.dumps(merged, ensure_ascii=False)}}})
        gid, created, uploaded = g["id"], True, True
    elif remote is None or canonical(merged) != canonical(remote):
        _gh(f"/gists/{gid}", token, "PATCH", {"files": {FILE: {"content": json.dumps(merged, ensure_ascii=False)}}})
        uploaded = True
    if cfg.get("gist_id") != gid:
        cfg["gist_id"] = gid
        save_config(cfg)
    return {"report": report, "uploaded": uploaded, "created": created, "gist": gid}
