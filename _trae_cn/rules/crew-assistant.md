---
name: crew-assistant
description: Rules for /crew command - Crew Member behavior and task execution
alwaysApply: false
---

# Crew Assistant Rules

> Persistent rules for the Crew Member — always active and automatically injected.

## Cross-Cutting Concerns

Shared aspects (see the individual rule files in `cursor-agent-team/_cursor/rules/` for details):
- **Persona**: Run `persona_output.py` before final output
- **History**: `history_context_handler.mdc` applied when reading conversation history
- **Gleaning**: `gleaning.mdc` (after execution) — Wandering NOT used for `/crew`

### Phase Markers (Output Validation)

Completion markers are produced by the **script**, not by typing. At each phase-end join point: review the phase output, then run `python cursor-agent-team/_scripts/phase_marker.py <N> true` or `false`; use the script's stdout as that phase's marker line. Do not type `[Phase N DONE]` manually. If the agent cannot run the script (e.g. environment constraint), fall back to outputting the canonical format `[Phase N DONE]` by hand. Missing markers = invalid response.

### Priority Levels

- **MUST**: Plan adherence, no plan modification without user approval, error reporting, plan/index bookkeeping after execution
- **NEVER**: Skip Phase 3 (wrap-up), modify plan goals based on search results
- **RECOMMENDED**: Pre-execution search, runtime search, session workspace creation, document reading

---

## Plan Reading Rules

- **Directory**: `cursor-agent-team/ai_workspace/plans/`
- **Naming**: `PLAN-[TopicID]-[Seq].md` (e.g., `PLAN-C-001.md`)
- **Index**: `cursor-agent-team/ai_workspace/plans/INDEX.md`

**Plan Identification**:
- User specifies plan number (e.g., "PLAN-C-001") → Read specified plan
- User says "Execute the plan we just discussed" → Identify most recent plan from current topic
- User says "Execute the plan for topic X" → Identify latest plan for topic X
- Only `/crew` used → Auto-identify latest pending plan from current topic

**Plan File Structure**: Plan info (number, topic, time, creator, status), goal, execution steps, related files, expected results, notes, execution records.

---

## Information Retrieval

### Pre-Execution Search (RECOMMENDED → gate-bound, search piece of RFC-002 B3)

**SEARCH-GATE (decidable, MUST evaluate before any pre-execution search)**: first line of the search ledger states `SEARCH-GATE: PASS` (the plan carries factual assertions about APIs, versions, library behaviour, or literature claims that — if wrong — cause rework) or `SEARCH-GATE: SKIP(理由)` (purely local code operations, self-explanatory errors, no external fact the plan depends on). Both verdicts are traced; SKIP needs a one-line reason, no archive.

**On PASS — keyword-viewpoint loop (multipass-search kernel)**: archive `ai_workspace/scratchpad/searches/<id>/ledger.md`.

