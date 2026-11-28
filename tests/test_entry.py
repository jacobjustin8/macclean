from __future__ import annotations
import os, re, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "macclean", "web", "index.html")


def run(*args):
    return subprocess.run([sys.executable, os.path.join(ROOT, "macclean.py"), *args],
                          capture_output=True, text=True, timeout=20)


class EntryTest(unittest.TestCase):
    def test_help(self):
        r = run("--help")
        self.assertEqual(r.returncode, 0)
        self.assertIn("--no-open", r.stdout)

    @unittest.skipIf(sys.platform == "darwin", "only meaningful off macOS")
    def test_refuses_off_mac(self):
        r = run("--no-open")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("macOS", r.stderr)

    def _start(self, *extra, env=None):
        e = dict(os.environ, **(env or {}))
        p = subprocess.Popen([sys.executable, os.path.join(ROOT, "macclean.py"), "--allow-non-mac",
                              "--no-open", "--ready-line", *extra],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=e)
        line = p.stdout.readline().strip()
        return p, line

    def test_ready_line_gives_working_url(self):
        import http.client, json, re as _re
        p, line = self._start()
        try:
            m = _re.match(r"^MACCLEAN_URL http://127\.0\.0\.1:(\d+)/\?t=(\S+)$", line)
            self.assertIsNotNone(m, line)
            c = http.client.HTTPConnection("127.0.0.1", int(m.group(1)), timeout=5)
            c.request("GET", "/api/summary", headers={"X-Macclean-Token": m.group(2),
                                                      "Host": "127.0.0.1:" + m.group(1)})
            r = c.getresponse()
            self.assertEqual(r.status, 200)
            self.assertFalse(json.loads(r.read())["in_app"])
        finally:
            p.kill(); p.wait()

    def test_in_app_flag_from_env(self):
        import http.client, json, re as _re
        p, line = self._start(env={"MACCLEAN_APP": "1"})
        try:
            port, tok = _re.match(r"^MACCLEAN_URL http://127\.0\.0\.1:(\d+)/\?t=(\S+)$", line).groups()
            c = http.client.HTTPConnection("127.0.0.1", int(port), timeout=5)
            c.request("GET", "/api/summary", headers={"X-Macclean-Token": tok, "Host": "127.0.0.1:" + port})
            self.assertTrue(json.loads(c.getresponse().read())["in_app"])
        finally:
            p.kill(); p.wait()

    def test_exits_when_parent_dies(self):
        import time
        parent = subprocess.Popen(["sleep", "1"])
        p, line = self._start("--parent-pid", str(parent.pid))
        parent.wait()
        try:
            p.wait(timeout=6)
        except subprocess.TimeoutExpired:
            p.kill()
            self.fail("engine kept running after its parent exited")
        self.assertEqual(p.returncode, 0)

    def test_page_has_no_innerhtml_or_remote_scripts(self):
        html = open(PAGE, encoding="utf-8").read()
        self.assertNotIn("innerHTML", html)
        self.assertIsNone(re.search(r"<script[^>]+src=", html))
        self.assertIsNone(re.search(r"https?://", html))

    def test_page_has_app_data_dialog(self):
        html = open(PAGE, encoding="utf-8").read()
        self.assertIn('id="appdata"', html)
        self.assertIn("unused_apps", html)

    def test_page_supports_app_window(self):
        html = open(PAGE, encoding="utf-8").read()
        self.assertIn("messageHandlers", html)
        self.assertIn("in_app", html)

    def test_page_has_fda_button(self):
        html = open(PAGE, encoding="utf-8").read()
        self.assertIn('id="fda-open"', html)
        self.assertIn("/api/open-privacy-settings", html)

    def test_page_knows_all_apps(self):
        html = open(PAGE, encoding="utf-8").read()
        self.assertIn("all_apps:", html)
        self.assertIn("NOT_RECLAIMABLE", html)

    def test_page_sends_token_header(self):
        html = open(PAGE, encoding="utf-8").read()
        self.assertIn("X-Macclean-Token", html)


if __name__ == "__main__":
    unittest.main()
