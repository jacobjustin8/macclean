"""Index of installed apps, used to tell leftovers from live app data."""
from __future__ import annotations

import os
import plistlib
import re
from dataclasses import dataclass, field

from . import fsutil

_TEAM_ID = re.compile(r"^[A-Z0-9]{10}\.")
_RDNS = re.compile(r"^[a-z0-9-]+(\.[a-z0-9_-]+){2,}$")
_BUNDLE_EXT = (".app", ".appex", ".xpc", ".bundle")


@dataclass
class AppIndex:
    ids: set = field(default_factory=set)    # lowercased bundle IDs
    names: set = field(default_factory=set)  # lowercased app / executable names


def _read_plist(path):
    try:
        with open(path, "rb") as f:
            return plistlib.load(f)
    except Exception:
        return None


def _add_bundle(bundle, index, depth=0):
    info = _read_plist(os.path.join(bundle, "Contents", "Info.plist"))
    if isinstance(info, dict):
        bid = info.get("CFBundleIdentifier")
        if isinstance(bid, str) and bid:
            index.ids.add(bid.lower())
            index.names.add(bid.lower().rsplit(".", 1)[-1])
        for key in ("CFBundleName", "CFBundleDisplayName", "CFBundleExecutable"):
            v = info.get(key)
            if isinstance(v, str) and v:
                index.names.add(v.lower())
    index.names.add(os.path.splitext(os.path.basename(bundle))[0].lower())
    if depth >= 4:
        return
    contents = os.path.join(bundle, "Contents")
    for sub in ("Library/LoginItems", "Library/LaunchServices", "Helpers", "PlugIns",
                "XPCServices", "Frameworks", "Applications", "MacOS", "Library/SystemExtensions"):
        d = os.path.join(contents, sub)
        for name in fsutil.safe_listdir(d):
            p = os.path.join(d, name)
            if name.endswith(_BUNDLE_EXT) and not os.path.islink(p):
                _add_bundle(p, index, depth + 1)


def build_index(env) -> AppIndex:
    index = AppIndex()
    for base in (env.r("Applications"), env.h("Applications"),
                 env.r("System", "Applications"), env.r("System", "Applications", "Utilities")):
        for name in fsutil.safe_listdir(base):
            p = os.path.join(base, name)
            if os.path.islink(p):
                continue
            if name.endswith(".app"):
                _add_bundle(p, index)
            elif os.path.isdir(p):
                # One level of subfolders, e.g. /Applications/Utilities or vendor folders.
                for sub in fsutil.safe_listdir(p):
                    sp = os.path.join(p, sub)
                    if sub.endswith(".app") and not os.path.islink(sp):
                        _add_bundle(sp, index)
    return index


def normalize_name(name: str):
    """Turn a ~/Library entry name into a lowercased bundle ID, or None."""
    n = name
    for suf in (".plist", ".savedState"):
        if n.endswith(suf):
            n = n[: -len(suf)]
    if n.startswith("group."):
        n = n[len("group."):]
    n = _TEAM_ID.sub("", n)
    n = n.lower()
    return n if _RDNS.match(n) else None


def is_installed(bid: str, index: AppIndex) -> bool:
    if bid in index.ids:
        return True
    for inst in index.ids:
        if bid.startswith(inst + ".") or inst.startswith(bid + "."):
            return True
    return False
