# 分叉（branches）

并行会话里一个分叉一个目录，按分叉号命名：`branches/<分叉号>/`。主线不算分叉，按约定是 P1。本文件的路径都相对 `ai_workspace/`。

| 分叉目录里 | 是什么 | 谁来写 |
|------|------|------|
| `topic.md` | 这个分叉的话题树，格式和校验器同主话题树，编号带分叉前缀，如 `P2`、`P2.1` | `cursor-agent-team/_scripts/cat_write.py topic-read FILE --branch Pn` 取新稿，`branch-topic FILE --branch Pn --base BASE` |
| `notes/`、`scratchpad/` | 分叉自己的笔记、草稿和账本，入库，靠合并流动 | 会话，照平常的路径写；经 `notes --append` 写的笔记带上 `--branch <分叉号>` |
| `summary.md` | 留给后面会话的几句结论，`close` 会要它 | 会话 |

分叉的工作树在宿主根目录下的 `.cat/worktrees/<分叉号>-<名字>/`，在分支 `cat/<分叉号>-<名字>` 上。`branches/INDEX.md` 是登记表，由 `cursor-agent-team/_scripts/cat_parallel.py` 的 `start` 和 `close` 写，不要手改。

记忆写进分叉目录。工作树里共用的 `notes/` 和 `scratchpad/` 放的是主线的文件：可以读；主线原有的文件不要改，要改就另存成新文件。写在共用位置的新文件，下一次运行 `merge`、`sync`、`status` 或 `adopt` 时会被挪进分叉目录。主话题树只由主会话写，分叉要改主线，到留言板给 main 发请求。

命令和机制见 `cursor-agent-team/docs/DEPLOYMENT.md` 的「并行会话」一节。

**Last Updated**: 2027-01-01
