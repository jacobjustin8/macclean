"""Your apps' log files in ~/Library/Logs."""
from __future__ import annotations

import os

from .common import path_item, entries


def scan(env, platform, index, now):
    out = []
    for p in entries(env.h("Library", "Logs")):
        if os.path.basename(p) == "macclean":
            continue
        it = path_item("logs", p)
        if it:
            out.append(it)
    return out
