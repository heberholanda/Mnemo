"""What Mnemo may change on its own, checked in code rather than trusted to the model."""
import re

from . import common, project

COMMIT_MESSAGE = "docs: mnemo curation"
STATUS_WORDS = re.compile(r"superseded|replaced|obsolete|substitu|obsolet|reemplaz", re.I)
MAX_STATUS_NOTE = 100


def _squash(text: str) -> str:
    return " ".join(text.split())


def automatic(edit: dict, docs: dict) -> bool:
    """Only date fixes, status notes and removal of true duplicates are automatic."""
    text, old, new = docs.get(edit["file"], ""), edit["old"], edit["new"]
    if not old.strip() or text.count(old) != 1 or "[redacted]" in old + new:
        return False
    if edit["kind"] == "date":
        return re.sub(r"\d", "", old) == re.sub(r"\d", "", new)
    if edit["kind"] == "status":
        # The original line stays whole; only a short "superseded/obsolete" note is added.
        note = new.replace(old.strip(), "", 1)
        return old.strip() in new and len(note) <= MAX_STATUS_NOTE and bool(STATUS_WORDS.search(note))
    if edit["kind"] == "duplicate":
        needle = _squash(old)
        return not new.strip() and len(needle) >= 20 and sum(_squash(d).count(needle) for d in docs.values()) >= 2
    return False


def _clean_and_tracked(root, name: str) -> bool:
    return bool(project.git(root, "ls-files", "--", name)) and not project.git(root, "status", "--porcelain", "--", name)


def _busy(root) -> bool:
    git_dir = root / (project.git(root, "rev-parse", "--git-dir") or ".git")
    return any((git_dir / n).exists() for n in ("MERGE_HEAD", "rebase-merge", "rebase-apply", "CHERRY_PICK_HEAD"))


def _replace(path, old: str, new: str) -> bool:
    raw = path.read_bytes().decode("utf-8")
    if "\r\n" in raw:
        old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
    if raw.count(old) != 1:
        return False
    path.write_bytes(raw.replace(old, new).encode("utf-8"))
    return True


def commit(root, names: list) -> None:
    if names:
        project.git(root, "add", "--", *names)
        project.git(root, "commit", "-q", "-m", COMMIT_MESSAGE, "--", *names)


def apply_automatic(root, edits: list, docs: dict) -> list:
    """Apply and commit what is allowed. Returns the edits that need the user's approval.

    A file is touched only when git can undo it: tracked and without pending changes.
    """
    paths = project.doc_paths(root)
    eligible = {e["file"] for e in edits if e["file"] in docs}
    safe = set() if _busy(root) else {n for n in eligible if _clean_and_tracked(root, n)}
    waiting, changed = [], []
    for edit in edits:
        name = edit["file"]
        if name not in docs:
            continue
        if name in safe and automatic(edit, docs) and _replace(paths[name], edit["old"], edit["new"]):
            changed.append(name)
        else:
            waiting.append(edit)
    commit(root, sorted(set(changed)))
    if changed:
        common.log(f"{root}: curated {sorted(set(changed))}")
    return waiting


def apply_approved(root, edits: list) -> list:
    """Apply edits the user approved. Returns those that no longer match the file."""
    paths = project.doc_paths(root)
    failed, changed, commit_names = [], [], []
    for edit in edits:
        name, path = edit["file"], paths.get(edit["file"])
        # Commit only files that had no work in progress before this run.
        if name not in changed and path and _clean_and_tracked(root, name):
            commit_names.append(name)
        if not path:
            failed.append(edit)
        elif edit["kind"] == "delete":
            path.unlink()
            changed.append(name)
        elif _replace(path, edit["old"], edit["new"]):
            changed.append(name)
        else:
            failed.append(edit)
    commit(root, sorted(set(commit_names) & set(changed)))
    return failed
