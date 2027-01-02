# AI 工作区（ai_workspace）

这里是智能体的记忆，放在盘上，也进 git。文中所有路径都相对 `cursor-agent-team/ai_workspace/`，带 `cursor-agent-team/` 前缀的除外，那种从宿主根目录算起。

## 为什么有这个工作区

要紧的东西写到这里，不留在对话里。对话很长，没有重点；笔记和草稿是提炼过的部分，仓库把它们带到下一次会话。同类工具的做法可以对照：

- Letta 文档，2026：每个智能体的记忆放在属于它自己的 git 仓库里，根目录有一份 MEMORY.md 索引，https://docs.letta.com/concepts/memfs
- Ki-Seki/agent-memory 协议，2026：多数回合什么都不记，能重新查到的东西不记，https://github.com/Ki-Seki/agent-memory/blob/main/src/agent_memory/PROTOCOL.md
- tigerless-labs/agent-memory，2026：一条记忆一个文件，更新用取代，旧的那条留在库里，https://github.com/tigerless-labs/agent-memory

## 入库

`ai_workspace/` 下的东西默认入库，只有运行期产物和灵感卡不入。哪一区入、哪一区不入、怎么改，见 `cursor-agent-team/docs/DEPLOYMENT.md` 的「状态层入库」一节；提交用 `cursor-agent-team/_scripts/commit_workspace.py` 带明确的文件路径。

## 速查表

下表是每样东西放在哪、叫什么、由谁来写。

| 东西 | 路径 | 命名或写法 |
|------|------|------|
| 话题树 | `discussion_topics.md` | 先用 `cursor-agent-team/_scripts/cat_write.py topic-read FILE` 取新稿，再用 `topic-round FILE --base BASE` 写 |
| 深度笔记 | `notes/` | `note_<主题>_YYYYMMDD.md` |
| 一次任务的笔记 | `scratchpad/notes/` | `note_<主题>_YYYYMMDD.md` |
| 计划 | `plans/` | `PLAN-<话题号>-<序号>.md` |
| 需求 | `agent_requirements/` | `AGENT-REQUIREMENT-<话题号>-<序号>.md` |
| 会话记录 | `crew/sessions/`、`prompt_engineer/sessions/`、`spec_translator/sessions/` | `session_YYYYMMDD_HHMMSS/` |
| 分叉话题 | `branches/<分叉号>/topic.md` | `cursor-agent-team/_scripts/cat_write.py topic-read FILE --branch Pn` 取新稿，`branch-topic FILE --branch Pn --base BASE` 写，编号带分叉前缀 |
| 留言 | `board/<编号>-<简名>.md` | `cursor-agent-team/_scripts/cat_parallel.py board post` 或 `board reply` |
| 记忆 | `memory/<类别>/` | `<YYYYMMDD-HHMMSS>-<短标题>.md`，由 `cursor-agent-team/_scripts/cat_memory.py` 写 |
| 灵感卡脚本 | `inspiration_capital/scripts/` | `create_card.py`、`draw_cards.py` |

表里的文件名都是沿用的写法；脚本检查的只有计划编号和留言、记忆的文件名，其余不检查。

## 笔记放两处

跨会话的深度笔记放 `notes/`，一次任务的笔记放 `scratchpad/notes/`。追加深度笔记用 `cursor-agent-team/_scripts/cat_write.py notes --append`，它在主线写 `notes/`，在分叉自动写 `branches/<分叉号>/notes/`，显式给出的 `--branch <分叉号>` 必须与本分叉一致。主线里，收尾一步写的收尾记录和交接快照也在 `notes/`。`scratchpad/notes/` 没有专门的入口，只有 `cursor-agent-team/_scripts/new_scaffold.py new-session` 能在那里起一份 `session_*.md`。一次任务的笔记直接在这里写文件。两处默认都可入库。旧笔记留在原位，引用时注明原路径。

## 禁止事项

