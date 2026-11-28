"""Every app on the Mac with its size — removable ones can be ticked one by one."""
from __future__ import annotations

import datetime as dt
import os

from .. import fsutil
from ..model import Item
from .common import entries
from .unused_apps import _apps, _info


def _system_apps(env):
    found = []
    for base in (env.r("System", "Applications"), env.r("System", "Applications", "Utilities")):
        found.extend(p for p in entries(base) if p.endswith(".app"))
    # Apps like Safari appear in /Applications as links into the read-only system volume.
    found.extend(p for p in entries(env.r("Applications")) if p.endswith(".app") and os.path.islink(p))
    return found


def _item(path, info, size, date, why, blocked=None):
    bid, name = info
    extra = {"bundle_id": bid, "app_name": name}
    if blocked:
        extra["blocked"] = blocked
    return Item(category="all_apps", path=path, size=size, date=date, label=name,
                why=why, review=True, extra=extra)


def scan(env, platform, index, now):
    apps = _apps(env)
    used = platform.last_used(apps) if apps else {}
    running = platform.running_bundle_ids()
    out = []
    for app in apps:
        info = _info(app)
        if info is None:
            continue
        last = used.get(app)
        why = ("Last opened " + dt.datetime.fromtimestamp(last).strftime("%Y-%m-%d")
               if last is not None else "No record of being opened")
        blocked = "Quit the app to remove it" if info[0] in running else None
        out.append(_item(app, info, fsutil.dir_size(app), last, why, blocked))
    for app in _system_apps(env):
        real = os.path.realpath(app)
        info = _info(real)
        if info is None:
            continue
        out.append(_item(app, info, fsutil.dir_size(real), None, "Part of macOS", "Part of macOS"))
    return out
