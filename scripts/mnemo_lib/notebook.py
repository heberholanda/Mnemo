"""NotebookLM through the notebooklm-py command line. No model is involved."""
import json
import os
import shutil
import tempfile
from pathlib import Path

from . import common


class NotebookError(RuntimeError):
    pass


def base_command() -> list:
    if os.environ.get("MNEMO_NOTEBOOKLM_CMD"):
        return common.command("MNEMO_NOTEBOOKLM_CMD", [])
    installed = shutil.which("notebooklm")
    if installed:
        return [installed]
    version = common.config()["notebooklm_version"]
    return common.command("", ["uvx", "--from", f"notebooklm-py=={version}", "notebooklm"])


def call(*args, timeout: int = 300) -> dict:
    try:
        done = common.run([*base_command(), *args, "--json"], timeout=timeout)
    except (OSError, TimeoutError) as error:
        raise NotebookError(str(error)) from error
    except Exception as error:  # subprocess.TimeoutExpired
        raise NotebookError(f"{args[0]}: {error}") from error
    try:
        data = json.loads(done.stdout[done.stdout.index("{"):])
    except ValueError:
        data = {}
    if done.returncode != 0 or data.get("error"):
        detail = data.get("message") or data.get("details", {}).get("error") or done.stderr.strip() or done.stdout.strip()
        raise NotebookError(f"{' '.join(args[:2])} failed ({done.returncode}): {detail[:300]}")
    return data


BROWSERS = ("chrome", "msedge", "chromium")


def signed_in() -> str:
    """"" when NotebookLM accepts the saved sign-in, otherwise the reason it does not."""
    try:
        call("auth", "check", "--test", "--passive", timeout=60)
    except NotebookError as error:
        return str(error)
    return ""


def login(browser: str) -> int:
    """Open the sign-in window. It saves the session by itself and waits up to five minutes."""
    if os.environ.get("MNEMO_NOTEBOOKLM_CMD"):
        command = base_command()
    else:
        version = common.config()["notebooklm_version"]
        command = common.command("", ["uvx", "--from", f"notebooklm-py[browser]=={version}", "notebooklm"])
    return common.run([*command, "login", "--browser", browser], timeout=420).returncode


def list_notebooks() -> list:
    return [{"id": n["id"], "title": n.get("title", "")} for n in call("list").get("notebooks", [])]


def url(notebook_id: str) -> str:
    return f"https://notebooklm.google.com/notebook/{notebook_id}"


def ensure_notebook(title: str) -> str:
    for notebook in call("list").get("notebooks", []):
        if notebook.get("title") == title:
            return notebook["id"]
    return call("create", title)["notebook"]["id"]


def add_file(notebook_id: str, title: str, text: str) -> str:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"{title}.md"
        path.write_text(text, encoding="utf-8")
        added = call("source", "add", str(path), "--type", "file", "--title", title, "-n", notebook_id)
    return added["source"]["id"]


def wait_ready(notebook_id: str, source_id: str) -> None:
    call("source", "wait", source_id, "-n", notebook_id, "--timeout", "240")


def source_ids(notebook_id: str) -> set:
    return {s["id"] for s in call("source", "list", "-n", notebook_id).get("sources", [])}


def delete_source(notebook_id: str, source_id: str) -> None:
    try:
        call("source", "delete", source_id, "-n", notebook_id, "-y")
    except NotebookError:
        if source_id in source_ids(notebook_id):
            raise


def ask(notebook_id: str, question: str) -> dict:
    return call("ask", question, "-n", notebook_id, timeout=600)
