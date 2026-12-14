# A small, portable handoff

When a person changes computers or AI tools, reduce what the next task depends on. The main project remains authoritative. Reuse a suitable standalone note if one exists. Otherwise prepare a temporary export brief in the work area. Do not maintain another live state or automatically export a chat, personal instructions, credentials or a whole directory.

## What the recipient needs

Explain the reason for the decision and the state at the time of export. Identify the exact task and the files to open, the expected return, what was verified and what remains unknown. Include the baseline revision or a digest for any file that may be edited. Name missing large inputs by a stable, authorized retrieval description. Never put an access token into it. Write links relative to `START.md` using `files/<project-relative-path>`. Do not rely on local drive letters or a particular AI product.

For a wording change, include the subtitle text. If reviewing sync, add the relevant clip and time offset. For full rendering the source media and environment may be necessary. Do not pretend a partial package supports a larger task.

## Optional local command

Use Python 3.9+ from a trusted environment. Replace `HELPER` with `scripts/handoff.py` from this skill. Select every file explicitly. Inspect the plan and actual contents first. Sending or uploading the result is a separate decision.

```sh
python -B -S -X utf8 HELPER --root project --brief work/brief.md --include captions.srt
python -B -S -X utf8 HELPER --root project --brief work/brief.md --include captions.srt --out handoff.zip
```

No destination means preview only. Use a new ZIP outside the project. The default uncompressed input budget is 8 MiB. Above that, narrow the scope or deliberately change `--max-mib`. Inputs must be plain local files, without hidden paths, links, traversal or obvious credential filenames. These checks cannot detect secrets in document bodies, metadata or embedded archives. Use a quiet, trusted folder. ZIP contents are unencrypted. A failed write can leave an unverified candidate. Only use a successful `verified` result.

The recipient opens `START.md`, checks the list of supplied files, and returns the change separately. `SHA256SUMS` records the starting bytes. On return, compare the owner's current file to that baseline. If another person or AI already changed it, review both edits side by side. Never overwrite the newer work blindly. Rerun domain checks before publishing. Keep private project transfers separate from the public skill repository.
