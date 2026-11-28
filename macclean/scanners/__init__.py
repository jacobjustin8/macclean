"""Scanners: one module per category.

ALL is in claim order: when two scanners find the same path, the earlier
(more specific) one keeps it.
"""
from . import (developer, installers, unused_apps, backups, leftovers, caches, logs,
               screenshots, duplicates, downloads, all_apps)

ALL = [developer, installers, unused_apps, backups, leftovers, caches, logs, screenshots,
       duplicates, downloads, all_apps]