- 话题树先用 `cursor-agent-team/_scripts/cat_write.py topic-read FILE` 取新稿，再用 `topic-round FILE --base BASE` 写。BASE 取自读取时的 base，冲突后重读新稿，只重放本轮改动。
- 分叉话题和留言只经 `cat_write.py` 写（`branch-topic`、`board-post`、`board-reply`），分叉里用 `cursor-agent-team/_scripts/cat_parallel.py board post`；`merge` 会核对留言的格式和发信人。
- 不手改 `branches/INDEX.md`，它由 `cat_parallel.py` 的 `start` 和 `close` 维护。
- 计划不存到 `plans/` 之外：`plan-status` 和 `index-rebuild` 只认这个目录里的文件。
- 不删受保护的文件，清单见下一节。

## 受保护的文件与清理

清理脚本不带 `--force` 时不删下面这些文件：

```
README.md
crew/README.md
plans/README.md
plans/INDEX.md
prompt_engineer/README.md
discussion_topics.md
scratchpad/README.md
branches/README.md
branches/INDEX.md
board/README.md
```

`memory/` 和各层 `notes/` 默认都受保护，包括旧笔记和分叉笔记。这份清单要和脚本里的保持一致。

清理命令是 `python3 cursor-agent-team/_scripts/cleanup_ai_workspace.py --older-than <天数>`。它会走遍 `ai_workspace/` 下的每个文件，删掉修改时间超过指定天数、又不受保护的那些。草稿、账本和留言都在其内，它们都是入库的记忆。先加 `--dry-run` 看一遍清单，再决定删不删：`python3 cursor-agent-team/_scripts/cleanup_ai_workspace.py --older-than <天数> --dry-run`。

## 目录结构

```
ai_workspace/
├── discussion_topics.md          # 话题树
├── notes/                        # 跨会话的深度笔记，另有收尾记录和交接快照
├── plans/                        # 执行计划
├── agent_requirements/           # 智能体需求文档
├── templates/                    # 需求文档的模板
├── topic_archives/               # 归档的话题
├── memory/                       # 记忆，一类一个子目录
│   ├── rulings/                  # 维护者说过的话：纠正、确认和划定的禁区
│   ├── decisions/                # 定下来的做法和被否掉的办法
│   ├── facts/                    # 项目里的事实
│   └── lessons/                  # 踩过的坑和管用的做法
├── scratchpad/                   # 工作记忆：账本、草稿、一次任务的笔记
│   ├── notes/                    # 一次任务的笔记
│   ├── scripts/                  # 临时脚本
│   ├── analysis/                 # 分析结果
│   ├── drafts/                   # 文稿草稿
│   └── temp/                     # 临时文件放这里，不入库
├── crew/                         # /crew 的工作区
│   └── sessions/                 # 会话记录
├── prompt_engineer/              # /prompt_engineer 的工作区
│   └── sessions/                 # 会话记录
├── spec_translator/              # /spec_translator 的工作区
│   └── sessions/                 # 会话记录
├── branches/                     # 并行会话，一个分叉一个目录
├── board/                        # 并行会话的共享留言板
├── parallel/                     # 宿主自己的 include.txt
├── inspiration_capital/          # 灵感卡
│   ├── cards/                    # 灵感卡存放处，不入库
│   └── scripts/                  # create_card.py、draw_cards.py
└── temp/                         # 临时文件放这里，不入库
```

习惯用到的子目录用到时再建，见 `scratchpad/README.md`。这棵树跟着脚本走：脚本改了目录，这里也要改。

## 去处

细节不在这里重复，各看各的说明：
- 记忆的六条原则和命令，见 `memory/README.md`。
- 六个习惯各把账本放在哪，见 `scratchpad/README.md`。
- 分叉目录里放什么，见 `branches/README.md`；留言怎么写、怎么读，见 `board/README.md`；`include.txt` 怎么用，见 `parallel/README.md`；灵感卡的脚本怎么用，见 `inspiration_capital/README.md`。
- 并行会话怎么运作，见 `cursor-agent-team/docs/DEPLOYMENT.md` 的「并行会话」一节。

**Last Updated**: 2026-12-31
