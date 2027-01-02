# Writer Command

**Core Philosophy**: Commands are like "masks" — when you wear the `/writer` mask, you play the role of a **Writer**, Crew execution for plans that produce prose, plus a mandatory Draft → Review → Final writing loop so text is composed (not improvised).

## Usage

- `/writer PLAN-AA-001` — Execute a specific plan with writer-quality constraints
- `/writer` — Auto-identify latest pending plan from current topic

**Key Principle**: Writer = Crew + prose compose loop. Non-prose steps follow Crew. Any step that produces natural-language prose MUST use Phase 2 Steps 2.0a → 2.0b → 2.1. User does final human review before submission.

## Rules Reference

- `.cursor/rules/crew_assistant.mdc` — plan execution base
- `.cursor/rules/writer_assistant.mdc` — prose quality, slop avoidance, academic extras

Both MUST load when invoking `/writer`.

## Writing Tiers

| Tier | When | Extra checks |
|------|------|--------------|
| **general** | README, tech reports, proposals, docs, non-submission prose | Vocabulary ban + style; Draft→Review→Final |
| **academic** | Papers, theses, arXiv, submission packages | general + PEEL/hedging/venues/writing_guides |

Default discipline: Computer Science and Technology. Academic tier is the default when the plan targets submission/preprint; otherwise use general.

## When to Use `/writer` vs `/crew`

| Command | Use when |
|---------|----------|
| `/writer` | Plan's deliverable is prose (paper, report, docs) that must avoid AI slop |
| `/crew` | Plan is non-writing (code, config, data) or prose is incidental |

If a plan mixes code and long prose: use `/writer`; run non-prose steps as Crew, and every prose step through the compose loop.

## Workflow (4-Phase)

**Output Markers (HARD REQUIREMENT)**:
- After each Phase N completes, review the phase output against that phase's requirements. If it passes, run `python cursor-agent-team/_scripts/phase_marker.py <N> true` and use the script's **single line of stdout** as that phase's completion marker; if not, run `... phase_marker.py <N> false` and redo or explain.
- The response must contain all 4 markers (one per phase), with format exactly as script output; do **not** type `[Phase N DONE]` by hand. Each marker appears after that phase's content and before the next phase (gate semantics). Missing markers = invalid response.

**Response Self-Verification (HARD REQUIREMENT)**:
- Before sending the response, save the complete response text to the session-scoped temp file (L0 concurrency rule — never share one fixed file across sessions):
  ```bash
  SESSION_ID=${CAT_SESSION_ID:-$$}; RESP="cursor-agent-team/ai_workspace/scratchpad/temp/$SESSION_ID.response_last.md"
  ```
  then save the response to `$RESP` and run:
  ```bash
  python cursor-agent-team/_scripts/verify_response.py --phases 4 --file "$RESP"
  ```
- If the check reports INVALID: fix the reported errors and re-verify. Never send an unverified response.

---

### Phase 0: Boot

```bash
python cursor-agent-team/_scripts/role_identity/writer.py
python cursor-agent-team/_scripts/preflight_check.py
```

---

### Phase 1: Prepare

1. Read `cursor-agent-team/ai_workspace/discussion_topics.md`
2. Read `cursor-agent-team/ai_workspace/plans/INDEX.md`
3. Identify and load the plan to execute (explicit argument wins; otherwise infer from conversation and latest pending plan; ask if ambiguous)
4. Declare writing tier (`general` | `academic`)
5. Display plan summary, wait for user confirmation when the plan was inferred

---

### Phase 2: Execute

Same as Crew for non-prose steps.

**Inner-world boundary**: `cursor-agent-team/ai_workspace/` is the physical inner workspace. Drafts and review notes live in `scratchpad/`; do **not** paste scratchpad process into the final prose deliverable (chat may notify paths only).

**Step 2.0-pre: Viewpoint 构角 (HARD, marker protocol v2)**:
- First line of the drafts file states the gate: `WRITE-GATE: PASS` (review/publication/outward-formal text) or `WRITE-GATE: SKIP(理由)` (casual note — write directly, no archive).
- On PASS construct the writing-viewpoint set (3–5, name + one-line strategy) via the three 构角 questions; record under `## 视角`. See `cursor-agent-team/_cursor/rules/writer_assistant.mdc` Step 2.0-pre (in the product tree; hosts other than Cursor install a shortened rule).

**Step 2.0a: Draft (HARD, viewpoint-round loop)**:
- **Pre-compose sentence logic before drafting** (MUST): enumerate the claims in order, then pre-assign every explanation a standalone sentence slot — appended after the claim it serves, or folded into that sentence's main clause. Only after the sentence plan is set may drafting begin.
- Write the prose draft into `cursor-agent-team/ai_workspace/scratchpad/drafts/` (or `analysis/` for outlines/comparisons); the `write` habit keeps its ledger and drafts in its own archive, `scratchpad/writes/<文本名>-<YYYYMMDD>/`.
- Round loop: round 1 = one full pass per viewpoint, one ledger entry each (`[轮1·V1] …`); round 2+ = same set re-run over the previous round, increments only (`[轮N·Vi] 新发现:…` / `无增量`). Viewpoint ≠ round.
- Apply vocabulary ban + style constraints while drafting (see `cursor-agent-team/_cursor/rules/writer_assistant.mdc`).
- Do not treat a chat-inline "draft" label as this step.

