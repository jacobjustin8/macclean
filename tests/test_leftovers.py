from __future__ import annotations
import os, plistlib, tempfile, unittest
from macclean.model import Env
from macclean import apps
from macclean.scanners import leftovers
from tests.helpers import FakePlatform, make_tree


def plist(bid, name):
    return plistlib.dumps({"CFBundleIdentifier": bid, "CFBundleName": name})


class LeftoverTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        home = os.path.join(self.root, "Users", "u")
        self.env = Env(home=home, root=self.root)
        make_tree(self.root, {"Applications": {"Foo.app": {"Contents": {
            "Info.plist": plist("com.Foo.App", "Foo"),
            "Library": {"LoginItems": {"FooHelper.app": {"Contents": {
                "Info.plist": plist("com.foo.helper", "FooHelper")}}}}}},
            "Utilities": {"Bar.app": {"Contents": {"Info.plist": plist("com.bar.tool", "Bar")}}},
            "Broken.app": {"Contents": {"Info.plist": b"not a plist"}}}})
        L = {
            "Application Support": {"com.foo.app": {"x": b"1"}, "Spotify": {"x": b"12"},
                                    "Foo": {"x": b"1"}, "CrashReporter": {"x": b"1"},
                                    "com.bar.tool": {"x": b"1"}},
            "Caches": {"com.foo.app.cache": {"x": b"1"}, "com.foo.helper": {"x": b"1"}},
            "Group Containers": {"ABCDE12345.com.foo.app": {"x": b"1"},
                                 "group.com.gone.app": {"x": b"123"}},
            "Preferences": {"com.gone.app.plist": b"pp", "com.apple.finder.plist": b"pp"},
            "Saved Application State": {"com.gone.app.savedState": {"x": b"1"}},
            "Containers": {},
        }
        make_tree(os.path.join(home, "Library"), L)
        self.index = apps.build_index(self.env)
        self.items = leftovers.scan(self.env, FakePlatform(), self.index, 0)
        self.by_name = {os.path.basename(i.path): i for i in self.items}

    def test_index_reads_nested_and_subfolder_apps(self):
        self.assertIn("com.foo.app", self.index.ids)
        self.assertIn("com.foo.helper", self.index.ids)
        self.assertIn("com.bar.tool", self.index.ids)
        self.assertIn("foo", self.index.names)

    def test_installed_case_different_not_flagged(self):
        self.assertNotIn("com.foo.app", self.by_name)

    def test_suffix_of_installed_not_flagged(self):
        self.assertNotIn("com.foo.app.cache", self.by_name)
        self.assertNotIn("com.foo.helper", self.by_name)

    def test_team_id_group_container_not_flagged(self):
        self.assertNotIn("ABCDE12345.com.foo.app", self.by_name)

    def test_gone_group_container_flagged(self):
        i = self.by_name["group.com.gone.app"]
        self.assertEqual(i.category, "leftovers")
        self.assertEqual(i.size, 3)

    def test_gone_plist_flagged_with_why(self):
        i = self.by_name["com.gone.app.plist"]
        self.assertEqual(i.category, "leftovers")
        self.assertIn("com.gone.app", i.why)
        self.assertIn("com.gone.app.savedState", self.by_name)

    def test_apple_not_flagged(self):
        self.assertNotIn("com.apple.finder.plist", self.by_name)

    def test_plain_name_low_confidence(self):
        self.assertEqual(self.by_name["Spotify"].category, "leftovers_low")
        self.assertNotIn("Foo", self.by_name)
        self.assertNotIn("CrashReporter", self.by_name)

    def test_all_flagged_need_review(self):
        self.assertTrue(self.items)
        self.assertTrue(all(i.review for i in self.items))

    def test_same_vendor_as_installed_app_is_low_confidence(self):
        # e.g. Microsoft AutoUpdate lives outside /Applications while Word is installed
        make_tree(self.env.h("Library", "Preferences"), {"com.foo.autoupdate2.plist": b"p"})
        items = leftovers.scan(self.env, FakePlatform(), self.index, 0)
        i = next(x for x in items if x.label == "com.foo.autoupdate2.plist")
        self.assertEqual(i.category, "leftovers_low")
        self.assertIn("same company", i.why)

    def test_normalize(self):
        self.assertEqual(apps.normalize_name("group.com.X.y"), "com.x.y")
        self.assertEqual(apps.normalize_name("ABCDE12345.com.x.y"), "com.x.y")
        self.assertEqual(apps.normalize_name("com.x.y.plist"), "com.x.y")
        self.assertIsNone(apps.normalize_name("Spotify"))
        self.assertIsNone(apps.normalize_name("com.x"))


if __name__ == "__main__":
    unittest.main()
