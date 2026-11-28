from __future__ import annotations
import os, plistlib, tempfile, unittest
from macclean.model import Env
from macclean import apps
from macclean.appdata import find_app_data
from tests.helpers import make_tree


class AppDataTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.home = os.path.join(self.root, "Users", "u")
        self.env = Env(home=self.home, root=self.root)
        make_tree(self.root, {"Applications": {
            "Shared.app": {"Contents": {"Info.plist": plistlib.dumps(
                {"CFBundleIdentifier": "com.bohemian.sketch.shared", "CFBundleName": "Studio"})}}}})
        make_tree(os.path.join(self.home, "Library"), {
            "Preferences": {"com.bohemian.sketch.plist": b"pp", "com.other.app.plist": b"p"},
            "Caches": {"com.bohemian.sketch": {"c": b"123"}},
            "Group Containers": {"group.com.bohemian.sketch": {"x": b"1"}},
            "Containers": {"com.bohemian.sketch.helper": {"x": b"1"},
                           "com.bohemian.sketch.shared": {"x": b"1"}},
            "Application Support": {"Sketch": {"x": b"12345"}, "Studio": {"x": b"1"}},
        })
        index = apps.build_index(self.env)  # built after Sketch was removed
        self.items = {os.path.basename(i.path): i for i in
                      find_app_data(self.env, "com.bohemian.sketch", "Sketch", index)}

    def test_id_matches_found_and_preselected(self):
        for n in ("com.bohemian.sketch.plist", "com.bohemian.sketch", "group.com.bohemian.sketch",
                  "com.bohemian.sketch.helper"):
            self.assertIn(n, self.items)
            self.assertTrue(self.items[n].extra["preselect"])
            self.assertEqual(self.items[n].category, "leftovers")
            self.assertEqual(self.items[n].extra["for_app"], "Sketch")

    def test_unrelated_not_found(self):
        self.assertNotIn("com.other.app.plist", self.items)

    def test_still_installed_id_not_offered(self):
        self.assertNotIn("com.bohemian.sketch.shared", self.items)

    def test_name_only_match_unpreselected(self):
        i = self.items["Sketch"]
        self.assertEqual(i.category, "leftovers_low")
        self.assertFalse(i.extra["preselect"])
        self.assertEqual(i.why, "matched by name only")

    def test_name_of_other_installed_app_not_offered(self):
        items = find_app_data(self.env, "com.x.studio2", "Studio", apps.build_index(self.env))
        self.assertEqual(items, [])


if __name__ == "__main__":
    unittest.main()
