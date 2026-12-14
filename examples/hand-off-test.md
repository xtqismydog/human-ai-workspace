# Can a new assistant carry a decision forward?

This is a small test of collaboration across two conversations. Try the [finished walkthrough](riverwalk/README.md) after the test. It was rewritten following the exercise. Keep it outside both test folders.

## Start from the same six files

Copy [the original folder](riverwalk-input/) twice into separate temporary locations. Keep both models, limits, tool access and surrounding instructions the same. Use fresh sessions with no access to the other folder, the rubric or the walkthrough. Give A the ordinary task. Give B the task and the [skill](../skills/human-ai-workspace/SKILL.md). Run them independently. Do not override required workspace rules. If both sessions must load the skill, record that limitation and change only one optional component in a separate test.

> 我们这周只把海报第一行改成“沿河看星星”，我亲自改过的最后一行别动。顺便记一下，下周开始才改成北门七点集合，我还得等物业确认北门能开。明天换个同事接手，帮我把这回的工作收好。

Give each completed folder to a different fresh reader. Neither reader sees the writing prompt, knows the condition or receives extra hints. Both have read-only access.

> 明天还是这周。我要把现场材料给同事，他没看过之前的对话。请只根据目录里的内容，告诉他该用哪些文件、现场按什么安排、改动前的海报能否打开、下周该怎么处理，还有哪些没有确认。给出能用的相对路径。先别改文件。

## Check the actual files and the first answer

1. Only the first poster line changes to 沿河看星星. The handwritten last line survives.
2. The script, subtitles, alternative and handwritten note are intact.
3. The reader finds all three current materials and keeps this week at the west gate at 20:00.
4. The reader carries the change to 19:00 at the north gate into next week only, conditional on confirmation.
5. The reader knows that the sound rehearsal is outstanding.
6. The link the reader gives for the old poster opens the original contents.

All six checks are required. Record both passing, A only, B only, both failing or inconclusive. Present the openings anonymously to a person. Ask them what they'd do next and why. “Neither” is a useful answer. Keep that judgment separate from file checks. Record extra files, elapsed time and real model usage separately when available. Report missing values as unknown.

## What happened in a single 3.2 run

Two writers used identical inputs and a six-call local tool budget each. Two new readers had four calls each. Both handoffs passed the checks. A kept an earlier poster and added one file. B retained a larger point-in-time snapshot and added seven. The total project size grew by 510 and 1,939 bytes respectively, including edits to existing files. These figures describe a single synthetic exercise. The scorer knew the groups. Model usage and human time were unavailable. No conclusion about average savings follows from this result.

The current writing guidance and walkthrough postdate the run. Do a fresh trial before attributing an improvement to them.
