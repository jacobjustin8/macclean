from __future__ import annotations
import http.client, json, os, tempfile, threading, time, unittest
from macclean.model import Env
from macclean.server import make_server
from tests.helpers import FakePlatform, make_tree, set_age


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.home = os.path.join(self.root, "Users", "u")
        make_tree(self.home, {"Downloads": {"old.zip": b"12345"}})
        set_age(self.home + "/Downloads/old.zip", 200)
        self.pf = FakePlatform()
        self.srv, self.token = make_server(Env(home=self.home, root=self.root), self.pf, port=0)
        self.port = self.srv.server_port
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()

    def req(self, method, path, body=None, token=True, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Host": host or f"127.0.0.1:{self.port}"}
        if token:
            headers["X-Macclean-Token"] = self.token
        data = None
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        c.request(method, path, body=data, headers=headers)
        r = c.getresponse()
        raw = r.read()
        c.close()
        try:
            return r.status, json.loads(raw or b"null")
        except ValueError:
            return r.status, raw

    def scan(self):
        self.assertEqual(self.req("POST", "/api/scan", {})[0], 202)
        for _ in range(200):
            st, prog = self.req("GET", "/api/scan/status")
            if prog["state"] == "done":
                break
            time.sleep(0.02)
        return self.req("GET", "/api/results")[1]

    def test_no_token_forbidden(self):
        self.assertEqual(self.req("GET", "/api/summary", token=False)[0], 403)

    def test_wrong_token_forbidden(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        c.request("GET", "/api/summary", headers={"X-Macclean-Token": "nope"})
        self.assertEqual(c.getresponse().status, 403)

    def test_bad_host_forbidden(self):
        self.assertEqual(self.req("GET", "/api/summary", host="evil.com")[0], 403)
        self.assertEqual(self.req("GET", "/", host="evil.com")[0], 403)

    def test_wrong_method(self):
        self.assertEqual(self.req("GET", "/api/trash")[0], 405)

    def test_bad_json(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        c.request("POST", "/api/trash", body=b"{nope", headers={"X-Macclean-Token": self.token,
                                                                "Host": f"127.0.0.1:{self.port}"})
        self.assertEqual(c.getresponse().status, 400)

    def test_results_404_before_scan(self):
        self.assertEqual(self.req("GET", "/api/results")[0], 404)

    def test_summary(self):
        st, s = self.req("GET", "/api/summary")
        self.assertEqual(st, 200)
        self.assertGreater(s["total"], 0)
        self.assertIsNone(s["available"])  # FakePlatform reports none
        self.assertIsNone(s["volume"])

    def test_summary_includes_volume_name(self):
        self.pf.volume = "Macintosh HD"
        self.assertEqual(self.req("GET", "/api/summary")[1]["volume"], "Macintosh HD")

    def test_summary_includes_macos_available_space(self):
        self.pf.available = 92_000_000_000
        st, s = self.req("GET", "/api/summary")
        self.assertEqual(s["available"], 92_000_000_000)

    def test_scan_then_trash(self):
        res = self.scan()
        dl = next(c for c in res["categories"] if c["key"] == "downloads")
        self.assertEqual(dl["count"], 1)
        item_id = dl["items"][0]["id"]
        st, out = self.req("POST", "/api/trash", {"ids": [item_id, "unknown"]})
        self.assertEqual(st, 200)
        by = {r["id"]: r for r in out["results"]}
        self.assertTrue(by[item_id]["ok"])
        self.assertFalse(by["unknown"]["ok"])
        self.assertEqual(out["freed_pending"], 5)
        self.assertFalse(os.path.exists(self.home + "/Downloads/old.zip"))

    def _unused_app_setup(self):
        import plistlib
        A = self.root + "/Applications/Foo.app"
        make_tree(A, {"Contents": {"Info.plist": plistlib.dumps(
            {"CFBundleIdentifier": "com.x.foo", "CFBundleName": "Foo"}), "bin": b"x" * 100}})
        make_tree(self.home + "/Library/Preferences", {"com.x.foo.plist": b"ppp"})
        self.pf.used[A] = time.time() - 400 * 86400
        res = self.scan()
        cat = next(c for c in res["categories"] if c["key"] == "unused_apps")
        return A, cat["items"][0]["id"]

    def test_trashing_unused_app_offers_its_data(self):
        A, app_id = self._unused_app_setup()
        st, out = self.req("POST", "/api/trash", {"ids": [app_id]})
        self.assertTrue(out["results"][0]["ok"])
        self.assertEqual(len(out["related"]), 1)
        rel = out["related"][0]
        self.assertEqual(rel["app"], "Foo")
        item = rel["items"][0]
        self.assertTrue(item["path"].endswith("com.x.foo.plist"))
        self.assertTrue(item["extra"]["preselect"])
        st, out2 = self.req("POST", "/api/trash", {"ids": [item["id"]]})
        self.assertTrue(out2["results"][0]["ok"])
        self.assertFalse(os.path.exists(item["path"]))

    def test_data_already_listed_elsewhere_is_offered_preselected(self):
        make_tree(self.home + "/Library/Caches", {"com.x.foo": {"c": b"cc"}})
        A, app_id = self._unused_app_setup()
        st, out = self.req("POST", "/api/trash", {"ids": [app_id]})
        items = {os.path.basename(i["path"]): i for i in out["related"][0]["items"]}
        self.assertIn("com.x.foo", items)
        self.assertTrue(items["com.x.foo"]["extra"]["preselect"])
        self.assertEqual(items["com.x.foo"]["extra"]["for_app"], "Foo")

    def _ids_for_app(self, res, path):
        out = {}
        for c in res["categories"]:
            for i in c["items"]:
                if i["path"] == path:
                    out[c["key"]] = i["id"]
        return out

    def test_unused_app_listed_in_both_groups_and_system_app_kept(self):
        make_tree(self.root + "/System/Applications/Mail.app/Contents", {"Info.plist":
            __import__("plistlib").dumps({"CFBundleIdentifier": "com.apple.mail", "CFBundleName": "Mail"})})
        A, app_id = self._unused_app_setup()
        res = self.req("GET", "/api/results")[1]
        self.assertEqual(set(self._ids_for_app(res, A)), {"unused_apps", "all_apps"})
        mail = self._ids_for_app(res, self.root + "/System/Applications/Mail.app")
        self.assertIn("all_apps", mail)

    def test_removing_from_all_apps_offers_data_and_clears_sibling(self):
        A, _ = self._unused_app_setup()
        ids = self._ids_for_app(self.req("GET", "/api/results")[1], A)
        st, out = self.req("POST", "/api/trash", {"ids": [ids["all_apps"]]})
        self.assertTrue(out["results"][0]["ok"])
        self.assertEqual(out["related"][0]["app"], "Foo")
        res = self.req("GET", "/api/results")[1]
        self.assertEqual(self._ids_for_app(res, A), {})

    def test_both_sibling_ids_move_once_without_error(self):
        A, _ = self._unused_app_setup()
        res = self.req("GET", "/api/results")[1]
        ids = self._ids_for_app(res, A)
        size = next(i["size"] for c in res["categories"] for i in c["items"] if i["id"] == ids["all_apps"])
        st, out = self.req("POST", "/api/trash", {"ids": [ids["unused_apps"], ids["all_apps"]]})
        self.assertTrue(all(r["ok"] for r in out["results"]), out["results"])
        self.assertEqual(len(out["related"]), 1)
        self.assertEqual(out["freed_pending"], size)   # counted once
        self.assertEqual(len(self.pf.trashed), 1)

    def test_failed_app_move_offers_nothing(self):
        A, app_id = self._unused_app_setup()
        self.pf.finder_available = False
        open(self.home + "/.Trash", "w").close()  # fallback can't create the Trash folder
        st, out = self.req("POST", "/api/trash", {"ids": [app_id]})
        self.assertFalse(out["results"][0]["ok"])
        self.assertEqual(out["related"], [])

    def test_open_full_disk_access_settings(self):
        self.assertEqual(self.req("POST", "/api/open-privacy-settings", {})[0], 200)
        self.assertEqual(self.pf.opened, ["privacy"])
        self.assertEqual(self.req("POST", "/api/open-privacy-settings", {}, token=False)[0], 403)

    def _dup_setup(self, n=2):
        data = os.urandom(1_100_000)
        for i in range(n):
            make_tree(self.home + f"/Documents/d{i}", {"same.bin": data})
        res = self.scan()
        cat = next(c for c in res["categories"] if c["key"] == "duplicates")
        return [i["id"] for i in cat["items"]]

    def test_any_duplicate_copy_can_be_removed(self):
        ids = self._dup_setup()
        st, out = self.req("POST", "/api/trash", {"ids": [ids[0]]})
        self.assertTrue(out["results"][0]["ok"], out)

    def test_suggested_keeper_can_be_removed(self):
        ids = self._dup_setup()
        res = self.req("GET", "/api/results")[1]
        keeper = next(i["id"] for c in res["categories"] for i in c["items"] if i.get("keeper"))
        st, out = self.req("POST", "/api/trash", {"ids": [keeper]})
        self.assertTrue(out["results"][0]["ok"], out)

    def test_cannot_remove_every_copy_at_once(self):
        ids = self._dup_setup(3)
        st, out = self.req("POST", "/api/trash", {"ids": ids})
        self.assertFalse(any(r["ok"] for r in out["results"]))
        self.assertIn("every copy", out["results"][0]["error"])

    def test_cannot_remove_last_remaining_copy(self):
        ids = self._dup_setup(2)
        self.assertTrue(self.req("POST", "/api/trash", {"ids": [ids[0]]})[1]["results"][0]["ok"])
        st, out = self.req("POST", "/api/trash", {"ids": [ids[1]]})
        self.assertFalse(out["results"][0]["ok"])
        self.assertIn("every copy", out["results"][0]["error"])

    def _raw(self, path, token=True):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        h = {"Host": f"127.0.0.1:{self.port}"}
        if token:
            h["X-Macclean-Token"] = self.token
        c.request("GET", path, headers=h)
        r = c.getresponse()
        return r.status, r.getheader("Content-Type"), r.read()

    def test_app_icon_served_for_scanned_apps_only(self):
        A, app_id = self._unused_app_setup()
        self.pf.icon_bytes = b"\x89PNG\r\n\x1a\nfake"
        st, ctype, body = self._raw("/api/icon?id=" + app_id)
        self.assertEqual((st, ctype), (200, "image/png"))
        self.assertEqual(body, self.pf.icon_bytes)
        self.assertEqual(self.pf.icon_requests, [A])
        res = self.req("GET", "/api/results")[1]
        dl = next(c for c in res["categories"] if c["key"] == "downloads")["items"][0]["id"]
        self.assertEqual(self._raw("/api/icon?id=" + dl)[0], 404)
        self.assertEqual(self._raw("/api/icon?id=nope")[0], 404)
        self.assertEqual(self._raw("/api/icon?id=" + app_id, token=False)[0], 403)

    def test_app_icon_missing_is_404(self):
        A, app_id = self._unused_app_setup()
        self.pf.icon_bytes = None
        self.assertEqual(self._raw("/api/icon?id=" + app_id)[0], 404)

    def test_reveal(self):
        res = self.scan()
        item_id = next(c for c in res["categories"] if c["key"] == "downloads")["items"][0]["id"]
        self.assertEqual(self.req("POST", "/api/reveal", {"id": item_id})[0], 200)
        self.assertEqual(self.req("POST", "/api/reveal", {"id": "zzz"})[0], 404)


if __name__ == "__main__":
    unittest.main()
