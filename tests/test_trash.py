from __future__ import annotations
import json, os, subprocess, tempfile, unittest
from unittest import mock
from macclean.model import Env, Item
from macclean import trash, fsutil
from macclean.platform import MacPlatform
from tests.helpers import FakePlatform, make_tree


class TrashTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.env = Env(home=self.home, root="/")
        self.pf = FakePlatform()
        self.logs = tempfile.mkdtemp()
        self.roots = {self.home + "/Downloads"}

    def item(self, rel, data=b"hello", cat="downloads", **kw):
        p = os.path.join(self.home, rel)
        make_tree(os.path.dirname(p), {os.path.basename(p): data})
        return Item(cat, p, fsutil.dir_size(p), None, os.path.basename(p), id="id-" + rel, **kw)

    def move(self, items):
        return trash.move_to_trash(items, self.env, self.pf, self.roots, log_dir=self.logs)

    def test_finder_success_logs(self):
        it = self.item("Downloads/a.zip")
        res = self.move([it])
        self.assertTrue(res[0]["ok"])
        self.assertEqual(res[0]["method"], "finder")
        self.assertFalse(os.path.exists(it.path))
        lines = open(os.path.join(self.logs, os.listdir(self.logs)[0])).read().splitlines()
        rec = json.loads(lines[0])
        self.assertEqual(rec["path"], it.path)
        self.assertEqual(rec["size"], 5)

    def test_finder_failure_falls_back_to_trash_folder(self):
        it = self.item("Downloads/a.zip")
        self.pf.finder_fails = {it.path}
        res = self.move([it])
        self.assertEqual(res[0]["method"], "trash-folder")
        self.assertTrue(os.path.exists(os.path.join(self.home, ".Trash", "a.zip")))

    def test_name_clash_gets_suffix(self):
        os.makedirs(os.path.join(self.home, ".Trash"))
        open(os.path.join(self.home, ".Trash", "a.zip"), "w").close()
        it = self.item("Downloads/a.zip")
        self.pf.finder_available = False
        self.move([it])
        self.assertTrue(os.path.exists(os.path.join(self.home, ".Trash", "a 2.zip")))

    def test_deleted_after_scan_rejected(self):
        it = self.item("Downloads/a.zip")
        os.remove(it.path)
        res = self.move([it])
        self.assertFalse(res[0]["ok"])
        self.assertEqual(res[0]["error"], "changed since scan")

    def test_size_changed_rejected_others_proceed(self):
        a = self.item("Downloads/a.zip")
        b = self.item("Downloads/b.zip")
        with open(a.path, "ab") as f:
            f.write(b"more")
        res = {r["id"]: r for r in self.move([a, b])}
        self.assertFalse(res[a.id]["ok"])
        self.assertTrue(res[b.id]["ok"])
        self.assertTrue(os.path.exists(a.path))

    def test_denylisted_rejected(self):
        it = self.item("Library/Keychains/k.db")
        res = self.move([it])
        self.assertFalse(res[0]["ok"])
        self.assertTrue(os.path.exists(it.path))

    def test_devcommand_and_blocked_rejected(self):
        d = Item("devcommands", "", 0, None, "Docker", id="d", extra={"command": "x"})
        b = self.item("Downloads/c", extra={"blocked": "quit"})
        res = self.move([d, b])
        self.assertFalse(any(r["ok"] for r in res))

    def test_odd_names_round_trip_through_fallback(self):
        it = self.item('Downloads/my "café" file.zip')
        self.pf.finder_available = False
        res = self.move([it])
        self.assertTrue(res[0]["ok"])
        self.assertTrue(os.path.exists(os.path.join(self.home, ".Trash", 'my "café" file.zip')))

    def test_available_capacity_parses_osascript_number(self):
        def fake_run(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 0, "92345678901\n", "")
        with mock.patch("macclean.platform.shutil.which", lambda c: "/usr/bin/" + c), \
             mock.patch("macclean.platform.subprocess.run", fake_run):
            self.assertEqual(MacPlatform().available_capacity("/"), 92345678901)

    def test_available_capacity_none_on_garbage(self):
        def fake_run(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 0, "undefined\n", "")
        with mock.patch("macclean.platform.shutil.which", lambda c: "/usr/bin/" + c), \
             mock.patch("macclean.platform.subprocess.run", fake_run):
            self.assertIsNone(MacPlatform().available_capacity("/"))

    def test_volume_name_from_diskutil_plist(self):
        import plistlib
        out = plistlib.dumps({"VolumeName": "Macintosh HD"}).decode()
        def fake_run(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 0, out, "")
        with mock.patch("macclean.platform.shutil.which", lambda c: "/usr/sbin/" + c), \
             mock.patch("macclean.platform.subprocess.run", fake_run):
            self.assertEqual(MacPlatform().volume_name("/"), "Macintosh HD")

    def test_volume_name_none_on_failure(self):
        with mock.patch("macclean.platform.shutil.which", lambda c: None):
            self.assertIsNone(MacPlatform().volume_name("/"))

    def test_privacy_settings_url(self):
        calls = []
        with mock.patch("macclean.platform.subprocess.run", lambda cmd, **kw: calls.append(cmd)):
            MacPlatform().open_privacy_settings()
        self.assertEqual(calls[0], ["open", "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"])

    def test_app_icon_uses_icns_with_sips_and_caches(self):
        import plistlib
        app = os.path.join(self.home, "Foo.app")
        make_tree(app, {"Contents": {"Info.plist": plistlib.dumps({"CFBundleIconFile": "foo"}),
                                     "Resources": {"foo.icns": b"icns"}}})
        cache = tempfile.mkdtemp()
        calls = []
        def fake_run(cmd, **kw):
            calls.append(cmd)
            open(cmd[cmd.index("--out") + 1], "wb").write(b"PNGDATA")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with mock.patch("macclean.platform.shutil.which", lambda c: "/usr/bin/" + c), \
             mock.patch("macclean.platform.subprocess.run", fake_run):
            pf = MacPlatform()
            self.assertEqual(pf.app_icon_png(app, cache), b"PNGDATA")
            self.assertEqual(pf.app_icon_png(app, cache), b"PNGDATA")   # second time from cache
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][0], "sips")
        self.assertIn(os.path.join(app, "Contents", "Resources", "foo.icns"), calls[0])

    def test_app_icon_none_when_tools_fail(self):
        app = os.path.join(self.home, "Bar.app")
        make_tree(app, {"Contents": {}})
        with mock.patch("macclean.platform.shutil.which", lambda c: None):
            self.assertIsNone(MacPlatform().app_icon_png(app, tempfile.mkdtemp()))

    def test_osascript_gets_paths_as_argv(self):
        calls = []
        def fake_run(cmd, **kw):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with mock.patch("macclean.platform.subprocess.run", fake_run):
            MacPlatform().trash_with_finder(['/x/a "b".zip', "/x/c"])
        cmd = calls[0]
        self.assertEqual(cmd[0], "osascript")
        self.assertEqual(cmd[-2:], ['/x/a "b".zip', "/x/c"])
        self.assertFalse(any('a "b"' in part for part in cmd[:-2]))


if __name__ == "__main__":
    unittest.main()
