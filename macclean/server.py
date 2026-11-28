"""Local web server: one static page plus a small token-protected JSON API."""
from __future__ import annotations

import hmac
import json
import os
import secrets
import shutil
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import apps, trash
from .appdata import find_app_data
from .scan import Scan

WEB_DIR = os.path.join(os.path.dirname(__file__), "web")
MAX_BODY = 1_048_576

ROUTES = {
    "/": "GET", "/index.html": "GET",
    "/api/summary": "GET", "/api/scan": "POST", "/api/scan/status": "GET",
    "/api/results": "GET", "/api/trash": "POST", "/api/reveal": "POST",
    "/api/open-privacy-settings": "POST", "/api/icon": "GET",
}


class _State:
    def __init__(self, env, platform):
        self.env = env
        self.platform = platform
        self.scan = None
        self.thread = None
        self.trash_lock = threading.Lock()

    def running(self):
        return self.thread is not None and self.thread.is_alive()


def make_server(env, platform, port=0):
    token = secrets.token_urlsafe(24)
    state = _State(env, platform)

    class Handler(BaseHTTPRequestHandler):
        server_version = "macclean"

        def log_message(self, fmt, *args):  # keep the terminal quiet
            pass

        # --- plumbing -------------------------------------------------
        def _send(self, status, payload=None, ctype="application/json", raw=None):
            body = raw if raw is not None else json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            if ctype.startswith("text/html"):
                self.send_header("Content-Security-Policy",
                                 "default-src 'self'; script-src 'unsafe-inline'; "
                                 "style-src 'unsafe-inline'; connect-src 'self'; "
                                 "img-src 'self' data: blob:; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(body)

        def _host_ok(self):
            port = self.server.server_port
            return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def _token_ok(self):
            return hmac.compare_digest(self.headers.get("X-Macclean-Token", ""), token)

        def _body(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > MAX_BODY:
                raise ValueError("too large")
            raw = self.rfile.read(n) if n else b"{}"
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("expected an object")
            return data

        def _dispatch(self, method):
            path = self.path.split("?", 1)[0]
            if not self._host_ok():
                return self._send(403, {"error": "bad host"})
            want = ROUTES.get(path)
            if want is None:
                return self._send(404, {"error": "not found"})
            if want != method:
                return self._send(405, {"error": "method not allowed"})
            if path in ("/", "/index.html"):
                return self._page()
            if not self._token_ok():
                return self._send(403, {"error": "bad token"})
            try:
                data = self._body() if method == "POST" else {}
            except (ValueError, UnicodeDecodeError):
                return self._send(400, {"error": "bad request body"})
            handler = getattr(self, "api_" + path[5:].replace("/", "_").replace("-", "_"))
            return handler(data)

        def do_GET(self):
            self._dispatch("GET")

        def do_POST(self):
            self._dispatch("POST")

        def do_PUT(self):
            self._dispatch("PUT")

        def do_DELETE(self):
            self._dispatch("DELETE")

        # --- routes ---------------------------------------------------
        def _page(self):
            try:
                with open(os.path.join(WEB_DIR, "index.html"), "rb") as f:
                    raw = f.read()
            except OSError:
                return self._send(404, {"error": "page missing"})
            self._send(200, raw=raw, ctype="text/html; charset=utf-8")

        def api_summary(self, data):
            root = state.env.root if os.path.isdir(state.env.root) else "/"
            u = shutil.disk_usage(root)
            try:
                available = state.platform.available_capacity(root)
            except Exception:
                available = None
            try:
                volume = state.platform.volume_name(root)
            except Exception:
                volume = None
            self._send(200, {"total": u.total, "free": u.free, "used": u.used,
                             "available": available, "volume": volume,
                             "in_app": os.environ.get("MACCLEAN_APP") == "1"})

        def api_scan(self, data):
            if state.running():
                return self._send(409, {"error": "scan already running"})
            state.scan = Scan(state.env, state.platform)
            state.thread = threading.Thread(target=state.scan.run, daemon=True)
            state.thread.start()
            self._send(202, {"started": True})

        def api_scan_status(self, data):
            if state.scan is None:
                return self._send(200, {"state": "idle", "current": None, "done": []})
            self._send(200, state.scan.progress)

        def api_results(self, data):
            if state.scan is None or state.scan.progress["state"] != "done":
                return self._send(404, {"error": "no finished scan yet"})
            self._send(200, state.scan.results())

        def api_trash(self, data):
            ids = data.get("ids")
            if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
                return self._send(400, {"error": "ids must be a list of strings"})
            if state.scan is None or state.running():
                return self._send(409, {"error": "run a scan first"})
            with state.trash_lock:
                items = state.scan.get(ids)
                # The same app can be listed in two groups: move each path once.
                by_path, siblings = {}, []
                for it in items:
                    if it.path and it.path in by_path:
                        siblings.append((it, by_path[it.path]))
                    else:
                        by_path[it.path or it.id] = it
                unique = list(by_path.values())
                # Duplicates: you choose which copies go, but never every copy of a file.
                refused = []
                wanted = {i.id for i in unique}
                for grp in {i.group for i in unique if i.category == "duplicates" and i.group}:
                    remaining = [i for i in state.scan.items.values()
                                 if i.category == "duplicates" and i.group == grp]
                    if remaining and all(i.id in wanted for i in remaining):
                        refused.extend(i for i in unique if i.category == "duplicates" and i.group == grp)
                refused_ids = {i.id for i in refused}
                unique = [i for i in unique if i.id not in refused_ids]
                results = trash.move_to_trash(unique, state.env, state.platform, state.scan.roots)
                results += [{"id": i.id, "path": i.path, "ok": False, "method": "none",
                             "error": "that would remove every copy of this file — keep at least one"}
                            for i in refused]
                by_id = {r["id"]: r for r in results}
                for it, first in siblings:
                    r = dict(by_id[first.id], id=it.id)
                    results.append(r)
                ok_ids = {r["id"] for r in results if r["ok"]}
                moved_paths = {i.path for i in unique if i.id in ok_ids and i.path}
                freed = sum(i.size for i in unique if i.id in ok_ids)
                for i in [i for i in list(state.scan.items.values()) if i.path in moved_paths]:
                    state.scan.items.pop(i.id, None)
                related = []
                removed_apps = [i for i in unique
                                if i.id in ok_ids and i.category in ("unused_apps", "all_apps")]
                if removed_apps:
                    index = apps.build_index(state.env)
                    for app in removed_apps:
                        found = find_app_data(state.env, app.extra.get("bundle_id", ""),
                                              app.extra.get("app_name", app.label), index)
                        stored = state.scan.add(found)
                        if stored:
                            related.append({"app": app.extra.get("app_name", app.label),
                                            "items": [s.to_json() for s in stored]})
            known = {i.id for i in items}
            for i in ids:
                if i not in known:
                    results.append({"id": i, "path": "", "ok": False, "method": "none",
                                    "error": "not in the latest scan"})
            self._send(200, {"results": results, "freed_pending": freed, "related": related})

        def api_icon(self, data):
            from urllib.parse import parse_qs, urlsplit
            item_id = (parse_qs(urlsplit(self.path).query).get("id") or [""])[0]
            items = state.scan.get([item_id]) if state.scan else []
            if not items or items[0].category not in ("all_apps", "unused_apps"):
                return self._send(404, {"error": "unknown app"})
            app_path = os.path.realpath(items[0].path)
            png = state.platform.app_icon_png(app_path, state.env.h("Library", "Caches", "macclean", "icons"))
            if not png:
                return self._send(404, {"error": "no icon"})
            self._send(200, raw=png, ctype="image/png")

        def api_open_privacy_settings(self, data):
            state.platform.open_privacy_settings()
            self._send(200, {"ok": True})

        def api_reveal(self, data):
            items = state.scan.get([data.get("id", "")]) if state.scan else []
            if not items or not items[0].path:
                return self._send(404, {"error": "unknown item"})
            state.platform.reveal(items[0].path)
            self._send(200, {"ok": True})

    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.daemon_threads = True
    return srv, token
