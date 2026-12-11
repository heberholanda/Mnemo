import os
import unittest

from support import MnemoTest
from mnemo_lib import sync
from mnemo_lib.store import Business, all_businesses


class SyncTest(MnemoTest):
    def test_one_source_per_theme_replaced_on_change(self):
        shop = Business("Shop")
        shop.set_section("decisions", "web", "- use SQLite")
        shop.set_section("decisions", "api", "- use REST")
        self.assertEqual(len(shop.queue()), 1, "changes to one theme merge into one item")
        self.assertEqual(sync.drain(shop)["sent"], ["decisions"])
        shop.set_section("decisions", "web", "- use Postgres")
        sync.drain(shop)
        [(title, text)] = self.notebooks()["Mnemo · Shop"]
        self.assertEqual(title, "decisions")
        self.assertIn("Postgres", text)
        self.assertIn("use REST", text)
        self.assertNotIn("SQLite", text)
        self.assertEqual(shop.queue(), [])

    def test_background_sync_keeps_the_business_name(self):
        Business("Snipe X").set_section("product", "web", "- a")
        [found] = all_businesses()
        sync.drain(found)
        self.assertIn("Mnemo · Snipe X", self.notebooks())

    def test_unchanged_content_is_not_queued(self):
        shop = Business("Shop")
        shop.set_section("product", "web", "- a")
        sync.drain(shop)
        shop.set_section("product", "web", "- a")
        self.assertEqual(shop.queue(), [])

    def test_failure_stays_queued_and_is_resent(self):
        shop = Business("Shop")
        shop.set_section("product", "web", "- a")
        for broken in ("all", "source add", "source wait"):
            os.environ["FAKE_NLM_FAIL"] = broken
            self.assertEqual(sync.drain(shop)["failed"], ["product"])
        self.assertEqual(shop.queue()[0]["attempts"], 3)
        self.assertIn("simulated outage", shop.queue()[0]["last_error"])
        os.environ["FAKE_NLM_FAIL"] = ""
        self.assertEqual(sync.drain(shop)["sent"], ["product"])
        self.assertEqual(len(self.notebooks()["Mnemo · Shop"]), 1, "no duplicate left behind")

    def test_sources_added_by_the_user_are_left_alone(self):
        shop = Business("Shop")
        shop.set_section("product", "web", "- a")
        sync.drain(shop)
        from mnemo_lib import notebook
        notebook.add_file(shop.state()["notebook_id"], "research", "mine")
        shop.set_section("product", "web", "")
        sync.drain(shop)
        self.assertEqual(self.notebooks()["Mnemo · Shop"], [("research", "mine")])


if __name__ == "__main__":
    unittest.main()
