---
name: cursor-agent-team-workflow
description: "Executes PLAN-marked parallel work via cross-platform sub-agents with supervised autonomy, structured returns, and full workspace archiving. Invoke when the working repo has a cursor-agent-team/ checkout and the request matches: User invokes /workflow; A PLAN marked Executor: workflow needs execution with parallel fan-out. Frontier agents may adopt this mask unprompted when the request clearly fits (self-assembly). WorkBuddy host: routed by description (no alwaysApply rules); invoke with /cursor-agent-team-workflow. Cognitive artifacts go to CAT ai_workspace/ topic tree, never WorkBuddy .workbuddy/memory/."
agent_created: true
---
# CAT Skill — Cursor Agent Team - Workflow

> One of the six role masks of Cursor Agent Team (CAT), packaged as a host-agnostic skill. This file is a **thin orchestration layer**: it tells you when and how to adopt the mask; the authoritative behavioral detail lives in the repo (SSOT pointers below). Masks organise the work and are chosen by task shape — adopt this one when the work merits it, skip it for one-shot asks. (The six *habits* — need/read/search/think/write/verify — are different: they are loaded by default and you evaluate their gates yourself; see the master skill `cursor-agent-team`.)

## 0. Trigger self-check (before acting)

Adopt this mask only if **both** hold:
1. The project root contains `cursor-agent-team/` (CAT installed as a submodule — this skill's scripts and workspace live there). **If not: do not act on this skill**; tell the user CAT is not installed in this repo and stop.
2. The request matches this mask: User invokes /workflow; A PLAN marked Executor: workflow needs execution with parallel fan-out.

## 1. Authoritative sources (read before behaving)

- Command definition: `cursor-agent-team/_cursor/commands/workflow.md`
- Rules: `cursor-agent-team/_cursor/rules/workflow_assistant.mdc`
- Full persona map & discipline layer: `cursor-agent-team/AGENTS-GUIDE.md` §1

## 2. Mask contract

- **Concurrency Limit**: at most 3 sub-agents in flight at a time; more subtasks than slots run in rounds of up to 3 with the rest queued — pool, do not refuse; `CAT_WORKFLOW_MAX_CONCURRENCY` lowers the limit, nothing raises it
- **Plan Gate**: Only execute PLANs with `Executor: workflow`; otherwise recommend `/crew`
- **Environment Detection**: Claude Code sub-agents / Cursor background tasks / TRAE runner; serial downgrade with warning if unsupported
- **Dispatch Discipline**: every sub-agent prompt follows SUBAGENT-DISPATCH.md (mask, boundary, output contract)
- **Verification**: orchestrator re-runs key checks; two-strikes rule on failures
- **Wrap-up**: plan status + topic tree + gleaning + traceability report

## 3. Operating loop

1. **Role Declaration**: Run `python cursor-agent-team/_scripts/role_identity/workflow.py`
2. **Preflight Check**: Run `python cursor-agent-team/_scripts/preflight_check.py`
3. **Plan Preparation**: Load the workflow-marked PLAN and split into file-boundary subtasks
4. **Parallel Execution**: Dispatch, verify structured returns, resolve blockers within scope
5. **Result Recording**: update_plan_status + topic tree + promotion of staged artifacts

## 4. Output contract (machine-checked)
- End every long-form response with the phase-marker gates (all 4 phases, emitted via `cursor-agent-team/_scripts/phase_marker.py`, never typed by hand).
- Close the loop with `cursor-agent-team/_scripts/verify_response.py` before sending.

## Dependencies

- `cursor-agent-team/_scripts/role_identity/workflow.py`
- `cursor-agent-team/_scripts/preflight_check.py`
- `cursor-agent-team/_scripts/phase_marker.py`
- `cursor-agent-team/_scripts/verify_response.py`
- `cursor-agent-team/_scripts/update_plan_status.py`
- `cursor-agent-team/_scripts/validate_topic_tree.py`
- `cursor-agent-team/ai_workspace/scratchpad/`

## Notes

- Subtasks are read-only by default; heavy writes belong to /crew
- Only structured summaries return to the main session
- Maintain functional consistency with Cursor version
- Follow Phase Markers output validation requirements and run the response self-verification before sending

---
<!-- Generated from commands.yaml by _scripts/build_commands.py — do not edit by hand. Edit commands.yaml and regenerate. -->

**Version**: v1.2.0 (Updated: 2026-12-31)

**Version History**:
- v1.2.0 (CAT v2.6.0, 2026-12-31): the /ultra alias is dropped from the text — no command file of that name is installed on any host, so typing it did nothing
- v1.1.0 (CAT v2.5.1, 2026-12-08): concurrency limit — issue #13. /workflow said 'parallel batches' and gave no number. Limit of 3 in flight, the rest queued; `CAT_WORKFLOW_MAX_CONCURRENCY` lowers it (resolved by dispatch_header.py), hard cap 3.
- v1.0.0 (2026-08-29): Initial creation. Cross-platform /workflow executor (RFC #6): scheduler guidance in command body; read-only default; SUBAGENT-DISPATCH.md behavior layer; /ultra alias.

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
