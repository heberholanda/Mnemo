"""Which project this is, which documents it has, and what must never leave it."""
import json
import os
import re
import time
from pathlib import Path

from . import common

DOC_SUFFIXES = {".md", ".mdx", ".rst", ".adoc", ".txt"}
SKIP_DIRS = {"node_modules", "vendor", "dist", "build", "target", "bin", "obj", ".git", "handoffs"}
SKIP_NAMES = re.compile(r"^(license|copying|notice|requirements|cmakelists|robots|package)", re.I)
MAX_DOC_CHARS = 100_000

SECRETS = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S),
    re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    re.compile(r"\b(?:gh[pousr]_|github_pat_|sk-|xox[abposr]-|AIza)[A-Za-z0-9_\-]{16,}"),
    re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
    re.compile(r"(?<=://)[^/\s:@]+:[^/\s@]+(?=@)"),
    re.compile(r"(?i)((?:password|passwd|senha|secret|token|api[_-]?key)[\"']?\s*[:=]\s*[\"']?)[^\s\"',;]{8,}"),
]


def redact(text: str) -> str:
    for pattern in SECRETS:
        text = pattern.sub(lambda m: (m.group(1) if m.groups() else "") + "[redacted]", text)
    return text


def git(root, *args) -> str:
    """Output of a git command, or "" when it fails or git is missing."""
    try:
        done = common.run(["git", "-c", "core.quotepath=off", "-C", str(root), *args], timeout=60)
    except OSError:
        return ""
    return done.stdout.strip("\n") if done.returncode == 0 else ""


def find_root(cwd) -> Path:
    top = git(cwd, "rev-parse", "--show-toplevel")
    return Path(top or cwd).resolve()


def is_git(root) -> bool:
    return bool(git(root, "rev-parse", "--show-toplevel"))


def repo_name(root: Path) -> str:
    url = git(root, "remote", "get-url", "origin")
    name = re.split(r"[/:\\]", url.rstrip("/"))[-1] if url else root.name
    return name[:-4] if name.endswith(".git") else name


def business_for(root: Path) -> str:
    repos = common.config()["repos"]
    name = repo_name(root)
    return repos.get(str(root)) or repos.get(name) or name


def memory_dir(root: Path) -> Path:
    config_dir = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return config_dir / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(root)) / "memory"


def _wanted(relative: str) -> bool:
    path = Path(relative)
    return (path.suffix.lower() in DOC_SUFFIXES
            and not SKIP_DIRS.intersection(path.parts[:-1])
            and not SKIP_NAMES.match(path.name))


def doc_paths(root: Path) -> dict:
    """Map of display name to file for every document and memory file."""
    if is_git(root):
        names = git(root, "ls-files", "-co", "--exclude-standard").splitlines()
    else:
        names = [p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()]
    found = {name: root / name for name in names if _wanted(name)}
    for name in ("CLAUDE.md", "CLAUDE.local.md"):
        found[name] = root / name
    for path in memory_dir(root).glob("*.md"):
        # Only facts about the project: the user's own preferences stay local.
        if re.search(r"^\s*type:\s*(project|reference)\s*$", common.read_text(path), re.M):
            found[f"memory/{path.name}"] = path
    return {name: path for name, path in sorted(found.items()) if path.is_file()}


def documents(root: Path) -> dict:
    return {name: redact(common.read_text(path)[:MAX_DOC_CHARS]) for name, path in doc_paths(root).items()}


def latest_handoff(root: Path) -> str:
    """The briefing a handoff plugin wrote today, if one is in use."""
    briefings = sorted((root / "docs" / "handoffs").glob("*.md"), key=lambda p: p.stat().st_mtime)
    if not briefings or time.time() - briefings[-1].stat().st_mtime > 12 * 3600:
        return ""
    return redact(common.read_text(briefings[-1])[:MAX_DOC_CHARS])


def transcript_text(path: str) -> str:
    """What was said in a session, without tool calls or their output."""
    said = []
    for line in common.read_text(Path(path)).splitlines() if path else []:
        try:
            entry = json.loads(line)
            role, content = entry["type"], entry["message"]["content"]
        except (ValueError, KeyError, TypeError):
            continue
        if role not in ("user", "assistant") or entry.get("isMeta"):
            continue
        if isinstance(content, list):
            content = "\n".join(c.get("text", "") for c in content if c.get("type") == "text")
        if content.strip():
            said.append(f"{role}: {content.strip()}")
    return redact("\n\n".join(said))[-60_000:]


def merged_prs_since(root: Path, commit: str) -> int:
    if not commit:
        return 0
    ref = "origin/HEAD" if git(root, "rev-parse", "--verify", "-q", "origin/HEAD") else "HEAD"
    subjects = git(root, "log", "--first-parent", "--pretty=%s", f"{commit}..{ref}").splitlines()
    return sum(bool(re.match(r"Merge pull request #\d+", s) or re.search(r"\(#\d+\)$", s)) for s in subjects)
