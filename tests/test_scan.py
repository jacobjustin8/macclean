from __future__ import annotations
import os, tempfile, types, unittest
from macclean.model import Env, Item
from macclean.scan import Scan, category_roots
from tests.helpers import FakePlatform, make_tree, set_age

NOW = 1_800_000_000.0


def fake_scanner(items=None, boom=False):
    def scan(env, platform, index, now):
        if boom:
            raise RuntimeError("kaput")
        return list(items(env) if callable(items) else items or [])
    return types.SimpleNamespace(scan=scan, __name__="fake")


class ScanTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.home = os.path.join(self.root, "Users", "u")
        os.makedirs(self.home)
        self.env = Env(home=self.home, root=self.root)

    def run_scan(self, **kw):
        s = Scan(self.env, FakePlatform(), now=NOW, **kw)
        s.run()
        return s

    def cat(self, res, key):
        return next(c for c in res["categories"] if c["key"] == key)

    def test_homebrew_counted_once(self):
        make_tree(self.home, {"Library": {"Caches": {"Homebrew": {"x": b"1" * 10}, "SomeCache": {"x": b"1"}}}})
        res = self.run_scan().results()
        self.assertEqual(self.cat(res, "developer")["count"], 1)
        self.assertEqual(self.cat(res, "caches")["count"], 1)

    def test_cache_of_removed_app_shows_as_leftover(self):
        make_tree(self.home, {"Library": {"Caches": {"com.gone.app": {"x": b"1"}}}})
        res = self.run_scan().results()
        self.assertEqual(self.cat(res, "leftovers")["count"], 1)
        self.assertEqual(self.cat(res, "caches")["count"], 0)

    def test_screenshot_in_downloads_only_in_screenshots(self):
        make_tree(self.home, {"Downloads": {"Screenshot 1.png": b"1"}})
        set_age(self.home + "/Downloads/Screenshot 1.png", 200, NOW)
        pf = FakePlatform()
        pf.shot_dir = self.home + "/Downloads"
        s = Scan(self.env, pf, now=NOW)
        s.run()
        res = s.results()
        self.assertEqual(self.cat(res, "screenshots")["count"], 1)
        self.assertEqual(self.cat(res, "downloads")["count"], 0)

    def test_failing_scanner_reports_error_and_others_run(self):
        good = Item("logs", self.home + "/Library/Logs/a.log", 5, None, "a.log")
        s = self.run_scan(scanners=[fake_scanner(boom=True), fake_scanner([good])])
        res = s.results()
        self.assertEqual(s.progress["state"], "done")
        self.assertEqual(self.cat(res, "logs")["count"], 1)
        self.assertTrue(any("error" in c for c in res["categories"]))

    def test_denylisted_item_dropped(self):
        bad = Item("logs", self.home + "/Library/Keychains/k", 5, None, "k")
        root = Item("downloads", self.home + "/Downloads", 5, None, "Downloads")
        s = self.run_scan(scanners=[fake_scanner([bad, root])])
        self.assertEqual(s.items, {})

    def test_size_excludes_keeper_and_blocked_and_ids_stable(self):
        a = Item("duplicates", self.home + "/Documents/a", 100, None, "a", keeper=True, group="g")
        b = Item("duplicates", self.home + "/Downloads/a", 100, None, "a", group="g")
        c = Item("caches", self.home + "/Library/Caches/c", 7, None, "c", extra={"blocked": "x"})
        s = self.run_scan(scanners=[fake_scanner([a, b, c])])
        res = s.results()
        self.assertEqual(self.cat(res, "duplicates")["size"], 100)
        self.assertEqual(self.cat(res, "caches")["size"], 0)
        self.assertEqual(len(b.id), 16)
        self.assertEqual(s.get([b.id, "nope"]), [b])

    def test_devcommand_gets_id(self):
        d = Item("devcommands", "", 0, None, "Docker", extra={"command": "docker system prune"})
        s = self.run_scan(scanners=[fake_scanner([d])])
        self.assertEqual(len(s.items), 1)

    def test_results_shape(self):
        res = self.run_scan(scanners=[]).results()
        self.assertIn("fda_ok", res)
        self.assertIn("finished_at", res)
        self.assertEqual([c["key"] for c in res["categories"]][0], "caches")

    def test_add_reuses_existing_and_drops_unsafe(self):
        a = Item("leftovers", self.home + "/Library/Preferences/a.plist", 5, None, "a.plist")
        s = self.run_scan(scanners=[fake_scanner([a])])
        again = Item("leftovers", self.home + "/Library/Preferences/a.plist", 5, None, "a.plist")
        bad = Item("leftovers", self.home + "/Library/Keychains/k", 5, None, "k")
        new = Item("leftovers", self.home + "/Library/Preferences/b.plist", 5, None, "b.plist")
        out = s.add([again, bad, new])
        self.assertIs(out[0], a)
        self.assertEqual(len(out), 2)
        self.assertEqual(len(s.items), 2)
        self.assertTrue(out[1].id)

    def test_category_roots_contains_downloads(self):
        self.assertIn(self.home + "/Downloads", category_roots(self.env))


if __name__ == "__main__":
    unittest.main()
