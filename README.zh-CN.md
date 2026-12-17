# Human-AI Workspace

**你改了主意，换个 AI 接手，还要从头解释一遍吗？**

[回到首页](README.md) · [English](README.en.md) · [读一份交接](examples/riverwalk/README.md) · [查看 Skill](skills/human-ai-workspace/SKILL.md)

假设你和 AI 在筹备一次夜游。海报改完了，你临走前又说了一句。

> 下周开始才改成北门七点集合，我还得等物业确认北门能开。

第二天，同事换了一个 AI 来发通知。如果它只记住了“北门七点”，今晚就有人会跑错地方。

打开[夜游项目](examples/riverwalk/README.md)。第一眼能看见明晚八点还去西门。顺着带队的过程读下去，能拿到现场用稿，也知道音响没彩排。要改下周通知时，物业那句还没等到的答复，决定了下一步能不能做。

这就是这个 Skill 的用处。人可以直接改稿、叫停或改变决定。下一个接手的 AI 要能找到你改过的原文，分清什么已经生效、什么仍在等你点头。项目里的普通文件就能把这件事说清楚。

## 改完以后还从原来的地方打开

3.3.0 把日常偏好和具体操作分开了。把 [AGENTS.md 示例](examples/AGENTS.example.md)里适用的部分合并到项目说明中，保留已有约定。需要修订、找回或交接时再加载 Skill。已经知道文件路径，就直接读要改的部分。项目里有能用的脚本和测试，先复用。重复计算很贵时，[比较存储、核验和重算的开销](skills/human-ai-workspace/references/reuse.md)。

修改一份普通本地文件时，先核对手改、备份原件，在工作区生成候选稿。检查内容和格式，再按审核过的摘要值替换原路径，回读确认。期间有人动过原件，先停下来合并。已存在的其他文件要自己判断用途，工具不会帮你清理。[操作步骤与限制](skills/human-ai-workspace/references/revision.md) · [修订测试](tests/test_revision.py)

在仓库根目录运行[海报演示](examples/try_revision.py)，只在临时目录里试一次正常修改和一次手改冲突。需要 Python 3.9+。

```sh
python -B -S -X utf8 examples/try_revision.py
```

## 怎么知道交接有没有用？

可以从一个小实验开始。让两位助手收到同一份项目和同一句临时变更，其中一位使用 Skill。收好两份工作现场，各交给一个没看过聊天的同事。问他们明晚去哪、下周能不能发通知、海报最后那句是不是还在。

[复做这道题](examples/hand-off-test.md)。我们用 3.2 做过一次。两个接手者都答对了，使用 Skill 的一组新增了 7 个文件，普通组新增了 1 个。两边都能找到旧海报。文件保留多少才值得，还要看人回头究竟会用到什么。

再试一个更小的任务。[原来的封面](examples/library/work/first-cut/cover.md)告诉读者什么时候能还书，到了图书馆还是得绕一圈。于是[新封面](examples/library/cover.md)把“东门”提到第一行。[口播](examples/library/script.md)和[字幕](examples/library/captions.srt)本来就说对了，继续沿用。下次再打开[项目首页](examples/library/README.md)，要检查的是小屏上看不看得清“东门”。

## 按你记得的说法找，不必记目录

在仓库根目录运行这条命令。需要 Python 3.9 或更高版本，只用标准库。

```sh
python -B -S -X utf8 skills/human-ai-workspace/scripts/find_files.py --root examples/library --html finder.html
```

双击 `finder.html`，搜“封面”看当前稿，再搜“旧稿 口播”打开最早的讲稿。试试只选“历史版本”。[六条回归用例](tests/test_find_files.py)逐一核对第一条结果是否指向预期的文件，覆盖三份当前稿和三份旧稿。它只能说明这个小样例能找回。

封面选定以后，过几天你也许还想看看当时比较过哪些设计。把对照页和选定版放在首页，用人记得住的词给整组起名。压缩包可以继续叫 `archive.zip`。[添加项目、别名和置顶入口](skills/human-ai-workspace/references/finding.md)。查找页有本机路径，请留在本机。

## 整理一次，回来几次才划算？

拿同一个问题试一下。封面、口播、字幕写的还书地点一致吗？三条路线都得读这三份稿件。区别在于，找到它们之前还要读多少。

| 读法 | 文件数 | UTF-8 字节 | 输入 token，o200k_base |
| --- | ---: | ---: | ---: |
| 全读项目里的 Markdown 和字幕，去掉另作练习的 transfer.md | 12 | 2,713 | 877 |
| 看首页，再读三份当前稿 | 4 | 1,127 | 377 |
| 已经知道路径，直接读三份稿 | 3 | 381 | 142 |

路径明确时可以省去首页这 235 个 token。换个会话、不记得位置时，再算一笔账。

