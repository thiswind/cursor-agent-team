# Branches

One directory per parallel session, named by branch number. `cat_parallel.py
start` allocates the number and commits the registry `INDEX.md`; nothing else
writes the registry.

| In `branches/<Pn>/` | What it is | Written by |
|------|------|------|
| `topic.md` | The branch's topic tree: same format and validator as `discussion_topics.md`; every ID carries the prefix — `P2`, `P2.1` | `cat_write.py branch-topic FILE --branch Pn` |
| `notes/`, `scratchpad/` | The branch's memory, tracked and carried by merge | the session, through the ordinary paths |
| `summary.md` | A few lines for the sessions that come after; `close` asks for it | the session |

Inside the branch's worktree the ordinary `ai_workspace/notes/` and
`ai_workspace/scratchpad/<habit>/` are links into this directory, so the path
every skill names already lands here. The main topic tree is written by the
main session only; a branch asks for a main-line change on the board.

**Last Updated**: 2026-12-31
