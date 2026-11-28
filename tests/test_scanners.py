from __future__ import annotations
import os, plistlib, tempfile, unittest
from macclean.model import Env
from macclean.apps import AppIndex
from macclean import fsutil
from macclean.scanners import caches, logs, downloads, screenshots, installers, backups, developer
from tests.helpers import FakePlatform, make_tree, set_age

NOW = 1_800_000_000.0
IS_ROOT = hasattr(os, "geteuid") and os.geteuid() == 0


class Base(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.home = os.path.join(self.root, "Users", "u")
        os.makedirs(self.home)
        self.env = Env(home=self.home, root=self.root)
        self.pf = FakePlatform()
        self.idx = AppIndex()

    def names(self, items):
        return sorted(os.path.basename(i.path) for i in items)


class CachesLogsTest(Base):
    def test_caches_lists_entries_except_homebrew(self):
        make_tree(self.home, {"Library": {"Caches": {"com.a.b": {"x": b"12"}, "Homebrew": {"x": b"1"}}}})
        items = caches.scan(self.env, self.pf, self.idx, NOW)
        self.assertEqual(self.names(items), ["com.a.b"])
        self.assertEqual(items[0].size, 2)
        self.assertEqual(items[0].category, "caches")

    def test_running_app_cache_blocked(self):
        make_tree(self.home, {"Library": {"Caches": {"com.run.app": {"x": b"1"}}}})
        self.pf.running = {"com.run.app"}
        items = caches.scan(self.env, self.pf, self.idx, NOW)
        self.assertIn("blocked", items[0].extra)

    def test_logs_skip_own_folder(self):
        make_tree(self.home, {"Library": {"Logs": {"a.log": b"1", "macclean": {"x": b"1"}}}})
        self.assertEqual(self.names(logs.scan(self.env, self.pf, self.idx, NOW)), ["a.log"])

    @unittest.skipIf(IS_ROOT, "root ignores permissions")
    def test_unreadable_subfolder_does_not_raise(self):
        make_tree(self.home, {"Library": {"Caches": {"locked": {"x": b"1"}}}})
        p = os.path.join(self.home, "Library", "Caches", "locked")
        os.chmod(p, 0)
        try:
            items = caches.scan(self.env, self.pf, self.idx, NOW)
            self.assertEqual(self.names(items), ["locked"])
        finally:
            os.chmod(p, 0o755)


class DownloadsTest(Base):
    def test_old_found_new_not(self):
        make_tree(self.home, {"Downloads": {"old.zip": b"1", "new.zip": b"2"}})
        set_age(self.home + "/Downloads/old.zip", 100, NOW)
        set_age(self.home + "/Downloads/new.zip", 10, NOW)
        self.assertEqual(self.names(downloads.scan(self.env, self.pf, self.idx, NOW)), ["old.zip"])

    def test_date_added_wins(self):
        make_tree(self.home, {"Downloads": {"a.zip": b"1"}})
        p = self.home + "/Downloads/a.zip"
        set_age(p, 400, NOW)
        self.pf.added[p] = NOW - 5 * 86400  # added recently
        self.assertEqual(downloads.scan(self.env, self.pf, self.idx, NOW), [])


class ScreenshotsTest(Base):
    def test_fallback_by_name(self):
        make_tree(self.home, {"Desktop": {"Screenshot 2024-01-01.png": b"1", "notes.png": b"1",
                                          "Screen Recording 1.mov": b"1", "Screenshot new.png": b"1"}})
        for n in ("Screenshot 2024-01-01.png", "notes.png", "Screen Recording 1.mov"):
            set_age(self.home + "/Desktop/" + n, 40, NOW)
        set_age(self.home + "/Desktop/Screenshot new.png", 3, NOW)
        got = self.names(screenshots.scan(self.env, self.pf, self.idx, NOW))
        self.assertEqual(got, ["Screen Recording 1.mov", "Screenshot 2024-01-01.png"])

    def test_metadata_list_used_and_outside_home_skipped(self):
        make_tree(self.home, {"Pics": {"cap.png": b"1"}})
        set_age(self.home + "/Pics/cap.png", 60, NOW)
        self.pf.screenshots = [self.home + "/Pics/cap.png", "/etc/hosts"]
        self.assertEqual(self.names(screenshots.scan(self.env, self.pf, self.idx, NOW)), ["cap.png"])


class InstallersBackupsTest(Base):
    def test_installer_detected_non_apple_ignored(self):
        make_tree(self.root, {"Applications": {
            "Install macOS Sonoma.app": {"Contents": {"Info.plist": plistlib.dumps(
                {"CFBundleIdentifier": "com.apple.InstallAssistant.Sonoma", "CFBundleDisplayName": "Install macOS Sonoma"})}},
            "Install macOS Fake.app": {"Contents": {"Info.plist": plistlib.dumps({"CFBundleIdentifier": "com.evil.x"})}}}})
        items = installers.scan(self.env, self.pf, self.idx, NOW)
        self.assertEqual([i.label for i in items], ["Install macOS Sonoma"])

    def test_backup_label(self):
        info = plistlib.dumps({"Device Name": "Justin's iPhone",
                               "Last Backup Date": __import__("datetime").datetime(2025, 3, 4)})
        make_tree(self.home, {"Library": {"Application Support": {"MobileSync": {"Backup": {
            "abc123": {"Info.plist": info, "data": b"xxxx"}}}}}})
        items = backups.scan(self.env, self.pf, self.idx, NOW)
        self.assertEqual(items[0].label, "Justin's iPhone — 2025-03-04")
        self.assertTrue(items[0].review)


class DeveloperTest(Base):
    def test_folders_and_archive_review(self):
        make_tree(self.home, {"Library": {"Developer": {"Xcode": {"DerivedData": {"a": b"1"},
                                                                  "Archives": {"b": b"1"}}},
                                          "Caches": {"Homebrew": {"c": b"1"}}},
                              ".npm": {"_cacache": {"d": b"1"}}})
        items = {os.path.basename(i.path): i for i in developer.scan(self.env, self.pf, self.idx, NOW)
                 if i.category == "developer"}
        self.assertEqual(sorted(items), ["Archives", "DerivedData", "Homebrew", "_cacache"])
        self.assertTrue(items["Archives"].review)
        self.assertFalse(items["DerivedData"].review)

    def test_devcommands_only_when_tool_present(self):
        self.assertEqual([i for i in developer.scan(self.env, self.pf, self.idx, NOW)
                          if i.category == "devcommands"], [])
        self.pf.commands[("docker", "system", "df")] = "Images 5GB reclaimable"
        cmds = [i for i in developer.scan(self.env, self.pf, self.idx, NOW) if i.category == "devcommands"]
        self.assertEqual([c.extra["command"] for c in cmds], ["docker system prune"])
        self.assertEqual(cmds[0].path, "")


class FdaTest(Base):
    def test_no_protected_folders_means_ok(self):
        self.assertTrue(fsutil.fda_ok(self.env))

    @unittest.skipIf(IS_ROOT, "root ignores permissions")
    def test_locked_mail_means_not_ok(self):
        p = os.path.join(self.home, "Library", "Mail")
        os.makedirs(p)
        os.chmod(p, 0)
        try:
            self.assertFalse(fsutil.fda_ok(self.env))
        finally:
            os.chmod(p, 0o755)


if __name__ == "__main__":
    unittest.main()
