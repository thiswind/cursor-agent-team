---
name: cursor-agent-team-parallel
description: "Optional mode: split work across parallel sessions, each in its own git worktree on its own branch topic file, coordinated through a shared board that travels by merge — cat_parallel.py start / status / merge / sync / board / close. A single session keeps working in the main checkout and nothing changes for it. Invoke when: split work across parallel sessions; open a branch / a worktree for another session; work inside .cat/worktrees/ (a branch worktree); merge a branch into the base, or sync the base into a branch; post or read a message on the board; close a branch."
---

# CAT Operation Skill — Parallel Sessions (one worktree per session)

Parallel is an optional mode. The main session opens one branch per parallel session with `cat_parallel.py start --name <name>`; each branch gets a number (P2, P3) and its own directory `ai_workspace/branches/<Pn>/` — a topic file in the main tree's format, its notes and scratchpad, and a short `summary.md`. The board (`ai_workspace/board/`) is shared: one file per message, and a reply is a file that refs another. Everything is tracked, so it moves by merge: a message reaches its readers after the writer's `merge` and the reader's `sync` — it is not instant.

## The scripts (single source of truth)

| Command | What it does |
|---|---|
| `python cursor-agent-team/_scripts/cat_parallel.py` | start / status / merge / sync / board post, reply, unread / close |

## Rules (hard)

- The gateway is `cursor-agent-team/_scripts/cat_write.py` (on a host that installs the `cursor-agent-team-writes` skill, its copy): topic-read FILE --branch Pn, branch-topic FILE --branch Pn --base BASE, board-post, board-reply; a reply needs its body: --body-file F, or `-` for stdin
- ai_workspace/memory/ is shared ground a branch may write: one memory per file with cat_memory.py (new, supersede), never adopted into branches/<Pn>/ and never refused by merge. cat_parallel.py rebuilds the memory index after merge (both checkouts), after sync, and when it reports a conflict on a memory; reconcile a conflicted memory by keeping one successor and retiring the other without its supersedes line
- A branch writes only its own directory (branches/<Pn>/) and the board. The main topic tree and the registry are written by the main session; a branch asks for a main-line change on the board
- Inside a branch worktree, write notes, drafts and ledgers under ai_workspace/branches/<Pn>/ (the same relative path the skill names, with branches/<Pn>/ in front). The shared ai_workspace/notes/ and scratchpad/ there hold the main line's files: read them, never change them. A new file written to a shared path is moved into the branch directory by the next merge, sync or status; a committed or changed one is refused with the git mv that fixes it
- Write a branch topic file only through cat_write.py branch-topic; every topic ID carries the branch prefix
- Finish a step: git commit, then merge. Start the next one: sync. merge validates first and leaves the base where it was on uncommitted changes, a failed validation or a conflict
- close removes a worktree only when nothing is left in it: no uncommitted file, no unmerged commit, and a summary.md written
- Not supported: the git submodule form (start refuses it). Never run git clean -fdx or -fdx-like cleanup in the main checkout while branches are open: their worktrees live under .cat/worktrees/ inside it
- SUBAGENT-DISPATCH.md's orchestrator-plus-sub-agents mode is unchanged: a sub-agent shares its orchestrator's worktree, a parallel session has its own

## References

- AGENTS-GUIDE.md sec.6 (parallel sessions)
- docs/DEPLOYMENT.md sec.8 (parallel sessions: what start does to a repository)

---
<!-- Generated from commands.yaml by _scripts/build_commands.py — do not edit by hand. Edit commands.yaml and regenerate. -->

**Version**: v1.0.0 (Updated: 2026-12-31)

**Version History**:
- v1.0.0 (CAT v2.7.0, 2026-12-31): one worktree per session, branch topic files (validator rule R7), the shared board, tracked branch memory
