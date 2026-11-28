"""Find the data a removed app left in ~/Library, by its bundle ID."""
from __future__ import annotations

import os

from . import fsutil
from .apps import normalize_name
from .model import Item
from .scanners.leftovers import FOLDERS, SHARED_DENY


def _claimed(entry_id, index):
    """True if a still-installed app owns this ID (same ID, or a sub-ID of it)."""
    return entry_id in index.ids or any(entry_id.startswith(i + ".") for i in index.ids)


def _item(category, path, why, preselect, app_name):
    try:
        date = os.lstat(path).st_mtime
    except OSError:
        return None
    return Item(category=category, path=path, size=fsutil.dir_size(path), date=date,
                label=os.path.basename(path), why=why, review=True,
                extra={"preselect": preselect, "for_app": app_name})


def find_app_data(env, bundle_id, app_name, index):
    bid = bundle_id.lower()
    out = []
    for folder in FOLDERS:
        base = env.h("Library", folder)
        for name in fsutil.safe_listdir(base):
            path = os.path.join(base, name)
            eid = normalize_name(name)
            if eid is not None:
                if (eid == bid or eid.startswith(bid + ".")) and not _claimed(eid, index):
                    it = _item("leftovers", path, f"belongs to {app_name}", True, app_name)
                    if it:
                        out.append(it)
            elif folder == "Application Support":
                low = name.lower()
                if low == app_name.lower() and low not in SHARED_DENY and low not in index.names:
                    it = _item("leftovers_low", path, "matched by name only", False, app_name)
                    if it:
                        out.append(it)
    return out