**预计净省输入量 = 接手次数 ×（原来每次读取量 − 现在每次读取量 − 补读概率 × 每次补读量）− 整理和维护总投入。**

假设整理和维护共花 1,000 个输入 token，每次有 10% 的概率再读 300 个。和每次全读相比，第 3 次接手开始有净收益，10 次净省 3,700 个。若每次都知道路径，10 次反而多花 3,650 个。下载仓库后可打开[交互计算器](examples/payoff.html)，改成自己的假设。

```sh
python -B -S -X utf8 tools/benchmark.py
python -B -X utf8 tools/benchmark.py --tokens --runs 10 --fixed-cost 1000 --fallback-probability 0.1 --fallback-cost 300
```

第一条命令在本机统计字节数。第二条需要安装 [tiktoken](https://github.com/openai/tiktoken)，首次可能下载公开编码表。[脚本](tools/benchmark.py)按每份文件的原始正文分别编码后相加。未计入提示词、工具包装、缓存、模型回复或等待时间。答对率、实际账单和耗时需要另测。

本地检索和盘点调用模型 **0 次**。让 AI 写摘要产生的开销要另计。快照还会占用一点空间，生成重复报告实际释放 **0 字节**。跨机传输多少、硬盘腾出多少，分别看发送字节和处理前后的可用空间。

## 先试一次断开聊天再接手

把[示例文件夹](examples/library/)和 [Skill](skills/human-ai-workspace/)交给一个没看过前面聊天的会话，发一句话。

> 用 human-ai-workspace，先看项目 README。我忘了上次改了什么。帮我找到该用的三份文件、改之前的封面，再说说现在能不能直接发。先别改东西。

如果它只找到最新封面，或者说成片已经导出，这次交接就没有成功。

## 放到自己的项目里

将 [skills/human-ai-workspace](skills/human-ai-workspace/) 整个目录放进目标仓库的 `.agents/skills/`，个人使用也可以放在 `~/.agents/skills/`。已有同名版本时先备份，避免重复安装。详见 [Codex 的技能发现说明](https://developers.openai.com/codex/skills/)。

> 用 $human-ai-workspace 整理这次改稿。首页只留每项用途的一份，讲稿和打印稿都要能打开。下周我回来时，能看到今天改了什么和为什么改。

已有 README、项目索引或 PR 就沿用。连续几次导出可以合成一个工作时段，换了目标再另写一段。工作时间没有可靠记录时只写交付时间。普通问答和小修无需额外建档。

## 换了台电脑，只想接着改一句话

把下面的例子交给没看过原聊天的人。运行命令前可去掉最后的 `--out library-handoff.zip`，先看将要携带的文件。

```sh
python -B -S -X utf8 skills/human-ai-workspace/scripts/handoff.py --root examples/library --brief transfer.md --include cover.md --include script.md --include captions.srt --out library-handoff.zip
```

对方解压后只需打开 `START.md`。用三份文字核对地点、给出封面第二行的备选句，原片留在制作电脑上。收回修改时对照起始校验值，避免覆盖另一位协作者的编辑。[交接说明](skills/human-ai-workspace/references/handoff.md)

## 项目安静下来以后再整理

```sh
python -B -S -X utf8 tools/after_work.py --root examples/library --idle-minutes 0.1 --poll-seconds 1
```

演示等六秒。正常使用省略这两个时间参数，只看元数据时默认等 60 分钟，加 `--duplicates` 比对文件内容时等 90 分钟。改动文件或出现忙碌标记就重新计时。默认生成一份盘点清单后退出。加 `--finder finder.html` 可以同时在项目外生成一份新的检索页。不会因文件变旧而删除它。安装 Skill 不会自动运行观察器。

## 可选工具

只用 Markdown 就能工作。想体验自动生成入口，可在仓库根目录运行下面的命令。需要 Python 3.9 或更高版本，无需安装第三方包。

```sh
python -B -S -X utf8 examples/start.py demo-workspace
python -B -S -X utf8 skills/human-ai-workspace/scripts/workspace_helper.py recall --root demo-workspace --query "东门"
python -B -S -X utf8 skills/human-ai-workspace/scripts/workspace_helper.py audit --root demo-workspace --hash
python -B -S -X utf8 -m unittest discover -s tests -v
```

第一条命令只在新目录演示两次交付，有同名目录就停止。打开打印出来的路径，看首页如何保留口播和字幕。自己的手写入口可以继续手写，[发布工具](skills/human-ai-workspace/references/helper.md)不会接管它。

[跨项目查找和空间盘点](tools/README.md)提供单独的只读工具。不会自动删文件或读取聊天记录。报告与工作清单可能含私人路径和内容，分享时只带虚构样例。

如果你遇到打开首页后仍得翻聊天的问题，欢迎用一个虚构例子提 issue，告诉我们当时最想找回的那件事。
