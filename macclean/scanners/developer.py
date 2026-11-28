"""Developer caches (moved to Trash) and developer commands (shown, never run)."""
from __future__ import annotations

import os

from ..model import Item
from .common import path_item

FOLDERS = [
    (("Library", "Developer", "Xcode", "DerivedData"), "Xcode build data", False, ""),
    (("Library", "Developer", "Xcode", "iOS DeviceSupport"), "Xcode device support files", False, ""),
    (("Library", "Developer", "CoreSimulator", "Caches"), "Simulator caches", False, ""),
    (("Library", "Developer", "Xcode", "Archives"), "Xcode Archives", True,
     "needed to read crash reports for builds you shipped"),
    (("Library", "Caches", "Homebrew"), "Homebrew download cache", False, ""),
    ((".npm", "_cacache"), "npm cache", False, ""),
]

COMMANDS = [
    (["docker", "system", "df"], "docker system prune", "Docker"),
    (["brew", "cleanup", "-n"], "brew cleanup", "Homebrew"),
    (["xcrun", "simctl", "list", "devices", "unavailable"], "xcrun simctl delete unavailable",
     "Unavailable simulators"),
]


def scan(env, platform, index, now):
    out = []
    for parts, label, review, why in FOLDERS:
        p = env.h(*parts)
        if os.path.isdir(p) and not os.path.islink(p):
            it = path_item("developer", p, label=label, review=review, why=why)
            if it:
                out.append(it)
    for probe, command, label in COMMANDS:
        res = platform.run(probe)
        if res is None:
            continue
        out.append(Item(category="devcommands", path="", size=0, date=None, label=label,
                        why=res.strip()[:300], extra={"command": command}))
    return out
