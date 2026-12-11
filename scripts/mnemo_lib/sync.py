"""Send queued theme files. Failures stay queued for the next run."""
from . import common, notebook
from .project import redact
from .store import Business


def notebook_title(business: Business) -> str:
    return f"Mnemo · {business.name}"


def _send(business: Business, item: dict, state: dict) -> None:
    theme = item["theme"]
    text = redact(common.read_text(business.theme_path(theme)))
    item["sha"] = business.digest(theme)
    old = state["sources"].get(theme)
    if text:
        source_id = notebook.add_file(state["notebook_id"], theme, text)
        # Remember the new source before waiting, so a failure never leaves a duplicate behind.
        state["stale"].append(source_id)
        business.save_state(state)
        notebook.wait_ready(state["notebook_id"], source_id)
        state["stale"].remove(source_id)
        state["sources"][theme] = {"id": source_id, "sha": item["sha"]}
    else:
        state["sources"].pop(theme, None)
    if old:
        state["stale"].append(old["id"])
    business.save_state(state)


def drain(business: Business) -> dict:
    """Send everything pending. Returns {"sent": [...], "failed": [...]}."""
    result = {"sent": [], "failed": []}
    items = business.queue()
    state = business.state()
    if not items and not state["stale"]:
        return result
    state["name"] = business.name
    try:
        if not state["notebook_id"]:
            state["notebook_id"] = notebook.ensure_notebook(notebook_title(business))
        business.save_state(state)
    except notebook.NotebookError as error:
        for item in items:
            _failed(business, item, error, result)
        return result
    for item in items:
        try:
            _send(business, item, state)
        except notebook.NotebookError as error:
            _failed(business, item, error, result)
        else:
            business.finish_item(item)
            result["sent"].append(item["theme"])
    # Only sources Mnemo created are ever listed here.
    for source_id in list(state["stale"]):
        try:
            notebook.delete_source(state["notebook_id"], source_id)
        except notebook.NotebookError as error:
            common.log(f"{business.name}: could not delete old source: {error}")
            continue
        state["stale"].remove(source_id)
        business.save_state(state)
    return result


def _failed(business: Business, item: dict, error: Exception, result: dict) -> None:
    item["attempts"] += 1
    item["last_error"] = str(error)
    business.update_item(item)
    result["failed"].append(item["theme"])
    common.log(f"{business.name}/{item['theme']}: {error}")
