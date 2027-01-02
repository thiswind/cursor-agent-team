# 分叉（branches）

并行会话里一个分叉一个目录，按分叉号命名：`branches/<分叉号>/`。主线不算分叉，按约定是 P1。本文件的路径都相对 `ai_workspace/`。

| 分叉目录里 | 是什么 | 谁来写 |
|------|------|------|
| `topic.md` | 这个分叉的话题树，格式和校验器同主话题树，编号带分叉前缀，如 `P2`、`P2.1` | `cursor-agent-team/_scripts/cat_write.py topic-read FILE --branch Pn` 取新稿，`branch-topic FILE --branch Pn --base BASE` |
| `notes/`、`scratchpad/` | 分叉自己的笔记、草稿和账本，入库，靠合并流动 | 分叉会话。`notes --append` 和收尾记录自动写入本分叉 |
| `summary.md` | 结论、验证、遗留和下一步，提交并合回再 `close` | 分叉末轮用 `closing_protocol.py --summary` 新建，主会话用 `cat_parallel.py handoff` 汇总 |

分叉的工作树在宿主根目录下的 `.cat/worktrees/<分叉号>-<名字>/`，在分支 `cat/<分叉号>-<名字>` 上。`branches/INDEX.md` 是登记表，由 `cursor-agent-team/_scripts/cat_parallel.py` 的 `start` 和 `close` 写，不要手改。

宿主业务代码按分工修改。笔记和草稿写进分叉目录，结构化记忆经 `cat_memory.py` 写进共用的 `memory/`。工作树里共用的 `notes/` 和 `scratchpad/` 放的是主线的文件：可以读；主线原有的文件不要改，要改就另存成新文件。写在共用位置的新文件，可用 `adopt` 搬进分叉目录，普通 `merge`、`sync`、`status` 也会尝试搬动。主话题树只由主会话写，分叉要改主线，到留言板给 main 发请求。

命令和机制见 `cursor-agent-team/docs/DEPLOYMENT.md` 的「并行会话」一节。

**Last Updated**: 2027-01-01
