"""Screenshots and screen recordings older than 30 days."""
from __future__ import annotations

import os

from .. import fsutil
from .common import path_item, entries

MAX_AGE_DAYS = 30
PREFIXES = ("Screenshot", "Screen Shot", "Screen Recording")


def scan(env, platform, index, now):
    paths = platform.screenshot_paths()
    if paths is None:
        folder = platform.screenshot_dir() or env.h("Desktop")
        paths = [p for p in entries(folder) if os.path.basename(p).startswith(PREFIXES)]
    home = os.path.normpath(env.home) + os.sep
    out = []
    for p in paths:
        if not os.path.normpath(p).startswith(home):
            continue
        try:
            st = os.lstat(p)
        except OSError:
            continue
        if os.path.isdir(p):
            continue
        when = fsutil.birth_time(st)
        if now - when > MAX_AGE_DAYS * 86400:
            it = path_item("screenshots", p, date=when)
            if it:
                out.append(it)
    return out
