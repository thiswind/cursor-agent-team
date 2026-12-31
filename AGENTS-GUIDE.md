# AGENTS-GUIDE.md — Quick Guide for Frontier-Model Agents

> **Who this is for**: frontier models working in a host project that has CAT installed. CAT does not raise what you can do. It is the working discipline that makes the work come out right — good habits for strong models.
>
> **Delegation posture** (owner's ruling, 2026-12-01): the owner decides *why* and *what*; you decide *how*. Treat every request as a strategy handed to a tactician — the route, the order of operations, the tooling and the verification are yours to choose and defend. Ask only when the strategy itself is ambiguous (the `need` habit), never for permission on tactics — unless the owner of this repo has said otherwise. **How a repo owner overrides**: one line in the host root `AGENTS.md` (or the host's instruction file) such as "CAT: ask before each step" or "CAT: tactics need my approval" — the always-on router and this guide both defer to it; no code change.
>
> **Companion doc**: `SUBAGENT-DISPATCH.md` — how an orchestrator dispatches mid-tier sub-agents wearing CAT personas.
>
> **Official support note**: reading persona files directly and following their behavioral mode — without slash-command injection — is an officially supported usage path (since v0.20.0).
>
> **Skills note** (v0.32.0 / v0.33.0): if your host surfaces skills (`.claude/skills/`, `.trae/skills/`, `.workbuddy/skills/`, or equivalent), CAT ships as `SKILL.md` packages — the `cursor-agent-team` master router, six masks, and **six habits** (`need` `read` `search` `think` `write` `verify`). The habits are **loaded by default**: nobody has to say "use multipass" or "use needfinding". Evaluate each gate yourself; **SKIP is the normal verdict** — each skill's first paragraph carries its threshold. The Trae CN layer (`install.py`, whose default is Trae CN and dispatches to `install_trae_cn.py`) carries five more, the operation skills (`writes` `closing` `doctor` `dispatch` `parallel`); the Claude Code installer ships the router, the masks, the habits and `parallel` (v2.7.0 — both layers carry it) without the other four; the WorkBuddy installer (v2.6.0) ships all 18 as skills under `.workbuddy/skills/` — it has no rules or command files, so a mask is the skill of the same name.

## 0. The six habits (loaded by default — what fires when)

| Skill | Fires when | Gate line | Ends with |
|---|---|---|---|
| `cursor-agent-team-need` | the request is vague enough that guessing the wrong picture wastes the turn | `NEED-GATE` | `NEED-CONVERGED: n/m` |
| `cursor-agent-team-read` | a spec, contract, reviewed draft or long plan steers the work and one missed line means rework | `READ-GATE` | `CONVERGED: R<n>` + 对照 |
| `cursor-agent-team-search` | the plan rests on APIs, versions, library behaviour or literature claims | `SEARCH-GATE` | `CONVERGED: R<n>` + 对照 |
| `cursor-agent-team-think` | a decision is irreversible or contested; the user says 全面思考 / 帮我拿主意 | `THINK-GATE` | `CONVERGED: R<n>` · verdict (≥2 roles per round, empty round) |
| `cursor-agent-team-write` | prose that matters (≥ 1 paragraph a reader will judge) | `WRITE-GATE` | `CONVERGED: R<n>` + 对照 |
| `cursor-agent-team-verify` | before you call something **done** — not before you send a message | `VERIFY-GATE` | release report (empty round after the last fix, residual risks, three-state verdict) |

Every ledger is checked by `python3 cursor-agent-team/_scripts/verify_mechanism.py <piece> <archive>`. The gate line is how you make the skip a *decision* rather than a drift. Running the suite for its own sake is ceremony — the owner rejects it explicitly.

## 1. Persona Map

Six masks, each = one generated command file + one persistent rules file. Masks **organise** the work; the habits **qualify** it — the two are orthogonal. Definitions live in the CAT copy inside the host project (path below shows the submodule layout; if installed differently, adjust the prefix):

