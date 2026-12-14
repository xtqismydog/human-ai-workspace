# What should travel, what should stay?

Choose by the next task and the cost of losing the item. A version can remain available on one designated machine or in verified storage without occupying every machine.

## During production

- Keep original inputs, hand edits, unique assets, accepted releases and their evidence retrievable. Use one clear owner for a large file. Prefer versioned storage and links to creating more full review copies.
- Keep the current result and, as a starting point, one useful previous revision close to hand per purpose. Protect named milestones, parallel variants and dependencies regardless of age. The size of the working set is a preference, never a deletion rule.
- Do not make every intermediate render a historical delivery. For a music-only revision prefer a mix or short audition before a full export. Test subtitles in the affected segment first. Preserve the settings, inputs and dependencies needed to rebuild an intermediate. Keep distinct final exports when actually required.
- Old successful results can leave the everyday working set after verifying an archive, a working restore path, links and evidence. Preserve the historical record. Mark a preview that was never retained as such. A summary, thumbnail, hash or expired URL cannot recreate the original.

## At a pause

Use project activity rather than system-wide input. With a runner, use the latest reliable project interaction or finished write as a baseline. In their absence observe a full quiet window (60 minutes for metadata by default, 90 for explicit byte comparisons). Project file changes are a proxy. They cannot detect reading or an invisible job. Writers can hold a project-root .workspace-busy marker during silent work. Ignore a stale plan when activity resumes. Do not assume a missing marker means safe to modify files.

The optional repository script tools/after_work.py runs in the foreground for one quiet window, rechecks the project and prints an inventory grouped by common revision folders. It neither installs a service nor modifies the project. The skill stays usable without the repository tools. A different project can remain active. An explicit request to wrap up can use a normal immediate handoff.

If reducing disk use matters, offer a review after a meaningful pause. A starting suggestion is 30 days after the last known project activity for rebuildable intermediate files. Unclear activity or modification time alone is insufficient. Keep scratch data separate from release history. A dormant project may have current deliverables that are several years old.

For each proposed cleanup, establish who owns it, which current, historical or other project references it, whether the exact item is needed and how it can be restored. Only describe something as downloadable again after checking availability, access, version and integrity. Test a restore if loss would matter. If a cache is managed by another application, prefer its own controls. Never infer permission to remove files. Report first. Any action needs authorization for the actual scope. Same-volume quarantine does not release the data.

## On another computer or AI

Read [handoff.md](handoff.md) for a small, explicit transfer. Carry only the note and inputs needed now. Leave large files, prior revisions, caches, environments and raw sessions on the owner machine unless required. A recipient needing a different input can ask for that specific file. A handoff is a temporary copy, not a new owner of shared state.

## Storage inspection

Inventory only the selected scope. Distinguish multiple paths to one file, equal independent files and merely similar revisions. Check aliases within a folder separately from independent copies elsewhere. Unseen hard links can keep data alive outside the inspected scope. Report logical bytes and limits. Never promise reclaimed space based on a duplicate count.

Keep application databases and managed attachments out of generic cleanup. When specifically asked to inspect an attachment folder, use read-only metadata, then hash and compare only as needed. Do not read messages, change application data, swap in hard links or assume an attachment can be downloaded again. Prefer the app's storage controls. A separately saved folder can be reviewed independently.

The optional repository utility `tools/space_report.py` reports these distinctions with `--show-links`, `--duplicates` and repeatable `--compare-root`. It may be absent from a skill-only install. It performs no cleanup, scheduling or transmission.
