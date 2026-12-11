"""Light and full reviews of one project, bootstrap audit and pending approvals."""
import json
import time
from pathlib import Path

from . import common, project, reviewer, rules
from .store import Business

BATCH_CHARS = 300_000
MIN_SESSION_CHARS = 1_500  # shorter sessions hold nothing worth a model call

TASK = """Keep this repository's section of each business theme file current.
Themes: {themes}. Return in "themes" only the themes that change, each with the complete new section.
Write each fact as "- [YYYY-MM-DD · active|superseded by <date>|obsolete · {repo}] fact". Today is {today}.
Update an existing line instead of adding a similar one. Never drop a fact: mark it superseded or obsolete.
Do not copy source code, logs or secrets. Do not use "<!--" markers.

In "edits" propose cleanups of the documents themselves. "old" must be copied exactly and appear once in "file".
kind "date": only digits of a wrong date change. kind "status": "new" keeps all of "old" and adds only a short note saying it is superseded or obsolete, and by what.
kind "duplicate": "new" is empty and the same text exists elsewhere. kinds "rewrite" and "delete" wait for approval."""


class Project:
    """Everything Mnemo remembers about one project folder."""

    def __init__(self, root):
        self.root = Path(root)
        self.registry = common.home() / "projects.json"
        self.data = common.read_json(self.registry, {}).get(str(self.root), {})

    def save(self, **changes) -> None:
        with common.lock("registry", stale_after=30, wait=5):
            everything = common.read_json(self.registry, {})
            self.data = {**everything.get(str(self.root), {}), **changes}
            everything[str(self.root)] = self.data
            common.write_json(self.registry, everything)

    @property
    def bootstrapped(self) -> bool:
        return bool(self.data.get("bootstrapped"))

    @property
    def business(self) -> Business:
        return Business(project.business_for(self.root))

    @property
    def repo(self) -> str:
        return project.repo_name(self.root)

    def changes(self):
        docs = project.documents(self.root)
        hashes = {name: common.sha(text) for name, text in docs.items()}
        seen = self.data.get("hashes", {})
        changed = {n: docs[n] for n in docs if hashes[n] != seen.get(n)}
        return docs, changed, sorted(set(seen) - set(docs))

    def full_review_due(self) -> str:
        """The reason a full review is due, or "" when it is not."""
        settings = common.config()
        if time.time() - self.data.get("last_full", 0) > settings["full_review_days"] * 86400:
            return "weekly"
        merged = project.merged_prs_since(self.root, self.data.get("last_full_commit"))
        return f"{merged} merged PRs" if merged >= settings["pr_threshold"] else ""

    # Approvals

    @property
    def pending_path(self) -> Path:
        return self.business.dir / "pending" / f"{common.slug(self.repo)}.json"

    def pending(self) -> list:
        return common.read_json(self.pending_path, [])

    def set_pending(self, edits: list) -> None:
        if not edits:
            self.pending_path.unlink(missing_ok=True)
            return
        common.write_json(self.pending_path, [{**e, "id": i} for i, e in enumerate(edits, 1)])

    def add_pending(self, edits: list) -> None:
        known = {(e["file"], e["old"], e["new"]): e for e in self.pending()}
        known.update({(e["file"], e["old"], e["new"]): e for e in edits})
        self.set_pending(list(known.values()))


def _batches(docs: dict):
    batch, size = {}, 0
    for name, text in docs.items():
        if batch and size + len(text) > BATCH_CHARS:
            yield batch
            batch, size = {}, 0
        batch[name] = text
        size += len(text)
    if batch:
        yield batch


FULL_TASK = """This is a full review of every document: also look for contradictions between them, duplicates and
obsolete content, and propose each cleanup in "edits"."""


def _data(label: str, value) -> str:
    return f'<data name="{label}">\n{value}\n</data>'


