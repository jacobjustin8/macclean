"""Per-app caches in ~/Library/Caches (the Homebrew cache is a Developer item)."""
from __future__ import annotations

import os

from ..apps import normalize_name
from .common import path_item, entries

SKIP = {"Homebrew", "macclean"}   # macclean keeps app icons here


def scan(env, platform, index, now):
    running = platform.running_bundle_ids()
    items = []
    for p in entries(env.h("Library", "Caches")):
        name = os.path.basename(p)
        if name in SKIP:
            continue
        bid = normalize_name(name) or name.lower()
        extra = {}
        if any(bid == r or bid.startswith(r + ".") for r in running):
            extra = {"blocked": "quit the app to clean"}
        it = path_item("caches", p, extra=extra)
        if it:
            items.append(it)
    return items
