"""Data types shared by the engine and the server."""
from __future__ import annotations

import os
from dataclasses import dataclass, field, asdict
from typing import Optional

CATEGORIES = [
    ("caches", "Caches"),
    ("logs", "Logs"),
    ("leftovers", "Leftovers from removed apps"),
    ("leftovers_low", "Possible leftovers — lower confidence"),
    ("downloads", "Old downloads (>90 days)"),
    ("screenshots", "Old screenshots (>30 days)"),
    ("duplicates", "Duplicates"),
    ("installers", "Old macOS installers"),
    ("unused_apps", "Unused apps (>6 months)"),
    ("backups", "iPhone/iPad backups"),
    ("developer", "Developer caches"),
    ("devcommands", "Developer commands (run yourself)"),
    ("all_apps", "All apps"),
]
CATEGORY_TITLES = dict(CATEGORIES)


@dataclass
class Env:
    """Where the user's home and the filesystem root are (tests use temp dirs)."""
    home: str
    root: str = "/"

    def h(self, *parts: str) -> str:
        return os.path.join(self.home, *parts)

    def r(self, *parts: str) -> str:
        return os.path.join(self.root, *parts)


@dataclass
class Item:
    category: str
    path: str
    size: int
    date: Optional[float]
    label: str
    why: str = ""
    review: bool = False
    group: str = ""
    keeper: bool = False
    extra: dict = field(default_factory=dict)
    id: str = ""

    def to_json(self) -> dict:
        return asdict(self)
