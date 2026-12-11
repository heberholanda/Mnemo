"""Stand-in for `claude -p`: answers from FAKE_CLAUDE (a JSON file) and records each call."""
import json
import os
import sys
from pathlib import Path

store = Path(os.environ["FAKE_CLAUDE"])
data = json.loads(store.read_text(encoding="utf-8"))
if data.get("fail"):
    print(json.dumps({"is_error": True, "result": "not logged in"}))
    sys.exit(1)
prompt = sys.stdin.buffer.read().decode("utf-8")
data.setdefault("calls", []).append({"model": sys.argv[sys.argv.index("--model") + 1], "prompt": prompt,
                                     "safe": "--safe-mode" in sys.argv, "child": os.environ.get("MNEMO_CHILD")})
store.write_text(json.dumps(data), encoding="utf-8")
print(json.dumps({"is_error": False, "structured_output": data["answer"]}))
