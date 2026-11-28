# Unused apps — design (short)

Date: 2026-11-28 · Status: draft for approval · Extends `2026-11-28-macclean-design.md`

## Intent
Find apps the user hasn't opened in a long time so they can remove them, then offer to
remove that app's data right after. Free space, without the risk of a blind uninstaller.

## Goals / non-goals / anti-goals
- **Goal:** new group **"Unused apps (>6 months)"**: name, size, last opened date.
- **Goal:** after unused apps are moved to the Trash, ask once: "Also remove their data?"
  with the matching items listed.
- **Non-goal:** name-based searching across the disk (approach B), system-wide data in
  `/Library`, login items / launch agents (still deferred).
- **Anti-goal:** listing an app that's in daily use, offering data another installed app
  still uses, or removing data the user didn't see listed.

## Approaches
- **A (chosen by user):** remove the app first; afterwards, find its data by bundle ID using
  the same rules as the leftover scan; offer it in a dialog.
- B: also search by app name everywhere — rejected: false matches on a cleanup tool.
- Removing app + data in one step — rejected by user in favour of app first, then ask.

## Decisions
**Which apps are listed**
- `.app` bundles in `/Applications`, one subfolder level of it, and `~/Applications`.
  Symlinks skipped (this also skips Safari, which lives on the read-only system volume).
  Nothing under `/System`. "Install macOS…" apps stay in their own group.
- Last opened = Spotlight `kMDItemLastUsedDate` (batched `mdls`, like date added).
- Listed when last opened > **180 days** ago; or when never opened/unknown **and** the
  app has been on the Mac > 180 days (date added, else file date) — shown as
  "Never opened (or unknown)".
- Skipped: apps running during the scan; apps whose bundle ID can't be read.
- Every item marked **Review**; `why` says "Last opened <date>" or "No record of being opened".
  Item stores the bundle ID and app name for the data step.
- Safety: `/Applications/*.app` and `/Applications/<folder>/*.app` (not symlinks) become
  allowed paths; everything else outside home stays denied.

**After moving apps to the Trash**
- For each unused app that was actually moved: rebuild the installed-app index (so the
  removed app no longer counts), then look in the six `~/Library` folders the leftover
  scan uses for entries whose bundle ID equals the app's ID or starts with `<id>.`,
  and that no still-installed app claims → **ticked** in the dialog.
- Application Support folders named exactly like the app (case-insensitive), not on the
  shared-folder list and not matching another installed app → listed **unticked**,
  "matched by name only".
- Found items join the current scan (Leftovers groups) with normal IDs, so moving them
  goes through the same re-checks, safety rules and log as everything else.
- Dialog: per app, its items with size and folder; buttons **Keep the data** /
  **Move these to Trash**. Keeping = they simply stay listed under Leftovers.
- If nothing is found, the normal "moved to the Trash" message is shown with no question.

**Calls I made (please check)**
- 6-month cutoff; never-opened apps only after 6 months on the Mac.
- Running apps skipped; whole group marked Review.
- Bundle-ID matches pre-ticked inside the dialog (the user just chose to remove that app);
  name-only matches never pre-ticked. The main lists still start with nothing ticked.

## Left to the builder
API shape (extend the trash response vs a separate call), dialog layout, wording.
