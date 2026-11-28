# macclean — design

Date: 2026-11-28 · Status: draft for approval

## 1. Intent

A personal Mac cleanup tool. It finds disk space being wasted by temp files,
caches, leftover data from apps that were uninstalled, old downloads, old
screenshots, duplicates, old macOS installers, old iPhone/iPad backups and
developer caches — shows exactly what it found — and moves only what the user
ticks to the Trash.

It is built first for the owner's own Mac. If it proves good, it will be
open-sourced, so it must be safe on a stranger's Mac and the code must be easy
to read and audit.

## 2. Goals, non-goals, anti-goals

**Goals**
- One command starts it; a local web page in the browser is the whole UI.
- Scan is read-only. Nothing changes until the user ticks items and confirms.
- Every finding is listed item by item, with size, date, location, a
  "Show in Finder" button, and (where not obvious) why it was flagged.
- Disk summary at the top: disk size, free space, size of current selection.
- Removal = move to the real Trash (with Finder "Put Back" when possible).
- A log of everything moved.
- Engine is separate from the UI, so a SwiftUI (or other) front end can be
  added later without rewriting it.

**Non-goals (v1)**
- Mac App Store distribution (sandboxing makes leftover cleanup impossible).
- System-level caches/logs, anything under `/System`, `/Library` (except the
  macOS installers in `/Applications`), other users' home folders.
- Uninstalling apps, scheduled or automatic cleaning.
- Running cleanup commands for the user (brew/docker/simctl) — v1 shows them.
- Deferred to later: large-file finder, "protected" list, Mail/Messages
  attachments, browser caches, leftover login items/launch agents, SwiftUI app.

**Anti-goals — failure even if it "works"**
- Deleting or suggesting anything that a working app or the user still needs
  without making that clear (especially a false "leftover" match).
- Any permanent deletion.
- Anything pre-ticked.
- The page being reachable or controllable by anything other than the user on
  this Mac.
- Triggering mass iCloud downloads while scanning.

## 3. Constraints

- macOS 12+ target. Python 3.9+ (the version Apple's Command Line Tools
  ship), **standard library only** — no pip installs.
- Needs Full Disk Access granted to the app that runs it (Terminal/iTerm) to
  see iPhone backups and some `~/Library` folders. Must detect missing access
  and say how to grant it, not fail silently.
- Moving items via Finder triggers a one-time macOS "Terminal wants to control
  Finder" prompt.
- Must be testable on Linux (development machine): macOS-only calls sit behind
  a small interface with fakes.

## 4. Approaches considered

| | Approach | Trade-off |
|---|---|---|
| A | Swift engine + SwiftUI app | Most native, slowest to build, needs Xcode, uncertain whether wanted |
| B | Command-line tool only | Fastest, very auditable, but no visual review of items |
| C | Engine + CLI first, SwiftUI later | Proven engine first, app later |
| **Chosen** | **Engine + small local web page** | Visual review without committing to SwiftUI; engine stays reusable |

User chose the engine with a small web UI; SwiftUI is undecided and deferred.
Python (stdlib) was the builder's call: zero dependencies, readable for
contributors, has an HTTP server built in, testable here.

## 5. Decisions

### 5.1 Running it
`python3 macclean.py` → picks a free port on `127.0.0.1`, generates a random
token, opens `http://127.0.0.1:<port>/?t=<token>` in the default browser.
Ctrl-C stops it. `--no-open` and `--port` flags.

### 5.2 Web security
- Bind `127.0.0.1` only.
- Every API call must carry the token (header `X-Macclean-Token`); else 403.
- Reject requests whose `Host` header isn't `127.0.0.1:<port>` / `localhost:<port>`
  (DNS-rebinding guard). No CORS headers.
- State-changing calls are POST only.

### 5.3 Categories and rules
Each path belongs to exactly one category (more specific wins, e.g. the
Homebrew cache goes to Developer, not Caches). Ages use "date added" where
macOS records it (`mdls kMDItemDateAdded`, batched), else file birth time.

| Category | What | Rule | Review flag |
|---|---|---|---|
| Caches | `~/Library/Caches/*` top-level entries | All; skip entries for apps currently running (via `lsappinfo`), shown greyed "quit app to clean" | no |
| Logs | `~/Library/Logs/*` | All, except macclean's own log folder | no |
| Leftovers from removed apps | Entries in `~/Library/{Application Support,Containers,Group Containers,Preferences,Saved Application State,Caches}` | See 5.4 | **yes** |
| Old downloads | Top-level items in `~/Downloads` | Date added > 90 days | no |
| Old screenshots | Files with `kMDItemIsScreenCapture == 1` (via `mdfind`, locale-independent); fallback name patterns "Screenshot*", "Screen Shot*", "Screen Recording*" in the screenshot folder (`defaults read com.apple.screencapture location`, else Desktop) | Older than 30 days | no |
| Duplicates | Files ≥ 1 MB in `~/Downloads`, `~/Desktop`, `~/Documents` | Group by size → hash first 64 KB → full SHA-256. Skip bundles/packages (`.app`, `.photoslibrary`, etc.), symlinks and iCloud-only files (`SF_DATALESS`) | keeper kept unticked |
| Old macOS installers | `/Applications/Install macOS*.app` whose bundle ID starts `com.apple.InstallAssistant` | All; may ask for admin password when moved | no |
| iPhone/iPad backups | `~/Library/Application Support/MobileSync/Backup/*` | All; show device name and last backup date from the backup's `Info.plist` | **yes** |
| Developer caches | Xcode `DerivedData`, `iOS DeviceSupport`, `CoreSimulator/Caches`; Xcode `Archives` (review); `~/Library/Caches/Homebrew`; `~/.npm/_cacache` | Folders that exist; size shown | Archives only |
| Developer commands (report only) | Docker (`docker system df`), Homebrew (`brew cleanup -n`), unavailable simulators (`xcrun simctl list`) | Show reclaimable size if the tool is installed, plus the exact command to run with a Copy button | n/a |

