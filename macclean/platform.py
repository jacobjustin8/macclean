"""Every macOS-specific call lives here, so the engine can be tested elsewhere."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import webbrowser
from datetime import datetime, timezone


def _parse_mdls_date(s: str):
    s = s.strip()
    if not s or s == "(null)":
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S %z").timestamp()
    except ValueError:
        return None


class MacPlatform:
    def _out(self, cmd, timeout=20):
        if not shutil.which(cmd[0]):
            return None
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.SubprocessError):
            return None
        return r.stdout if r.returncode == 0 else None

    def _mdls_dates(self, paths, attr):
        out = {}
        for i in range(0, len(paths), 200):
            chunk = paths[i:i + 200]
            # -raw prints values separated by NUL, in argument order.
            raw = self._out(["mdls", "-raw", "-name", attr, *chunk], timeout=60)
            if raw is None:
                continue
            for p, v in zip(chunk, raw.split("\0")):
                t = _parse_mdls_date(v)
                if t is not None:
                    out[p] = t
        return out

    def date_added(self, paths):
        return self._mdls_dates(paths, "kMDItemDateAdded")

    def last_used(self, paths):
        return self._mdls_dates(paths, "kMDItemLastUsedDate")

    def screenshot_paths(self):
        home = os.path.expanduser("~")
        raw = self._out(["mdfind", "-onlyin", home, "kMDItemIsScreenCapture == 1"], timeout=60)
        if raw is None:
            return None
        return [l for l in raw.splitlines() if l]

    def screenshot_dir(self):
        raw = self._out(["defaults", "read", "com.apple.screencapture", "location"])
        if not raw:
            return None
        return os.path.expanduser(raw.strip())

    def running_bundle_ids(self):
        raw = self._out(["lsappinfo", "list"])
        if not raw:
            return set()
        return {m.lower() for m in re.findall(r'bundleID="([^"]+)"', raw)}

    def available_capacity(self, path):
        """Free space as macOS Finder/System Settings shows it (includes purgeable space)."""
        script = ("ObjC.import('Foundation');"
                  "var k='NSURLVolumeAvailableCapacityForImportantUsageKey';"
                  "var u=$.NSURL.fileURLWithPath(" + json.dumps(path) + ");"
                  "var d=u.resourceValuesForKeysError($([k]), null);"
                  "String(ObjC.unwrap(d.objectForKey(k)))")
        raw = self._out(["osascript", "-l", "JavaScript", "-e", script])
        try:
            n = int(float((raw or "").strip()))
        except ValueError:
            return None
        return n if n > 0 else None

    def volume_name(self, path):
        raw = self._out(["diskutil", "info", "-plist", path])
        if not raw:
            return None
        try:
            import plistlib
            name = plistlib.loads(raw.encode()).get("VolumeName")
        except Exception:
            return None
        return name if isinstance(name, str) and name else None

    def run(self, cmd, timeout=20):
        return self._out(cmd, timeout=timeout)

    def trash_with_finder(self, paths):
        """Ask Finder to trash paths (so Put Back works). Returns paths that failed."""
        if not paths:
            return []
        if self._osascript_delete(paths):
            return []
        # Batch failed: find out which ones by trying individually.
        return [p for p in paths if os.path.lexists(p) and not self._osascript_delete([p])]

    def _osascript_delete(self, paths) -> bool:
        cmd = osascript_trash_cmd(paths)
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.SubprocessError):
            return False
        return r.returncode == 0

    def app_icon_png(self, app_path, cache_dir):
        """A 64-px PNG of the app's icon (as Finder shows it), cached; None if unavailable."""
        import hashlib
        import plistlib
        try:
            mtime = os.stat(app_path).st_mtime
        except OSError:
            return None
        key = hashlib.sha1(f"{app_path}\0{mtime}".encode()).hexdigest()
        out = os.path.join(cache_dir, key + ".png")
        if os.path.isfile(out):
            with open(out, "rb") as f:
                return f.read()
        try:
            os.makedirs(cache_dir, exist_ok=True)
        except OSError:
            return None
        icns = None
        try:
            with open(os.path.join(app_path, "Contents", "Info.plist"), "rb") as f:
                name = plistlib.load(f).get("CFBundleIconFile")
            if isinstance(name, str) and name:
                if not name.endswith(".icns"):
                    name += ".icns"
                candidate = os.path.join(app_path, "Contents", "Resources", name)
                if os.path.isfile(candidate):
                    icns = candidate
        except Exception:
            pass
        if icns and shutil.which("sips"):
            self._quiet(["sips", "-s", "format", "png", "-Z", "64", icns, "--out", out])
        if not os.path.isfile(out) and shutil.which("osascript"):
            # Apps whose icon lives in an asset catalog: ask macOS for the icon Finder shows.
            self._quiet(["osascript", "-l", "JavaScript", "-e", _ICON_JXA, app_path, out])
        if not os.path.isfile(out):
            return None
        with open(out, "rb") as f:
            data = f.read()
        return data if data else None

    def _quiet(self, cmd):
        try:
            subprocess.run(cmd, capture_output=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            pass

    def open_privacy_settings(self):
        """Open System Settings at Privacy & Security → Full Disk Access (fixed address)."""
        subprocess.run(["open", PRIVACY_FDA_URL], capture_output=True)

    def reveal(self, path):
        subprocess.run(["open", "-R", path], capture_output=True)

    def open_url(self, url):
        webbrowser.open(url)


_ICON_JXA = """
ObjC.import('AppKit');
function run(argv) {
  var img = $.NSWorkspace.sharedWorkspace.iconForFile(argv[0]);
  img.size = $.NSMakeSize(64, 64);
  var rep = $.NSBitmapImageRep.imageRepWithData(img.TIFFRepresentation);
  var png = rep.representationUsingTypeProperties($.NSBitmapImageFileTypePNG, $.NSDictionary.dictionary);
  png.writeToFileAtomically(argv[1], true);
  return 'ok';
}
"""

PRIVACY_FDA_URL = "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"


def osascript_trash_cmd(paths):
    """Paths go in argv (all absolute, so none look like options) — never interpolated into AppleScript source."""
    return ["osascript",
            "-e", "on run argv",
            "-e", "repeat with p in argv",
            "-e", 'tell application "Finder" to delete (POSIX file (p as text))',
            "-e", "end repeat",
            "-e", "end run",
            *paths]
