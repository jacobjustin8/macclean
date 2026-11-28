# All apps — design (short)

Date: 2026-11-28 · Status: draft for approval · Extends the unused-apps design

## Intent
See every app and how much space it takes, and remove big ones you don't need —
not only the unused ones.

## Decisions
- **New group "All apps"**, last in the list on the left. Every app in `/Applications`
  (plus one subfolder level) and `~/Applications`, sorted by size; each row shows size,
  last opened date (or "No record of being opened"), and Show in Finder.
- **Apple's built-in apps** (`/System/Applications`, and linked apps like Safari) are listed
  greyed out as "Part of macOS", no tick box. Their size is shown where it can be read.
- **Not reclaimable:** "All apps" is left out of the Reclaimable total, the storage bar,
  the group-count badge and "Select safe caches & logs". Its own "Select all in this group"
  is hidden, so you tick apps one by one. Group subtitle shows the total size of all apps.
- **Removing** works like Unused apps: Review badge, confirm dialog, then
  "Also remove their data?".
- **Apps in two groups:** an app can appear in both "Unused apps" and "All apps". Ticking it
  in one ticks it in the other; once moved to the Trash it disappears from both.
- "Install macOS…" apps stay in their own group and aren't repeated here.

## Approaches
- **Chosen:** a group in the existing list (least new UI, works like the other groups).
- Not chosen: a separate "Apps" tab with a full-width table.

## Calls I made
- No "select all" for this group (selecting every app is never what you want).
- Running apps are listed (unlike Unused apps) but can't be ticked: "Quit the app to remove it".

## Left to the builder
How the shared tick state between the two groups is kept, wording.
