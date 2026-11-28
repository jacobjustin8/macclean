"""Data left behind in ~/Library by apps that are no longer installed."""
from __future__ import annotations

import os

from .. import fsutil
from ..apps import normalize_name, is_installed
from ..model import Item

FOLDERS = ["Application Support", "Containers", "Group Containers", "Preferences",
           "Saved Application State", "Caches"]

# Plain-named Application Support folders that are shared or belong to macOS.
SHARED_DENY = {"crashreporter", "addressbook", "clouddocs", "knowledge", "icloud", "google",
               "apple", "callhistorydb", "callhistorytransactions", "dock",
               "com.apple.sharedfilelist", "mobilesync", "fileprovider", "caches",
               "cloudkit", "syncservices", "accounts", "networkserviceproxy",
               "homeenergyd", "familycircle", "identityservices", "askpermission",
               "animoji", "videoconference", "quicklook", "ubiquity", "microsoft",
               "adobe", "jetbrains", "mozilla", "chromium", "creative cloud libraries"}


def scan(env, platform, index, now):
    items = []
    for folder in FOLDERS:
        base = env.h("Library", folder)
        for name in fsutil.safe_listdir(base):
            if name.startswith("."):
                continue
            path = os.path.join(base, name)
            bid = normalize_name(name)
            if bid is not None:
                if bid.startswith("com.apple.") or is_installed(bid, index):
                    continue
                vendor = ".".join(bid.split(".")[:2])
                if any(i.startswith(vendor + ".") for i in index.ids):
                    items.append(_item("leftovers_low", path, name,
                                       f"no installed app has bundle ID {bid}, but an app from "
                                       f"the same company ({vendor}) is installed"))
                else:
                    items.append(_item("leftovers", path, name,
                                       f"no installed app has bundle ID {bid}"))
            elif folder == "Application Support":
                low = name.lower()
                if low in SHARED_DENY or low in index.names:
                    continue
                items.append(_item("leftovers_low", path, name,
                                   f"no installed app named {name}"))
    return items


def _item(cat, path, name, why):
    try:
        st = os.lstat(path)
        date = st.st_mtime
    except OSError:
        date = None
    return Item(category=cat, path=path, size=fsutil.dir_size(path), date=date,
                label=name, why=why, review=True)