Duplicate keeper rule: prefer the copy in Documents, then Desktop, then
Downloads; tie → oldest. All other copies listed, unticked.

### 5.4 Leftover detection (highest risk)
- Build the set of installed bundle IDs by reading `Info.plist`
  (`CFBundleIdentifier`) of every `.app` in `/Applications`, `~/Applications`,
  `/System/Applications` and one level of subfolders, including apps nested in
  them (`Contents/Library/LoginItems`, `Contents/Helpers`, etc.).
- Also collect installed app display names.
- An entry is a **leftover** if its name, after stripping known prefixes
  (`group.`, a 10-char team ID + `.`) and a `.plist`/`.savedState` suffix, is a
  reverse-DNS ID that is not an installed ID, not a prefix-extension of one
  (`com.foo.app.helper` matches `com.foo.app`), and not `com.apple.*`.
- Plain-named folders in Application Support (e.g. "Spotify") that match no
  installed app name go into a separate **"Possible leftovers — lower
  confidence"** group.
- Every leftover shows a "why" line, e.g. "no installed app has bundle ID
  com.spotify.client".
- Never pre-ticked. A short denylist of known shared folders
  (`CrashReporter`, `AddressBook`, `CloudDocs`, `Knowledge`, `iCloud`, `Google`
  [shared by multiple apps], etc.) is never flagged.

### 5.5 Removal
- Client sends **item IDs from the latest scan**, never paths. Server looks the
  IDs up, re-checks each item still exists with the same size/mtime (lstat,
  never following symlinks), and that it passes the safety denylist.
- Move via Finder (`osascript`, batched) so "Put Back" works. Fallback if
  Finder automation is denied: move into `~/.Trash` with a unique name (no Put
  Back) and say so.
- Items that fail (e.g. protected `Containers`) are reported per item; the
  rest proceed.
- Absolute denylist, checked at scan and at removal: `/System`, `/usr`, `/bin`,
  `/sbin`, `/private`, `/Library/Apple`, `~/Library/Keychains`,
  `~/Library/Mobile Documents`, `~/Library/Mail`, `~/Library/Messages`,
  `~/Pictures/*.photoslibrary`, the user's home folder itself, and any
  category root itself (e.g. never `~/Downloads` as a whole).
- Log: one JSON line per moved item (time, category, original path, size,
  method) in `~/Library/Logs/macclean/`.

### 5.6 Page
Single static `index.html` (vanilla HTML/CSS/JS, no CDN). Layout:

```
 macclean     Disk 494 GB · Free 61 GB · Selected 0 B (frees space after emptying Trash)   [Scan]
 ⚠ Full Disk Access is off — some items can't be seen. [How to turn it on]
 ▾ Caches & logs                 3.2 GB   ☐ all
   ☐ com.spotify.client   640 MB   Nov 2   ~/Library/Caches   [Show in Finder]
 ▸ Leftovers from removed apps   1.1 GB   ⚠ review
 ▸ Old downloads (>90 days)      4.8 GB
 ...
 ▸ Developer commands            (run yourself)  docker system prune  [Copy]
 Selected: 0 items, 0 B                          [Move to Trash]
```
- Categories collapsible; items sortable by size/date/name; long lists paged
  (show first 200, "show more").
- Confirmation dialog listing count and total before moving.
- After moving: results per item, and a reminder that space is freed only once
  the Trash is emptied.
- Scan progress shown per category (scan runs in a background thread; page
  polls).

### 5.7 API (JSON)
`GET /api/summary` · `POST /api/scan` · `GET /api/scan/status` ·
`GET /api/results` · `POST /api/trash {ids:[]}` · `POST /api/reveal {id}`
(`open -R`).

### 5.8 Code layout
```
macclean.py            entry point / CLI flags
macclean/
  model.py             Item, Category dataclasses
  platform.py          macOS calls (mdls, mdfind, lsappinfo, osascript, defaults) + fake for tests
  safety.py            denylist, path validation
  scanners/            one module per category
  apps.py              installed-app/bundle-ID index
  trash.py             removal + log
  server.py            HTTP server, token, routes
  web/index.html
tests/                 unittest, fake home folders built in temp dirs
```
All scanners take the home/root paths as parameters.

### 5.9 Testing
Stdlib `unittest`. Fake directory trees for every scanner; leftover matching
gets the most cases (helpers, group containers, team-ID prefixes, Apple IDs,
plain names). Safety tests: denylisted paths are rejected at scan and at
removal; stale IDs and changed files are rejected; symlinks are not followed.
Server tests: missing token → 403, bad Host → 403, GET on POST routes → 405.

## 6. Builder's calls (flagged for review)
- Python stdlib instead of Swift.
- Thresholds: downloads 90 days, screenshots 30 days, duplicates ≥ 1 MB.
- Caches of running apps are skipped (safety; not requested but kept).
- Developer commands (Docker/brew/simctl) are shown, not run.
- Xcode Archives and iPhone backups marked "review".
- Name "macclean"; licence chosen at open-source time.

## 7. Left to the builder
Visual styling, exact module split, port choice, paging size, wording.
