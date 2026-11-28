"""'Install macOS …' apps in /Applications."""
from __future__ import annotations

import fnmatch
import os
import plistlib

from .common import path_item, entries


def scan(env, platform, index, now):
    out = []
    for p in entries(env.r("Applications")):
        if not fnmatch.fnmatch(os.path.basename(p), "Install macOS*.app") or os.path.islink(p):
            continue
        try:
            with open(os.path.join(p, "Contents", "Info.plist"), "rb") as f:
                info = plistlib.load(f)
        except Exception:
            continue
        if not str(info.get("CFBundleIdentifier", "")).startswith("com.apple.InstallAssistant"):
            continue
        label = info.get("CFBundleDisplayName") or info.get("CFBundleName") or os.path.basename(p)
        it = path_item("installers", p, label=label,
                       why="macOS installer; can be downloaded again from Apple")
        if it:
            out.append(it)
    return out
