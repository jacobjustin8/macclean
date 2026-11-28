"""Helpers shared by scanners."""
from __future__ import annotations

import os

from .. import fsutil
from ..model import Item


def path_item(category, path, label=None, why="", review=False, date=None, extra=None):
    """Build an Item for a file or folder, or None if it vanished / can't be read."""
    try:
        st = os.lstat(path)
    except OSError:
        return None
    return Item(category=category, path=path, size=fsutil.dir_size(path),
                date=date if date is not None else fsutil.birth_time(st),
                label=label or os.path.basename(path), why=why, review=review,
                extra=extra or {})


def entries(base):
    return [os.path.join(base, n) for n in fsutil.safe_listdir(base)
            if not n.startswith(".")]
