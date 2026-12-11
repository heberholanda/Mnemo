"""Paths, configuration, atomic files, locking and subprocess helpers."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

THEMES = ("architecture", "decisions", "product", "competitors", "roadmap", "specs", "operations")
DEFAULTS = {"pr_threshold": 10, "full_review_days": 7, "repos": {}, "notebooklm_version": "0.8.7"}
LOG_LIMIT = 1_000_000


def home() -> Path:
    return Path(os.environ.get("MNEMO_HOME") or Path.home() / ".mnemo")


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9._-]+", "-", name.lower()).strip("-.") or "default"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return default


def write_text(path: Path, text: str) -> None:
    """Replace a file atomically, so a killed worker never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(text)
    os.replace(temp, path)


def read_json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path: Path, data) -> None:
    write_text(path, json.dumps(data, indent=2, ensure_ascii=False))


def config() -> dict:
    return {**DEFAULTS, **read_json(home() / "config.json", {})}


def log(message: str) -> None:
    path = home() / "mnemo.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size > LOG_LIMIT:
        os.replace(path, path.with_suffix(".log.1"))
    with path.open("a", encoding="utf-8") as stream:
        stream.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")


@contextmanager
def lock(name: str, stale_after: int = 3600, wait: float = 0):
    """Yield True when this process owns the lock, False when another one does."""
    path = home() / f"{name}.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if time.time() - path.stat().st_mtime > stale_after:
            path.unlink()
    except OSError:
        pass
    deadline = time.monotonic() + wait
    while True:
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL))
            break
        except (FileExistsError, PermissionError):  # Windows reports a file being deleted as denied
            if time.monotonic() >= deadline:
                yield False
                return
            time.sleep(0.05)
    try:
        yield True
    finally:
        path.unlink(missing_ok=True)


def command(env_var: str, fallback: list) -> list:
    """An external command, overridable with a JSON array (used by the tests)."""
    override = os.environ.get(env_var)
    if override:
        return json.loads(override)
    return [shutil.which(fallback[0]) or fallback[0], *fallback[1:]]


def run(args: list, cwd=None, stdin: str = None, timeout: int = 600, env: dict = None):
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(
        args, cwd=cwd, input=stdin, timeout=timeout, capture_output=True,
        encoding="utf-8", errors="replace", creationflags=flags,
        env={**os.environ, "PYTHONUTF8": "1", **(env or {})},
        **({} if stdin is not None else {"stdin": subprocess.DEVNULL}),
    )
