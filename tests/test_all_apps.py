from __future__ import annotations
import os, plistlib, tempfile, unittest
from macclean.model import Env, CATEGORIES
from macclean.apps import AppIndex
from macclean.scanners import all_apps
from tests.helpers import FakePlatform, make_tree

NOW = 1_800_000_000.0
DAY = 86400


def app(bid, name, size=1000):
    return {"Contents": {"Info.plist": plistlib.dumps({"CFBundleIdentifier": bid, "CFBundleName": name}),
                         "MacOS": {"bin": b"x" * size}}}


class AllAppsTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.home = os.path.join(self.root, "Users", "u")
        os.makedirs(self.home)
        self.env = Env(home=self.home, root=self.root)
        make_tree(self.root, {
            "Applications": {"Old.app": app("com.x.old", "Old", 3000), "Recent.app": app("com.x.recent", "Recent"),
                             "Running.app": app("com.x.running", "Running"),
                             "Broken.app": {"Contents": {"Info.plist": b"garbage"}}},
            "System": {"Applications": {"Mail.app": app("com.apple.mail", "Mail", 500),
                                        "Utilities": {"Terminal.app": app("com.apple.Terminal", "Terminal")}},
                       "Cryptexes": {"Safari.app": app("com.apple.Safari", "Safari", 777)}}})
        os.symlink(self.root + "/System/Cryptexes/Safari.app", self.root + "/Applications/Safari.app")
        self.pf = FakePlatform()
        self.pf.used[self.root + "/Applications/Old.app"] = NOW - 400 * DAY
        self.pf.used[self.root + "/Applications/Recent.app"] = NOW - 2 * DAY
        self.pf.running = {"com.x.running"}
        self.items = {i.label: i for i in all_apps.scan(self.env, self.pf, AppIndex(), NOW)}

    def test_category_is_last(self):
        self.assertEqual(CATEGORIES[-1], ("all_apps", "All apps"))

    def test_regular_apps_listed_old_and_recent(self):
        self.assertIn("Old", self.items)
        self.assertIn("Recent", self.items)
        self.assertNotIn("blocked", self.items["Recent"].extra)
        self.assertTrue(self.items["Old"].review)
        self.assertGreaterEqual(self.items["Old"].size, 3000)
        self.assertTrue(self.items["Recent"].why.startswith("Last opened"))

    def test_system_apps_blocked(self):
        for n in ("Mail", "Terminal"):
            self.assertEqual(self.items[n].extra["blocked"], "Part of macOS")

    def test_symlinked_app_blocked_with_target_size(self):
        s = self.items["Safari"]
        self.assertEqual(s.extra["blocked"], "Part of macOS")
        self.assertGreaterEqual(s.size, 777)

    def test_running_app_blocked(self):
        self.assertEqual(self.items["Running"].extra["blocked"], "Quit the app to remove it")

    def test_broken_skipped(self):
        self.assertEqual(len(self.items), 6)


if __name__ == "__main__":
    unittest.main()