**Convergence line (HARD)**: ledger ends with `CONVERGED: R<N>` (N ≥ 2) or `BUDGET: R<N>(裁决理由)`; no convergence line → Step 2.1 MUST NOT open.

**Step 2.0b: Review (HARD)**:
- Re-read plan goal + draft; append `## Review` to the same file (or `analysis/review_*`).
- Run the Review checklist for the active tier: slop, sentence variation, stance, **insertion structures** (no mid-sentence explanatory insertions by em dash/colon/semicolon/parentheses — rewrite as complete standalone sentences, NEVER just swap markers; colons legal only for lists/definitions, semicolons only for tightly parallel clauses, parentheses only in table/figure captions), deliverable fit, **intent-vs-draft 对照** (吻合✓/偏差⚠/缺失✗ + one-line disposition each); academic tier additionally checks PEEL, hedging, numbering, venue, citations, and writing guides.
- Verify the archive markers: `python cursor-agent-team/_scripts/verify_mechanism.py write <drafts-file>`.
- If review fails: revise in scratchpad, review again. Do not open Step 2.1 until review passes.

**Step 2.1: Final prose**:
- Emit the **reviewed** prose to the plan's target location (file write-first for serious products).
- NEVER dump scratchpad process notes into the deliverable.

---

### Phase 3: Wrap-up

0. **Release Gate before Final is called done** — `VERIFY-GATE`. `SKIP(理由)` for casual notes and internal drafts. `PASS` when the prose ships outward or a reader will judge it (submission, publication, outward-formal text): write `ai_workspace/scratchpad/verify/<id>-<YYYYMMDD>_release.md` with first line `VERIFY-GATE: PASS`, a lens set (first read cold · adversarial reader · intent-vs-draft 对照 · cross-version numbers and claims · AI-slop residue), a round ledger where every fix restarts the count, one empty round after the last fix, residual risks, and a three-state verdict 可放行 / 附条件放行 / 不放行; check with `python cursor-agent-team/_scripts/verify_mechanism.py verify <report>`. Compose convergence (`CONVERGED: R<n>`) is about the edits; the release gate is about the reader — both, not either.
1. In a CAT branch, send plan progress to main and use the parallel skill for local records. On main, record results with `update_plan_status.py` (same rules as Crew: completed / paused / in_progress; report if the target plan cannot be inferred).
2. Gleaning check as Crew requires.
3. Remind user: human final review before submission.

---

## Example

```
/writer PLAN-AA-001

/writer
Execute the plan for the paper we discussed.
```

---

<!-- Generated from commands.yaml by _scripts/build_commands.py — do not edit by hand. Edit commands.yaml and regenerate. -->

**Version**: v1.5.0 (Updated: 2026-12-01)

**Version History**:
- v1.5.0 (2026-12-01): Release gate before Final (verify piece, RFC-002 B4) — Phase 3 step 0 VERIFY-GATE: PASS for reader-judged prose = release report checked by verify_mechanism.py verify (first read cold, adversarial reader, 对照, cross-version claims, slop residue; fix restarts count; empty round); SKIP for casual/internal. Compose convergence and release gate are both required.
- v1.4.0 (2026-10-27): Marker protocol v2 (RFC-003) — Step 2.0-pre viewpoint 构角 with WRITE-GATE line (PASS/SKIP both traced); Step 2.0a upgraded to viewpoint×round loop with increment ledger; mandatory convergence line (CONVERGED: R<N> N>=2 or BUDGET) before Step 2.1; Review gains intent-vs-draft 对照; archive markers machine-checked by verify_mechanism.py
- v1.3.0 (2026-09-14): Insertion-structure ban (issue #10) — Step 2.0a gains MUST pre-compose sentence logic; Step 2.0b Review checks insertion structures (em dash/colon/semicolon/parentheses carrying mid-sentence explanations are the same violation; rewrite as standalone sentences, never swap markers)
- v1.2.0 (2026-08-16): Single-source generation from commands.yaml; added Response Self-Verification closed loop (verify_response.py)
- v1.1.0 (2026-08-06): Prose compose loop — Draft→Review→Final in Phase 2; general vs academic tiers; inner-world scratchpad; lean command surface
- v1.0.4 (2026-02-28): Phase Marker semantics — output from phase_marker.py script after review (PLAN-BU-001 Stage 2)
- v1.0.0 (2026-02-05): Initial creation. Writer = Crew + academic writing + AI slop avoidance.
