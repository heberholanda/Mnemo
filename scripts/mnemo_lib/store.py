"""On-disk data of one business: theme files, sync state and the queue."""
import re
import time

from . import common


class Business:
    def __init__(self, name: str):
        self.name = name
        self.dir = common.home() / "businesses" / common.slug(name)

    def theme_path(self, theme: str):
        return self.dir / "themes" / f"{theme}.md"

    def sections(self, theme: str) -> dict:
        text = common.read_text(self.theme_path(theme))
        return dict(re.findall(r"<!-- repo:(.+?) -->\n(.*?)\n<!-- /repo -->", text, re.S))

    def set_section(self, theme: str, repo: str, content: str) -> None:
        """Replace what one repository contributes to a theme, then queue the file."""
        sections = self.sections(theme)
        content = re.sub(r"<!-- /?repo(:.*?)? -->", "", content).strip()
        if content:
            sections[repo] = content
        elif sections.pop(repo, None) is None:
            return
        parts = [f"# {self.name}: {theme}"]
        for name in sorted(sections):
            parts.append(f"<!-- repo:{name} -->\n{sections[name]}\n<!-- /repo -->")
        common.write_text(self.theme_path(theme), "\n\n".join(parts) + "\n" if sections else "")
        self.save_state({**self.state(), "name": self.name})
        self.enqueue(theme)

    def state(self) -> dict:
        return {"notebook_id": None, "sources": {}, "stale": [], **common.read_json(self.dir / "state.json", {})}

    def save_state(self, state: dict) -> None:
        common.write_json(self.dir / "state.json", state)

    def bind_notebook(self, notebook_id: str) -> None:
        """Use an existing notebook. Sources made for another one are forgotten and everything is resent."""
        state = self.state()
        if state["notebook_id"] != notebook_id:
            state.update(notebook_id=notebook_id, sources={}, stale=[], name=self.name)
            self.save_state(state)
            for path in sorted((self.dir / "themes").glob("*.md")):
                self.enqueue(path.stem)

    def digest(self, theme: str) -> str:
        return common.sha(common.read_text(self.theme_path(theme)))

    def enqueue(self, theme: str) -> None:
        """One file per theme: a newer change replaces the older item."""
        path = self.dir / "queue" / f"{theme}.json"
        digest = self.digest(theme)
        if self.state()["sources"].get(theme, {}).get("sha") == digest:
            path.unlink(missing_ok=True)
            return
        item = common.read_json(path, {"enqueued_at": time.time(), "attempts": 0, "last_error": None})
        common.write_json(path, {**item, "theme": theme, "sha": digest})

    def queue(self) -> list:
        items = [common.read_json(p, None) for p in sorted((self.dir / "queue").glob("*.json"))]
        return [item for item in items if item]

    def update_item(self, item: dict) -> None:
        common.write_json(self.dir / "queue" / f"{item['theme']}.json", item)

    def finish_item(self, item: dict) -> None:
        """Drop an item, unless the theme changed again while it was being sent."""
        if self.digest(item["theme"]) == item["sha"]:
            (self.dir / "queue" / f"{item['theme']}.json").unlink(missing_ok=True)
        else:
            self.enqueue(item["theme"])


def all_businesses() -> list:
    root = common.home() / "businesses"
    found = []
    for directory in sorted(root.glob("*")) if root.is_dir() else []:
        title = common.read_json(directory / "state.json", {}).get("name") or directory.name
        found.append(Business(title))
    return found
