# Desktop App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A `macclean.app` (Swift AppKit + WKWebView) that starts the existing engine and shows its page in its own window.

**Architecture:** The engine gains `--ready-line` (prints `MACCLEAN_URL <url>`) and `--parent-pid` (exits when the app dies). `app/main.swift` launches `/usr/bin/python3 Resources/engine/macclean.py`, reads the ready line, loads it in a WKWebView, restricts navigation to that origin, bridges Copy to NSPasteboard, and terminates the engine on quit. `build-app.sh` compiles with `swiftc` and assembles the bundle.

**Tech Stack:** Python 3.9 stdlib; Swift 5 (AppKit, WebKit) via Command Line Tools; bash.

**Spec:** `docs/superpowers/specs/2026-11-28-desktop-app-design.md`

## Global Constraints
- No Xcode, no paid tools: `swiftc`, `codesign -s -`, `sips`, `iconutil` only. macOS 12 minimum (`-target` arm64/x86_64 `-apple-macos12.0`, universal via `lipo` when both compile).
- Bundle ID `io.github.macclean`; window 1280×860 default, 980×640 minimum; engine start timeout 15 s; terminate SIGTERM then SIGKILL after 3 s.
- Only `http://127.0.0.1:<engine port>` may load in the window.
- `python3 macclean.py` from Terminal keeps working unchanged.

## Review Focus
1. Engine never prints the ready line (Python missing / crash) — window shows the reason, not a blank page. (Swift; manual check on Mac.)
2. App force-quit / crash — engine exits by itself via parent watch. Test in Task 1.
3. Ready line arrives split across pipe reads — app buffers until newline. (Swift; code review.)
4. Clipboard inside the window — page uses the bridge when present, browser API otherwise. Test in Task 2.
5. Spaces in the bundle path (e.g. a folder named "My Apps") — engine path passed as argv, not a shell string. (Swift; code review.)

---

### Task 1: Engine flags
**Files:** Modify `macclean.py`, `macclean/server.py`; Test `tests/test_entry.py`, `tests/test_server.py`
- Produces: `--ready-line` → first stdout line exactly `MACCLEAN_URL http://127.0.0.1:<port>/?t=<token>` (flushed). `--parent-pid N` → background thread checks every 1 s; when `os.kill(N, 0)` fails, shuts the server down and exits 0. Env `MACCLEAN_APP=1` → `/api/summary` includes `"in_app": true` (else false).
- [ ] Tests: ready line printed and server answers `/api/summary` with the token from it; with `--parent-pid` of a `sleep 1` process the engine exits within 6 s; `in_app` false by default, true with env var.
- [ ] FAIL → implement → PASS → suite → commit `feat: engine flags for the desktop app`.

### Task 2: Page adjustments
**Files:** Modify `macclean/web/index.html`; Test `tests/test_entry.py`
- [ ] Test: page contains `messageHandlers` and `in_app`.
- [ ] `copy()` uses `window.webkit.messageHandlers.copy.postMessage(text)` when present; FDA notice step 2 reads "Turn it on for macclean" when `summary.in_app`, else the Terminal wording. Commit `feat: page works inside the app window`.

### Task 3: Swift app, icon, build script
**Files:** Create `app/main.swift`, `app/Info.plist`, `app/AppIcon.png` (1024², generated with PIL), `build-app.sh`; Test `tests/test_app_files.py`
- [ ] Tests: `Info.plist` parses with `plistlib`, has `CFBundleIdentifier == "io.github.macclean"`, `LSMinimumSystemVersion == "12.0"`, `CFBundleExecutable == "macclean"`, `CFBundleIconFile == "AppIcon"`; `bash -n build-app.sh` exits 0; `main.swift` mentions `--ready-line`, `--parent-pid`, `MACCLEAN_URL`, `NSPasteboard`, `decidePolicyFor`; icon is 1024×1024 PNG.
- [ ] Build script: checks `swiftc`; compiles per arch, `lipo` if both; assembles `build/macclean.app` (MacOS, Resources/engine with `macclean.py` + `macclean/` minus `__pycache__`, icon via `sips`+`iconutil`, Info.plist); `codesign --force --deep -s -`; `--install` copies to `/Applications` (replacing via `ditto` into a temp then `mv`; asks before replacing an existing copy).
- [ ] FAIL → implement → PASS → commit `feat: macOS app wrapper and build script`.

### Task 4: README
- [ ] "Desktop app" section: build, install, first-run permissions (Full Disk Access for macclean, Finder prompt), uninstall. Commit `docs: desktop app`.