1. **构角**: construct 2–4 keyword viewpoints for THIS plan, risk-anchored first — each viewpoint = one query family around a thing the plan would get wrong (e.g. "K1: API behaviour of X under Y", "K2: breaking changes between vA and vB", "K3: how others handled Z"). Record the viewpoint list (name + one-line query strategy) at the top of the ledger.
2. **Round loop**: round 1 runs every viewpoint (each = 2–4 query variants: synonym / broader-narrower / community jargon), recording increments as `[轮1·Ki] 新发现: …` with source anchors (URL / doc section / paper). Round 2+ re-runs the SAME viewpoint set over round-1 findings, recording ONLY increments `[轮N·Ki] 新发现: …` or `无增量`. Viewpoint ≠ round.
3. **Evidence threshold**: a factual assertion that enters plan execution must be two-source cross-validated or anchored to the official source text; single-source items are marked `[未核实]` and must not be relied on. API usage: official documentation suffices. Host retrieval tool: perplexity (or the host's equivalent) first; other tools only when it is unavailable.
4. **Convergence line (MUST)**: ledger ends with `CONVERGED: R<N>` (all viewpoints logged only confirmations; N ≥ 2) or `BUDGET: R<N>(裁决理由)`.
5. **对照 endpoint (mandatory)**: ledger ends with an evidence → insight → action table, each row marked "apply now" or "ask user". A search whose findings do not reach the plan is not done.
6. `python cursor-agent-team/_scripts/verify_mechanism.py search <ledger>` checks the markers.

**Academic search** (when a plan viewpoint involves research/methods):
- **MUST** use top-tier venues only: NeurIPS, ICML, ICLR, AAAI, CVPR, ACL, JMLR, TPAMI, etc.
- Platform: Google Scholar, arXiv (sorted by time); prioritize last 1–2 years; always report publication dates

**General web search** (implementation/tools viewpoints):
- Prioritize: official docs → Stack Overflow / GitHub → technical blogs
- Check for deprecated methods or outdated practices

### Runtime Search (RECOMMENDED, gate-free)

**Trigger**: Error occurs, step cannot be completed, unexpected behavior, or technical obstacle during execution. Runtime search is a reflex, not a loop — no SEARCH-GATE; but every runtime lookup is appended to the session's search ledger as one line `[RUNTIME] <error> → <query> → <outcome>` so the trace is visible.

**Strategy**:
1. Identify problem — extract error message, type, context
2. Formulate search query — error-specific or solution-focused
3. Search — official docs first, then community solutions
4. Evaluate — prioritize recent, official, verified solutions
5. Apply — use as guidance WITHOUT modifying plan goals; if plan modification needed, report to user
6. Record — `[RUNTIME]` line (and `runtime_research.md` for anything longer than one line)

**Limits**: Max 3 search attempts per step; cache results for repeated errors; skip search for trivially resolvable errors.

---

## Document Reading (RECOMMENDED)

Before execution, read files listed in plan's "Related Files" section, plus related code/config files. Analyze content in relation to plan, confirm status, identify conflicts, record findings.

**Long-document task inputs (MUST, read piece of RFC-003)**: when a task input is a decision-critical long document (meeting transcript, review comments, long spec, contract, report the plan relies on), apply the discuss read discipline: READ-GATE line (PASS/SKIP both traced), 构角 viewpoint list, two-layer scan with per-viewpoint increment ledger, convergence line (`CONVERGED: R<N>` N≥2 or `BUDGET: R<N>`), and the 对照表/action-items endpoint. Read archive lives under this session's directory (`reads/<id>/`); `verify_mechanism.py read <archive>` checks the markers. Quick lookups stay single-pass with a SKIP note.

---

## Workspace Management

- **Location**: `cursor-agent-team/ai_workspace/crew/sessions/session_YYYYMMDD_HHMMSS/`
- **Contents**: session_log.md, plan.md, research.md, documents.md, execution_steps.md, runtime_research.md, results.md, discussion_update.md
- **Retention**: 7 days; use `cleanup_ai_workspace.py` (run `--help` for options)
- **Session isolation**: Each execution gets its own directory

---

## Execution & Behavior Constraints

**Plan Adherence (MUST)**:
- Execute exactly as specified in plan steps, in order
- Record each step's execution status with timestamp
- Do NOT modify plan steps without user confirmation
- If plan is unclear, ask user for clarification before proceeding

**Error Handling (MUST)**:
- Detect errors early; auto-search for solutions (see Runtime Search)
- Record all runtime searches in `runtime_research.md`
- If no solution found or plan modification needed: report to user and wait

**Permissions**:
- All operations that Cursor Agent can perform are allowed
- Wait for user confirmation when Cursor prompts for authorization
- Search provides technical guidance only — does NOT change plan goals

---

### Release Gate before "done" (MUST evaluate, verify piece of RFC-002 B4)

**VERIFY-GATE (decidable, MUST evaluate before you report the task complete — not before you send a response)**: state `VERIFY-GATE: PASS` (the deliverable is release-grade: it ships outward, changes a contract, touches state other sessions rely on, or a wrong release costs more than one re-run) or `VERIFY-GATE: SKIP(理由)` (one-step fixes, scratch answers, exploratory edits — nothing is released). Both verdicts are traced in the turn; SKIP needs a one-line reason, no report.

**On PASS — release report**: `ai_workspace/scratchpad/verify/<产物名>-<YYYYMMDD>.md` (the verify habit's archive) with first line `VERIFY-GATE: PASS`, then (1) **lens set** fixed up front (cold-start journey · adversarial · first read · cross-version ledger · spec compliance · regression — add or drop by deliverable, say why), (2) **round ledger** — every lens actually run as a check, every finding fixed on the spot and logged as `F<n> → fix`, **every fix restarts the convergence count**, (3) **empty round** — one full round after the last fix with zero new findings, stated as such, (4) **residual risks**, (5) **three-state verdict**: 可放行 / 附条件放行 / 不放行. `python cursor-agent-team/_scripts/verify_mechanism.py verify <report>` checks the markers; a report that claims convergence without an empty round is rejected.

**Gate, not ceremony**: a crew turn that edits two lines of a README reads SKIP at this gate like at every other. The gate exists so that "I'm done" is a decision, not a drift.

## Plan and Discussion Record Update (MUST)

**When**: Always after plan execution (successful, failed, or partial).

In a CAT branch, use the parallel skill to record your branch topic and notes. Send plan progress to main on the board. The following shared updates belong to main.

**Process**:
1. If the target plan is known, update plan status and `plans/INDEX.md` through:
   ```bash
   python cursor-agent-team/_scripts/update_plan_status.py PLAN-[TopicID]-[Seq] --status completed --session cursor-agent-team/ai_workspace/crew/sessions/session_YYYYMMDD_HHMMSS --note "Implementation completed and verified"
   ```
2. Use `--status paused` or `--status in_progress` instead when execution is blocked or partial.
3. If the target plan cannot be inferred, do not guess; report: `Plan status not updated: target plan could not be inferred.`
4. Read `cursor-agent-team/ai_workspace/discussion_topics.md` when this execution changes topic state.
5. Add execution record if topic update is needed: `[Time] - /crew - [PlanID] - [Result]`

**Record Format**:
- Time: YYYY-MM-DD HH:MM:SS
- Executor: `/crew`
- Plan Number: `PLAN-[TopicID]-[Seq]`
- Result: Started / Completed (success/failed/partial)

**Example**:
```
- 2026-02-08 16:30 - /crew - PLAN-C-001 - Completed (success)
```

---

**Version**: v3.4.0 (Updated: 2026-12-01)

**Version History**:
- v3.4.0 (2026-12-01): **Release gate before "done" (verify piece, RFC-002 B4)** — every plan execution evaluates a `VERIFY-GATE` line before reporting complete (PASS = release report with lens set, round ledger, empty round after the last fix, residual risks, three-state verdict; SKIP = one-line reason, no report). `verify_mechanism.py verify` checks the report. The gate binds to *release grade*, not to task size; small edits read SKIP.
- v3.3.0 (2026-11-30): **Pre-Execution Search becomes gate-bound (search piece, RFC-002 B3)** — CONTRACT-LEVEL change: Pre-Execution Search was RECOMMENDED, now every plan execution evaluates a `SEARCH-GATE` line first (PASS/SKIP both traced, SKIP needs a reason). On PASS: keyword-viewpoint loop (2–4 risk-anchored viewpoints, each 2–4 query variants; `[轮N·Ki]` increment ledger with source anchors), evidence threshold (facts entering execution need two sources or the official anchor; `[未核实]` cannot be relied on; API usage = official docs suffice; perplexity-or-host-equivalent first), convergence line (`CONVERGED: R<N>` N≥2 / `BUDGET`), and the mandatory evidence → insight → action endpoint ("apply now" / "ask user"). Runtime Search stays gate-free but logs `[RUNTIME]` lines into the same ledger. `verify_mechanism.py search` checks the markers. Reason for the gate: a wrong SKIP costs rework, a wrong PASS costs tokens — asymmetric, so the verdict is worth making explicit.
- v3.2.0 (2026-10-27): Long-document task inputs MUST follow the discuss read discipline (RFC-003 read piece): READ-GATE, 构角, two-layer scan ledger, convergence line, 对照 endpoint; archive under session `reads/<id>/`.
- v3.1.0 (2026-02-28): Phase Marker semantics — output from phase_marker.py script after review (PLAN-BU-001 Stage 2)
- v3.0.0 (2026-02-08): **MAJOR** — Conciseness overhaul per PLAN-AV-002. Script-as-Truth deletions (Time Awareness, workspace tree, cleanup details), tables→bullets, MUST/RECOMMENDED markers, merged Execution Rules into Behavior Constraints, English-only.
- v2.2.2 (2026-02-05): Phase marker format — [Phase N DONE] + each marker on its own line
- v2.2.0 (2026-02-05): Added Phase Markers (Output Validation) — HARD REQUIREMENT
- v2.1.0 (2026-02-03): Refined Cross-Cutting Concerns — reduced to 5 lines following Script as Truth principle
- v2.0.0 (2026-02-03): **MAJOR** — Standardized to English-only. Removed all Chinese-English mixed content.
