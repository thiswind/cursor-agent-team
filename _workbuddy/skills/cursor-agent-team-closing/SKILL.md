---
name: cursor-agent-team-closing
description: "Orchestrate the seven closing steps — topic-tree round, response verify, closing note, the memory gate, handoff snapshot, commit, round audit — via closing_protocol.py; stop-at-first-failure with recovery hints. The memory gate (3.0.0) must be answered: --memory ID... or --memory-skipped REASON. Invoke when: session wrap-up / closing; handoff / archive this session; topic tree round before ending; commit the workspace; the closing memory gate: was anything worth remembering. WorkBuddy host: routed by description (no alwaysApply rules); invoke with /cursor-agent-team-closing. Cognitive artifacts go to CAT ai_workspace/ topic tree, never WorkBuddy .workbuddy/memory/."
agent_created: true
---
# CAT Operation Skill — Session Closing (seven steps, one command)

Seven steps become one command (the first five were prompt paragraphs; the round audit was added 2026-11-30, the memory gate in 3.0.0). Each step other than the memory gate is skipped when its argument is absent, so partial closings stay honest. For a tree use `cat_write.py topic-read FILE` and pass `--tree-file FILE --tree-base BASE` after editing the new draft. Read with `--branch Pn` inside a parallel branch. Closing targets your branch topic and notes. Add `--summary TEXT` once on the final round. Commit other owned paths separately, sync, verify, review and merge before close. Main uses `cat_parallel.py handoff` to collect summaries. On conflict reread and reapply this round only. Do not publish the draft twice.

**The memory gate (step 4, 3.0.0).** Closing asks whether anything this round is worth remembering — rulings first, then decisions, lessons, facts. Answer it one of two ways, and either answer is written into the closing note:
- something is: write it (`cat_memory.py new` or `supersede`), then
  pass `--memory <id>` for each memory of this round;
- nothing is: pass `--memory-skipped "REASON"`. Most rounds remember
  nothing; that is normal.

With neither, the protocol does not start: the gate is decided before any step writes anything, so a rerun with the answer writes no second note. The gate has to be answered; the answer does not have to be a memory. Only named new memories matching gateway receipts travel with the closing, including any verified predecessor retirement. Skipping never sweeps up older files. Resolve pre-existing drafts and staged targets separately. The commit uses a private index in the owning repository. In a submodule use a private local branch. The parent pointer stays unchanged. Git exclusions block new targets. Review them or use `--no-commit` for disk only.

## The scripts (single source of truth)

| Command | What it does |
|---|---|
| `python cursor-agent-team/_scripts/closing_protocol.py` | orchestrator: --tree-file FILE --tree-base BASE / --verify-file / --note / --memory ID... | --memory-skipped REASON / --snapshot-title / --summary TEXT / --commit-msg |
| `python cursor-agent-team/_scripts/commit_workspace.py` | commit explicitly owned whole files via a private index and verify the commit tree |

## Rules (hard)

- Closing is one command, not six remembered steps
- A failed step prints its recovery hint; earlier steps are already done — do not redo them
- Snapshot notes are CREATE-only; never edit old snapshots
- The memory gate is answered every closing: --memory ID... or --memory-skipped REASON. Skipping is normal; leaving it unstated means the protocol does not start, and nothing has been written

## References

- AGENTS-GUIDE.md sec.4 (session handoff pattern)
- DESIGN-SKILLIFY-005 G8 (workshop plans/)

---
<!-- Generated from commands.yaml by _scripts/build_commands.py — do not edit by hand. Edit commands.yaml and regenerate. -->

**Version**: v1.2.2 (Updated: 2026-12-31)

**Version History**:
- v1.2.1 (CAT v3.0.0, 2026-12-31): the memory gate is decided before any step runs; a rerun writes no line twice and commits nothing when nothing is new
- v1.2.2 (CAT v3.0.0, 2026-12-31): inside a parallel branch worktree the closing note, the memory-gate line and the snapshot are written under branches/<Pn>/notes/ and committed with the round
- v1.2.0 (CAT v3.0.0, 2026-12-31): seven steps — step 4 is the memory gate (--memory ID... or --memory-skipped REASON, written to the closing note; undecided stops the protocol); the commit step takes memory files written during the round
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
