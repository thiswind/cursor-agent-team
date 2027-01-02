# 工作记忆（scratchpad）

`scratchpad/` 是工作记忆：习惯的账本、草稿、一次任务的笔记。本文件的路径都相对 `ai_workspace/scratchpad/`。它入库，只有 `temp/` 不入。并行会话的分叉把自己的一份放在 ai_workspace/ 根下的 `branches/<分叉号>/scratchpad/`；分叉工作树里共用的这个目录放的是主线的文件。

## 六个习惯的归档（有机检）

每个习惯把账本写进自己的子目录，写完跑 `python3 cursor-agent-team/_scripts/verify_mechanism.py <习惯> <档案>`。首行总是 `<习惯大写>-GATE: PASS` 或 `SKIP(理由)`；PASS 的档案还恰好带一行收敛行，写法见各习惯的技能。

| 习惯 | 目录 | 放什么 |
|------|------|------|------|
| read | `reads/<文档名>-<YYYYMMDD>/` | `viewpoints.md` 和 `ledger.md` |
| search | `searches/<课题>-<YYYYMMDD>/` | `ledger.md`、`SURVEY.md`、`INSIGHTS.md` |
| think | `thinks/YYYY-MM-DD-<议题>.md` | 会议纪要，结论在前 |
| write | `writes/<文本名>-<YYYYMMDD>/` | 各轮草稿、`ledger.md`、意图与成稿的对照表 |
| need | `needs/<议题>-<YYYYMMDD>.md` | 原话封存、五信号、三缺口、诉求书 |
| verify | `verify/<产物名>-<YYYYMMDD>.md` | 放行报告：镜头清单、轮次、空轮、残余风险 |

机检也接受 `deliberation`，它是 `think` 的别名。六个习惯的子目录用到时再建；下面五个目录是预建的。

## 其他

| 东西 | 目录 | 说明 |
|------|------|------|
| 一次任务的笔记 | `notes/` | 跨会话深度笔记经 `cat_write.py notes --append` 追加到 `ai_workspace/notes/`，分叉自动写自己的 `notes/`。旧笔记不搬删 |
| 临时脚本 | `scripts/` | |
| 分析结果 | `analysis/` | |
| 文稿草稿 | `drafts/` | writer 面具和 discuss 面具用的 |
| 临时文件 | `temp/` | 不入库 |

**Last Updated**: 2027-01-01
