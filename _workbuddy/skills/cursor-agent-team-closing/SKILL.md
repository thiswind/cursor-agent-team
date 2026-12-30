---
name: cursor-agent-team-closing
description: "Orchestrate the six closing steps — topic-tree round, response verify, closing note, handoff snapshot, commit, round audit — via closing_protocol.py; stop-at-first-failure with recovery hints. Invoke when: session wrap-up / closing; handoff / archive this session; topic tree round before ending; commit the workspace. WorkBuddy host: routed by description (no alwaysApply rules); invoke with /cursor-agent-team-closing. Cognitive artifacts go to CAT ai_workspace/ topic tree, never WorkBuddy .workbuddy/memory/."
agent_created: true
---
# CAT Operation Skill — Session Closing (six steps, one command)

Six steps become one command (the first five were prompt paragraphs; the sixth, the round audit, was added 2026-11-30). Each step is skipped when its argument is absent, so partial closings stay honest; the commit step runs commit_workspace.py (add -f + per-path assert), the same helper shipped in v0.23.0.

## The scripts (single source of truth)

| Command | What it does |
|---|---|
| `python cursor-agent-team/_scripts/closing_protocol.py` | orchestrator: --tree-file / --verify-file / --note / --snapshot-title / --commit-msg |
| `python cursor-agent-team/_scripts/commit_workspace.py` | add -f + per-path tracked assert + commit (v0.23.0) |

## Rules (hard)

- Closing is one command, not six remembered steps
- A failed step prints its recovery hint; earlier steps are already done — do not redo them
- Snapshot notes are CREATE-only; never edit old snapshots

## References

- AGENTS-GUIDE.md sec.4 (session handoff pattern)
- DESIGN-SKILLIFY-005 G8 (workshop plans/)

---
<!-- Generated from commands.yaml by _scripts/build_commands.py — do not edit by hand. Edit commands.yaml and regenerate. -->

**Version**: v1.1.0 (Updated: 2026-12-31)

**Version History**:
- v1.1.0 (CAT v2.6.0, 2026-12-31): step count corrected to six — the round audit has run as step 6/6 since 2026-11-30 while this text said five
- v1.0.0 (2026-09-08): five-step orchestrator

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
