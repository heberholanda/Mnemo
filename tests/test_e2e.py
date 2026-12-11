"""Bootstrap, a closed PR, sync, a simulated outage and the retry, through the real entry point."""
import json
import os
import shutil
import subprocess
import sys
import time
import unittest

from support import ROOT, MnemoTest
from mnemo_lib import common
from mnemo_lib.store import Business

ENTRY = str(ROOT / "scripts" / "mnemo.py")


@unittest.skipUnless(shutil.which("uv"), "uv is required, as it is by the plugin")
class EndToEndTest(MnemoTest):
    def mnemo(self, *args, stdin=""):
        done = subprocess.run([sys.executable, ENTRY, *args], cwd=self.repo, input=stdin,
                              capture_output=True, encoding="utf-8", timeout=120)
        return done.returncode, done.stdout + done.stderr

    def hook(self, event, **payload):
        """Run a hook exactly as hooks.json declares it, `uv run` included."""
        declared = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
        name = {"session-start": "SessionStart", "session-end": "SessionEnd", "post-tool": "PostToolUse"}[event]
        entry = declared[name][0]["hooks"][0]
        args = [a.replace("${CLAUDE_PLUGIN_ROOT}", str(ROOT)) for a in entry["args"]]
        done = subprocess.run([shutil.which(entry["command"]), *args], cwd=self.repo, capture_output=True,
                              input=json.dumps({"cwd": str(self.repo), **payload}), encoding="utf-8", timeout=120)
        return done.returncode, done.stdout + done.stderr

    def wait_for(self, check, message):
        for _ in range(300):
            if check() and not (common.home() / "worker.lock").exists():
                return
            time.sleep(0.1)
        self.fail(f"{message}\n{common.read_text(common.home() / 'mnemo.log')}")

    def uploaded(self):
        try:
            return "".join(text for _, text in self.notebooks().get("Mnemo · shop", []))
        except (OSError, ValueError):
            return ""

    def decide_on(self, fact):
        self.answer({"themes": [{"theme": "decisions", "content": f"- [2026-01-01 · active · shop] {fact}"}], "edits": []})

    def test_full_cycle(self):
        self.repo = self.make_repo(files={"docs/decisions.md": "We use SQLite.\n"})

        _, out = self.hook("session-start")
        self.assertIn("/mnemo:bootstrap", out)
        self.assertEqual(self.hook("session-start")[1], "", "the hint is shown once")

        self.decide_on("use SQLite")
        self.answer({"report": "stale: none", "edits": [], **json.loads((self.tmp / "claude.json").read_text())["answer"]})
        code, out = self.mnemo("bootstrap", "audit")
        self.assertEqual(code, 0, out)
        self.assertIn("stale: none", out)
        self.assertFalse((self.tmp / "nlm.json").exists(), "nothing is sent before approval")
        self.answer({"themes": [{"theme": "decisions", "content": "- [2026-01-01 · active · shop] use SQLite"}],
                     "edits": [{"file": "docs/decisions.md", "kind": "status", "old": "We use SQLite.",
                                "new": "We use SQLite. (noted)", "reason": "r"}]})
        code, out = self.mnemo("bootstrap", "finish")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.git(self.repo, "log", "--pretty=%s").strip(), "initial", "nothing edited unapproved")
        self.assertIn("use SQLite", self.uploaded())

        # A pull request is closed while NotebookLM is down.
        self.commit(self.repo, {"docs/decisions.md": "We use Postgres.\n"}, "feat: switch database (#7)")
        self.decide_on("use Postgres")
        os.environ["FAKE_NLM_FAIL"] = "source add"
        self.hook("post-tool", tool_input={"command": "gh pr merge 7 --squash"})
        shop = Business("shop")
        self.wait_for(lambda: any(i["attempts"] for i in shop.queue()), "the item should fail and stay queued")
        self.assertNotIn("Postgres", self.uploaded())
        self.hook("session-end")
        self.wait_for(lambda: shop.queue()[0]["attempts"] >= 2, "retried silently at session end")

        _, out = self.hook("session-start")
        self.assertIn("sync still failing, 1 item(s) pending", out)
        self.wait_for(lambda: shop.queue()[0]["attempts"] >= 3, "session start retries too")

        os.environ["FAKE_NLM_FAIL"] = ""
        self.hook("session-end")
        self.wait_for(lambda: not shop.queue() and "Postgres" in self.uploaded(), "resent from the queue")
        self.assertNotIn("SQLite", self.uploaded())

        code, out = self.mnemo("ask", "which database?")
        self.assertEqual(code, 0, out)
        self.assertIn("[1] decisions", out)

    def test_hooks_do_nothing_inside_a_review(self):
        self.repo = self.make_repo()
        self.setenv("MNEMO_CHILD", "1")
        self.assertEqual(self.hook("session-start"), (0, ""))


if __name__ == "__main__":
    unittest.main()
