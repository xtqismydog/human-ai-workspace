# Search notes or inspect disk use

The search and inventory utilities use Python 3.9+ and its standard library. Use quiet, trusted local folders. JSON output can contain private text or filenames. Keep it local.

## Find a file or compare reading costs

[Open an offline catalogue or query exact paths](../skills/human-ai-workspace/references/finding.md). Add `--finder finder.html` to `after_work.py` to create a new local search page for the watched project on quiet completion. Use an unused path outside that project. For repeated manual updates, the finder command supports `--refresh`.

[Compare the same three drafts](../README.en.md#when-does-organising-pay-off) with `benchmark.py`. The optional token mode needs tiktoken. The standard byte mode works offline.

## Find a decision in existing projects

```sh
python -B -S -X utf8 tools/find_notes.py --root examples/library --query "东门"
python -B -S -X utf8 tools/find_notes.py --root examples/library --note work/first-cut/README.md --query "路线" --limit 5
```

Repeat `--root` to search several projects. Only `README.md`, `PROJECT_CARD.md`, `review/current/ACCEPTANCE_NOTE.md` and extra relative Markdown files selected with `--note` are read. Results show literal, case-insensitive matches in input order with headings, line numbers and short excerpts. The reader skips common link destinations, comments and code blocks. It cannot guarantee redaction or interpret every Markdown dialect.

For work periods created with the catalogue helper use [recall](../skills/human-ai-workspace/references/helper.md) to search recorded decisions and get their current targets.

## Inspect a folder

```sh
python -B -S -X utf8 tools/space_report.py --root examples/library --top 5
python -B -S -X utf8 tools/space_report.py --root examples/library --duplicates
```

The first command reads metadata recursively. It groups logical sizes by extension and time since modification. The second reads nonempty files with matching sizes, groups by SHA-256 and compares bytes. Hard links to the same file count once within a scan. Linked directories, reparse points and offline files are skipped. Type labels are estimates. Review `issues` and `skipped` before interpreting results. A scan is not an atomic snapshot.

Our example deliberately keeps matching snapshots. `repeated_logical_bytes` counts extra copies in exact-match groups. Actual disk savings are unknown. Different cuts of a video may have few identical bytes. Modified time cannot tell you when you last used the file.

**Keep live messenger folders outside generic cleanup.** Inspect only separately saved attachments or selected project folders. These tools have no delete, deduplication, scheduling or upload operation.

## Review one quiet project

```sh
python -B -S -X utf8 tools/after_work.py --root examples/library
python -B -S -X utf8 tools/space_report.py --root examples/library/work/first-cut --compare-root examples/library/work/east-gate --show-links
```

The first command observes one selected local project. It checks metadata every 30 seconds and waits for 60 quiet minutes for metadata or 90 with `--duplicates`. Use `--idle-minutes` and `--poll-seconds` to change the intervals. A project-root `.workspace-busy` or `review/.workspace-review.lock` postpones the scan. A detected change during the inventory invalidates it. The command prints one Markdown checklist, including common `output/vN` and `work/vN` directories, then exits. Use `--out` to select a new external Markdown file or `--duplicates` for optional byte comparisons. Ctrl+C cancels. No service or cleanup runs after exit.

Use a small, trusted project folder. Full metadata walks can be expensive on deep dependency trees. Polling cannot detect reading, an unmarked silent render, or changes that disappear between samples. A quiet project is a cue for review only. Keep long silent jobs marked busy. Never start a watcher over an entire drive or an active application data store.

The second command compares a primary folder to one or more nonoverlapping folders. Repeat `--compare-root` as needed. This explicitly reads equal-size candidates and verifies their bytes. The report numbers the other folders starting at 1. `matched_primary_bytes` counts each matching primary file once. Shared hard links are excluded. `--show-links` reveals relative names, observed paths and reported link counts. Extra paths can exist outside the scan. `alias_bytes` is how much a naive path-based count overstates logical bytes. These are different from recoverable disk space.

## 中文速查

在仓库根目录运行上面的命令。把 `examples/library` 换成项目路径，每多查一个项目就再加一个 `--root`。默认只搜入口，其他 Markdown 可以用 `--note` 指定。结果会显示项目、文件、行号、小标题和短摘录。

空间盘点一次只选一个文件夹。默认只看元数据，加 `--duplicates` 才比对文件内容。同一文件的多个硬链接在一次扫描内只算一次。重点看 `largest` 和 `duplicate_groups`。示例里的历史快照故意和当前稿相同，应当保留。聊天软件内部的附件用客户端管理，自己另存的文件夹可以单独盘点。

退出码 0 表示完成，1 表示部分路径有问题，2 表示参数或根目录错误。相对文件名和摘录也可能涉及隐私。

观察整理使用 `after_work.py`。从启动时开始，在前台连续观察 60 分钟无变更后输出一次清单，指定 `--duplicates` 时默认等待 90 分钟，随后退出。重启命令会重新计时。`.workspace-busy` 可让长时间无写入的渲染任务暂缓盘点。`--out` 只能指向项目外的新 Markdown 文件。默认不会保存或修改文件。小项目更适合轮询。

空间盘点可加 `--show-links` 检查硬链接，`--compare-root` 指向其他独立目录，比对同大小文件的真实内容。对照目录可重复指定。此模式会读取候选文件，不会将它们复制到报告中。
