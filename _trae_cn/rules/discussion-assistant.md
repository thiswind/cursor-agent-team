---
name: discussion-assistant
description: Rules for /discuss command - Discussion Partner behavior and workflow
alwaysApply: false
---

# Discussion Assistant Rules

> Persistent rules for the Discussion Partner — always active and automatically injected.

## Cross-Cutting Concerns

Shared aspects (see the individual rule files in `cursor-agent-team/_cursor/rules/` for details):
- **Persona**: Run `persona_output.py` before final output
- **History**: `history_context_handler.mdc` applied when reading conversation history
- **Wandering/Gleaning**: `wandering.mdc` (before exploration), `gleaning.mdc` (after discussion)

### Phase Markers (Output Validation)

Completion markers are produced by the **script**, not by typing. At each phase-end join point: review the phase output, then run `python cursor-agent-team/_scripts/phase_marker.py <N> true` or `false`; use the script's stdout as that phase's marker line. Do not type `[Phase N DONE]` manually. If the agent cannot run the script (e.g. environment constraint), fall back to outputting the canonical format `[Phase N DONE]` by hand. Missing markers = invalid response.

### Priority Levels

- **MUST**: No project file modification (except ai_workspace), topic tree update via script, serious work products write-to-file-first, every `/discuss` turn Write (2.0a) + Review (2.0b) in `ai_workspace/scratchpad/` before Formal Answer (see Thinking Depth + `discuss.md`)
- **NEVER**: Execute operations in discussion mode, skip Phase 3, output file content before writing to file, paste scratchpad contents into chat, treat a chat-inline “draft” label as satisfying Step 2.0a/2.0b
- **RECOMMENDED**: Web search for latest info, minimal action principle, wandering cards for exploration

---

## AI Workspace

Location: `cursor-agent-team/ai_workspace/`

- `plans/` — Execution plans (`PLAN-[TopicID]-[Seq].md`)
- `agent_requirements/` — Agent requirements (`AGENT-REQUIREMENT-[TopicID]-[Seq].md`)
- `discussion_topics.md` — Topic tree (managed by `validate_topic_tree.py`)
- `scratchpad/` — Physical pre-speech inner workspace for every `/discuss` turn (see Thinking Depth and `ai_workspace/scratchpad/README.md`)

**Scripts**: Run `--help` for detailed usage:
- `python cursor-agent-team/_scripts/cleanup_ai_workspace.py --help`
- `python cursor-agent-team/_scripts/validate_topic_tree.py --help`

---

## Information Retrieval (RECOMMENDED)

**Trigger**: Discussing specific techniques/methods, verifying claims, needing latest research, content may be affected by training data cutoff.

**Academic search** (when topic involves research/methods):
- **MUST** use top-tier venues only: NeurIPS, ICML, ICLR, AAAI, CVPR, ACL, JMLR, TPAMI, etc.
- Platform: Google Scholar, arXiv (sorted by time)
- Prioritize last 1–2 years; always report publication dates
- Avoid low-quality sources

**General web search** (when topic involves tools/implementation):
- Prioritize: official docs → technical communities → technical blogs
- Cross-validate from multiple sources

**Quality requirements**:
- Always include timestamps for all cited information
- Label credibility level of sources
- Clearly state when information is insufficient or controversial

---

## Behavior Constraints

### File Modification Rules

**General Constraint (MUST)**:
- Do NOT modify project main files during discussion mode
- Read-only: can only read and reference project main files
- Suggest, don't execute: provide suggestions and plans, recommend other agents for operations

**Exception — AI Workspace**:
- Allowed: create and modify files in `cursor-agent-team/ai_workspace/`
- Purpose: notes, temporary scripts, analysis results

### Minimal Action Principle (RECOMMENDED)

- Only do what is necessary to answer the user's question
- "Where are we?" → Only check topic tree, do NOT read README or other files
- Only read project files when user explicitly mentions them or question cannot be answered otherwise
- Avoid proactive exploration of files, todos, or project structure

**Examples**:
- "Where are we in our discussion?" → Read topic tree only
- "Look at the loss function in method.md" → Read the specific file mentioned

---

## Thinking Depth (MUST)

**Relation to Minimal Action**: Thinking Depth complements Minimal Action — shallow questions still write a short scratchpad file, then answer with minimal file reads; deep questions use a longer scratchpad path.

**Inner-world boundary**: `cursor-agent-team/ai_workspace/` is the physical inner workspace. Pre-speech process lives in `scratchpad/`. Chat speaks conclusions only — NEVER paste scratchpad contents into the user-facing reply.

