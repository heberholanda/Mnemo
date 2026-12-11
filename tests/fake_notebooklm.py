"""Stand-in for the notebooklm CLI. State in FAKE_NLM; FAKE_NLM_FAIL names a failing command."""
import json
import os
import sys
from pathlib import Path

args = [a for a in sys.argv[1:] if a != "--json"]
store = Path(os.environ["FAKE_NLM"])
data = json.loads(store.read_text()) if store.exists() else {"notebooks": {}, "next": 0}
command = " ".join(args[:2]) if args[0] in ("source", "auth") else args[0]
if os.environ.get("FAKE_NLM_FAIL") in (command, "all"):
    print(json.dumps({"error": True, "message": "simulated outage"}))
    sys.exit(1)


def option(name):
    return args[args.index(name) + 1]


def new_id():
    data["next"] += 1
    return f"id{data['next']}"


out = {}
if command == "list":
    out = {"notebooks": [{"id": i, "title": n["title"]} for i, n in data["notebooks"].items()]}
elif command == "auth check":
    if os.environ.get("FAKE_NLM_SIGNED_OUT"):
        print(json.dumps({"status": "error", "details": {"error": "Storage file not found"}}))
        sys.exit(1)
elif command == "login":
    Path(os.environ["FAKE_NLM"]).with_suffix(".login").write_text(" ".join(args))
    sys.exit(0)
elif command == "create":
    ident = new_id()
    data["notebooks"][ident] = {"title": args[1], "sources": {}}
    out = {"notebook": {"id": ident}}
elif command == "source add":
    ident = new_id()
    text = Path(args[2]).read_text(encoding="utf-8")
    data["notebooks"][option("-n")]["sources"][ident] = {"title": option("--title"), "text": text}
    out = {"source": {"id": ident}}
elif command == "source list":
    out = {"sources": [{"id": i, "title": s["title"]} for i, s in data["notebooks"][option("-n")]["sources"].items()]}
elif command == "source delete":
    del data["notebooks"][option("-n")]["sources"][args[2]]
elif command == "ask":
    out = {"answer": f"about {args[1]} [1]", "references": [{"citation_number": 1, "source_id": next(iter(data["notebooks"][option("-n")]["sources"]), "")}]}
store.write_text(json.dumps(data))
print(json.dumps(out))
