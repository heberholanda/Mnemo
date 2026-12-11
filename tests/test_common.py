import unittest

from support import MnemoTest
from mnemo_lib import common


class CommonTest(MnemoTest):
    def test_lock_is_exclusive_and_released(self):
        with common.lock("worker") as first:
            with common.lock("worker") as second:
                self.assertEqual((first, second), (True, False))
        with common.lock("worker") as third:
            self.assertTrue(third)

    def test_config_keeps_defaults_for_missing_keys(self):
        common.write_json(common.home() / "config.json", {"pr_threshold": 3})
        self.assertEqual(common.config()["pr_threshold"], 3)
        self.assertEqual(common.config()["full_review_days"], 7)


if __name__ == "__main__":
    unittest.main()
