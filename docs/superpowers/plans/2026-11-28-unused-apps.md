# Unused Apps Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add an "Unused apps (>6 months)" group and, after unused apps are trashed, offer their data (found by bundle ID) in a follow-up dialog.

**Architecture:** New scanner `scanners/unused_apps.py` using a new `Platform.last_used`. New `appdata.find_app_data()` reuses `apps.normalize_name/is_installed` and the leftover folder list. The trash API returns `related` data items, which are added to the live `Scan` so they are trashed through the existing checked path.

**Tech Stack:** Python 3.9 stdlib, vanilla JS.

**Spec:** `docs/superpowers/specs/2026-11-28-unused-apps-design.md` (extends `2026-11-28-macclean-design.md`)

## Global Constraints
- Python 3.9 compatible, stdlib only; never permanent deletion; main lists start unticked.
- Cutoff `180` days. Category key `unused_apps`, title `Unused apps (>6 months)`, all items `review=True`.
- File names rendered as text only (no `innerHTML`).

## Review Focus
1. App whose Info.plist is missing/garbled — skipped, scan continues. Test in Task 1.
2. An app bundle that's a symlink (e.g. Safari) — never listed, never allowed by safety. Tests in Task 1.
3. Data entry also claimed by another still-installed app (shared vendor helper ID) — not offered. Test in Task 2.
4. Trash where the app move fails — no data offered for that app. Test in Task 3.
5. Same data item already present in the scan as a leftover — reused (same id), not duplicated. Test in Task 3.

---

### Task 1: Platform.last_used, safety, unused-apps scanner

**Files:** Modify `macclean/platform.py`, `macclean/safety.py`, `macclean/model.py`, `macclean/scanners/__init__.py`, `tests/helpers.py`; Create `macclean/scanners/unused_apps.py`; Test `tests/test_unused_apps.py`, `tests/test_safety.py`

**Interfaces:**
- Produces: `Platform.last_used(paths: list[str]) -> dict[str, float]` (mdls `kMDItemLastUsedDate`, same batching/parsing as `date_added`; FakePlatform attr `used`). `safety.is_allowed` also allows `<root>/Applications/*.app` and `<root>/Applications/<dir>/*.app` (not symlinks). `CATEGORIES` gains `("unused_apps", "Unused apps (>6 months)")` after `installers`. `scanners.ALL` gains `unused_apps` after `installers`. Items: `extra={"bundle_id": <lower id>, "app_name": <name>}`, `date` = last used or None, `why` = `"Last opened <YYYY-MM-DD>"` or `"No record of being opened"`.

- [ ] Tests: old app (last used 200 days) listed with size; recent (10 days) not; never-used app added 400 days ago listed with "No record"; never-used app added 30 days ago not; running bundle ID skipped; `Install macOS X.app` skipped; symlinked app skipped; broken plist skipped; app in `/Applications/Utilities/` found; safety allows `<root>/Applications/Foo.app` and `<root>/Applications/Sub/Foo.app`, denies `<root>/Applications/Foo.app/Contents/x` and a symlinked app.
- [ ] Run → FAIL; implement; run → PASS; full suite PASS; commit `feat: unused apps group`.

### Task 2: Find an app's data

**Files:** Create `macclean/appdata.py`; Test `tests/test_appdata.py`

**Interfaces:**
- Consumes: `apps.build_index`, `apps.normalize_name`, `apps.is_installed`, `scanners.leftovers.FOLDERS`, `SHARED_DENY`.
- Produces: `find_app_data(env, bundle_id: str, app_name: str, index) -> list[Item]` — `index` built after removal. Entries in the leftover folders whose normalized ID equals `bundle_id` or starts with `bundle_id + "."` and are not `is_installed` → `Item(category="leftovers", review=True, extra={"preselect": True, "for_app": app_name}, why="belongs to <app_name>")`. Application Support entries whose name lowercased equals `app_name.lower()`, not in `SHARED_DENY`, not in `index.names` → `category="leftovers_low"`, `extra={"preselect": False, "for_app": app_name}`, `why="matched by name only"`.

- [ ] Tests: ID match in Preferences (`.plist`), Caches, Group Containers (`group.` prefix) and Containers found and preselected; helper `bid.helper` found; unrelated `com.other.app` not found; entry whose ID belongs to a still-installed app (`bid.shared` where index has `bid.shared`) not offered; name-only `Application Support/Sketch` found unpreselected; name folder matching another installed app not offered.
- [ ] FAIL → implement → PASS → suite → commit `feat: find an app's data by bundle ID`.

### Task 3: Trash API returns related data; Scan.add

**Files:** Modify `macclean/scan.py`, `macclean/server.py`; Test `tests/test_server.py`, `tests/test_scan.py`

**Interfaces:**
- Produces: `Scan.add(items: list[Item]) -> list[Item]` — assigns ids, drops unsafe, returns the stored items (existing item with same id reused). `/api/trash` response gains `"related": [{"app": str, "items": [item_json...]}]` only for successfully moved `unused_apps` items whose lookup found something.

- [ ] Tests: `Scan.add` of an item already present returns the existing one, no duplicate; unsafe item dropped. Server: scan finds an unused app (FakePlatform `used` old) + its Preferences plist; trash the app → response `related[0].app == "Foo"` with the plist item preselected; trashing that related id then succeeds; when Finder and fallback both fail for the app (make `.Trash` a file), `related` is empty.
- [ ] FAIL → implement → PASS → suite → commit `feat: offer an app's data after removing it`.

### Task 4: Page

**Files:** Modify `macclean/web/index.html`, `tests/test_entry.py`

- [ ] Test: page contains `id="appdata"` dialog and no `innerHTML`.
- [ ] Add `GROUP_INFO.unused_apps` (icon `i-box`-style app icon, review, description per spec). After trash, merge `related` items into `state.results` categories (by category key, skip ids already present); if any related, show `#appdata` dialog grouped per app with checkboxes (`checked = extra.preselect`), "Keep the data" / "Move these to Trash" (calls `/api/trash` with ticked ids, then shows the normal result). Otherwise show normal result.
- [ ] Browser check against mock Mac with an old unused app + its data. Suite PASS. Commit `feat: unused apps in the page with data follow-up`.
