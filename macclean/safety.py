"""The rules that decide what may ever be suggested or moved."""
from __future__ import annotations

import fnmatch
import os

from .model import Env

# Relative to the filesystem root.
ROOT_DENY = ["System", "usr", "bin", "sbin", "private", "Library/Apple",
             "Library", "Applications"]
# Relative to home.
HOME_DENY = ["Library/Keychains", "Library/Mobile Documents", "Library/Mail",
             "Library/Messages", "Library/CloudStorage", "Library/Accounts",
             "Library/Cookies"]
INSTALLER_GLOB = "Install macOS*.app"


def _under(path: str, base: str) -> bool:
    base = base.rstrip(os.sep)
    return path == base or path.startswith(base + os.sep)


def is_allowed(path: str, env: Env, category_roots) -> tuple:
    if not path or not os.path.isabs(path):
        return False, "not an absolute path"
    if os.sep + ".." + os.sep in path + os.sep or path.endswith(os.sep + ".."):
        return False, "path contains '..'"
    p = os.path.normpath(path)
    home = os.path.normpath(env.home)
    if p == home:
        return False, "home folder itself"
    for r in category_roots:
        if p == os.path.normpath(r):
            return False, "a whole category folder"
    if fnmatch.fnmatch(os.path.basename(p), "*.photoslibrary"):
        return False, "Photos library"
    for rel in HOME_DENY:
        if _under(p, os.path.join(home, rel)):
            return False, "protected location"
    apps = os.path.normpath(env.r("Applications"))
    parent = os.path.dirname(p)
    if p.endswith(".app") and (parent == apps or os.path.dirname(parent) == apps):
        if os.path.islink(p) or os.path.islink(parent):
            return False, "linked app (part of macOS)"
        return True, ""
    if _under(p, home):
        return True, ""
    for rel in ROOT_DENY:
        if _under(p, os.path.normpath(env.r(rel))):
            return False, "system location"
    return False, "outside your home folder"
