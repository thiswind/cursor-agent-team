---
name: cursor-agent-team-parallel
description: "Optional mode: split work across parallel sessions, each in its own git worktree on its own branch topic file, coordinated through a shared board that travels by merge — cat_parallel.py start / status / merge / sync / board / handoff / close. A single session keeps working in the main checkout and nothing changes for it. Invoke when: split work across parallel sessions; open a branch / a worktree for another session; work inside .cat/worktrees/ (a branch worktree); merge a branch into the base, or sync the base into a branch; post or read a message on the board; close a branch. WorkBuddy host: routed by description (no alwaysApply rules); invoke with /cursor-agent-team-parallel. Cognitive artifacts go to CAT ai_workspace/ topic tree, never WorkBuddy .workbuddy/memory/."
agent_created: true
---
# CAT Operation Skill — Parallel Sessions (one worktree per session)

Parallel is an optional mode. The main session opens one branch per parallel session with `cat_parallel.py start --name <name>`; each branch gets a number (P2, P3) and its own directory `ai_workspace/branches/<Pn>/` — a topic file in the main tree's format, its notes and scratchpad, and a short `summary.md`. The board (`ai_workspace/board/`) is shared: one file per message, and a reply is a file that refs another. Everything is tracked, so it moves by merge: a message reaches its readers after the writer's `merge` and the reader's `sync` — it is not instant.

## The scripts (single source of truth)

| Command | What it does |
|---|---|
| `python cursor-agent-team/_scripts/cat_parallel.py` | start / status / sync / merge [--reviewed SHA] / board post, reply, unread / handoff [Pn ...] / close |

## Rules (hard)

- The gateway is `cursor-agent-team/_scripts/cat_write.py` (on a host that installs the `cursor-agent-team-writes` skill, its copy): topic-read FILE --branch Pn, branch-topic FILE --branch Pn --base BASE, board-post, board-reply; a reply needs its body: --body-file F, or `-` for stdin
- Use one worktree per independent session. Enter it and use its scripts with CAT overrides unset. Sync before work. Read branches/INDEX.md, your topic.md, notes/ and summary.md, then board unread
- Edit assigned host code. Agree on owners for shared interfaces, dependencies, lockfiles and tracked generated files. Regenerate from source and review those files together. Keep local build output out of Git
- Under cursor-agent-team/ write only your branches/<Pn>/ files, new board messages from your ID and structured memory records. Main owns the main topic tree and shared plans. Ask main on the board. The registry, CAT code, root rules and installation layers are protected
- Use cat_memory.py for memory/. Merge rejects malformed records, duplicate IDs, broken succession and deletions. Preserve the base chain. If the branch wins, supersede the current base successor with a fresh record. In either case retire the unpublished proposal without its supersedes line, pointing superseded_by at the winner. See AGENTS-GUIDE.md §7.7. Replies must refer to existing messages. Never edit, move or delete board history
- Keep notes and scratchpad under branches/<Pn>/. For uncommitted files, status, sync, adopt and ordinary merge require both paths absent from HEAD and the index and the destination free. Staged deletions stay in place. Clean committed additions get a separate move commit. Existing main files are read-only
- Use the branch prefix on every topic ID. After topic-read FILE --branch Pn, choose branch-topic or closing_protocol.py --tree-file FILE --tree-base BASE --note TEXT with --memory ID or --memory-skipped REASON. Re-read and reapply on conflict. Closing saves only this round. Use --summary TEXT on the final round to create summary.md or explicitly commit a reviewed summary with conclusions, evidence, open work and next steps
- Commit business files and messages separately by path. Sync again. Resolve conflicts in the branch, rebuild, test and review the integrated commit. Run merge --reviewed SHA with that full hash. Repeat sync and review if either side changes. Plain merge may first integrate new base changes locally. Only use that mode when host policy permits it. Both checkouts must be clean. CAT serializes validation and fast-forward
- Close only after the summary and all commits reach main. Run handoff [Pn ...] in the main checkout on the registered base. Omit IDs for all entries on that base. Main checks the evidence and records accepted conclusions, branch IDs, paths and next steps on a fresh main draft. The next session reads the registry, summaries, topic files and notes
- Not supported: the git submodule form (start refuses it). Never run git clean -fdx or -fdx-like cleanup in the main checkout while branches are open: their worktrees live under .cat/worktrees/ inside it
- SUBAGENT-DISPATCH.md's orchestrator-plus-sub-agents mode is unchanged: a sub-agent shares its orchestrator's worktree, a parallel session has its own

## References

- AGENTS-GUIDE.md sec.6 (parallel sessions)
- docs/DEPLOYMENT.md — 并行会话

---
<!-- Generated from commands.yaml by _scripts/build_commands.py — do not edit by hand. Edit commands.yaml and regenerate. -->

**Version**: v1.0.0 (Updated: 2026-12-31)

**Version History**:
- v1.0.0 (CAT v2.7.0, 2026-12-31): one worktree per session, branch topic files (validator rule R7), the shared board, tracked branch memory

<!-- Generated from _skills/ by _scripts/build_workbuddy.py — do not edit by hand. Edit _skills/ or build_workbuddy.py and regenerate. -->

---

## WorkBuddy host notes (CAT adapter)

This skill is CAT's host-agnostic discipline content adapted for WorkBuddy, a
fourth host alongside Cursor, Claude Code and Trae CN. WorkBuddy-specific
contracts that override nothing above but bind how it is used here:

- **Routing**: WorkBuddy has no `alwaysApply` rules directory. Discovery is
  via this skill's `description` (kept in context) and explicit invocation;
  `/<skill-name>` invokes the skill directly — there is no separate command
  file. Adopt the mask/habit when the request matches, `SKIP(reason)` otherwise.
- **Memory policy (hard)**: cognitive artifacts — drafts, findings, decisions,
  test records, handoff snapshots — land in `cursor-agent-team/ai_workspace/`
  and its topic tree `discussion_topics.md`, **never** in WorkBuddy's
  `.workbuddy/memory/`. Other host agents (Claude Code, Trae CN, ChatGPT
  reading the conversation) read the same `ai_workspace/`; writing to
  WorkBuddy-private memory would make them lose information. Use `cat_write.py`
  for state writes; run scratchpad drafts under `ai_workspace/scratchpad/`.
- **Sub-agent dispatch**: WorkBuddy has real Agent/team tools and a task list.
  Use them for the parallel-dispatch intent of `SUBAGENT-DISPATCH.md`. CAT's
  "max 3 concurrent" cap and "detect host background-task capability" were
  prompt-only conventions, **not** a runtime — do not reproduce them as hard
  constraints. Keep the parts that audit well: explicit mask binding, minimal
  complete input, the four-field receipt (`summary/files_changed/verification/
  leftovers`), file-boundary write splits, and two-strikes rejection.
- **Phase markers**: `phase_marker.py` / `verify_response.py` remain available
  machine-checked contracts. If a WorkBuddy session does not run them, the
  gate is a discipline choice, not a host failure — report the gate line.
