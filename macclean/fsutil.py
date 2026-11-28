"""Small filesystem helpers that never follow symlinks and never raise."""
from __future__ import annotations

import os
import stat as statmod

SF_DATALESS = 0x40000000  # macOS: file content lives only in iCloud


def safe_listdir(path: str) -> list:
    try:
        return sorted(os.listdir(path))
    except OSError:
        return []


def dir_size(path: str) -> int:
    """Allocated-agnostic byte size of a file or folder tree, lstat only."""
    try:
        st = os.lstat(path)
    except OSError:
        return 0
    if not statmod.S_ISDIR(st.st_mode):
        return st.st_size
    total = 0
    stack = [path]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        s = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if statmod.S_ISDIR(s.st_mode):
                        stack.append(e.path)
                    else:
                        total += s.st_size
        except OSError:
            continue
    return total


def birth_time(st) -> float:
    return getattr(st, "st_birthtime", None) or st.st_mtime


def is_dataless(st) -> bool:
    return bool(getattr(st, "st_flags", 0) & SF_DATALESS)


def fda_ok(env) -> bool:
    """True unless a Full-Disk-Access-protected folder exists but can't be read."""
    for p in (env.h("Library", "Mail"), env.h("Library", "Safari")):
        if os.path.isdir(p):
            try:
                os.listdir(p)
                return True
            except PermissionError:
                return False
            except OSError:
                continue
    return True