def _prompt(current: Project, docs: dict, removed: list, full: bool, session: str) -> str:
    business, repo = current.business, current.repo
    sections = {t: business.sections(t).get(repo, "") for t in common.THEMES}
    parts = [
        TASK.format(themes=", ".join(common.THEMES), repo=repo, today=time.strftime("%Y-%m-%d")),
        *([FULL_TASK] if full else []),
        _data("current sections", json.dumps({t: s for t, s in sections.items() if s}, ensure_ascii=False)),
        *(_data(name, text) for name, text in docs.items()),
    ]
    if removed:
        parts.append("Documents deleted since the last review: " + ", ".join(removed))
    handoff = project.latest_handoff(current.root)
    if handoff:
        parts.append(_data("latest session handoff", handoff))
    elif session:
        parts.append('Also record the decisions and facts of this session in the themes, and return in "summary" '
                     "a short briefing of it: what was done, decided and left open.")
        parts.append(_data("session transcript", session))
    return "\n\n".join(parts)


def review(current: Project, full: bool, transcript: str = "", edit: bool = True) -> None:
    """Run one review and queue what changed. Raises ReviewError without advancing state."""
    docs, changed, removed = current.changes()
    session = project.transcript_text(transcript)
    if len(session) < MIN_SESSION_CHARS or project.latest_handoff(current.root):
        session = ""
    if not full and not changed and not removed and not session:
        return
    material = docs if full else changed
    business, repo = current.business, current.repo
    model = reviewer.FULL if full else reviewer.LIGHT
    edits = []
    for number, batch in enumerate(_batches(material) if material else [{}]):
        answer = reviewer.ask_claude(_prompt(current, batch, removed, full, session if number == 0 else ""), reviewer.CURATION_SCHEMA, model, current.root)
        for entry in answer["themes"]:
            theme, content = entry["theme"], project.redact(entry["content"])
            old = business.sections(theme).get(repo, "")
            if not full and len(content) < len(old) / 2:
                common.log(f"{business.name}/{theme}: light review tried to drop content, kept the old one")
                continue
            business.set_section(theme, repo, content)
        edits += answer["edits"]
        if session and answer.get("summary"):
            # One briefing per repository, replaced each session.
            common.write_text(business.dir / "sessions" / f"{common.slug(repo)}.md", project.redact(answer["summary"]))
    if edit:
        current.add_pending(rules.apply_automatic(current.root, edits, docs))
    after = project.documents(current.root)
    done = {"hashes": {n: common.sha(t) for n, t in after.items()}}
    if full:
        done.update(last_full=time.time(), last_full_commit=project.git(current.root, "rev-parse", "HEAD"))
    current.save(**done)


AUDIT = """Audit this project's documentation before it is organized. Use Read, Grep and Glob to check claims
against the code. Report, in markdown, what is outdated, duplicated, contradictory or missing, with the last
update date of each item (given below). Change nothing. List each concrete fix in "edits": "old" copied
exactly from the file, "new" its replacement; kind "delete" removes the whole file."""


def audit(current: Project) -> str:
    docs = project.documents(current.root)
    dates = {n: project.git(current.root, "log", "-1", "--format=%as", "--", n) or "uncommitted" for n in docs}
    history = project.git(current.root, "log", "-60", "--format=%as %s")
    answer = None
    reports, edits = [], []
    for batch in _batches(docs):
        prompt = "\n\n".join([
            AUDIT,
            _data("last update dates", json.dumps(dates, indent=1)),
            _data("recent git history", history),
            *(_data(name, text) for name, text in batch.items()),
        ])
        answer = reviewer.ask_claude(prompt, reviewer.AUDIT_SCHEMA, reviewer.FULL, current.root, "Read,Grep,Glob")
        reports.append(answer["report"])
        edits += [e for e in answer["edits"] if e["file"] in docs]
    report = "\n\n".join(reports) or "No documents found."
    current.set_pending(edits)
    common.write_text(current.business.dir / "pending" / f"{common.slug(current.repo)}-audit.md", report)
    return report


def decide(current: Project, apply: str = "", discard: str = "") -> list:
    """Apply or discard pending items by id ("1,3" or "all"). Returns those that failed."""
    items = current.pending()

    def pick(spec):
        wanted = {s.strip() for s in spec.split(",") if s.strip()}
        return [i for i in items if "all" in wanted or str(i["id"]) in wanted]

    chosen, dropped = pick(apply), pick(discard)
    failed = rules.apply_approved(current.root, chosen)
    done = {i["id"] for i in chosen + dropped}
    current.set_pending([i for i in items if i["id"] not in done])
    return failed
