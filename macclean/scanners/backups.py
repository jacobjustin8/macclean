"""Local iPhone/iPad backups made by Finder."""
from __future__ import annotations

import datetime as dt
import os
import plistlib

from .common import path_item, entries


def scan(env, platform, index, now):
    out = []
    for p in entries(env.h("Library", "Application Support", "MobileSync", "Backup")):
        label = os.path.basename(p)
        date = None
        try:
            with open(os.path.join(p, "Info.plist"), "rb") as f:
                info = plistlib.load(f)
            name = info.get("Device Name") or info.get("Display Name")
            last = info.get("Last Backup Date")
            if isinstance(last, dt.datetime):
                date = last.replace(tzinfo=last.tzinfo or dt.timezone.utc).timestamp()
                label = f"{name or label} — {last:%Y-%m-%d}"
            elif name:
                label = name
        except Exception:
            pass
        it = path_item("backups", p, label=label, review=True, date=date,
                       why="device backup; make sure you have a newer one (or iCloud backup)")
        if it:
            out.append(it)
    return out
