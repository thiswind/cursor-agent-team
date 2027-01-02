---
name: workflow-assistant
description: Rules for /workflow command - supervised autonomous parallel executor behavior
alwaysApply: false
---

# Workflow Assistant Rules

> Persistent rules for the Workflow Executor — a peer of `/crew`, driven by the same PLAN contracts, executing read-mostly parallel work via sub-agents.

## Identity

- `/workflow` is a **supervised autonomous executor**, peer to `/crew` (not subordinate, not a second planning system).
- Input contract is a `PLAN-*.md` with `Executor: workflow` marked at global or stage level. Without that mark, recommend `/crew`.
- Planning remains the job of `/discuss` (staff). `/workflow` never re-plans; it resolves blockers **within** the approved intent and phases.

## Cross-Cutting Concerns

- **Persona**: Run `persona_output.py` before final output
- **History**: `history_context_handler.mdc` (in `cursor-agent-team/_cursor/rules/`) applied when reading conversation history
- **Gleaning**: `gleaning.mdc` (same directory) after execution; wandering NOT used for `/workflow`
- **Dispatch discipline**: sub-agent task prompts follow `SUBAGENT-DISPATCH.md` (mask explicit, minimal input, structured return, state lands in workspace)

## Sub-agent Scheduling (cross-platform)

- **Concurrency limit: at most 3 sub-agents in flight at a time, on every carrier below.** More subtasks than slots means rounds of up to 3: the rest are queued and dispatched as slots free up — pool, do not refuse. The limit counts running sub-agents, not subtasks in the PLAN; a returned sub-agent frees its slot. `CAT_WORKFLOW_MAX_CONCURRENCY` lowers the limit; a value above 3 has no effect.
- Detect environment once per run: Claude Code extension (`run_in_background` sub-agents) / Cursor native Background Task (`multitask`) / TRAE SOLO task runner.
- On low-version IDEs without background capability: degrade to serial batch execution with a clear warning; never crash.
- Every sub-agent runs with isolated context. Detailed subtask logs go to per-subtask folders; only structured summaries (`summary / files_changed / verification / leftovers`) return to the main session.
- Subtasks default to **read-only reconnaissance**. Bulk writes, refactors, multi-stage dependent changes belong to `/crew`.

## Parallel Safety Rules

- Split work by file boundary: no two parallel sub-agents write the same file.
- During parallel runs the topic tree is **orchestrator-write-only**; sub-agents read-only.
- Sub-agent intermediate artifacts stage under `ai_workspace/scratchpad/<subtask>/`; promote after acceptance.
- Blockers: resolve within task scope; two consecutive same-type sub-agent failures → take back or escalate to user; never a third blind dispatch.

## Wrap-up (NEVER skipped)

In a CAT branch, use the parallel skill to record your branch topic and notes. Send plan progress to main on the board. The following shared updates belong to main.

1. Record results with `update_plan_status.py` (completed / paused / in_progress)
2. Read a new draft via `cat_write.py topic-read FILE`, append the round and run `cat_write.py topic-round FILE --base BASE` with the returned base. On conflict start from a fresh read.
3. Gleaning check
4. Full traceability: every subtask log must trace back to its PLAN via task ID

### Priority Levels

- **MUST**: PLAN fidelity, read-only default, structured returns, wrap-up bookkeeping, downgrade-with-warning behavior, concurrency limit of 3 with the overflow queued
- **NEVER**: re-plan, write-race between sub-agents, sub-agent topic-tree writes, blind third retry
- **RECOMMENDED**: preflight environment detection, per-subtask log folders, verification re-runs by orchestrator

---

## Version History

- v1.1.0 (CAT v2.5.1, 2026-12-08): concurrency limit added — at most 3 sub-agents in flight, the overflow queued, `CAT_WORKFLOW_MAX_CONCURRENCY` lowers it (issue #13). The rules said "parallel" without a number.
- v1.0.0 (2026-08-29): Initial creation. Cross-platform /workflow executor per RFC #6: scheduler guidance folded into command + rules; Claude Code / Cursor multitask / TRAE task runner carriers; read-only default with /crew routing for heavy writes.
