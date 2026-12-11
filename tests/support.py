"""Shared fixtures: an isolated MNEMO_HOME and throwaway git repositories."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))


class MnemoTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name).resolve()
        self.setenv("MNEMO_HOME", str(self.tmp / "home"))
        self.setenv("CLAUDE_CONFIG_DIR", str(self.tmp / "claude"))
        self.setenv("MNEMO_CHILD", "")
        self.setenv("FAKE_CLAUDE", str(self.tmp / "claude.json"))
        self.setenv("MNEMO_CLAUDE_CMD", json.dumps([sys.executable, str(ROOT / "tests" / "fake_claude.py")]))
        self.answer({"themes": [], "edits": []})
        self.setenv("FAKE_NLM", str(self.tmp / "nlm.json"))
        self.setenv("FAKE_NLM_FAIL", "")
        self.setenv("MNEMO_NOTEBOOKLM_CMD", json.dumps([sys.executable, str(ROOT / "tests" / "fake_notebooklm.py")]))

    def setenv(self, name, value):
        old = os.environ.get(name)
        os.environ[name] = value
        self.addCleanup(lambda: os.environ.pop(name) if old is None else os.environ.__setitem__(name, old))

    def git(self, repo, *args):
        return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout

    def make_repo(self, name="shop", files=None):
        repo = self.tmp / name
        repo.mkdir()
        self.git(repo, "init", "-q", "-b", "main")
        self.git(repo, "config", "user.email", "test@example.com")
        self.git(repo, "config", "user.name", "Test")
        self.git(repo, "config", "core.autocrlf", "false")
        self.commit(repo, files or {"README.md": "# Shop\n"}, "initial")
        return repo

    def commit(self, repo, files, message):
        for path, text in files.items():
            (repo / path).parent.mkdir(parents=True, exist_ok=True)
            (repo / path).write_text(text, encoding="utf-8", newline="\n")
        self.git(repo, "add", "-A")
        self.git(repo, "commit", "-qm", message)

    def notebooks(self):
        data = json.loads((self.tmp / "nlm.json").read_text())
        return {n["title"]: sorted((s["title"], s["text"]) for s in n["sources"].values())
                for n in data["notebooks"].values()}

    def answer(self, answer, fail=False):
        path = self.tmp / "claude.json"
        data = json.loads(path.read_text()) if path.exists() else {}
        path.write_text(json.dumps({**data, "answer": answer, "fail": fail}))

    def calls(self):
        return json.loads((self.tmp / "claude.json").read_text()).get("calls", [])
