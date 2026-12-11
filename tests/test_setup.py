import json
import os
import subprocess
import sys
import unittest

from support import ROOT, MnemoTest
from mnemo_lib import curate, hooks, notebook, sync
from mnemo_lib.store import Business


class SetupTest(MnemoTest):
    def mnemo(self, *args):
        self.setenv("MNEMO_NO_BROWSER", "1")
        done = subprocess.run([sys.executable, str(ROOT / "scripts" / "mnemo.py"), *args], cwd=self.repo,
                              capture_output=True, encoding="utf-8", timeout=60)
        return done.returncode, done.stdout + done.stderr

    def setUp(self):
        super().setUp()
        self.repo = self.make_repo("shop")

    def test_doctor_reports_sign_in_and_notebooks(self):
        notebook.ensure_notebook("Existing")
        code, out = self.mnemo("doctor")
        report = json.loads(out)
        self.assertEqual((code, report["signed_in"], report["project"]["business"]), (0, True, "shop"))
        self.assertEqual([n["title"] for n in report["notebooks"]], ["Existing"])
        self.assertIsNone(report["notebook"])

    def test_doctor_explains_a_missing_sign_in(self):
        self.setenv("FAKE_NLM_SIGNED_OUT", "1")
        report = json.loads(self.mnemo("doctor")[1])
        self.assertFalse(report["signed_in"])
        self.assertIn("Storage file not found", report["sign_in_problem"])
        self.assertEqual(report["notebooks"], [])

    def test_login_opens_the_chosen_browser(self):
        code, _ = self.mnemo("login", "--browser", "msedge")
        self.assertEqual(code, 0)
        self.assertEqual((self.tmp / "nlm.login").read_text(), "login --browser msedge")

    def test_existing_notebook_receives_everything(self):
        existing = notebook.ensure_notebook("Team notebook")
        shop = Business("shop")
        shop.set_section("product", "shop", "- a")
        sync.drain(shop)
        code, out = self.mnemo("config", "notebook", existing[:3])
        self.assertEqual(code, 0, out)
        self.assertIn("notebooklm.google.com/notebook/" + existing, out)
        self.assertEqual([i["theme"] for i in shop.queue()], ["product"])
        sync.drain(shop)
        self.assertEqual(self.notebooks()["Team notebook"][0][0], "product")
        self.assertEqual(self.mnemo("open")[1].strip(), notebook.url(existing))

    def test_unknown_notebook_is_refused(self):
        code, out = self.mnemo("config", "notebook", "nope")
        self.assertEqual(code, 1)
        self.assertIn("No single notebook", out)

    def test_expired_sign_in_tells_the_user_what_to_do(self):
        current = curate.Project(self.repo)
        current.save(bootstrapped=True)
        shop = Business("shop")
        shop.set_section("product", "shop", "- a")
        for _ in range(2):
            os.environ["FAKE_NLM_FAIL"] = "all"
            sync.drain(shop)
        item = shop.queue()[0]
        item["last_error"] = "Storage file not found: login required"
        shop.update_item(item)
        [line] = hooks.notices(current)
        self.assertIn("/mnemo:setup", line)


if __name__ == "__main__":
    unittest.main()
