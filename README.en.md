# Human-AI Workspace

**You changed your mind. Will the next AI know what still applies?**

[中文首页](README.md) · [中文使用说明](README.zh-CN.md) · [Read a handoff](examples/riverwalk/README.md) · [Read the skill](skills/human-ai-workspace/SKILL.md)

You and an AI are planning a night walk. Just before you leave, you add one detail.

> Switch to the north gate at seven starting next week, once the building manager confirms the gate can open.

The next morning a colleague asks another AI to send the announcement. If all it remembers is “north gate at seven”, people will turn up at the wrong place tonight.

Open the [walk handoff](examples/riverwalk/README.md). Tomorrow’s guide still meets everyone at the west gate at eight. The run-through leads to the script and the untested sound system. When the guide gets to next week’s announcement, a pending confirmation explains why it must wait.

This Agent Skill helps people change the plan, edit the actual work and hand it to another assistant without replaying the chat. Ordinary project files carry the decision, its timing and the human edits that must survive. Both sample projects are fictional and written in Chinese.

## Keep one current file per purpose

With 3.3.0, you can merge the relevant lines of the [optional Chinese AGENTS.md example](examples/AGENTS.example.md) into your project instructions. Keep existing rules. Put the purpose, current result and pending decision where a person will see them. A revised poster keeps its path. A script for the host serves a different purpose and keeps its own link.

If the agent knows the path, it can go straight to the file. Otherwise it follows the shared project page and opens the relevant drafts. Reuse existing build and test commands. [Weigh storage against recomputation](skills/human-ai-workspace/references/reuse.md) and validate inputs, tool versions and outputs before relying on a cached result.

Run the [poster demo](examples/try_revision.py) from the repository root with Python 3.9+. It only writes to temporary directories.

```sh
python -B -S -X utf8 examples/try_revision.py
```

The first run backs up the old poster, checks the candidate and verifies the replacement at the original path. The second detects a human edit after staging and stops with both versions intact. Use [revise.py](skills/human-ai-workspace/scripts/revise.py) only for trusted local files. Review content separately. The helper cannot lock out every external writer. [Procedure in Chinese](skills/human-ai-workspace/references/revision.md) · [Tests](tests/test_revision.py)

## Can another person pick it up?

Give two assistants the same project and the same late change. Have one use the skill. Hand each result to a fresh reader who never saw the conversation. Ask where to go tomorrow, when to send next week’s notice and whether the line you edited survived.

[Repeat the exercise](examples/hand-off-test.md). In one paired trial of 3.2, both readers got the essentials right. The skill run added seven files and the ordinary run added one. Both kept the old poster. The extra history has a cost even when the handoff succeeds.

For a smaller example, the [first cover](examples/library/work/first-cut/cover.md) told library visitors when to return books. They still had to walk around the building looking for the box. The [revised cover](examples/library/cover.md) puts the east gate first. The [script](examples/library/script.md) and [subtitles](examples/library/captions.srt) already had the right location. The [project page](examples/library/README.md) points the next reader to the remaining phone preview.

## Find the file by what you remember

Try the sample with Python 3.9+ from the repository root. The offline finder uses the standard library. It works on folders with handwritten notes.

```sh
python -B -S -X utf8 skills/human-ai-workspace/scripts/find_files.py --root examples/library --html finder.html
```

Open `finder.html` locally. Search `封面` for the current cover, then `旧稿 口播` for the old script. The [six sample queries](tests/test_find_files.py) check exact first results against three current and three earlier files. This small regression fixture says little about an unfamiliar project. [Add projects, nicknames and a pinned comparison page](skills/human-ai-workspace/references/finding.md). Keep the generated page private. It includes local paths.

After choosing a cover, you may still want to compare the original designs side by side. Keep the comparison one click from the entry, with the chosen cover clearly identified. A ZIP named `archive.zip` gives you very little to search for.

## When does organising pay off?

One repeatable question in the library example asks whether all three current drafts name the same location. Each route includes those same three files. The full read also includes older drafts and checks. The guided route includes the entry that tells you which files to use.

| Reading route | Files | UTF-8 bytes | Input tokens, o200k_base |
| --- | ---: | ---: | ---: |
| All Markdown and subtitles except transfer.md | 12 | 2,713 | 877 |
| Entry and current drafts | 4 | 1,127 | 377 |
| Direct, if you know the paths | 3 | 381 | 142 |

