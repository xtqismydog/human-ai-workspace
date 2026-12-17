# 只修订一份已存在的本地交付物

用本技能 scripts/revise.py，Python 3.9+ 标准库。只用于可信本地目录里的普通文件。代码仓库的源码、超大视频、云端原生文档、多件协同发布继续走各自的版本和验证机制。微小编辑有现成可靠历史时直接核对即可。

1. 确认人真正使用的路径和手改。先检查项目里有没有可复用的构建与验证命令。下例从本仓库根目录执行，安装后请换成技能脚本的实际路径。FILE 是原路径，WORK 是同一卷的工作子目录，如 work/revisions。已有历史目录时沿用其内部专用子目录。不要把新文件名当作 FILE。
2. 在输出的 candidate 路径生成候选。用对应工具检查内容与格式，Word 要回读并渲染。preview 返回的 SHA 必须属于检查过的那份候选；只在核对通过后 apply。
3. 更新现有入口，当前链接仍指向 FILE。保留上一次和本次的实际快照，链接用人能读懂的名称。检查其他交付物和历史链接。最后 verify 并回读成品，再发原路径。

~~~text
python -B -X utf8 skills/human-ai-workspace/scripts/revise.py prepare FILE --work WORK
python -B -X utf8 skills/human-ai-workspace/scripts/revise.py preview FILE --job JOB
python -B -X utf8 skills/human-ai-workspace/scripts/revise.py apply FILE --job JOB --sha256 SHA
python -B -X utf8 skills/human-ai-workspace/scripts/revise.py verify FILE --job JOB --sha256 SHA
~~~

JOB 是 prepare 返回的工作目录。相同内容的同名快照在 WORK/versions 内复用，工作记录不作为项目状态。程序检查新增的同格式邻居，防止另存绕过。一并创建的独立成果须核实用途后按文件名传 --independent，不得豁免同一份修订。旧邻居和其他目录仍要人工区分，不按文件名自动删。

占用时查是否有未保存手改，保留候选。只有确认可安全关闭时，才释放目标、重新核对并重试，恢复原有打开状态。若原件变动，重新取材合并。操作系统拒绝、锁冲突、读回不符均先核查实际文件与历史，不能把另存版挂成当前稿。工具只协调使用它的写入者，无法锁住任意外部应用，不能代替内容验收。
