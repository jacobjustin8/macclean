"""Apps you haven't opened in more than 6 months."""
from __future__ import annotations

import datetime as dt
import fnmatch
import os
import plistlib

from .. import fsutil
from .common import path_item, entries

MAX_AGE_DAYS = 180


def _apps(env):
    found = []
    for base in (env.r("Applications"), env.h("Applications")):
        for p in entries(base):
            if os.path.islink(p):
                continue
            if p.endswith(".app"):
                found.append(p)
            elif os.path.isdir(p):
                found.extend(q for q in entries(p) if q.endswith(".app") and not os.path.islink(q))
    return [p for p in found if not fnmatch.fnmatch(os.path.basename(p), "Install macOS*.app")]


def _info(app):
    try:
        with open(os.path.join(app, "Contents", "Info.plist"), "rb") as f:
            info = plistlib.load(f)
    except Exception:
        return None
    if not isinstance(info, dict):
        return None
    bid = info.get("CFBundleIdentifier")
    if not isinstance(bid, str) or not bid:
        return None
    name = info.get("CFBundleDisplayName") or info.get("CFBundleName") or os.path.basename(app)[:-4]
    return bid.lower(), str(name)


def scan(env, platform, index, now):
    apps = _apps(env)
    if not apps:
        return []
    used = platform.last_used(apps)
    added = platform.date_added(apps)
    running = platform.running_bundle_ids()
    limit = MAX_AGE_DAYS * 86400
    out = []
    for app in apps:
        info = _info(app)
        if info is None:
            continue
        bid, name = info
        if bid in running:
            continue
        last = used.get(app)
        if last is not None:
            if now - last <= limit:
                continue
            why = "Last opened " + dt.datetime.fromtimestamp(last).strftime("%Y-%m-%d")
        else:
            try:
                since = added.get(app) or fsutil.birth_time(os.lstat(app))
            except OSError:
                continue
            if now - since <= limit:
                continue
            why = "No record of being opened"
        it = path_item("unused_apps", app, label=name, why=why, review=True,
                       extra={"bundle_id": bid, "app_name": name})
        if it:
            it.date = last
            out.append(it)
    return out
