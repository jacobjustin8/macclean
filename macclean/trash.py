"""Move scanned items to the Trash — re-checked, never permanently deleted."""
from __future__ import annotations

import datetime as dt
import json
import os
import time

from . import fsutil, safety


def _unique_in(folder, name):
    stem, ext = os.path.splitext(name)
    candidate, n = name, 2
    while os.path.lexists(os.path.join(folder, candidate)):
        candidate = f"{stem} {n}{ext}"
        n += 1
    return os.path.join(folder, candidate)


def _check(item, env, roots):
    if item.category == "devcommands" or not item.path:
        return "commands are run by you, not by macclean"
    if "blocked" in item.extra:
        return item.extra["blocked"]
    ok, reason = safety.is_allowed(item.path, env, roots)
    if not ok:
        return f"not allowed: {reason}"
    if not os.path.lexists(item.path) or fsutil.dir_size(item.path) != item.size:
        return "changed since scan"
    return ""


def move_to_trash(items, env, platform, category_roots, log_dir=None):
    results = {it.id: {"id": it.id, "path": it.path, "ok": False, "method": "none", "error": ""}
               for it in items}
    todo = []
    for it in items:
        err = _check(it, env, category_roots)
        if err:
            results[it.id]["error"] = err
        else:
            todo.append(it)

    failed = set(platform.trash_with_finder([it.path for it in todo])) if todo else set()
    trash_dir = env.h(".Trash")
    for it in todo:
        r = results[it.id]
        if it.path not in failed and not os.path.lexists(it.path):
            r.update(ok=True, method="finder")
            continue
        try:
            os.makedirs(trash_dir, exist_ok=True)
            os.rename(it.path, _unique_in(trash_dir, os.path.basename(it.path)))
            r.update(ok=True, method="trash-folder")
        except OSError as e:
            r["error"] = f"could not move: {e.strerror or e}"

    _log([(it, results[it.id]) for it in todo if results[it.id]["ok"]],
         log_dir or env.h("Library", "Logs", "macclean"))
    return [results[it.id] for it in items]


def _log(done, log_dir):
    if not done:
        return
    try:
        os.makedirs(log_dir, exist_ok=True)
        path = os.path.join(log_dir, dt.date.today().isoformat() + ".jsonl")
        with open(path, "a", encoding="utf-8") as f:
            for it, r in done:
                f.write(json.dumps({"time": time.time(), "category": it.category,
                                    "path": it.path, "size": it.size,
                                    "method": r["method"]}, ensure_ascii=False) + "\n")
    except OSError:
        pass  # logging must never block a cleanup