| Mask | Role | Phases | Command def | Rules file | Core duty |
|------|------|--------|-------------|------------|-----------|
| `discuss` | Discussion Partner | 4 | `cursor-agent-team/_cursor/commands/discuss.md` | `_cursor/rules/discussion_assistant.mdc` | Explore, suggest, plan — never execute; recommend `/crew` when operations are needed |
| `crew` | Crew Member | 4 | `cursor-agent-team/_cursor/commands/crew.md` | `_cursor/rules/crew_assistant.mdc` | Execute a PLAN step-by-step as specification; auto-search on errors (max 3/step, logged); no deviation without approval |
| `workflow` | Workflow Executor | 4 | `cursor-agent-team/_cursor/commands/workflow.md` | `_cursor/rules/workflow_assistant.mdc` | Supervised parallel execution of `Executor: workflow` plans via cross-platform sub-agents; read-only subtasks by default, write-heavy work routes to `/crew`; behavior layer follows `SUBAGENT-DISPATCH.md` |
| `prompt_engineer` | Prompt Engineer | 5 | `cursor-agent-team/_cursor/commands/prompt_engineer.md` | `_cursor/rules/prompt_engineer_assistant.mdc` | Iterate LangGPT-format prompt templates with the user; strict file naming |
| `spec_translator` | Spec-Kit Translator | 5 | `cursor-agent-team/_cursor/commands/spec_translator.md` | `_cursor/rules/spec_translator_assistant.mdc` | Fully automatic PLAN → spec-kit docs conversion; zero interaction |
| `writer` | Writer (Crew + prose loop) | 4 | `cursor-agent-team/_cursor/commands/writer.md` | `crew_assistant.mdc` + `writer_assistant.mdc` (both load) | Draft → Review → Final prose loop; academic tiers; CCF-A/B/C-only citations |

**When to self-adopt which mask** (frontier-agent usage):

