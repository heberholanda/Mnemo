import unittest

from support import MnemoTest
from mnemo_lib import project, rules


def edit(kind, old, new, file="docs/a.md"):
    return {"file": file, "kind": kind, "old": old, "new": new, "reason": "r"}


LINE = "- We deploy the API on Fridays only.\n"


class RulesTest(MnemoTest):
    def repo(self):
        return self.make_repo(files={"docs/a.md": f"Updated 2026-01-01\n{LINE}- Use SQLite\n", "docs/b.md": LINE})

    def test_rewriting_or_deleting_needs_approval(self):
        docs = project.documents(self.repo())
        self.assertFalse(rules.automatic(edit("rewrite", "- Use SQLite", "- Use Postgres"), docs))
        self.assertFalse(rules.automatic(edit("status", "- Use SQLite", "- Use Postgres"), docs))
        self.assertFalse(rules.automatic(edit("status", "- Use SQLite", "- Use SQLite (please add a date)"), docs))
        self.assertTrue(rules.automatic(edit("status", "- Use SQLite", "- Use SQLite (superseded by 2026-02-01)"), docs))
        self.assertFalse(rules.automatic(edit("date", "- Use SQLite", ""), docs))
        self.assertFalse(rules.automatic(edit("duplicate", "- Use SQLite", ""), docs))
        self.assertFalse(rules.automatic(edit("delete", "", ""), docs))

    def test_allowed_fixes_are_committed_alone(self):
        repo = self.repo()
        (repo / "wip.txt").write_text("mine", encoding="utf-8")
        waiting = rules.apply_automatic(repo, [
            edit("date", "2026-01-01", "2026-02-01"),
            edit("duplicate", LINE, ""),
            edit("rewrite", "- Use SQLite", "- Use Postgres"),
        ], project.documents(repo))
        self.assertEqual([e["kind"] for e in waiting], ["rewrite"])
        self.assertEqual(self.git(repo, "log", "-1", "--pretty=%s").strip(), rules.COMMIT_MESSAGE)
        self.assertEqual(self.git(repo, "show", "--name-only", "--pretty=", "HEAD").split(), ["docs/a.md"])
        self.assertEqual(self.git(repo, "status", "--porcelain").strip(), "?? wip.txt")

    def test_files_with_pending_changes_are_not_touched(self):
        repo = self.repo()
        (repo / "docs/a.md").write_text("Updated 2026-01-01\nwork in progress\n", encoding="utf-8")
        waiting = rules.apply_automatic(repo, [edit("date", "2026-01-01", "2026-02-01")], project.documents(repo))
        self.assertEqual(len(waiting), 1)
        self.assertIn("2026-01-01", (repo / "docs/a.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
