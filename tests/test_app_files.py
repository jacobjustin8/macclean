from __future__ import annotations
import os, plistlib, struct, subprocess, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")


class AppFilesTest(unittest.TestCase):
    def test_info_plist(self):
        with open(os.path.join(APP, "Info.plist"), "rb") as f:
            info = plistlib.load(f)
        self.assertEqual(info["CFBundleIdentifier"], "io.github.macclean")
        self.assertEqual(info["LSMinimumSystemVersion"], "12.0")
        self.assertEqual(info["CFBundleExecutable"], "macclean")
        self.assertEqual(info["CFBundleIconFile"], "AppIcon")
        self.assertTrue(info["NSAppTransportSecurity"]["NSAllowsLocalNetworking"])
        self.assertIn("Trash", info["NSAppleEventsUsageDescription"])

    def test_build_script_syntax(self):
        r = subprocess.run(["bash", "-n", os.path.join(ROOT, "build-app.sh")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(os.access(os.path.join(ROOT, "build-app.sh"), os.X_OK))

    def test_swift_source_has_key_parts(self):
        src = open(os.path.join(APP, "main.swift"), encoding="utf-8").read()
        for needle in ("--ready-line", "--parent-pid", "MACCLEAN_URL", "NSPasteboard", "decidePolicyFor",
                       "MACCLEAN_APP", "SIGKILL", "applicationWillTerminate"):
            self.assertIn(needle, src)

    def test_app_delegate_can_be_created_at_top_level(self):
        # An explicit @MainActor class can't be created from main.swift's top-level code
        # (error: call to main actor-isolated initializer in a synchronous nonisolated context).
        src = open(os.path.join(APP, "main.swift"), encoding="utf-8").read()
        self.assertNotIn("@MainActor\nfinal class AppDelegate", src)

    def test_icon_is_1024_png(self):
        with open(os.path.join(APP, "AppIcon.png"), "rb") as f:
            head = f.read(24)
        self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", head[16:24]), (1024, 1024))


if __name__ == "__main__":
    unittest.main()
