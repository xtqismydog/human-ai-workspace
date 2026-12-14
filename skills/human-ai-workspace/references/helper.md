# Optional catalogue helper

Python 3.9+, standard library. This tool manages a local project whose fallback entry is `review/current/ACCEPTANCE_NOTE.md`. For a handwritten index, make normal edits to that index instead. Use trusted local plans and projects only. Run with a UTF-8 console. Replace `HELPER` below with this skill's `scripts/workspace_helper.py` path.

## Resume or look something up

```sh
python -B -S -X utf8 HELPER recall --root project
python -B -S -X utf8 HELPER recall --root project --query "字幕" --limit 3
python -B -S -X utf8 HELPER browse --root project
python -B -S -X utf8 HELPER audit --root project --hash
```

- `recall` returns current targets, the latest registered next action and up to five matching work periods, newest delivery first. It searches literal case-insensitive substrings in a delivery's outcome, rationale, instructions, verification limit, UTC timestamps and the labels and paths it changed. A match returns that entire period. It does not search file bodies or chat, and creates no index. A date matches a recorded endpoint or delivery, without inferring activity on intervening days.
- `browse` lists all current records and the successful publication chain. An empty or unmanaged result says nothing about other project files.
- `audit` checks current file metadata, copies, snapshots and relevant original evidence. `--hash` compares recorded digests where available. Check older recovery material separately before relying on it. File checks do not establish business correctness. All three commands are read-only.

## Publish one decision

Save a JSON plan outside the reading area. Supply changed artifacts only. Prepare and check new files before publishing. A plan is a one-time input. Use its next action as the single live instruction only when the entry owns state. Otherwise point it at the existing task record or give a review instruction.

```json
{
  "task_id": "library",
  "language": "zh",
  "summary": "把夜间还书的入口写上封面",
  "session": {
    "id": "night-return",
    "why": "读者到了闭馆时间，仍不知道应该走哪一侧。",
    "how": "把封面缩小到手机列表的大小，检查“东门”两个字是否清楚。",
    "started_at": "2026-05-08T09:10:00Z",
    "ended_at": "2026-05-08T09:45:00Z"
  },
  "artifacts": [
    {"artifact_id": "cover", "source": "cover.md", "label": "封面文案", "delivery": "copy"}
  ],
  "verification": {
    "status": "partial",
    "limit": "已核对文字，尚未在手机上看缩略图。",
    "evidence": ["check.txt"]
  },
  "next_action": "在手机上看一眼封面。"
}
```

```sh
python -B -S -X utf8 HELPER publish --root project --plan plan.json
python -B -S -X utf8 HELPER publish --root project --plan plan.json --apply
```

Preview validates the input and ownership without writing to the project. Review before applying. No tool reads a chat transcript to decide when a work period starts.

- Keep `task_id` stable within the project. Use stable `artifact_id` values even if filenames move. With no ID the normalized path is the key. Do not silently change identification methods. Omission keeps an item current. A new label alone cannot retire an unrelated artifact.
- `session` is optional. Use a new ID per meaningful work period. Only consecutive successful deliveries with the same explicit ID form a group. The latest outcome represents the group, so write it to cover the period. All constituent deliveries remain linked. When supplying a session, include nonempty `id`, `why` and `how`. If the reason is unknown, do not invent it. Omit the session or explicitly record the uncertainty.
- Omit both times unless a trustworthy interval is available. Use ISO 8601 with a timezone. Intervals display in UTC, spanning the earliest start and latest end in the group. Without complete times the helper shows the latest delivery time only. Old plans with no session remain independent. `language` selects `zh` or `en` for generated labels, defaulting to the existing setting or Chinese. The supplied prose stays as written.
- `passed` and `partial` require a nonempty list of existing evidence files. Use `verification.limit` for concrete gaps. `unverified` is labelled. `failed` never publishes. The caller owns the verification claims.
- `link` points at an existing result. Use it for large immutable outputs or reviewed code. A mutable linked file can change independently of the catalogue. Prefer `copy` for editable handoffs. It stores one SHA-256 checked version with a clean filename in the working archive. For a fixed human path use the manual archive-and-switch procedure in [protocol.md](protocol.md).
- Linked files and evidence up to 1 MiB default to verified snapshots. Larger links use `reference` and retain no old bytes. Require retained immutable originals or specify `"retention": "snapshot"` on an artifact or verification object. A moved or overwritten reference cannot restore a file. `publish --hash` additionally records large file identities. A hash cannot replace a backup.

## What changes on disk

New managed projects keep delivery pages, manifests, rollback entries and snapshots in `work/review-history/<task>/<version>/`. Existing managed projects using `review/history` keep that location. Legacy `review/versions` records stay discoverable. One human page links to all current results and the latest three periods, with older links folded. The helper never moves existing user files into an archive.

A publication lock and content rechecks protect the single entry switch. The whole filesystem is not transactional. Before a failed switch the prior entry remains intact and a failed candidate may be retained in `review/.failed`. Do not blindly clear stale locks. A handwritten entry or another task is protected. Paths must resolve inside the project. Only one publisher should own shared entries. Do not hand-edit generated pages or manifests.

Local manifests include a machine-specific absolute project root. Moving a managed project requires a reviewed rebind or manual handoff. Do not share working archives as a public example. The chain supports up to 1,000 deliveries. There is no automatic cleanup, scheduling, force unlock or bulk migration.
