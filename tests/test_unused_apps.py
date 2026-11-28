from __future__ import annotations
import os, plistlib, tempfile, unittest
from macclean.model import Env
from macclean.apps import AppIndex
from macclean.scanners import unused_apps
from tests.helpers import FakePlatform, make_tree, set_age

NOW = 1_800_000_000.0
DAY = 86400


def app(bid, name):
    return {"Contents": {"Info.plist": plistlib.dumps({"CFBundleIdentifier": bid, "CFBundleName": name}),
                         "MacOS": {"bin": b"x" * 1000}}}


class UnusedAppsTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.home = os.path.join(self.root, "Users", "u")
        os.makedirs(self.home)
        self.env = Env(home=self.home, root=self.root)
        A = self.root + "/Applications"
        make_tree(A, {"Old.app": app("com.x.Old", "Old"), "Recent.app": app("com.x.recent", "Recent"),
                      "Never.app": app("com.x.never", "Never"), "NewNever.app": app("com.x.newnever", "NewNever"),
                      "Running.app": app("com.x.running", "Running"),
                      "Install macOS Z.app": app("com.apple.InstallAssistant.Z", "Install"),
                      "Broken.app": {"Contents": {"Info.plist": b"garbage"}},
                      "Utilities": {"Tool.app": app("com.x.tool", "Tool")}})
        os.symlink("/tmp", A + "/Safari.app")
        make_tree(self.home, {"Applications": {"Mine.app": app("com.x.mine", "Mine")}})
        self.pf = FakePlatform()
        for n, d in [("Old", 200), ("Recent", 10), ("Running", 300)]:
            self.pf.used[A + f"/{n}.app"] = NOW - d * DAY
        self.pf.used[A + "/Utilities/Tool.app"] = NOW - 400 * DAY
        self.pf.used[self.home + "/Applications/Mine.app"] = NOW - 250 * DAY
        self.pf.added[A + "/Never.app"] = NOW - 400 * DAY
        self.pf.added[A + "/NewNever.app"] = NOW - 30 * DAY
        self.pf.running = {"com.x.running"}
        self.items = {os.path.basename(i.path): i for i in unused_apps.scan(self.env, self.pf, AppIndex(), NOW)}

    def test_old_app_listed_with_details(self):
        i = self.items["Old.app"]
        self.assertEqual(i.category, "unused_apps")
        self.assertTrue(i.review)
        self.assertGreaterEqual(i.size, 1000)
        self.assertEqual(i.extra["bundle_id"], "com.x.old")
        self.assertEqual(i.extra["app_name"], "Old")
        self.assertTrue(i.why.startswith("Last opened "))

    def test_recent_not_listed(self):
        self.assertNotIn("Recent.app", self.items)

    def test_never_opened_old_listed(self):
        self.assertEqual(self.items["Never.app"].why, "No record of being opened")
        self.assertIsNone(self.items["Never.app"].date)

    def test_never_opened_new_not_listed(self):
        self.assertNotIn("NewNever.app", self.items)

    def test_running_skipped(self):
        self.assertNotIn("Running.app", self.items)

    def test_installer_symlink_and_broken_skipped(self):
        for n in ("Install macOS Z.app", "Safari.app", "Broken.app"):
            self.assertNotIn(n, self.items)

    def test_subfolder_and_home_apps_found(self):
        self.assertIn("Tool.app", self.items)
        self.assertIn("Mine.app", self.items)


if __name__ == "__main__":
    unittest.main()
