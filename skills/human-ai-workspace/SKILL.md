---
name: human-ai-workspace
description: Revise existing deliverables in place, protect human edits, recover earlier work, organize projects and hand off decisions. Keep one visible result per purpose and reuse tools. No scaffolding for routine questions.
metadata:
  version: "3.3.0"
---

# Human-AI Workspace

先判断本次是在修订同一件成果、增加独立成果，还是只查资料。用户改过的原件、已生效的决定和明确的例外优先。使用对方的语言。

**同用途修订先锁定原路径。** 先查真实文件和手改，再动手。文件占用、改了内容、做过新验证都不构成另存理由。普通本地单文件修订用 [原位修订](references/revision.md) 和 scripts/revise.py。已有等效保护可复用。多文件、移动、发布、托管目录另看 [保护和交付](references/protocol.md)。发布前核对旧稿可恢复、候选通过领域检查。完成前核对原路径、最新版内容、可见同用途份数、入口及历史链接。检查不符先纠正，无法替换时只报暂存位置和阻碍。禁止改名绕过、批量清理或关闭未保存的文件。

**让人打开就明白。** 在标题或第一屏交代用途、结果和下一步，读到要用的地方就能打开文件。独立成果各留一个当前入口。保留用户记得的叫法和可恢复的旧版，过程细节放后面。复用原入口，缺少时才用 review/current/ACCEPTANCE_NOTE.md。新建或重排入口看 [写法](references/writing.md)。只维护一处变化中的任务状态，必要时看 [接续](references/context-note.md)。问答、只读、微改和紧急处理省去额外记录。

**只取本轮需要的内容。** 已知文件直接读相应部分。否则先读入口中相关的一段，检查实际成果。查不到再扩大范围，旧版与维护版分开。找文件看 [检索](references/finding.md)。写新脚手架前检查项目内已验证的构建、渲染和验收命令，按输入、版本和环境校验后复用。高频或昂贵任务看 [复用与计价](references/reuse.md)。不因命中缓存就跳过本次验收。

- 只有切换协作者或设备才读 [交接](references/handoff.md)。保持原有入口和任务，不要求新会话。
- 空间和保留决策看 [存储](references/storage.md)。原件、手改、依赖、证据和历史不按成本或年龄删除。托管目录工具见 [helper](references/helper.md)，手写入口继续手动维护。
- 日期默认取实际 UTC+00:00，保留历史命名及业务时区。给出直接结果、实际检查和未确认项。不要把已生成写成用户已接受。
