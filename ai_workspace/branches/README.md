# Branches

One directory per parallel session, named by branch number. `cat_parallel.py
start` allocates the number and commits the registry `INDEX.md`; nothing else
writes the registry.

| In `branches/<Pn>/` | What it is | Written by |
|------|------|------|
| `topic.md` | The branch's topic tree: same format and validator as `discussion_topics.md`; every ID carries the prefix — `P2`, `P2.1` | `cat_write.py branch-topic FILE --branch Pn` |
| `notes/`, `scratchpad/` | The branch's memory, tracked and carried by merge | the session, through the ordinary paths |
| `summary.md` | A few lines for the sessions that come after; `close` asks for it | the session |

Write your memory here: `branches/<Pn>/notes/`, `branches/<Pn>/scratchpad/…`.
The shared `ai_workspace/notes/` and `scratchpad/` in the worktree hold the
main line's files — read them, do not change them. A new file written there
by mistake is moved into this directory by the next `cat_parallel.py merge`,
`sync` or `status`; a changed or committed one is refused by `merge`, with
the `git mv` that fixes it. The main topic tree is written by the main
session only; a branch asks for a main-line change on the board.

**Last Updated**: 2026-12-31