- Incoming request is a **question / "what should we do"** → `discuss` behavior (answer, don't touch project files; workspace notes OK)
- Incoming request is **"do it"** with an agreed plan → `crew` behavior (plan-as-spec fidelity, phase ledger, wrap-up bookkeeping)
- Large fan-out of read-only recon / batch audit / multi-branch comparison → `workflow` behavior (sub-agent dispatch per `SUBAGENT-DISPATCH.md`; write-heavy work → `/crew`)
- Long prose deliverable → `writer` behavior (compose loop + anti-AI-slop constraints)
- Prompt/role engineering task → `prompt_engineer` behavior
- PLAN → spec-kit conversion → `spec_translator` behavior

**Legacy persona rules** (optional, pre-v0.32 "discipline layer"; not habits): `history_context_handler.mdc` (strip persona styling from history; keep technical facts), `gleaning.mdc` (post-work inspiration cards), `tts_speech_rules.mdc` (speak only on explicit request), `social_media_policy.mdc` (rules override persona on public networks), plus optional `persona_input_layer.mdc` / `persona_output_layer.mdc` / `wandering.mdc` / `persona_definition.mdc`. The six habits in §0 are the actual discipline layer; these are persona-era rules kept for compatibility.

**Key hard rules common to all masks**:

1. Workspace writes go under `cursor-agent-team/ai_workspace/` — never scatter temp files elsewhere.
2. The topic tree (`ai_workspace/discussion_topics.md`) is modified **only** via `validate_topic_tree.py update` — never by hand.
3. Serious work products are written to files first, then summarized in chat (path pointers, not dumps).
4. Phase markers (`[Phase N DONE]`) and the response self-verification loop are machine-checked contracts — honor them in long-form responses.

## 2. Scripts Reference

All scripts live under `cursor-agent-team/_scripts/` (stdlib-only unless noted; run with the host's Python ≥3.10).

### Generation & verification spine

| Script | Purpose | Invoke | Side effects |
|--------|---------|--------|--------------|
| `build_commands.py` | Regenerate all platform command artifacts from `commands.yaml` (single source) | `python3 _scripts/build_commands.py`; `--check` (CI drift gate) | Writes `_cursor/ _claude/ _trae_cn/` artifacts; `--check` read-only. **Needs PyYAML** |
| `verify_response.py` | Verify a saved response contains all phase markers, in order, unique | `--phases N --file response.md` / `--stdin` / `--json` | Read-only; imports `build_marker` from `phase_marker.py` |
| `phase_marker.py` | Emit canonical `[Phase N DONE]` line | `python3 phase_marker.py <N> true` | Read-only stdout |
| `build_workbuddy.py` (v2.6.0) | Regenerate `_workbuddy/skills/` from the host-agnostic `_skills/` (18 skills) | `python3 _scripts/build_workbuddy.py`; `--check` (CI drift gate) | Writes `_workbuddy/` artifacts; `--check` read-only. **Needs PyYAML** |

### Workspace state guardians

| Script | Purpose | Invoke | Side effects |
|--------|---------|--------|--------------|
| `validate_topic_tree.py` | R1–R4 rules + one-step update + auto-archive | `validate --old A --new B`; `update --stdin` (+`--dry-run`) | `update` writes topic tree + temp backup; auto-archives retired topics |
| `update_plan_status.py` | PLAN status/INDEX bookkeeping | `update_plan_status.py PLAN-B-001 --status completed` | Writes plan file + INDEX.md |
| `generate_ai_workspace.py` | Install-time workspace scaffolding | (no flags) / `--force` (dangerous) | Writes `ai_workspace/` — non-destructive by default (READMEs/templates refreshed, user history preserved) |
| `cleanup_ai_workspace.py` | Safe deletion inside workspace | `--pattern x --older-than 7` + `--dry-run` | Deletes (protected list enforced); **logs to `temp/cleanup.log` even in dry-run** |
| `cleanup_topic_tree_temp.py` | Whitelist cleanup of validation temps | (no flags) / `--dry-run` | Deletes whitelisted temp files only |
| `cat_write.py` | The single write gateway (notes, topic round, plan status, branch topic file, board message) | `cat_write.py notes --append f.md "msg"`; `topic-round FILE`; `branch-topic FILE --branch P2`; `board-post` / `board-reply` | flock-serialized, validated, atomic, journaled under `temp/` |
| `cat_parallel.py` (v2.7.0) | Parallel sessions: one worktree per session | `start --name <n>`; `status`; `merge`; `sync`; `board post\|reply\|unread`; `adopt`; `close` | `start` commits the registry and adds a worktree under `.cat/worktrees/`; `merge` fast-forwards the base only after validation; `close` removes a worktree only when nothing of yours is left in it |

### Boot & persona

| Script | Purpose | Invoke | Side effects |
|--------|---------|--------|--------------|
| `preflight_check.py` | Session bootstrap status (<10 lines) | (no flags) | Read-only |
| `persona_output.py` | Persona styling at output stage | (prompt format) / `--check` / `--json` | Read-only; PyYAML optional (degrades gracefully) |
| `role_identity/*.py` | Role declaration lines | `python3 role_identity/crew.py` | Read-only stdout |
| `tts_speak.py` | macOS `say` wrapper | `tts_speak.py "text"` / `--check` | Audio; writes capability cache |
| `ai_workspace/inspiration_capital/scripts/`: `create_card.py` / `draw_cards.py` (the one set that lives outside `_scripts/`) | Scatter-card bank | `python3 ai_workspace/inspiration_capital/scripts/create_card.py --source X --trigger Y`; `.../draw_cards.py --count 3` | create writes card file; draw read-only |

## 3. ai_workspace Usage

The workspace is CAT's core architectural bet: agent cognition externalized to disk (scratchpad reasoning, external memory beyond the context window, staged generation). Treat it as your working memory, not a log dumping ground.

### Directory semantics

| Path (under `ai_workspace/`) | What it is | Discipline |
|------------------------------|------------|------------|
| `discussion_topics.md` | Timeline SSOT (topic tree) | Append-only; changes only via `validate_topic_tree.py`; R1: topic IDs never deleted |
| `plans/` (`PLAN-*.md` + INDEX.md) | Unexecuted schemes, ledger-style | Append-only; status via `update_plan_status.py` |
| `scratchpad/` | Working memory: ledgers, drafts, session notes (`notes/` `analysis/` `scripts/` `temp/` `drafts/` subdirs are scaffolded; the six habits add `needs/` `reads/` `searches/` `thinks/` `writes/` `verify/` and the masks may add `figures/` `research/` — created on first use) | Tracked and committed with the work (v2.7.0); `scratchpad/temp/` is the one part left out. Process never leaks into chat |
| `notes/` | Deep notes `note_*.md`, closing log, handoff snapshots | Tracked (v2.7.0). The top-level `notes/` is legacy; canonical notes live in `scratchpad/notes/` — prefer the scratchpad location |
| `branches/<Pn>/` | One directory per parallel session: `topic.md` (same format and validator as the main tree, IDs prefixed `P2.`), its `notes/` and `scratchpad/`, `summary.md`; `branches/INDEX.md` is the registry | Written by that branch only; `INDEX.md` only by `cat_parallel.py` (§6) |
| `board/` | Shared message board of parallel sessions: one file per message, a reply is a file that refs another | Only through `cat_write.py board-post` / `board-reply`; it moves by merge, it is not instant |
| `inspiration_capital/cards/` | Scatter-card creativity bank | Flat, no categories, append-only |
| `sessions dirs` (`crew/` `prompt_engineer/` `spec_translator/`) | Per-mask session snapshots | Ephemeral; 7-day retention |
| `topic_archives/` | Retired topics (auto-archived by validator) | Write-once |
| `temp/` | Validation temps, cleanup log | Disposable |

### Write discipline

- **notes vs plans split**: notes = technical facts that happened; plans = schemes not yet executed. Same event can produce both, in different voices.
- **Topic tree edits**: always `validate_topic_tree.py update --stdin`; `--old` for preservation checks should come from `git show HEAD:<path>`, never /dev/null.
- **Agent memory is committed (v2.7.0)**: `ai_workspace/` is a form of agent memory. The conversation log is long, unstructured and low in value; notes and drafts are the distilled part. A session is expected to save what matters to disk here instead of keeping it in the conversation, and the repository carries it to the next session. So notes, the whole `scratchpad/` (ledgers and drafts), `plans/`, the session records, `branches/**` and `board/` are tracked by default; only runtime artefacts stay out (`temp/`, `scratchpad/temp/`, `*.bak`, `*.log`, caches) and the user's scatter cards. The rules are in the nested `.gitignore`, with a commented line for each zone a host may want untracked.
- **Tracked is not committed**: nothing under `ai_workspace/` is added to a commit by CAT on its own. A session commits its memory with its work; `commit_workspace.py` takes explicit paths and asserts per path that the file is tracked. On a host that predates v2.7.0 the notes and drafts already on disk become addable after the upgrade — `cat_doctor.py` and every installer count them, and the host agent decides which to commit.
- **The nested `.gitignore` is the authority**: a host's ROOT `.gitignore` cannot un-ignore what the nested file excludes, and it cannot override it; to change a zone, edit the nested file (the commented lines show how).

### Known pitfalls (machine-verified)

- **LS-type tools can drop content on large directories** — cross-check with `ls -l -t` / `tree` before concluding a dir is empty.
- **R2 (ellipsis check) matches 略 only when standalone or in an omission phrase** (此处略/下略/从略/略去/后略...). Ordinary words containing the character (策略/战略/忽略/简略) pass since the 2026-11-30 kanban harvest; earlier builds false-positived on them.
- **Dry-run still logs**: both cleanup scripts append to `temp/cleanup.log` even with `--dry-run`.
- **Protected files** (never delete): workspace READMEs, topic tree, plans/INDEX.md — enforced by `cleanup_ai_workspace.py`.

## 4. Session Handoff Pattern

Cross-session state survives via disk, not memory. The handoff contract has two halves:

> **Notice to host agents — v0.30.0 upgrade (2026-11-30).** Your project has NOT been broken into and you have done nothing wrong. The owner authorised a fleet upgrade; the workshop session rsynced the product tree in `cursor-agent-team/` to v0.30.0. Your `ai_workspace/` (topic tree, notes, plans) was not touched. **You do not need to do anything now** — no reinstall, no migration, no change to your flow; keep following the cold-start checklist. What changed: crew's pre-execution search now starts with a `SEARCH-GATE` line; discuss gains a `NEED-GATE` for vague requests; `verify_mechanism.py` gained `search`/`need` subcommands and fixed four lenient-checker leaks (they only affected how strictly an archive is validated — never your data); `dispatch_header.py` gained `--answer-protocol`. All existing scripts stay backward compatible. Full list: `CHANGELOG.md` → `[0.30.0]`. If you also see v0.29.1 in your git log from the same afternoon: same owner-authorised fleet round (R2 validator fix), same "nothing to do" applies.

### State SSOT (v2, since 2026-08-31 — the project-root HANDOFF.md is retired)

State lives in `cursor-agent-team/ai_workspace/`: topic tree (timeline) + `notes/` (deep snapshots) + `plans/`, and since v2.7.0 the branch registry `branches/INDEX.md` and the board `board/` when parallel sessions are in use. Project-root `AGENTS.md` is routing only, zero state. Legacy HANDOFF.md files, if found, are migrated per the `cat-handoff` skill's §6 procedure (a separate skill that is not shipped with CAT; without it, copy the file's still-valid content into a note under `ai_workspace/scratchpad/notes/` and leave the file in place).

### Closing protocol (end of every significant session)

One command (v0.24.0) — `closing_protocol.py` orchestrates the six steps,
skipping absent arguments and stopping at the first failure with a recovery
hint:

```bash
python3 _scripts/closing_protocol.py \
    --tree-file /tmp/tree_round.md \      # 1 topic-tree round (validator-gated)
    --verify-file "$RESP" \               # 2 response self-verify (with --stamp)
    --note "did X" \                      # 3 closing note (via cat_write gateway)
    --snapshot-title "Y wrap-up" \        # 4 handoff snapshot note (create-only)
    --commit-msg "chore: session close"    # 5 commit_workspace.py
                                           # 6 round audit (--audit-since, warning only)
```

The six steps behind it: topic tree append (via validator) → verify → deep
notes if new stack/pitfall → handoff snapshot (a dated note; the project-root
HANDOFF.md file itself is legacy since the 2026-08-31 all-hosts migration —
state SSOT is the topic tree + notes/) → commit (the sync point).

**Writes to shared state go through the gateway** (v0.24.0): notes appends,
topic-tree rounds, plan checkbox flips, INDEX rebuilds — all via
`cat_write.py` (flock-serialized, validated, atomic, journaled). Do not
Write/Edit state files directly.

**Parallel sessions** fall in two kinds. Sessions that share the main
checkout: `git log` before acting; append-only edits on shared files (topic
tree via gateway); claim files in notes/ for long tasks (`new_scaffold.py
new-session`); commit = sync point. Sessions that each get a worktree of
their own (§6): write your own branch directory and the board, `merge` at
the end of a step, `sync` before the next one.

**In a branch worktree, the closing step has one more question**: are there
commits that the base does not have yet? `cat_parallel.py close` refuses
while there are (§6).

## 5. Deployment Topologies & Cold-Start Self-Check

> Harvested from the host-agent community ledger (2026-09, FR-0012/0013/0015/0017). These are field-proven deployment practices, not requirements — adopt what matches your host's shape.

### 5.1 The two deployment shapes

| Shape | What it looks like | Watch out for |
|---|---|---|
| **Plain directory** (default) | `cursor-agent-team/` is a normal tracked dir of the host repo | Since v2.7.0 the nested `.gitignore` tracks the agent memory by default (`discussion_topics.md`, `plans/**`, `notes/`, `scratchpad/`, the session records, the READMEs) and excludes only the runtime zones (`temp/`, `sessions/`, `scratchpad/temp/`, `*.bak`, `*.log`) and the scatter cards — a plain `git add` picks the state layer up. Commit through `_scripts/commit_workspace.py`, which asserts per path that the state files are tracked; use `git add -f` only for a file deliberately kept inside an excluded zone. Parallel sessions (§6) need this shape |
| **Git submodule** | `cursor-agent-team` is a gitlink (mode 160000) pinned to an upstream tag | **The state layer lives in the host's tree; the submodule's own repo never receives host state** (FR-0017). Since v0.24 the nested whitelist `.gitignore` lets the tracked state files enter the host repo with a plain `git add`; commit host-side through `_scripts/commit_workspace.py`, and check with `cat_doctor.py` that the state files are tracked. A host's ROOT `.gitignore` can still exclude them — that overrides the nested file |

### 5.2 Cold-start self-check (one command, v0.24.0)

```bash
python3 cursor-agent-team/_scripts/cat_doctor.py
```

Runs all five checks (form / version / ignore policy / layout / install
layer) and prints
one verdict; `--fleet ROOT...` audits several hosts, `--json` for scripts.
Two lines are information, not checks: the ignore line ends with how many
note and scratchpad files on disk are not tracked yet (they are memory
since v2.7.0; nothing is committed by itself), and the `parallel` line says
whether this is a branch worktree (§6) and how many are open.
It subsumes the manual two-command check this section used to teach (VERSION
+ `git ls-files`). `cat_doctor.py` recognises two shapes, plain directory
and git submodule. A `cursor-agent-team/` directory that is neither — a nested
`.git` with no gitlink, a `.gitmodules` entry with no gitlink, a gitlink
whose checkout is missing — is reported as `form=unknown` with the concrete
mismatch stated, and is a critical item.

### 5.3 Field-proven host practices (from the ledger)

- **Root-level `notes/` counterexample, corrected** (FR-0012, direction fixed in v0.24.0 per DESIGN-DEPLOYDOC-003 §2.1): the ledger host deliberately kept a root-level `notes/` as a **positive pattern** — a git-tracked scratch layer adjacent to (not inside) the submodule, immune to submodule pointer resets, caught by no nested .gitignore. The earlier v0.23.0 text mis-filed it as an anti-pattern. If you adopt it: root `notes/` is host-owned state, NOT the CAT state layer — CAT notes still live under `ai_workspace/notes/`; never let cleanup scripts touch the root one, and teach cold-start readers both paths.
- **Desktop routing AGENTS.md for multi-project desks** (FR-0013): when one AGENTS.md routes several CAT hosts (e.g. a Desktop-level router), keep the router thin — one cold-start pointer per host project, zero state in the router itself; each host keeps its own tree. Three weeks field-tested.
- **Public mirror exclusion triple** (FR-0015): when the host repo is mirrored to a public remote, exclude ① `ai_workspace/` (state and agent memory), ② `notes/` (may quote private material), ③ `_scripts/` local tooling — via an explicit mirror exclude list + a graded scan (exact-path match, then basename match, then content keyword) + a reverse check that the mirror 404s for those paths. Field-proven; run the triple after every mirror sync. Since v2.7.0 notes and drafts are tracked, so they are in the repository the mirror would copy: the exclusion is what keeps them out.

### 5.4 Upgrade SOP (v0.23.0+)

1. `cd <host>/cursor-agent-team && git fetch --tags && git log --oneline HEAD..v0.24.0` — read what changed (CHANGELOG first); plain-dir hosts without a git checkout: compare VERSION files
2. Re-run the cold-start self-check (§5.2) — confirm the shape is intact before touching anything
3. Update the copy: plain-dir hosts re-run the installer (idempotent, never deletes `ai_workspace/`; v0.24.0+ warns before overwriting locally-edited owned files); submodule hosts `git checkout v0.24.0` in the submodule and bump the pointer
4. Re-run `python3 _scripts/build_commands.py --check` (if harness artifacts live in the host) and the test suite once
5. Append a topic-tree round noting the version bump (validator), and commit with `commit_workspace.py` (state files are tracked by default under the v0.24 whitelist; `add -f` only for a file inside an excluded zone)
6. If the host's tree predates the FR-0011 template skeleton, backfill missing structure in the same round — don't defer

## 6. Parallel Sessions (optional, v2.7.0)

Parallel is an **optional mode**. One session keeps working in the main
checkout and nothing changes for it. When work is to be split, the main
session gives each parallel session a git worktree of its own:

```bash
python3 cursor-agent-team/_scripts/cat_parallel.py start --name <name>   # main checkout
# inside the new worktree (.cat/worktrees/<Pn>-<name>/):
python3 cursor-agent-team/_scripts/cat_parallel.py sync                  # before a step
python3 cursor-agent-team/_scripts/cat_parallel.py merge                 # after a step
python3 cursor-agent-team/_scripts/cat_parallel.py close                 # at the end
```

Each branch gets a number (`P2`, `P3`, the main line being `P1`) and its own
directory `ai_workspace/branches/<Pn>/`: a `topic.md` in the main tree's
format (every ID carries the prefix — `P2`, `P2.1`; written through
`cat_write.py branch-topic`), its notes and scratchpad, and a short
`summary.md` for the sessions that come after. The shared message board is
`ai_workspace/board/`: one file per message, a reply is a file that refs
another (`cat_parallel.py board post` / `board reply`). Everything is
tracked and moves by merge.

**Who writes what.** A branch writes its own directory and the board. The
main topic tree and the registry `branches/INDEX.md` are written by the main
session only; a branch that needs a main-line change asks on the board.

**Where your memory goes.** Write notes, drafts and ledgers under
`ai_workspace/branches/<Pn>/` — the relative path the skill names, with
`branches/<Pn>/` in front. The shared `ai_workspace/notes/` and
`scratchpad/` in your worktree hold the main line's files: read them, never
change them. If you write a new file to a shared path by habit, the next
`merge`, `sync` or `status` moves it into the branch directory and tells you
(`adopt` does it on demand); a file you already committed there is moved
and the move committed by the same commands. A main-line file you changed is
refused by `merge` with the reason: save it as a new file of your own.

**Step rhythm.** Finish a step: `git commit`, then `merge` — it validates the
branch (topic file, board format, nothing outside the branch's own paths) and
moves the base to it. `merge` refuses and leaves the base where it was on
uncommitted changes, a failed validation or a conflict; a conflict is left in
the branch worktree for the session to resolve. Before the next step: `sync`.
Several sessions may `start` at once: allocation is locked per repository, so
two of them never take the same number.
`status` lists every branch with ahead/behind, uncommitted files and unread
messages. Every `merge`, `sync`, `status` and the cold start print the unread
board messages.

**Limits.** Messages are not instant: one reaches its readers after the
writer's `merge` and their `sync`. The git submodule form is not supported
(`start` refuses it). Nothing is merged automatically and no other session's
worktree is touched.
`close` removes a worktree only when nothing of yours is left in it: no
uncommitted, untracked or ignored file, no unmerged commit, a `summary.md`
written. It lists what it finds and stops; `--force` is the only way past and
it prints what it is about to discard.

**Two warnings.** Never run `git clean -fdx` in the main checkout while
branches are open: their worktrees live under `.cat/worktrees/` inside it and
would be deleted with everything in them. And plain git works inside a branch
worktree (`git add -A`, `git add <path>`, `git commit -a`, `git stash`);
`git` needs 2.20 or later for the parallel mode.

This is a second way to parallelise beside `SUBAGENT-DISPATCH.md`: there an
orchestrator dispatches sub-agents that share its checkout; here independent
sessions each own a worktree. The two coexist.

- `README.md` — human-facing entry
- `SUBAGENT-DISPATCH.md` — orchestrator→sub-agent dispatch best practice (companion doc)
- `docs/DEPLOYMENT.md` — where CAT lives and how it tracks (§6 there: what `cat_parallel.py start` does to a repository)
- `CODE_WIKI.md`-equivalent architecture docs live in the workshop repo, not the product repo
