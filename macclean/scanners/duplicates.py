"""Identical files (≥ 1 MB) in Documents, Desktop and Downloads."""
from __future__ import annotations

import hashlib
import os
import stat as statmod
from collections import defaultdict

from .. import fsutil
from ..model import Item

MIN_SIZE = 1_048_576
HEAD = 65_536
CHUNK = 1_048_576
FOLDERS = ["Documents", "Desktop", "Downloads"]  # also keeper priority, best first
SKIP_DIR_EXT = (".app", ".photoslibrary", ".bundle", ".framework", ".pkg", ".xcarchive",
                ".musiclibrary", ".tvlibrary", ".fcpbundle", ".imovielibrary", ".logicx")


def _hash(path, limit=None):
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            if limit:
                h.update(f.read(limit))
            else:
                for block in iter(lambda: f.read(CHUNK), b""):
                    h.update(block)
    except OSError:
        return None
    return h.hexdigest()


def _walk(root):
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames
                       if not d.startswith(".") and not d.lower().endswith(SKIP_DIR_EXT)]
        for n in filenames:
            if n.startswith("."):
                continue
            p = os.path.join(dirpath, n)
            try:
                st = os.lstat(p)
            except OSError:
                continue
            if not statmod.S_ISREG(st.st_mode) or fsutil.is_dataless(st) or st.st_size < MIN_SIZE:
                continue
            yield p, st


def scan(env, platform, index, now):
    by_size = defaultdict(list)
    rank = {}
    for r, folder in enumerate(FOLDERS):
        for p, st in _walk(env.h(folder)):
            by_size[st.st_size].append((p, st))
            rank[p] = r
    out = []
    for size, files in by_size.items():
        if len(files) < 2:
            continue
        by_head = defaultdict(list)
        for p, st in files:
            hh = _hash(p, HEAD)
            if hh:
                by_head[hh].append((p, st))
        for group in by_head.values():
            if len(group) < 2:
                continue
            by_full = defaultdict(list)
            for p, st in group:
                fh = _hash(p)
                if fh:
                    by_full[fh].append((p, st))
            for fh, same in by_full.items():
                if len(same) < 2:
                    continue
                same.sort(key=lambda x: (rank[x[0]], fsutil.birth_time(x[1]), x[0]))
                for i, (p, st) in enumerate(same):
                    out.append(Item(category="duplicates", path=p, size=size,
                                    date=fsutil.birth_time(st), label=os.path.basename(p),
                                    why=f"{len(same)} identical copies", group=fh[:12],
                                    keeper=(i == 0)))
    return out
