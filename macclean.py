#!/usr/bin/env python3
"""macclean — start the local cleanup page.

    python3 macclean.py            # opens the page in your browser
    python3 macclean.py --no-open  # just print the address
"""
from __future__ import annotations

import argparse
import os
import sys

if sys.version_info < (3, 9):
    sys.exit("macclean needs Python 3.9 or newer (run: xcode-select --install)")

from macclean.model import Env
from macclean.platform import MacPlatform
from macclean.server import make_server


def _watch_parent(pid, srv):
    """Stop the server when the app that started us goes away (even if it crashed)."""
    import threading
    import time

    original_ppid = os.getppid()

    def watch():
        while True:
            time.sleep(1)
            try:
                os.kill(pid, 0)
                alive = os.getppid() == original_ppid or original_ppid != pid
            except ProcessLookupError:
                alive = False
            except PermissionError:
                alive = True
            if not alive:
                srv.shutdown()
                return

    threading.Thread(target=watch, daemon=True).start()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Find reclaimable space on your Mac and move "
                                             "what you choose to the Trash.")
    ap.add_argument("--port", type=int, default=0, help="port to use (default: any free port)")
    ap.add_argument("--no-open", action="store_true", help="don't open the browser")
    ap.add_argument("--allow-non-mac", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--ready-line", action="store_true",
                    help="print 'MACCLEAN_URL <url>' as the first line (used by the Mac app)")
    ap.add_argument("--parent-pid", type=int, default=0,
                    help="exit when this process ends (used by the Mac app)")
    args = ap.parse_args(argv)

    if sys.platform != "darwin" and not args.allow_non_mac:
        print("macclean only runs on macOS.", file=sys.stderr)
        return 2

    # MACCLEAN_HOME / MACCLEAN_ROOT exist for development against a fake Mac tree only.
    home = os.environ.get("MACCLEAN_HOME") or os.path.expanduser("~")
    root = os.environ.get("MACCLEAN_ROOT") or "/"
    platform = MacPlatform()
    srv, token = make_server(Env(home=home, root=root), platform, port=args.port)
    url = f"http://127.0.0.1:{srv.server_port}/?t={token}"
    if args.ready_line:
        print(f"MACCLEAN_URL {url}", flush=True)
    else:
        print(f"macclean is running at:\n  {url}\nPress Ctrl-C to stop.", flush=True)
    if args.parent_pid:
        _watch_parent(args.parent_pid, srv)
    if not args.no_open:
        platform.open_url(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
