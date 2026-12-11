"""The background process: review, then send the queue."""
import os
import subprocess
import sys
from pathlib import Path

from . import common, curate, project, reviewer, sync
from .store import all_businesses

ENTRY = Path(__file__).resolve().parent.parent / "mnemo.py"


def spawn(root, transcript: str = "") -> None:
    """Start a worker that outlives the session, and return at once."""
    # Not sys.executable: under `uv run` it can live in a temporary environment that is
    # deleted when the hook exits, taking the worker with it. Mnemo needs only the stdlib.
    python = getattr(sys, "_base_executable", None) or sys.executable
    args = [python, str(ENTRY), "worker", "--project", str(root), "--transcript", transcript]
    quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                 close_fds=True, cwd=str(Path.home()))
    if os.name != "nt":
        subprocess.Popen(args, start_new_session=True, **quiet)
        return
    flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    try:
        subprocess.Popen(args, creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **quiet)
    except OSError:  # the parent's job object does not allow breaking away
        subprocess.Popen(args, creationflags=flags, **quiet)


def process(current: curate.Project, force_full: bool = False, transcript: str = "", edit: bool = True) -> str:
    """Review one project. Returns an error message, or "" on success."""
    if not current.bootstrapped:
        return ""
    reason = "forced" if force_full else current.full_review_due()
    try:
        curate.review(current, bool(reason), transcript, edit)
    except reviewer.ReviewError as error:
        common.log(f"{current.root}: {error}")
        current.save(review_failures=current.data.get("review_failures", 0) + 1, last_review_error=str(error))
        return str(error)
    if reason:
        common.log(f"{current.root}: full review ({reason})")
    if current.data.get("review_failures"):
        current.save(review_failures=0, last_review_error=None)
    return ""


def drain_all() -> list:
    return [(business.name, sync.drain(business)) for business in all_businesses()]


def run(root, transcript: str = "") -> None:
    """One worker at a time; a request that arrives meanwhile is picked up before it exits."""
    requests = common.home() / "requests"
    common.write_json(requests / common.sha(f"{root}|{transcript}")[:16], [str(root), transcript])
    with common.lock("worker") as owned:
        if not owned:
            return
        while True:
            waiting = sorted(requests.glob("[0-9a-f]*"))
            if not waiting:
                return
            for request in waiting:
                target, session = common.read_json(request, ["", ""])
                request.unlink(missing_ok=True)
                try:
                    if target and Path(target).is_dir():
                        process(curate.Project(project.find_root(target)), transcript=session)
                    drain_all()
                except Exception as error:  # a background process has nowhere else to report
                    common.log(f"worker {target}: {error!r}")
