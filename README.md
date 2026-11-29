# macclean

A careful, open-source cleanup tool for your Mac. It finds space you can free up, shows you
**every item** it found and why, and moves only what you tick to the **Trash** — it never
deletes anything permanently, and nothing ever leaves your Mac.

- **Caches & logs** — app caches and log files (caches of open apps are left alone)
- **Leftovers from removed apps** — settings and data apps left behind in `~/Library`
- **Old downloads** (> 90 days) and **old screenshots** (> 30 days)
- **Duplicates** — identical files; you pick which copies go, the last copy always stays
- **Old macOS installers** and **iPhone/iPad backups**
- **Developer caches** — Xcode, Homebrew, npm (plus Docker/Homebrew commands to run yourself)
- **Unused apps** (not opened in 6 months) and **All apps** with sizes and icons — remove an app,
  then choose whether to remove its data too

## Install the Mac app

1. Download `macclean-…-mac.zip` from the [latest release](https://github.com/jacobjustin8/macclean/releases/latest).
2. Double-click the zip, then drag **macclean** into **Applications**.
3. **First launch (one time):** macclean isn't signed with a paid Apple Developer account, so
   macOS stops it the first time. Open it once, click **Done**, then go to
   **System Settings → Privacy & Security**, scroll down and click **Open Anyway** next to macclean.

Requirements: macOS 12 or later, and Python 3 from Apple's free Command Line Tools. If it's
missing, macclean tells you; install it by running `xcode-select --install` in Terminal.

### Permissions you'll see

- **Full Disk Access** — needed to see things like iPhone backups. macclean shows a button that
  opens the right page in System Settings; turn it on for **macclean**, then quit and reopen it.
- **"macclean wants to control Finder"** — allow it, so items go to the Trash with **Put Back**
  available. If you refuse, macclean moves items into `~/.Trash` itself (no Put Back for those).

## Run it in your browser instead

No app needed — just Python 3 (see above):

```bash
git clone https://github.com/jacobjustin8/macclean.git   # or "Download ZIP" on GitHub and unzip
cd macclean
python3 macclean.py
```

Your browser opens the macclean page; press **Ctrl-C** in Terminal to stop. The page is served
only to your own Mac (`127.0.0.1`) and protected by a one-time key — nobody else on your network
can open it.

## How to use it

1. Click **Scan**. Scanning only reads; nothing changes.
2. Pick a group on the left, look through the items (use **Show in Finder** if unsure), tick what
   you want gone.
3. Click **Move to Trash** and confirm.
4. Empty the Trash when you're happy — that's when the space is actually freed.

## Safety

- Scanning never changes anything. Nothing is pre-ticked.
- Never touched: `/System`, `/usr`, `/Library`, apps that are part of macOS, your Keychains,
  iCloud Drive, Mail, Messages, Photos libraries, or a whole folder like `~/Downloads` itself.
- Items marked **Review** (leftovers, backups, apps) deserve a second look before you remove them.
- Before moving, every item is checked again; anything that changed since the scan is skipped.
- You can never remove every copy of a duplicate file.
- Everything moved is logged to `~/Library/Logs/macclean/<date>.jsonl`.
- No network access, no accounts, no analytics.

## Build the app yourself

Needs Apple's Command Line Tools (no Xcode):

```bash
./build-app.sh            # builds build/macclean.app
./build-app.sh --install  # builds and copies it to /Applications
```

A self-built app opens without the security prompt.

## Development

```bash
python3 -m unittest discover -s tests -v
```

- Python 3.9+, standard library only. The engine (`macclean/`) knows nothing about the page,
  so other front ends can be added.
- The page is `macclean/web/index.html` (plain HTML/CSS/JS, no internet resources).
- The Mac app is `app/main.swift`: a window that starts the engine and shows its page.
- Design notes and plans live in `docs/superpowers/`.
- To test against a fake Mac folder: `MACCLEAN_HOME=… MACCLEAN_ROOT=… python3 macclean.py --allow-non-mac`.

### Releasing

Push a version tag and GitHub builds the Mac app and publishes it on the Releases page:

```bash
git tag v0.1.0
git push origin v0.1.0
```

Remember to bump the version in `app/Info.plist` and `macclean/__init__.py` first.

## License

[MIT](LICENSE) © 2026 Justin Jacob
