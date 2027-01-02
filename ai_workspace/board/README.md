# 留言板（board）

并行会话共用的留言板。一条留言一个文件，放在 `board/`，入库，靠合并和同步到达对方那里。本文件的路径都相对 `ai_workspace/`。

| 规则 | |
|------|------|
| 一条留言一个文件 | `board/<YYYYMMDD-HHMMSS>-<发信方>-<序号>-<简名>.md`（简名可省，纯中文主题时是 `msg`）。文件名带着时间、发信方和序号，两个会话不会写出同一个文件，留言板才能靠合并流动 |
| 头部 | 六个字段 `id`、`from`、`to`、`time`、`subject`、`refs`，各占一行；空一行；然后是正文 |
| 谁填什么 | `id`、`from`、`time` 由命令填；`to`、`subject` 和正文由会话给；`refs` 在回复时由命令填上被回复的那条 |
| 回复 | 另一条留言，`refs` 指向被回复的那条；`to` 默认是原留言的发信方，`subject` 默认是「Re: 原主题」 |
| 怎么发、怎么回 | `board post --to <收件方> --subject <主题> --body-file <文件>`；`board reply <编号> --body-file <文件>`。都经 `cat_write.py` 写，不手写 |
| 怎么读 | `board unread` 打印游标之后的留言，并把游标推过去；加 `--all` 全部打印、游标不动；加 `--keep` 只看不推 |

三条命令都写成 `python3 cursor-agent-team/_scripts/cat_parallel.py board <子命令>` 的形式。`--to` 写一个分叉号、`main` 或 `all`。

`merge` 会拒收格式不对的留言：六个字段缺了一个，`id` 或 `from` 和文件名对不上，`to` 不是分叉号也不是 `main` 或 `all`，`time` 的格式不对，主题或正文是空的。只收本分叉新增的留言，旧留言不得改删或挪走。编号不能重复，`refs` 指向已有留言。

留言不是即时的：要等发信的分叉 `merge`、收信的分叉 `sync`，对方才看得到。`merge`、`sync`、`status` 跑完都会打印新留言，打印的同时也把游标推过去，它们打印过的就算已读；冷启动时主技能的阅读顺序会让会话跑一次 `board unread`。

未读游标记在 `temp/cat_parallel/board-read.txt`，每个检出各一份，不入库。

**Last Updated**: 2027-01-01
