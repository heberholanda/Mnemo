import json
import unittest

from support import MnemoTest
from mnemo_lib import curate, reviewer


def themes(content):
    return {"themes": [{"theme": "decisions", "content": content}], "edits": []}


class CurateTest(MnemoTest):
    def project(self):
        current = curate.Project(self.make_repo())
        current.save(bootstrapped=True)
        return current

    def test_light_review_uses_haiku_isolated_and_only_changes(self):
        current = self.project()
        self.answer(themes("- [2026-01-01 · active · shop] use SQLite"))
        curate.review(current, full=False)
        curate.review(current, full=False)
        [call] = self.calls()
        self.assertEqual((call["model"], call["safe"], call["child"]), ("haiku", True, "1"))
        self.assertIn("# Shop", call["prompt"])
        self.assertEqual(len(current.business.queue()), 1)

    def test_light_review_cannot_wipe_a_section(self):
        current = self.project()
        current.business.set_section("decisions", "shop", "- a long established fact about the business")
        self.answer(themes(""))
        curate.review(current, full=False)
        self.assertIn("established", current.business.sections("decisions")["shop"])

    def test_session_is_summarized_when_there_is_no_handoff(self):
        current = self.project()
        curate.review(current, full=False)
        transcript = self.tmp / "t.jsonl"
        said = [{"type": "user", "message": {"content": "We will charge monthly. " * 100}},
                {"type": "assistant", "message": {"content": [{"type": "tool_use", "input": "SECRET"}]}}]
        transcript.write_text("\n".join(json.dumps(line) for line in said), encoding="utf-8")
        self.answer({**themes("- monthly billing"), "summary": "Billing decided."})
        curate.review(current, False, str(transcript))
        prompt = self.calls()[-1]["prompt"]
        self.assertIn("charge monthly", prompt)
        self.assertNotIn("SECRET", prompt)
        self.assertEqual((current.business.dir / "sessions" / "shop.md").read_text(), "Billing decided.")

    def test_failed_review_is_retried(self):
        current = self.project()
        self.answer(themes("x"), fail=True)
        with self.assertRaises(reviewer.ReviewError):
            curate.review(current, full=False)
        self.assertTrue(current.changes()[1])

    def test_approved_items_are_applied_at_once(self):
        current = self.project()
        current.add_pending([{"file": "README.md", "kind": "rewrite", "old": "# Shop", "new": "# Store", "reason": "r"}])
        self.assertEqual(curate.decide(current, apply="all"), [])
        self.assertIn("# Store", (current.root / "README.md").read_text(encoding="utf-8"))
        self.assertEqual(current.pending(), [])
        self.assertEqual(self.git(current.root, "status", "--porcelain").strip(), "")


if __name__ == "__main__":
    unittest.main()
