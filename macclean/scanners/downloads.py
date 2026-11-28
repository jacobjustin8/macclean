"""Top-level items in ~/Downloads added more than 90 days ago."""
from __future__ import annotations

import os

from .. import fsutil
from .common import path_item, entries

MAX_AGE_DAYS = 90


def scan(env, platform, index, now):
    paths = entries(env.h("Downloads"))
    added = platform.date_added(paths) if paths else {}
    out = []
    for p in paths:
        try:
            when = added.get(p) or fsutil.birth_time(os.lstat(p))
        except OSError:
            continue
        if now - when > MAX_AGE_DAYS * 86400:
            it = path_item("downloads", p, date=when)
            if it:
                out.append(it)
    return out