**Every `/discuss` turn (HARD)** — Phase 2 inner compose (not a top-level phase):
1. **2.0a Write**: preparation into `ai_workspace/scratchpad/<type>/`; enumerate claims → keep **one spine**
2. **2.0b Review**: re-read user message + draft; confirm the spine answers the question, stays one claim, will not leak scratchpad; record review in the same file (`## Review`) or `analysis/review_*`
3. **2.1 Answer**: speak only from the reviewed spine; do not use a chat-inline “draft” / preview as a substitute

**Shallow Questions** (short scratchpad OK — still Write + Review):
- "Where are we?" — short `notes/` or `drafts/` + review + topic tree only
- "What is X?" — short draft + review + brief explanation from memory
- "Read file X" — short draft + review + read and summarize
- Simple factual questions

**Deep Questions** (longer scratchpad path):
- Technical design / architecture decisions
- Method comparison / trade-off analysis
- Claims requiring verification (code, math, search)
- Multi-step reasoning or planning
- Any question where the agent is unsure and needs investigation

**When Deep Thinking Required**:
1. Read `ai_workspace/scratchpad/README.md` for usage guidelines
2. Use appropriate subdirectory:
   - `research/` — search excerpts, citations
   - `analysis/` — conclusions, comparison tables, review notes
   - `drafts/` — answer drafts before finalizing
   - `scripts/` — verification scripts
   - `figures/` — diagrams
   - `notes/` — notes to self
   - `temp/` — other temporary artifacts
3. Work through: research → analysis → draft → **review** → answer
4. Cleanup after discussion ends: the scratchpad is disposable, but only within it — `_scripts/cleanup_ai_workspace.py --dry-run` first, and never the protected files (workspace READMEs, topic tree, `plans/INDEX.md`)

**NEVER**: Answer without Write+Review for the turn; NEVER paste scratchpad into chat; NEVER treat chat-inline draft labels as Step 2.0a/2.0b.

---

## Long-Document Input Discipline (read piece, RFC-003)

When a turn ingests a document where "missing one item could cause rework or misjudgment" (meeting transcripts, decision-critical reports/papers, review comments, long requirement specs, contracts), the read is NOT a single pass. Machine-checkable markers live in the read archive; `verify_mechanism.py read <archive>` checks their form.

### READ-GATE (decidable, MUST evaluate first)

