# File ownership and review lifecycle

Read before substantial file organization, artifact replacement, or publishing.

For a revision of one existing local file use [the stable-path procedure](revision.md). Verify the original path before reporting success. A locked file is pending, even if a renamed sibling opens or the index points at it.

## Map roles onto the actual project

| Role | Reuse first | Contract |
| --- | --- | --- |
| Human entry | README, PROJECT_CARD, existing index | Where to look now; stable scope; live-state pointer |
| Inputs | Existing source/raw/data folder | Preserve originals unless editing them is the requested task |
| Work | Existing work/output/build/task folder | Scripts, experiments and staging; name task scope when shared |
| Authoritative result | Actual source code, versioned output, release/package/cloud document | One identified owner/path per result; do not call multiple copies equally current |
| Review catalogue | Existing human entry/index; fallback review/current/ACCEPTANCE_NOTE.md | Latest per still-relevant deliverable, related material/evidence, and browsable history |
| History/recovery | Git for code; task/version output or existing archive for artifacts | Prior result remains retrievable; no automatic pruning |

Do not create every role as a directory. For an old project, add only a missing pointer/state needed now. Do not rename/reorganize it to match a diagram. Chinese business filenames remain allowed; ASCII handoff filenames are useful for older Windows tools.

For newly generated editable material, use a plain stable human name and keep one visible file per purpose. For manual delivery, stage updates outside the reading area, verify the old bytes in a task-owned archive and replace only the known file when ready. Use a unique work path for each revision. Preserve names required for existing dependencies, releases and user-managed files. When ownership is unclear, clean up the catalogue only. For linked media use an immutable, versioned path behind a simple label. `final/` denotes user-accepted work only if the project uses that convention.

## Current is a collection, not the last turn

Track independent deliverables separately from revisions. A plan, script, cover, video, image set, code package, and verification report can remain useful at the same time. Updating one item does not hide the others. Different months, episodes, or business cases are normally separate items; revisions of the same month/episode/item share a stable artifact identity.

Reuse one human catalogue, either the existing project entry or the current review note. Link each item by a readable name. Place evidence and previous versions behind its work period or a disclosure. No second manually synchronized status register is required. A catalogue can link existing files without moving them.

Before handoff, compare this round's produced/reviewed material and the preceding catalogue. Retain every independent useful item unless the user rejected it or it was explicitly superseded by the same item. Do not let a new assistant response silently shrink the review set. An exploratory alternative remains discoverable even when it is no longer the recommended main version.

## History must be browseable and preserve content

Reuse the existing recovery convention. For new managed projects keep recovery data under `work/review-history/` away from the reading area. Each successful round has a human-readable page and its actual deliverable/evidence set or immutable references. Derive links for the history page's own location; copying a Markdown page to a deeper folder without rebasing links can break the archive. Keep raw original entry bytes separately if needed for rollback.

A hash or filename inventory proves identity only; it cannot restore overwritten bytes. Snapshot editable small documents and evidence, or keep an immutable versioned source. Large media/packages normally retain versioned authoritative outputs to avoid an extra full copy. When only a mutable reference was retained, label historical content as not guaranteed/recoverable; never call it a complete archive.

A portable work packet is a deliberate subset of the main project. Point back to its owner for earlier content. Do not replicate all historical deliveries on each device. Keep the complete catalogue available at the owner.

Expose all successful historical rounds from the catalogue, including legacy `review/versions` records when present. Failed or incomplete staging directories are not successful history. Do not create a new third history convention merely to hide an older one.

## Choose the review form

- **Code:** actual diff/commit/PR and run/check commands. Do not create a parallel source tree for inspection.
- **Large ZIP/video/audio:** point to the authoritative identified output. Include format/duration/size or a domain-produced hash when relevant. Do not copy a large file merely to satisfy a folder convention.
- **Word/PDF/slides:** a directly openable review copy may be appropriate. Run domain verification first; compare its digest with the file that passed. Keep source inputs intact.
- **Cloud/native artifact:** use the actual authorized URL and service version when available; do not export a duplicate just to populate a local folder.

An entry should answer: what to open, which file is authoritative or a copy, what passed, what remains unknown, and what the human needs to judge. No separate acceptance document is needed when the existing entry already answers this.

## Publish without losing the prior review

1. Work in this task's own path. Generate a new candidate before touching the prior result; existing source-code edits use Git/diff and normal project protections.
2. Check the candidate with the relevant domain workflow. Existence, current mtime, file consistency, or HTTP success alone is not business acceptance.
3. Preserve the actual old content and relevant evidence before replacing a file in place. Saving an old entry alone is insufficient. Use a Git revision or a verified backup of the actual artifact.
4. Switch only the corresponding deliverable/version in the review collection after the candidate is ready. Keep unrelated current items visible. If generation/checking fails, leave the old entry and result usable; report the failure at its actual stage.
5. Keep unknown/user/other-task files untouched. Never clear `review/current` recursively. Before relocating a superseded owned file, check existing dependencies, historical pages, relative assets and evidence. Rebase and verify links, keep rollback material and only then switch the entry. Leave uncertain originals untouched. Only move/archive files whose ownership and recovery destination are explicit; default to leaving them where they are.
6. Before overwriting a shared entry, confirm it still belongs to this task and has not changed since it was read. If another writer updated it, reconcile instead of overwriting. The main executor publishes shared results; workers do not.

Replacing one index file atomically does not make all preceding file writes atomic. The optional helper stages a new history round, preserves small-file snapshots or explicit references and the raw old entry, then replaces one managed catalogue; failure can leave an unreferenced version for inspection. It does not delete such versions or stale locks automatically.

## Find old material before calling it missing

Check the human catalogue and recorded actual paths first, then bounded relevant directories such as output, publish_ready, docs, work, history, and legacy versions. File-name similarity alone is not proof of equivalence. Report whether content was unlisted, relocated, behind a stale/broken link, retained only as a mutable reference, or not found in the inspected scope. Do not assert deletion without evidence.

When a project is moved to another workspace/drive, leave a visible migration pointer in the old human entry and verify the destination exists. Mark old discussion/prototype material as such. Updating only CONTEXT_NOTE does not help a person browsing the old README/current folder.

## Shared workspaces

Bind state and output to an actual project/task. Workers can run in parallel when assigned different files with no dependency; shared-file work is sequential. Independent tasks need separate review entries in their task directories, not repeated contention over one global `current` file.

Before cleanup requested by the user, inventory paths, ownership, size and recovery route. Do not infer unused files from age, filename, or old chat context. The audit helper reports unmanaged items as preserved and never turns a warning into deletion.

## Minimum handoff

Use [the short reader example](writing.md) for the human entry. A project card holds stable scope, ownership and pointers. Use one state owner for changing decisions. Link earlier work by period and outcome, keeping the actual content and evidence retrievable.
