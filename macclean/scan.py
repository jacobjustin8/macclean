"""Runs every scanner, keeps one category per path, assigns IDs."""
from __future__ import annotations

import hashlib
import threading
import time

from . import apps, fsutil, safety, scanners as scanner_pkg
from .model import CATEGORIES, CATEGORY_TITLES


def category_roots(env) -> set:
    h = env.h
    return {h("Downloads"), h("Desktop"), h("Documents"), h("Library"), h("Library", "Caches"),
            h("Library", "Logs"), h("Library", "Application Support"), h("Library", "Containers"),
            h("Library", "Group Containers"), h("Library", "Preferences"),
            h("Library", "Saved Application State"), h("Library", "Developer"),
            h("Library", "Application Support", "MobileSync"),
            h("Library", "Application Support", "MobileSync", "Backup"),
            h(".npm"), env.r("Applications")}


def _item_id(item) -> str:
    key = item.path or item.extra.get("command", item.label)
    return hashlib.sha1(f"{item.category}\0{key}".encode()).hexdigest()[:16]


class Scan:
    def __init__(self, env, platform, now=None, scanners=None):
        self.env = env
        self.platform = platform
        self.now = now
        self.scanners = scanner_pkg.ALL if scanners is None else scanners
        self.items = {}
        self.errors = {}
        self.progress = {"state": "idle", "current": None, "done": []}
        self.finished_at = None
        self.fda_ok = True
        self.roots = category_roots(env)
        self._lock = threading.Lock()

    def run(self) -> None:
        self.progress = {"state": "running", "current": None, "done": []}
        now = self.now if self.now is not None else time.time()
        try:
            self.fda_ok = fsutil.fda_ok(self.env)
            index = apps.build_index(self.env)
        except Exception as e:  # pragma: no cover - defensive
            self.progress["state"] = "error"
            self.errors["_setup"] = str(e)
            return
        claimed = set()
        for mod in self.scanners:
            name = getattr(mod, "__name__", "scanner").rsplit(".", 1)[-1]
            self.progress["current"] = name
            try:
                found = mod.scan(self.env, self.platform, index, now)
            except Exception as e:
                self.errors[name] = f"{type(e).__name__}: {e}"
                self.progress["done"].append(name)
                continue
            for it in found:
                if it.category == "all_apps":
                    # A full inventory: shares paths with other groups and may show
                    # display-only system apps (blocked, so they can never be moved).
                    if "blocked" not in it.extra and not safety.is_allowed(it.path, self.env, self.roots)[0]:
                        continue
                elif it.category != "devcommands":
                    if it.path in claimed:
                        continue
                    if not safety.is_allowed(it.path, self.env, self.roots)[0]:
                        continue
                    claimed.add(it.path)
                it.id = _item_id(it)
                with self._lock:
                    self.items[it.id] = it
            self.progress["done"].append(name)
        self.finished_at = time.time()
        self.progress["current"] = None
        self.progress["state"] = "done"

    def results(self) -> dict:
        with self._lock:
            items = list(self.items.values())
        cats = []
        err_by_cat = dict(self.errors)
        for key, title in CATEGORIES:
            mine = sorted((i for i in items if i.category == key), key=lambda i: -i.size)
            size = sum(i.size for i in mine if not i.keeper and "blocked" not in i.extra)
            entry = {"key": key, "title": title, "size": size, "count": len(mine),
                     "items": [i.to_json() for i in mine]}
            cats.append(entry)
        if err_by_cat:
            # Scanner modules map to categories by name; unknown ones are attached to the first.
            for name, msg in err_by_cat.items():
                target = next((c for c in cats if c["key"] == name or c["key"].startswith(name)), None)
                (target or cats[0]).setdefault("error", msg)
        return {"categories": cats, "fda_ok": self.fda_ok, "finished_at": self.finished_at}

    def add(self, items) -> list:
        """Add items found after the scan (e.g. a removed app's data). Returns stored items."""
        out = []
        with self._lock:
            by_path = {i.path: i for i in self.items.values() if i.path}
            for it in items:
                existing = by_path.get(it.path)
                if existing is not None:
                    # Already listed (e.g. as a cache while the app was installed):
                    # keep it where it is, but mark which app it belongs to.
                    for k in ("preselect", "for_app"):
                        if k in it.extra:
                            existing.extra[k] = it.extra[k]
                    out.append(existing)
                    continue
                if not safety.is_allowed(it.path, self.env, self.roots)[0]:
                    continue
                it.id = _item_id(it)
                self.items[it.id] = it
                by_path[it.path] = it
                out.append(it)
        return out

    def get(self, ids) -> list:
        with self._lock:
            return [self.items[i] for i in ids if i in self.items]