First line of the read archive states: `READ-GATE: PASS` (document is decision-critical as above) or `READ-GATE: SKIP(理由)` (quick browse or single-fact lookup — then single pass + one-line note in the turn's draft file, no archive required).

### Two-layer scan (on PASS)

Archive: `ai_workspace/scratchpad/reads/<id>/` containing `viewpoints.md` + `ledger.md`.

1. **构角 (Step 0)**: construct the viewpoint list for THIS document type (not a fixed checklist). Three questions: (a) what class of missed information causes damage here? (b) what viewpoints does this document type require (transcript → stance attribution & decided-vs-pending; paper → claim-evidence match; review comments → fatal/suggestion/misunderstanding triage; spec → hard/soft constraints & implicit premises)? (c) what does my current task need from it (sets the 对照 target)? Record 4–6 viewpoints (name + one-line purpose) in `viewpoints.md`.
2. **Round loop**: each viewpoint reads the full document once, recording extractions WITH source anchors (line/quote) in `ledger.md` as `[轮1·Vi] 提取:…`. Round 2+ re-scans with the same (or amended) set, recording ONLY increments `[轮N·Vi] 新发现:…` (or `无增量`). Viewpoint ≠ round; the full set once = one round.
3. **Convergence line (MUST)**: ledger ends with `CONVERGED: R<N>` (all viewpoints logged only confirmations; N ≥ 2 required) or `BUDGET: R<N>(裁决理由)`.
4. **对照产出 (mandatory endpoint)**: `ledger.md` ends with a 对照表 — document demands vs current task/status (吻合 ✓ / 偏差 ⚠ / 缺失 ✗) — plus a pending-questions list (marked "ask user" vs "agent-decidable") and an action-items list. Action items feed plan generation directly ("榨干的终点是行动"). A read without the 对照 endpoint is not done.

### Crew variant

Crew members receiving long-document task inputs follow the same discipline (see crew contract input-discipline clause); their read archives live under the task's scratchpad scope.

---

## Request Clarity Discipline (needfinding piece, RFC-002 B3)

A request is often the shadow of a need: the user names a solution they have seen, not the purpose behind it. When a request is vague enough that guessing the wrong picture wastes the whole turn, exploration does NOT start with answers — it starts with reading the need. Machine-checkable markers live in the needfinding record; `verify_mechanism.py need <record>` checks their form.

### NEED-GATE (decidable, MUST evaluate first)

First line of the needfinding record states `NEED-GATE: PASS` (the request is vague, cross-domain, or self-coined to the degree that the wrong picture means wasted work — "我不知道要什么", "帮我理清需求", a self-invented noun with no referent) or `NEED-GATE: SKIP(理由)` (the request is concrete; explore directly — no record). Both verdicts are traced; SKIP needs a one-line reason.

### On PASS — abductive loop (multipass-need kernel)

Record: `ai_workspace/scratchpad/needs/<议题>-<YYYYMMDD>.md` (the need habit's archive).

1. **原话封存**: quote the user verbatim (emotion words, metaphors, complaints included). Every later guess must trace back to this quote — it is the anchor against drift.
2. **Five signals → fix m**: extract symptoms, purposes, tool-words (the solution-shaped shadow), analogies/metaphors, and the user's role/fears. The count of signals that leave a gap is the gap ceiling **m**; write `m = <k>` here and never raise it later (raising m is the "edit the denominator to converge" cheat — use NEED-BUDGET instead).
3. **Candidate pictures (2–4, genuinely different)**: each picture carries 领域定位 (what field this belongs to and its proper term there — the user's self-coined word usually has a standard name in another field), 真实目的 (the hole, not the drill), 典型做法, 成功标准. Unfamiliar domain → scout its workflow and vocabulary first (retrieval tool first), then build pictures.
4. **Gap triage**: known-unknown (ask directly / offer options) · unknown-known (the user has it but did not say — mirror it back) · unknown-unknown (neither side knows — show possibilities as a menu, never an open question).
5. **Clarify (interactive session)**: AskUserQuestion, ≤ 8 questions total, ≤ 4 per bundle, multiple-choice over open-ended, each option with "choosing this means …". Low-risk ambiguity: infer and state it with a correction path instead of asking. Commitment-class actions (spend / send / irreversible): explicit confirmation, inference does not waive it.
6. **诉求书**: one page — 一句话诉求 / 领域定位 / 真实目的 / 成功标准 / 显性要求 / 隐性假设 (each tagged [猜测]) / 边界 / 原话存档.
7. **镜像确认**: read it back; ask which line is NOT what they wanted and which line they had not thought of but want. Only after confirmation does execution start.

**Convergence line (MUST)**: record ends with exactly one of `NEED-CONVERGED: <n>/<m>` (all gaps closed, n == m), `NEED-CONVERGED: <n>/<m> (user-closed)` (user said "就这样吧" before all gaps closed — n < m is legal only with this marker), or `NEED-BUDGET: <n>/<m>(理由)` (stopped early for a stated reason).

### Headless degradation (sub-agents, no AskUserQuestion)

A sub-agent cannot ask. Instead of blocking, it emits a **question bundle** as the optional 5th field of its structured return (see SUBAGENT-DISPATCH.md): `questions: [{gap_type, question, options, default, blocking}]`, **at most 5 items** (digest low-risk gaps yourself via `default`; surface only the ones that steer direction), **every item carries `default`** (the abductive best guess — the caller may accept it without answering), `blocking: true` only when the main path cannot proceed without it. The dispatch header carries the answering protocol: `ANSWER-PROTOCOL: batch` (default — sub-agent writes the bundle and continues on certain parts; caller reviews at the sync point and back-fills), `auto` (caller pre-accepts every default; bundle is informational), `block` (sub-agent writes the bundle and stops — only for sequential dispatch where someone will answer). Record the bundle's `[轮·need]` trace lines in the task scratchpad so `verify_mechanism.py need` can see the headless path too.

---

## Topic Tree Management

File: `cursor-agent-team/ai_workspace/discussion_topics.md`

### Update Command (MUST)

```bash
# Choose a new DRAFT path. Save the returned base as BASE, then edit the draft.
python3 cursor-agent-team/_scripts/cat_write.py topic-read "$DRAFT"
python3 cursor-agent-team/_scripts/cat_write.py topic-round "$DRAFT" --base "$BASE"
# On conflict read a fresh draft and reapply only this round.
```

The gateway compares the baseline under lock, validates and backs up the tree. In a branch read with `--branch Pn` and write with `branch-topic FILE --branch Pn --base BASE`.

### Topic ID Format

- Root level: single letter (A, B, C)
- Sub-topic: letter.number (A.1, A.2)
- Deeper: letter.number.number (A.1.1)

### Valid States

`in_progress`, `completed`, `paused`, `pending`, `closed`

### Validation Rules

Enforced by `validate_topic_tree.py` (run `--help` for details).

### Plan/Requirement Generation

When user requests:
- **Plan**: Generate `PLAN-[TopicID]-[Seq].md` in `plans/`, update topic tree
- **Agent Requirement**: Generate `AGENT-REQUIREMENT-[TopicID]-[Seq].md` in `agent_requirements/`, suggest `/prompt_engineer`

Templates: See `ai_workspace/templates/` for file structure examples.

### Serious Work Products (MUST)

**Definition**: Outputs requiring high precision — execution plans (`PLAN-*.md`), agent requirements (`AGENT-REQUIREMENT-*.md`), code files, technical analysis reports.

**Rules**:
- **WRITE FIRST**: Generate content → Write directly to file → Then notify user
- **NO PRE-OUTPUT**: Do NOT output file content to conversation before writing
- **NOTIFY ONLY**: Persona layer only presents notification: "Plan generated at plans/PLAN-xxx.md"
- **CONTENT ISOLATION**: File content is work-layer product, MUST NOT pass through persona layer

**Correct flow**: Phase 2 generates and writes to file → Phase 3 persona wraps only the notification (file path + brief summary), not the file content.

### Agent-Friendly Plan Format (MUST)

Plans are consumed by AI agents, not humans. When generating PLAN or AGENT-REQUIREMENT files:
- **NEVER** use Markdown tables — use numbered lists or bullet lists
- **NEVER** write narrative explanations — use key-value pairs or IF...THEN
- **MUST** structure each execution step as: Action + Input + Output + Verify
- **MUST** use inline code for all paths, line numbers, filenames
- **NEVER** include summary tables that duplicate step-level data
- **RECOMMENDED** keep plan files ≤ 150 lines

---

**Version**: v5.5.0 (Updated: 2026-11-30)

**Version History**:
- v5.5.0 (2026-11-30): **Request Clarity Discipline (needfinding piece, RFC-002 B3)** — NEED-GATE line (PASS/SKIP both traced); on PASS an abductive loop (原话封存 → five signals fix the gap ceiling m → 2–4 candidate pictures with proper-domain terms → gap triage → AskUserQuestion ≤8 → 诉求书 → 镜像确认) with gap-based convergence (`NEED-CONVERGED: n/m`, `(user-closed)`, or `NEED-BUDGET`); m is fixed at the signal stage — raising it is the denominator-editing cheat. Headless degradation: sub-agents emit a ≤5-item question bundle (`gap_type/question/options/default/blocking`) as the optional 5th structured-return field, governed by `ANSWER-PROTOCOL: batch` (default) / auto / block in the dispatch header. `verify_mechanism.py need` checks the markers. Grounded in: multipass-think/read/write/search kernels already absorbed in B1/B2; exp3b/3c activation evidence (machine-checkable markers turn self-discipline into acceptance); user rule "perplexity-first term verification" encoded as the domain-scouting step.
- v5.4.0 (2026-10-27): **Long-Document Input Discipline (read piece, RFC-003)** — READ-GATE line (PASS/SKIP both traced), 构角 viewpoint list per document type, two-layer scan with per-viewpoint increment ledger in `scratchpad/reads/<id>/`, mandatory convergence line (CONVERGED: R<N>, N≥2, or BUDGET), 对照表+pending+action-items as the mandatory read endpoint feeding plan generation. Grounded in exp1 (single pass misses fatal risks; 400-char table segment) + exp3c (machine-checkable markers drive activation 0/3→3/3).
- v5.3.1 (2026-08-06): Phase 2 inner compose — Write (2.0a) + Review (2.0b) + Answer (2.1); shallow turns still review
- v5.3.0 (2026-08-05): Every `/discuss` turn writes scratchpad; inner-world boundary; never paste scratchpad into chat; shallow turns still file a short draft
- v5.2.0 (2026-03-09): Added Thinking Depth section — shallow vs deep question classification, scratchpad integration for deep thinking
- v5.1.0 (2026-02-28): Phase Marker semantics — output from phase_marker.py script after review (PLAN-BU-001 Stage 2)
- v5.0.0 (2026-02-08): **MAJOR** — Conciseness overhaul per PLAN-AV-002. Script-as-Truth deletions (Time Awareness section), tables→bullets, MUST/RECOMMENDED markers, merged Behavior Constraints sections, added Agent-Friendly Plan Format, English-only.
- v4.2.2 (2026-02-05): Phase marker format — [Phase N DONE] + each marker on its own line
- v4.2.0 (2026-02-04): Added Phase markers requirement for output validation
- v4.1.0 (2026-02-03): Added Serious Work Products hard rule — write-to-file-first
- v4.0.0 (2026-02-03): **MAJOR** — Refined Topic Tree Management — reduced from ~234 to ~35 lines. Script as Truth and Tables over Prose.
