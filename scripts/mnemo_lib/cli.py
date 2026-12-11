"""Commands the user runs on purpose, through the skills. These may block."""
import os

from . import common, curate, notebook, project, reviewer, sync, worker


def _report_sync(results) -> int:
    code = 0
    for name, result in results:
        if result["sent"]:
            print(f"{name}: sent {', '.join(result['sent'])}")
        if result["failed"]:
            code = 1
            print(f"{name}: FAILED, kept in the queue: {', '.join(result['failed'])} (see mnemo.log)")
    return code


def _show_pending(current: curate.Project) -> None:
    items = current.pending()
    if not items:
        print("Nothing awaits approval.")
    for item in items:
        print(f"\n[{item['id']}] {item['kind']} {item['file']}: {item['reason']}")
        for label, text in (("-", item["old"]), ("+", item["new"])):
            print("\n".join(f"  {label} {line}" for line in text.splitlines()))


def _curate(current: curate.Project, everything: bool, edit: bool = True) -> int:
    roots = [current.root]
    if everything:
        registry = common.read_json(current.registry, {})
        roots = [r for r, data in registry.items() if data.get("bootstrapped") and os.path.isdir(r)]
    elif not current.bootstrapped:
        print("This project is not set up yet: run /mnemo:bootstrap first.")
        return 1
    code = 0
    for root in roots:
        error = worker.process(curate.Project(root), force_full=True, edit=edit)
        print(f"{root}: {'review failed: ' + error if error else 'reviewed'}")
        code = code or int(bool(error))
    return _report_sync(worker.drain_all()) or code


def _ask(current: curate.Project, question: str) -> int:
    business = current.business
    notebook_id = business.state()["notebook_id"]
    if not notebook_id:
        print(f"No notebook yet for {business.name}.")
        return 1
    answer = notebook.ask(notebook_id, question)
    print(answer.get("answer", ""))
    references = answer.get("references") or []
    if references:
        titles = {s["id"]: s.get("title") for s in notebook.call("source", "list", "-n", notebook_id)["sources"]}
        print("\nSources:")
        for ref in references:
            quote = " ".join((ref.get("cited_text") or "").split())[:160]
            print(f"[{ref.get('citation_number')}] {titles.get(ref.get('source_id'), ref.get('source_id'))} {quote}")
    return 0


def _config(current: curate.Project, key: str, value: str) -> int:
    path = common.home() / "config.json"
    stored = common.read_json(path, {})
    if key and value is not None:
        if key == "business":
            stored.setdefault("repos", {})[current.repo] = value
        else:
            stored[key] = int(value)
        common.write_json(path, stored)
    settings = common.config()
    print(f"business: {current.business.name} (repository {current.repo})")
    print(f"pr_threshold: {settings['pr_threshold']}\nfull_review_days: {settings['full_review_days']}\nfile: {path}")
    return 0


def run(args) -> int:
    current = curate.Project(project.find_root(os.getcwd()))
    try:
        if args.command == "curate":
            return _curate(current, args.all)
        if args.command == "review":
            if args.apply or args.discard:
                for item in curate.decide(current, args.apply, args.discard):
                    print(f"Could not apply, the file changed: [{item['id']}] {item['file']}")
            _show_pending(current)
        elif args.command == "bootstrap" and args.step == "audit":
            print(curate.audit(current))
            print("\n--- Proposed changes (nothing has been modified) ---")
            _show_pending(current)
        elif args.command == "bootstrap":
            current.save(bootstrapped=True, last_full=0)
            # The user already decided on the audit: consolidate without touching the documents.
            return _curate(current, False, edit=False)
        elif args.command == "ask":
            return _ask(current, " ".join(args.question))
        elif args.command == "config":
            return _config(current, args.key, args.value)
        else:
            business = current.business
            print(f"business: {business.name}\nbootstrapped: {current.bootstrapped}")
            print(f"awaiting approval: {len(current.pending())}")
            for item in business.queue():
                print(f"queued: {item['theme']} (attempts {item['attempts']}) {item['last_error'] or ''}")
        return 0
    except (reviewer.ReviewError, notebook.NotebookError) as error:
        print(f"Mnemo: {error}")
        return 1
