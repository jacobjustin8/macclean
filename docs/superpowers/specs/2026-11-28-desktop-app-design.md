# macclean desktop app — design (short)

Date: 2026-11-28 · Status: draft for approval · Extends `2026-11-28-macclean-design.md`

## Intent
Open macclean like any Mac app — a Dock icon and its own window — with no Terminal and no
browser tab. Same engine, same page design.

## Goals / non-goals / anti-goals
- **Goals:** double-click `macclean.app` (in Applications/Dock) → window with the current
  page; quitting the app stops the engine; no "bad token" tabs; Copy and Show in Finder work.
- **Non-goals:** rewriting the UI in SwiftUI; Mac App Store; paid code signing/notarization;
  auto-updates; a menu-bar mode.
- **Anti-goals:** the engine left running after the app quits; the page reachable outside
  the app's window more than it is today; a build that needs paid tools.

## Approaches
- **A (chosen):** small Swift app (AppKit window + WebKit view) that starts the existing
  Python engine in the background and shows its page. One UI to maintain; reuses tested code.
- B: rebuild the screens in SwiftUI — several times the work, two UIs to keep in sync.
- C: an AppleScript launcher that opens the browser — still a browser tab, so it misses the point.

## Decisions
- **Build without Xcode:** `./build-app.sh` uses `swiftc` from Apple's free Command Line
  Tools (already on the Mac, since `python3` works) to produce `macclean.app`, then
  copies it to `/Applications` only if asked (`--install`). Built locally, so macOS shows
  no "unidentified developer" warning on this Mac (that only applies to downloaded apps).
  The script signs ad hoc (`codesign -s -`), which is free.
- **Bundle layout:** `Contents/MacOS/macclean` (Swift), `Contents/Resources/engine/`
  (`macclean.py` + `macclean/`), `Contents/Resources/AppIcon.icns`, `Info.plist`
  (bundle ID `io.github.macclean`, minimum macOS 12).
- **Engine start:** the app runs `/usr/bin/python3 engine/macclean.py --no-open --port 0`
  with a new `--ready-line` flag that prints one line `MACCLEAN_URL <url>`; the app reads
  it, loads the URL in the window. If Python is missing or the engine fails to start within
  15 s, the window shows a plain message with the reason (and the "install Command Line
  Tools" hint).
- **Lifetime:** closing the window quits the app; quitting terminates the engine
  (SIGTERM, then SIGKILL after 3 s). The engine also exits if its parent app dies
  (it watches its parent process id).
- **Inside the window:** only the engine's own `127.0.0.1:<port>` address may load; any
  other navigation is blocked. "Copy" uses a bridge to the Mac clipboard (the web
  clipboard API isn't dependable inside an app window); the page falls back to it when present.
- **Window:** title "macclean", default 1280×860, minimum 980×640, size/position remembered.
  Standard app menu with Quit (⌘Q), Edit menu (copy/select-all), Reload (⌘R).
- **Permissions:** Full Disk Access and the Finder prompt now name **macclean** rather than
  Terminal; the page's Full Disk Access notice says "macclean" when running inside the app.
- **Icon:** a simple drive-and-sparkle icon in the design's blue, generated as a PNG here;
  the build script turns it into `.icns` with macOS's `sips` and `iconutil`.
- Running from Terminal (`python3 macclean.py`) keeps working as before.

## Limits to know
- I can't compile Swift in my workspace, so the first build happens on your Mac; if
  `swiftc` reports an error, paste it and I'll fix it.
- Sharing the app with other people later would show the "unidentified developer"
  warning (needs a paid Apple Developer account to remove).

## Left to the builder
Swift file layout, exact icon artwork, message wording.
