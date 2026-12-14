---
name: human-ai-workspace
description: Help people and AI collaborators revise and hand off work without losing human edits, decisions or approval conditions. Use for iterative deliverables, handoff, finding deliverables, context recovery, or organizing project files. Show one current result per purpose and a short timeline of decisions. Skip scaffolding for Q&A, read-only checks, and tiny edits.
metadata:
  version: "3.2.1"
---

# Human-AI Workspace

A person can correct the plan or edit the work at any time. Before editing, inspect the actual file and identify what the person changed. Keep those edits intact unless explicitly superseded. Distinguish a proposed change, the condition and date that activate it, and the rule in force today. Check again before handing work to another assistant.

## Find a result first

If the path is known and the user only needs the file, verify it and link it directly. Otherwise use the words the person remembers. For a group of alternatives, distinguish the last complete set from the maintained choice. Keep a named comparison one click from the human entry. If an archive hides the group, verify the members and offer a small local preview when appropriate. Avoid unpacking full dependencies.

Read [finding.md](references/finding.md) when names or entry links are insufficient. Search selected roots with `scripts/find_files.py`. For explicit cross-project lookup on this machine, if `~/.human-ai-workspace/projects.json` exists use `--config personal --query "…"`. Recheck the live target. Do not treat a catalogue miss, a timestamp or a label as proof. Keep private absolute paths out of shared examples.

## Start or resume

- Bind the request to the actual project and task. Look first at its existing README, index, PR or review page and the latest **relevant** work period. Check the live files before relying on a note. A working directory or the newest timestamp alone is weak evidence.
- On resumption, lead with the last meaningful change, its reason if known, and the next unresolved action. Open the exact result or evidence as needed. Search earlier periods only for missing context. If work is already clear, continue directly.
- Use one place for changing state. Reuse an existing task section. Only if continuity is costly and no such section exists, use `work/CONTEXT_NOTE.md`. Read [context-note.md](references/context-note.md) when saving or restoring state. Preserve corrections, effective dates, rejected paths and verification gaps. Never turn the note into a diary.
- For substantial work, briefly identify the work area and review entry. Reuse project conventions. Avoid imposing folders, an extra source tree, a meeting ritual or a new chat. Q&A, read-only checks and tiny edits need no bookkeeping. Minimize it for urgent work.

## Leave a page a person can read

For durable edits, update the existing human entry. Fall back to `review/current/ACCEPTANCE_NOTE.md` only if needed. Read [writing.md](references/writing.md) when creating or restructuring it. Write in the reader's language.

Follow one decision or one real sequence of actions at a time. Start with the point that might confuse the person returning. Explain how it arose when known, what follows from it and where they can act. Put a file link at the moment the reader needs it. Leave inventories and evidence below the explanation. Before handing off, check that a reader could tell why the next step follows without assembling scattered facts.

1. Begin with the decision someone needs now. Link each useful result once with a plain name. Keep separate purposes, audiences, formats and episodes accessible. Only a revision of the same item replaces its previous link. Editing the cover leaves the script and video visible.
2. Show recent work by **period + outcome**, newest first. Group related attempts toward one decision. A handoff, change of goal or meaningful return can begin a new period. Neither a message nor elapsed minutes alone define one. Use known times only. A publication timestamp is a point, never evidence of a work interval.
3. Link each period to a short account in ordinary prose. Explain the problem that motivated it, what changed and how to use or check it. Name the remaining uncertainty. Keep steps, raw evidence and earlier successful versions reachable below the first screen. Do not promote every render into a new period.
4. Keep the live next action in its one owner. An entry can link there. A historical page records only what was true then. Avoid a second changing checklist.

## When work pauses or changes computers

- Keep the current and one useful prior revision handy per purpose by default. Pin milestones and dependencies. Keep older successful content recoverable on its owner or in verified storage. Skip repeated full exports of exploratory changes. Read [storage.md](references/storage.md) for retention decisions.
- Defer optional inventory and transfer preparation until a natural pause. Start with 60 quiet minutes for metadata or 90 for optional byte comparisons. Adjust for project cost. These are heuristics, never deletion rules. Ongoing edits, renders, other writers or a return restart the wait. A skill alone cannot run after a session stops. Only claim a watcher is active when actually started. Do not delay the requested deliverable or a necessary handoff to wait out the timer.
- For another AI or computer, read [handoff.md](references/handoff.md). Export only a self-contained brief and the inputs required for that task. Check for conflicting edits on return. Never sync a whole personal agent workspace by default.

## Change files safely

Read [protocol.md](references/protocol.md) before moving, replacing or publishing. Keep simple names such as `答辩讲稿.docx`. Use the work area for revisions, evidence and recoverable old content. Keep technical IDs and version suffixes out of human labels unless they distinguish real releases. Do not bulk-rename an existing project.

- Generate and domain-check the candidate first. Preserve prior bytes and evidence by verified snapshot, Git revision or retained immutable source. A hash or mutable link alone cannot restore content. Switch only the relevant entry after verification. Failure keeps the previous entry and result usable.
- For editable documents with a stable visible file, archive and verify the prior file first, then replace only the owned copy. Prefer an existing immutable version or the smallest verified snapshot that can restore the change and its necessary evidence. Reuse earlier retained bytes for untouched items when available. For large media link one retained version. Avoid extra review copies. Check all links from their actual page locations. Preserve unknown files, human edits and other tasks. Never clear a review directory.
- One main executor updates the shared entry and state. Independent tasks use their own paths. Use domain checks for the actual result, including document readback/rendering when applicable. State what remains untested and distinguish ready for review from user acceptance.
- Age and duplicate bytes do not authorize deletion. For storage questions see [storage.md](references/storage.md). Keep originals, delivery history, other projects and application data protected.

## Dates and tooling

Default new project-document dates, dated filenames and handoff metadata to verified UTC+00:00 (`YYYY-MM-DD (UTC+00:00)` or ISO 8601 with `Z`) unless instructed otherwise. Preserve historical names and explicit business-event timezones. Clearly label local work times if the reader requests them.

For repeated publication or lookup in a managed project see [helper.md](references/helper.md). Optional Python commands `recall`, `browse` and `audit` are read-only. `publish` previews unless given `--apply`. Use an existing handwritten workflow directly. Do not convert it just to run the helper.

Finish with the result, a direct review link and material checks or limits. Mention any decision left to the human.
