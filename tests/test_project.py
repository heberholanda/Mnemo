import unittest

from support import MnemoTest
from mnemo_lib import project


class ProjectTest(MnemoTest):
    def test_documents_skip_code_and_licenses_and_redact_secrets(self):
        token = "ghp_" + "a" * 30
        repo = self.make_repo(files={
            "docs/plan.md": f"use {token} and password = hunter2hunter2\n",
            "src/app.py": "print(1)\n",
            "LICENSE.md": "mit\n",
            "node_modules/x/readme.md": "x\n",
            "docs/handoffs/h.md": "briefing\n",
        })
        docs = project.documents(repo)
        self.assertEqual(list(docs), ["docs/plan.md"])
        self.assertNotIn(token, docs["docs/plan.md"])
        self.assertNotIn("hunter2", docs["docs/plan.md"])
        self.assertEqual(project.latest_handoff(repo), "briefing\n")

    def test_only_project_memories_are_collected(self):
        repo = self.make_repo()
        memory = project.memory_dir(repo)
        memory.mkdir(parents=True)
        (memory / "a.md").write_text("---\ntype: project\n---\nfact\n", encoding="utf-8")
        (memory / "b.md").write_text("---\ntype: user\n---\nprivate\n", encoding="utf-8")
        names = [n for n in project.documents(repo) if n.startswith("memory/")]
        self.assertEqual(names, ["memory/a.md"])

    def test_counts_merged_pull_requests(self):
        repo = self.make_repo()
        start = project.git(repo, "rev-parse", "HEAD")
        self.commit(repo, {"a.md": "a"}, "feat: a (#1)")
        self.commit(repo, {"b.md": "b"}, "Merge pull request #2 from x/y")
        self.commit(repo, {"c.md": "c"}, "chore: no pr")
        self.assertEqual(project.merged_prs_since(repo, start), 2)


if __name__ == "__main__":
    unittest.main()
