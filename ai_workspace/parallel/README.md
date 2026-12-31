# Parallel Sessions

Optional mode (v2.7.0): one git worktree per parallel session, opened by the
main session with `python3 cursor-agent-team/_scripts/cat_parallel.py start
--name <name>`. Each branch gets a number (`P2`) and its own directory
`branches/<Pn>/` — topic file, notes, scratchpad, and a short `summary.md`
for the sessions that come after. The shared message board is `board/`.

`include.txt` is the host's own list, one path per line relative to the host
root, of files that git ignores but a new worktree needs (a local `.env`
file, for instance). `start` copies each into the worktree. It is empty by
default. Install layers (`.claude/`, `.trae/`) are copied without being
listed.

Read-only in here: `branches/INDEX.md` is kept by `cat_parallel.py`.

**Last Updated**: 2026-12-31
