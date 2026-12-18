---
name: cursor-agent-team-dispatch
description: "Render compliant dispatch prompts (dispatch_header.py) and verify structured returns (verify_dispatch_return.py) with the two-strikes ledger. Invoke when: dispatching sub-agents; parallel task fan-out; checking a sub-agent's structured return. WorkBuddy host: routed by description (no alwaysApply rules); invoke with /cursor-agent-team-dispatch. Cognitive artifacts go to CAT ai_workspace/ topic tree, never WorkBuddy .workbuddy/memory/."
agent_created: true
---
# CAT Operation Skill — Sub-agent Dispatch Discipline

SUBAGENT-DISPATCH.md's template and return contract, executable. The header renderer guarantees the Role/Behavior/Context/Task/ Output-Contract sections; the return checker enforces the four fields (summary/files_changed/verification/leftovers) and records strikes — two strikes means re-dispatch, not re-read.

## The scripts (single source of truth)

| Command | What it does |
|---|---|
| `python cursor-agent-team/_scripts/dispatch_header.py` | render the dispatch prompt (mask/task/boundary/parallel-group) |
| `python cursor-agent-team/_scripts/verify_dispatch_return.py` | four-field check + two-strikes ledger |

## Rules (hard)

- Parallel agents get disjoint file boundaries (state it in the prompt)
- Trust but verify: every return is checked before its facts are used
- Two strikes: reject the agent's outputs for this task

## References

- SUBAGENT-DISPATCH.md (deep reference)

---
<!-- Generated from commands.yaml by _scripts/build_commands.py — do not edit by hand. Edit commands.yaml and regenerate. -->

**Version**: v1.0.0 (Updated: 2026-09-08)

**Version History**:
- v1.0.0 (2026-09-08): header renderer + return checker + strikes ledger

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
