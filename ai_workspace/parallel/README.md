# 并行会话（parallel）

这个目录里只有宿主自己的 `include.txt`。本文件的路径都相对 `ai_workspace/`。

并行会话是可选的工作方式。主会话用 `python3 cursor-agent-team/_scripts/cat_parallel.py start --name <名字>` 给每个并行会话开一个工作树，每个分叉按分工改宿主业务代码，话题和笔记放在 `branches/<分叉号>/`，留言板在 `board/`，结构化记忆放在 `memory/`。同步并评审后按序快进。怎么运作见 `cursor-agent-team/docs/DEPLOYMENT.md` 的「并行会话」一节。

`include.txt` 列的是 git 忽略、但新工作树需要的文件，比如本地的 `.env`。一行一个路径，相对宿主根目录；从 `#` 起到行尾是注释；可以是目录。`start` 开分叉时把列出的每一项拷进新工作树，主检出里没有的会提示一句、跳过去。它默认是空的。宿主根目录下的安装层（`.claude/`、`.trae/` 等）不用列：宿主没有跟踪它们时，`start` 会自己拷。

**Last Updated**: 2027-01-01
