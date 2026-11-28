from __future__ import annotations
import os, plistlib, re, unittest
import macclean

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


class ReleaseFilesTest(unittest.TestCase):
    def test_license_is_mit_with_owner(self):
        text = read("LICENSE")
        self.assertIn("MIT License", text)
        self.assertIn("Copyright (c) 2026 Justin Jacob", text)

    def test_versions_match(self):
        with open(os.path.join(ROOT, "app", "Info.plist"), "rb") as f:
            self.assertEqual(plistlib.load(f)["CFBundleShortVersionString"], macclean.__version__)

    def test_release_workflow_builds_and_publishes_zip(self):
        wf = read(".github", "workflows", "release.yml")
        for needle in ("tags:", "macos-latest", "./build-app.sh", "ditto -c -k --keepParent",
                       "gh release create", "contents: write"):
            self.assertIn(needle, wf)

    def test_tests_workflow_covers_python_39(self):
        wf = read(".github", "workflows", "tests.yml")
        self.assertIn('"3.9"', wf)
        self.assertIn("unittest discover", wf)

    def test_readme_has_install_steps_and_license(self):
        r = read("README.md")
        self.assertIn("Open Anyway", r)
        self.assertIn("releases/latest", r)
        self.assertIn("[MIT](LICENSE)", r)


if __name__ == "__main__":
    unittest.main()
