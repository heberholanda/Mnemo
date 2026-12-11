"""Hook handlers. They must return fast: real work happens in the worker."""
import json
import os
import re
import sys
import time

from . import curate, project, worker
from .store import all_businesses

PR_CLOSED = re.compile(r"\bgh\s+pr\s+(merge|close)\b")
SIGN_IN = re.compile(r"auth|login|log in|sign.?in|cookie|storage_state|expired|unauthori[sz]ed|\b40[13]\b", re.I)


def _age(seconds: float) -> str:
    days = int(seconds // 86400)
    return f"{days} day(s)" if days else f"{int(seconds // 3600)} hour(s)"


def notices(current: curate.Project) -> list:
    """One-line warnings for the user. Nothing here asks a question."""
    if not current.bootstrapped:
        if current.data.get("told_bootstrap") or not project.is_git(current.root):
            return []
        current.save(told_bootstrap=True)
        return ["Mnemo: run /mnemo:bootstrap to organize this project's memory."]
    lines = []
    stuck = [i for b in all_businesses() for i in b.queue() if i["attempts"] >= 2]
    if stuck:
        age = _age(time.time() - min(i["enqueued_at"] for i in stuck))
        error = stuck[0]["last_error"] or ""
        hint = "the NotebookLM sign-in probably expired, run /mnemo:setup" if SIGN_IN.search(error) else error[:160]
        lines.append(f"Mnemo: sync still failing, {len(stuck)} item(s) pending for {age}: {hint}")
    if current.data.get("review_failures", 0) >= 2:
        lines.append(f"Mnemo: reviews are failing: {current.data.get('last_review_error', '')[:160]}")
    if current.pending():
        lines.append(f"Mnemo: {len(current.pending())} change(s) await approval: /mnemo:review")
    return lines


def handle(event: str) -> None:
    if os.environ.get("MNEMO_CHILD"):
        return
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    except ValueError:
        payload = {}
    cwd = payload.get("cwd") or os.getcwd()
    if event == "post-tool":
        if PR_CLOSED.search(payload.get("tool_input", {}).get("command", "")):
            worker.spawn(project.find_root(cwd))
    elif event == "session-start":
        current = curate.Project(project.find_root(cwd))
        lines = notices(current)
        if lines:
            print(json.dumps({"systemMessage": "\n".join(lines)}))
        if current.bootstrapped:
            worker.spawn(current.root)
    elif event == "session-end":
        # Claude Code allows about 1.5 s here, so even finding the project is left to the worker.
        worker.spawn(cwd, payload.get("transcript_path") or "")
