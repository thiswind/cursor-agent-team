状态落盘到 `cursor-agent-team/ai_workspace/`，不留在对话里。满足任一触发时机就做一轮收尾：完成一轮实质性工作（方案或决定敲定、一节改完、一轮审阅改完）；换章节、换话题或开始下一阶段之前；每天收工之前；用户说「先停一下」的时候；上下文明细快满、即将被压缩之前。

收尾四步：

1. **话题树**：在话题树 `discussion_topics.md` 对应话题下追加本轮 round 记录。整棵树先写到 `ai_workspace/scratchpad/temp/` 下的临时文件，再经 `python3 cursor-agent-team/_scripts/cat_write.py topic-round <临时文件>` 落盘，它先过 `validate_topic_tree.py` 校验再写入。只追加新 round，不改旧条目，不手改话题树。
2. **状态笔记**：在 `ai_workspace/notes/` 写或更新状态快照，写清进行到哪一步、已定结论和理由、未决问题、下一步、关键文件路径，标准是下一个会话 3 分钟内能接上。逐行追加用 `python3 cursor-agent-team/_scripts/cat_write.py notes --append "<内容>" <文件名>`。
3. **计划**：本轮在推进某份计划时，更新对应 `ai_workspace/plans/PLAN-*.md` 的进度和 `ai_workspace/plans/INDEX.md`。
4. **git**：本轮正文改动和 `ai_workspace/` 状态一起本地提交。被 ignore 的状态文件用 `python3 cursor-agent-team/_scripts/commit_workspace.py <路径...> -m "<提交信息>"` 确认入库，它强制添加并逐个断言真的暂存了。只暂存本轮的文件，提交信息写明改了什么、为什么。

不在项目根新建 HANDOFF、STATE 之类的状态文件，状态唯一信源是 `cursor-agent-team/ai_workspace/`。精确细节以文件和 git 为准，不依赖对话记忆。完整收尾协议见 `cursor-agent-team/AGENTS-GUIDE.md` 第 4 节，可用 `python3 cursor-agent-team/_scripts/closing_protocol.py` 一次跑完。
