from __future__ import annotations
import os, tempfile, unittest
from macclean.model import Env
from macclean.safety import is_allowed


class SafetyTest(unittest.TestCase):
    def setUp(self):
        self.env = Env(home="/Users/u", root="/")
        self.roots = {"/Users/u/Downloads", "/Users/u/Library/Caches"}

    def ok(self, p):
        return is_allowed(p, self.env, self.roots)[0]

    def test_system_denied(self):
        self.assertFalse(self.ok("/System/Library/x"))

    def test_keychains_denied(self):
        self.assertFalse(self.ok("/Users/u/Library/Keychains/login.keychain-db"))

    def test_icloud_denied(self):
        self.assertFalse(self.ok("/Users/u/Library/Mobile Documents/x"))

    def test_mail_and_photos_denied(self):
        self.assertFalse(self.ok("/Users/u/Library/Mail/V10"))
        self.assertFalse(self.ok("/Users/u/Pictures/Photos Library.photoslibrary"))

    def test_home_itself_denied(self):
        self.assertFalse(self.ok("/Users/u"))
        self.assertFalse(self.ok("/Users/u/"))

    def test_category_root_denied(self):
        self.assertFalse(self.ok("/Users/u/Downloads"))

    def test_item_in_downloads_allowed(self):
        self.assertTrue(self.ok("/Users/u/Downloads/a.zip"))

    def test_prefix_lookalike_not_confused(self):
        # /Users/u/Library/MailX is not /Users/u/Library/Mail
        self.assertTrue(self.ok("/Users/u/Library/MailX"))

    def test_installer_allowed(self):
        self.assertTrue(self.ok("/Applications/Install macOS Sonoma.app"))

    def test_apps_in_applications_allowed(self):
        self.assertTrue(self.ok("/Applications/Foo.app"))
        self.assertTrue(self.ok("/Applications/Utilities/Foo.app"))

    def test_inside_app_bundle_denied(self):
        self.assertFalse(self.ok("/Applications/Foo.app/Contents/x"))
        self.assertFalse(self.ok("/Applications/A/B/Foo.app"))

    def test_symlinked_app_denied(self):
        import tempfile
        root = tempfile.mkdtemp()
        os.makedirs(root + "/Applications")
        os.symlink("/tmp", root + "/Applications/Safari.app")
        env = Env(home=root + "/Users/u", root=root)
        self.assertFalse(is_allowed(root + "/Applications/Safari.app", env, set())[0])

    def test_relative_and_dotdot_denied(self):
        self.assertFalse(self.ok("/Users/u/Downloads/../Library/Keychains/x"))
        self.assertFalse(self.ok("Downloads/a"))

    def test_env_root_applied(self):
        env = Env(home="/tmp/r/Users/u", root="/tmp/r")
        self.assertTrue(is_allowed("/tmp/r/Applications/Install macOS X.app", env, set())[0])
        self.assertFalse(is_allowed("/tmp/r/System/x", env, set())[0])


if __name__ == "__main__":
    unittest.main()