If the paths are already known, skip the extra 235 tokens. For uncertain returns, model expected net input savings as `N × (baseline − guided − p × F) − C`. Let `C` cover setup and ongoing maintenance, `p` the chance of needing a fallback, `F` its additional input and `N` the number of returns. At 1,000 tokens of overhead and a 10% chance of reading 300 extra tokens, the guided route first beats a full read on return 3. Over ten returns it saves 3,700 tokens against full reads or costs 3,650 more than direct reads. These assumptions are adjustable.

```sh
python -B -S -X utf8 tools/benchmark.py
python -B -X utf8 tools/benchmark.py --tokens --runs 10 --fixed-cost 1000 --fallback-probability 0.1 --fallback-cost 300
```

The first command counts bytes offline. The second requires [tiktoken](https://github.com/openai/tiktoken) and may fetch the public encoding on first use. Open [the interactive calculator](examples/payoff.html) locally to change the assumptions. It uses the bundled sample counts.

The [benchmark](tools/benchmark.py) encodes each file body separately. It excludes tool output wrappers, prompts, caching, model responses and retry time. It measures input size only. Answer quality, time saved and actual billing require separate measurements. The local finder and inventory tools make **zero model calls**. Their snapshots consume disk space. A duplicate report frees zero bytes.

## Try it without installing anything

Start a fresh session with access to this checkout and ask it to do the following.

> Use skills/human-ai-workspace/SKILL.md. I lost the chat. Open examples/library/README.md. Which files do I use, what changed, and what is still untested? Find the actual previous cover. Leave everything untouched.

For a tougher test, give the new session only the [example folder](examples/library/) and the skill. A good answer can point to both versions and explain why the location moved into the headline. It won't claim that a video is ready.

## Use it with Codex

Copy just [skills/human-ai-workspace](skills/human-ai-workspace/) into the target repository's `.agents/skills/` directory, or `~/.agents/skills/` for personal use. Keep any existing installation safe and avoid duplicate skill names. See [Codex skill discovery](https://developers.openai.com/codex/skills/).

> Use $human-ai-workspace. I revised only the cover. Keep the script and subtitles easy to find. Give me one place to return to next week.

The skill works with your existing README, PR or project index. It can operate entirely in Markdown. Changing state lives in one place. A revision replaces one result. A different audience or episode can keep its own result. Small fixes and questions need no new files.

## Change computers without taking the whole workspace

Give a fresh assistant the small ZIP below. It can check the location in three texts and suggest a shorter second line for the cover without the original footage or any conversation history. Omit `--out library-handoff.zip` for a preview.

```sh
python -B -S -X utf8 skills/human-ai-workspace/scripts/handoff.py --root examples/library --brief transfer.md --include cover.md --include script.md --include captions.srt --out library-handoff.zip
```

Open `START.md` after extraction. Compare the starting hashes before accepting returned edits. [How the handoff works](skills/human-ai-workspace/references/handoff.md).

## Review the files when the project goes quiet

```sh
python -B -S -X utf8 tools/after_work.py --root examples/library --idle-minutes 0.1 --poll-seconds 1
```

The demo waits six seconds. With the time options omitted, the foreground tool observes 60 quiet minutes for metadata or 90 for an explicit --duplicates scan before printing a single checklist in Chinese. Add `--finder finder.html` to create a new private search page outside the project at the same time. Activity resets the timer. Installing the skill starts no service. [Options and limitations](tools/README.md).

## Run the optional tools

Python 3.9+ and the standard library suffice. From this checkout, create a fresh local demo and look up the decision about the east gate.

```sh
python -B -S -X utf8 examples/start.py demo-workspace
python -B -S -X utf8 skills/human-ai-workspace/scripts/workspace_helper.py recall --root demo-workspace --query "东门"
python -B -S -X utf8 skills/human-ai-workspace/scripts/workspace_helper.py audit --root demo-workspace --hash
python -B -S -X utf8 -m unittest discover -s tests -v
```

The demo refuses an existing folder. Its printed path opens a generated page. [Managed publication](skills/human-ai-workspace/references/helper.md) previews by default and leaves handwritten entries alone. Generated pages support Chinese and English. The skill itself follows the reader’s language.

[Search existing project notes or inspect disk use](tools/README.md) with the separate read-only tools. They require no account, database or model.

## Limits that matter

- A pointer alone cannot restore overwritten bytes. Keep the actual files, snapshots or immutable versions.
- No automatic file deletion, transcript collection or cloud service. The tools read the local files you select. Private project pages, reports and manifests can contain sensitive text, filenames and paths. Keep them out of public repositories.
- This skill does not replace a media check, a business review or a backup. A completed publication says only what was recorded.

Found a handoff where you still had to reopen the chat? A small fictional example with the missing fact makes a useful issue. Please omit client files and private transcripts.
