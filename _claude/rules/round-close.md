状态落盘到 `cursor-agent-team/ai_workspace/`，不留在对话里。满足任一触发时机就做一轮收尾：完成一轮实质性工作（方案或决定敲定、一节改完、一轮审阅改完）；换章节、换话题或开始下一阶段之前；每天收工之前；用户说「先停一下」的时候；上下文明细快满、即将被压缩之前。

先确认所在检出。在普通目录宿主中，每个独立会话各用一棵工作树，切到目标检出再用其中的脚本。下列主线步骤在分叉里按本段调整。分叉只改分工内的宿主代码，状态写在 `ai_workspace/branches/<Pn>/`，含自己的话题、笔记和草稿。留言只追加，结构化记忆经 `cat_memory.py` 写到共用的 `ai_workspace/memory/`。主话题和共享计划交给主会话，登记表交给 `cat_parallel.py`。

收尾四步：

1. **话题树**。先用 `python3 cursor-agent-team/_scripts/cat_write.py topic-read FILE` 把 `discussion_topics.md` 复制到 `ai_workspace/scratchpad/temp/` 下的新文件，保存返回的 `base`。只在副本追加本轮 round。用 `cat_write.py topic-round FILE --base BASE` 经 `validate_topic_tree.py` 校验写入，或交给收尾命令的 `--tree-file FILE --tree-base BASE`，二选一。分叉读取加 `--branch Pn`，写用 `branch-topic FILE --branch Pn --base BASE`，或交给同一收尾命令写本分叉的 `topic.md`。冲突后重读新稿，只重放本轮改动，不能给旧稿换基线。
2. **状态笔记**。在 `ai_workspace/notes/` 写清进度、决定及理由、未决问题、下一步和关键路径。手工追加用 `python3 cursor-agent-team/_scripts/cat_write.py notes --append "<内容>" <文件名>`。分叉中笔记、记忆门行和快照自动落在自己的 `notes/`。自动收尾用 `--note`，另须用 `--memory ID` 逐条点名本轮记忆或给 `--memory-skipped "理由"`。
3. **计划**。分叉在小结或留言中报告进度。主会话另用 `update_plan_status.py PLAN-ID --status completed` 更新已完成的计划与 `ai_workspace/plans/INDEX.md`。未完成时按实际状态填写。
4. **git**。自动收尾只提交可核对的本轮状态。其余文件逐一复核后用 `python3 cursor-agent-team/_scripts/commit_workspace.py <文件路径...> -m "<提交信息>"` 提交。目标已有暂存、混入旧稿或归属不明时先停下拆分。子模块只在自身本地分支保存，宿主指针不变。

分叉末轮可用 `--summary "结论、验证、遗留和下一步"` 新建并提交 `summary.md`。已有小结单独复核提交。分叉先 `sync`，冲突留在分叉处理。验证并评审最新提交，依次 `cat_parallel.py merge --reviewed SHA`，基线变化就重新同步复审。小结合回后再 `close`。主会话用 `cat_parallel.py handoff` 读已合入的小结，核对后按需汇总到主树。

不在项目根新建 HANDOFF、STATE 之类的状态文件，状态唯一信源是 `cursor-agent-team/ai_workspace/`。精确细节以文件和 git 为准，不依赖对话记忆。完整收尾协议见 `cursor-agent-team/AGENTS-GUIDE.md` 第 4 节，自动收尾入口为 `python3 cursor-agent-team/_scripts/closing_protocol.py`，须带记忆闸门参数。
