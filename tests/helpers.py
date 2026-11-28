"""Test helpers: fake platform and fake file trees."""
from __future__ import annotations

import os
import time


class FakePlatform:
    def __init__(self):
        self.added = {}            # path -> timestamp
        self.used = {}             # path -> last-used timestamp
        self.screenshots = None    # list[str] | None
        self.shot_dir = None
        self.running = set()
        self.commands = {}         # tuple(cmd) -> output
        self.finder_fails = set()  # paths finder refuses
        self.finder_available = True
        self.trashed = []
        self.revealed = []
        self.opened = []
        self.available = None
        self.volume = None

    def volume_name(self, path):
        return self.volume

    def available_capacity(self, path):
        return self.available

    def date_added(self, paths):
        return {p: self.added[p] for p in paths if p in self.added}

    def last_used(self, paths):
        return {p: self.used[p] for p in paths if p in self.used}

    def screenshot_paths(self):
        return self.screenshots

    def screenshot_dir(self):
        return self.shot_dir

    def running_bundle_ids(self):
        return set(self.running)

    def run(self, cmd, timeout=20):
        return self.commands.get(tuple(cmd))

    def trash_with_finder(self, paths):
        """Simulated Finder: moves accepted paths into self.finder_bin."""
        if not self.finder_available:
            return list(paths)
        import shutil, tempfile
        if not getattr(self, "finder_bin", None):
            self.finder_bin = tempfile.mkdtemp()
        failed = []
        for p in paths:
            if p in self.finder_fails:
                failed.append(p)
                continue
            shutil.move(p, os.path.join(self.finder_bin, str(len(self.trashed)) + "-" + os.path.basename(p)))
            self.trashed.append(p)
        return failed

    def app_icon_png(self, app_path, cache_dir):
        self.icon_requests = getattr(self, "icon_requests", []) + [app_path]
        return getattr(self, "icon_bytes", None)

    def open_privacy_settings(self):
        self.opened.append("privacy")

    def reveal(self, path):
        self.revealed.append(path)

    def open_url(self, url):
        self.opened.append(url)


def make_tree(base, spec):
    """Create files/dirs. spec values: bytes -> file, dict -> dir, str starting '->' -> symlink."""
    os.makedirs(base, exist_ok=True)
    for name, val in spec.items():
        p = os.path.join(base, name)
        if isinstance(val, dict):
            make_tree(p, val)
        elif isinstance(val, str) and val.startswith("->"):
            os.symlink(val[2:], p)
        else:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(val)


def set_age(path, days, now=None):
    t = (now or time.time()) - days * 86400
    os.utime(path, (t, t), follow_symlinks=False)
