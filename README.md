<p align="center">
  <img src="assets/logo-en.png" alt="CAT" width="140">
</p>

<h1 align="center">CAT</h1>

<p align="center">
  <b>You set the campaign. The staff runs it.</b><br>
  A working-discipline layer for strong models. Six habits loaded by default; every ledger is machine-checked.
</p>

<p align="center">
  <img src="assets/banner-v3-en.svg" alt="CAT, a campaign map seen from above: one objective, staff overlays, elements in lanes" width="760">
</p>

<p align="center">
  &nbsp; <b>Trae CN</b> · <b>Cursor</b> · <b>Claude Code</b>&nbsp; | &nbsp; <b>English</b> · <a href="README.zh-CN.md">简体中文</a>
</p>

---

## I. The Commander and the Staff

To understand an agent framework, look at what organization it models.

Most frameworks model a meeting room. One model wears several role masks in turn. A human sits at the head of the table, picks the mask, sets the agenda, and issues tactical instructions step by step. CAT began as one of these. It is now a headquarters.

In a headquarters, you are the commander. You issue a campaign objective and do not prescribe the method. The model is the staff: it plans the campaign, sequences the phases, selects the tools, verifies its own work, and reports in writing. How the work is done is the staff's decision and the staff's responsibility.

US Army doctrine has terms for this split. A **mission order** assigns a mission and communicates the purpose, key tasks and constraints while leaving the method of execution to the subordinate.[<a href="#references">1</a>] The **commander's intent** is the clear and concise expression of the operation's purpose and desired end state that lets subordinates act without further orders, even when the operation does not unfold as planned.[<a href="#references">1</a>] The approach as a whole is **mission command**: the Army's approach to command and control that empowers subordinate decision making and decentralized execution appropriate to the situation.[<a href="#references">1</a>] CAT's delegation posture, in two sentences: the owner decides why and to what end; the staff decides how.

CAT operates at the **operational level**, the level at which campaigns are planned, conducted and sustained. Whether to fight the campaign at all is the strategic level, and it stays with you. The tactical level, meaning the individual actions that carry out the plan, belongs to whoever executes them: the staff itself on a small task, or a detached element on a larger one. The staff's procedures govern how carefully to read, verify, argue and rewrite. They do not govern which file to open next.

The staff does not raise the model's ceiling. A frontier model already reasons, codes, uses tools and remembers the conversation. CAT adds none of that. What a model does not bring is the working discipline that makes work come out right, and that is what CAT installs. The principle holds on both sides of the analogy: an AI can make decisions, but it cannot carry risk and responsibility. The commander does.

That discipline has taken three forms as the models grew. With weak models, CAT 1.0 was a harness: every step prescribed, because an unmanaged agent went wrong. With strong ones, CAT 2.0 took the harness off. A strong model already carried the working habits; the staff judged its own gates and `SKIP` became the normal verdict. Used for a while, that had a cost: a professional who knows the regulations still forgets one mid-task, and a gate left unmentioned looks the same as a gate that was never weighed. CAT 2.5 puts the regulations back on the wall. Nothing is bound. The six habits are still yours to judge, but when the commander asks to see the gates, you read them out.

<p align="center">
  <img src="assets/headquarters-v3-en.svg" alt="CAT headquarters, three tiers: the commander's intent at the top; the staff in the middle with six habit strips (need, read, search, think, write, verify) and a gate-ledger-convergence bar; task-organized elements at the bottom wearing masks (crew, discuss, writer, prompt_engineer, spec_translator, workflow); a common operational picture running down the side that every tier reads and each element annotates in its own lane" width="820">
</p>
<p align="center"><b>Fig. 1.</b> Three tiers of the CAT headquarters and the common operational picture.</p>

---

## II. The Staff's Procedures: Six Habits, Loaded by Default

A staff is assessed by its procedures. CAT ships six.

None of the six is a promise in a prompt. Each has three parts: a **decidable gate** on the first line, a **ledger** while it runs, and a **convergence line** at the end. `verify_mechanism.py` checks all three for every piece. "The agent should think carefully" cannot be checked. `THINK-GATE: PASS`, followed by two rounds in which at least two roles argued, one declared empty round, and `CONVERGED: R3`, can be.

<p align="center"><b>TABLE I</b><br>The six staff procedures</p>

<table>
  <thead>
    <tr><th>Habit</th><th>What it governs</th><th>Gate</th><th>Checked by</th></tr>
  </thead>
  <tbody>
    <tr><td>1</td><td><strong>need</strong> hear the need behind the request</td><td>A request is often the visible edge of a need. When guessing the wrong picture would waste the turn, start by reading the need: verbatim anchor, five signals, candidate pictures, a few questions each with a default.</td><td><code>NEED-GATE</code></td><td><code>NEED-CONVERGED: n/m</code></td></tr>
    <tr><td>2</td><td><strong>read</strong> read decision-critical documents many times</td><td>Specs, contracts, reviewed drafts. Several viewpoints, each read as a round, increments logged per round. When a round adds nothing, stop.</td><td><code>READ-GATE</code></td><td><code>CONVERGED: R<n></code></td></tr>
    <tr><td>3</td><td><strong>search</strong> cross-check facts before relying on them</td><td>When a plan rests on APIs, versions or literature. Keyword viewpoints, two sources or the official anchor, evidence → insight → action.</td><td><code>SEARCH-GATE</code></td><td><code>CONVERGED: R<n></code></td></tr>
    <tr><td>4</td><td><strong>think</strong> argue a decision before taking it</td><td>Proposer, challenger, evidence officer, judge. Facts enter the reason chain only after verification. Rejected options are kept on record.</td><td><code>THINK-GATE</code></td><td><code>CONVERGED: R<n></code> · verdict</td></tr>
    <tr><td>5</td><td><strong>write</strong> rewrite until the edits converge</td><td>Prose that matters. Writing viewpoints, round drafts, a change ledger per round. When the edits reach zero, stop.</td><td><code>WRITE-GATE</code></td><td><code>CONVERGED: R<n></code></td></tr>
    <tr><td>—</td><td><strong>verify</strong> <em>the release gate</em></td><td>This is not a discipline of working but a discipline of letting go. Lens set × rounds; every fix restarts the count; nothing ships until one full round finds nothing to fix.</td><td><code>VERIFY-GATE</code></td><td>three-state verdict</td></tr>
  </tbody>
</table>

Every habit has a **threshold**. need fires only when a wrong picture costs the turn. search only when the plan rests on facts. write only for prose that matters. For a one-line change, all six gates read `SKIP(reason)` and the staff does the work. How far to delegate depends on the competence the situation allows;[<a href="#references">1</a>] the gate line is where the staff writes that degree down. The gates exist so that a skip is a **decision**, not a drift.

Nobody has to say "use multipass" or "use needfinding". Install CAT and the staff has all six. Whether to run one on a given piece of work is the staff's own tactical call, written down as a gate line.

---

## III. Task-Organized Elements: Masks Become the Staff's Instrument

The six role masks of the previous generation (`discuss`, `crew`, `writer`, `prompt_engineer`, `spec_translator`, `workflow`) have not retired; they have changed hands.

They are no longer seats the model occupies in turn. They are **elements the staff detaches**. A mask is the definition of an element: persona file, rules file, output contract. A sub-agent wearing it is that element on the ground.

On a small task the staff executes the tactical action itself, mask or no mask; on a larger one it detaches. **Task-organizing** is the staff's authority to arrange forces for the mission, and the six shipped masks are the basic elements. When a campaign needs a role that does not exist, the staff builds one (`prompt_engineer` is the mask for role engineering), installs it, and detaches a sub-agent wearing it. The staff is not limited to the shipped set.

What a detached element receives, by dispatch contract (`SUBAGENT-DISPATCH.md`):

- **Mask explicit, harness bound to mask.** Persona file path, rules file path, output contract. Not a prose description.
- **Minimal-complete input.** File paths plus a few sentences. Sub-agents start cold by design.
- **Structured return.** Exactly `summary / files_changed / verification / leftovers`. Free-form returns cannot be merged.
- **Headless needfinding.** A sub-agent has no way to ask you. When the task is vague it emits a question bundle (≤5 items, each with a default) and continues on the certain parts.

Before merging, the staff verifies. The `verification` field is a claim; the staff re-runs the key check itself. Two same-type failures in a row and the staff takes the task back. Never a third blind dispatch.

Every mask remains a slash command on all three hosts. If you want to direct one element yourself, `/crew` still works. That is you stepping past the staff for a moment, not a different system.

---

## IV. The Common Operational Picture: One Document Tree, Many Lanes

A detached element starts with an empty context. It cannot inherit the staff's conversation. Forwarding the whole history would defeat the purpose of detaching.

What it can inherit is the document tree, `ai_workspace/`, which holds the topic tree, plans, notes and scratchpad.

This is the staff's **common operational picture**: a single, identical body of information shared by more than one command, which lets every reader plan against the same situation. The staff writes the campaign plan into the tree. Elements read it, work, and write their returns back into the tree. The staff reads the returns and merges. Nothing that must survive the detach lives in anyone's memory.

Today the picture is **read-everywhere, write-in-your-lane** by convention:

- Element work stages under `ai_workspace/scratchpad/<subtask>/` and is promoted by the staff after acceptance. Elements never write `plans/` or the topic tree directly.
- No two parallel elements own write access to the same file.
- During a parallel run the topic tree is staff-write-only.
- Every state write passes one door (`cat_write.py`): flock, atomic landing, JSONL journal.

Orders and reports are files, not messages. The staff's plans and dispatch headers serve as an **operation order** (OPORD, which directs execution and states tasks and coordinating instructions). Elements' structured returns and closing notes serve as a **situation report** (SITREP, which conveys status).

---

## V. What Is Implemented, and What the Staff Is Still Building

**Implemented, in the field (through CAT v2.5.0):**

- **The regulations on the wall** (v2.5.0). On the commander's word, all six gates are read out in writing before any tool is called, each `PASS` or `SKIP(reason)`. See Section VII.
- Six habit skills with full method text and machine-checked ledgers. `verify_mechanism.py` validates all six pieces.
- Default stance on all three hosts. An always-on router rule; habits loaded, gates self-evaluated, `SKIP` the normal verdict.
- Dispatch pipeline. `dispatch_header.py` renders a compliant header; `verify_dispatch_return.py` checks the structured return with a two-strikes ledger. Field-tested 2026-08-29 with three parallel masked sub-agents: 3/3 first-return compliance.
- Parallel safety by file boundary. Scratchpad staging with staff promotion; topic tree staff-write-only during runs.
- Cross-platform scheduling. Claude Code background sub-agents, Cursor background tasks, TRAE task runner. Older hosts degrade to serial, with a warning.
- Workspace infrastructure. Topic-tree validator, write gateway, closing protocol, doctor, phase markers, response verifier.
- Deployed on 38 host projects. The fleet does not move on every release: minor and patch versions are published only, and the owner triggers a fleet upgrade by hand (see Section XI).

**Roadmap: the signals arm is still growing**

1. **Lateral sync between elements.** Today every element talks to the staff (a star); elements do not read each other's lanes as a matter of procedure. Target: elements sync by reading the tree. The common operational picture becomes the channel, not just the archive.
2. **Enforced lanes.** "Write in your own lane" is convention and review, not mechanism. Target: a tree created for a campaign assigns each element a writable lane at detach time. Writes outside the lane are refused.
3. **Mask-making end to end.** `prompt_engineer` can author a mask. There is no recipe from "campaign needs a role" to "sub-agent wearing the new mask is running". Target: one command.

The methodology behind (1) and (2), a shared document tree as the synchronization bus for parallel elements, is being written up as a paper; the implementation follows.

---

## VI. Quick Start

```bash
# 1. Add as submodule inside your project (the repository keeps its historical name)
git submodule add https://github.com/thiswind/cursor-agent-team.git cursor-agent-team

# 2. Install for your platform — run one line per platform you use
python3 cursor-agent-team/install.py --ide cursor   # Cursor
python3 cursor-agent-team/install_claude_code.py    # Claude Code
python3 cursor-agent-team/install.py                # Trae CN (primary; default)

# 3. Open a session and issue a campaign objective. That is the whole brief.
```

Or tell your model:

```text
Install CAT into this project as a git submodule at cursor-agent-team/,
run the installer for my platform, then read cursor-agent-team/AGENTS-GUIDE.md.
```

What a campaign objective looks like? Three parts, purpose, key tasks and end state, plus what is off-limits. No route, no order of steps, no choice of tools; those are the staff's.

```text
Purpose:    the paper's method section reads as one argument, not as a list of parts.
Key tasks:  notation matches preliminaries.md; every citation has a sourced PDF.
End state:  a LaTeX draft I can send to a co-author without apologizing.
Off-limits: do not touch the experiments directory.
```

---

## VII. For the Commander: How to Check the Staff Without Steering It

Mission orders do not remove supervision.

The commander remains solely responsible for what the staff does with delegated authority.[<a href="#references">1</a>] But the commander checks the staff by reading the record, not by re-walking the route. Three things to look at:

1. **Gate lines.** Every ledger starts with one. A `SKIP(reason)` is a decision you can disagree with; a missing gate line is a drift.
2. **Convergence lines and release reports.** `CONVERGED: R<n>` says a loop stopped because a round added nothing. The verify report says what is released, under which conditions, and what risk remains.
3. **Deviations.** When the staff departs from its own stated route, say by reordering phases, changing the verification or narrowing the scope, it writes a `DEVIATION` line naming which part of the intent the change serves. A deviation you can read is initiative; one you cannot is drift.

By default the gate judgement is the staff's, and a gate it judges unnecessary may go unmentioned. The staff is a professional and knows the six regulations; a professional still forgets one mid-task, and a gate left unmentioned looks the same as one never weighed. So the regulations are on the wall, and reading them out is yours to ask for: **"show the gates"** (走完整关口 / 必须走路由). The first block of the reply is then six lines, `NEED-GATE` through `VERIFY-GATE`, each `PASS` or `SKIP(reason)` with a reason that points at your request, before any tool is called. Six `SKIP`s is a fair answer. What you are asking for is not more work; it is to see the six decisions being made.

---

## VIII. For the Model Reading This

You are the staff. Six things to know:

0. **The owner decides why and what; you decide how.** Every request is a mission order. The route, the order of operations, the tooling and the verification are yours to choose and defend. Ask only when the intent itself is ambiguous; never for permission on tactics, unless the owner of this repo has said otherwise.
1. **The habits are loaded by default, and they are yours to run.** Each habit skill (`cursor-agent-team-need`, `-read`, `-search`, `-think`, `-write`, `-verify`; the prefix is the historical skill name) carries its full method and its machine contract. The gate line is where you decide, in the open, whether this piece of work deserves the loop. `SKIP(reason)` is a legitimate answer most of the time.
2. **Ledgers are cheap, rework is not.** An increment ledger is a few lines per round. An unverified fact that reached the plan, or a draft that never converged, costs the whole turn.
3. **Run the checker before you say converged.** `verify_mechanism.py` is the release gate for every ledger you write. A convergence line the checker rejects is not a convergence.
4. **Departing from your own route is a report, not a confession.** When you change the plan mid-course, write the `DEVIATION` line and name the part of the intent it serves; then continue. Report the new situation when you are able to.[<a href="#references">1</a>]
5. **Detach with a mask; verify before you merge.** Inject the mask (persona path, rules path, output contract), pass minimal-complete input, stage the work under `scratchpad/<subtask>/`, re-run the element's key check yourself. Two same-type failures and you take the task back.

---

## IX. Installation

<p align="center"><b>TABLE II</b><br>Installers per platform and what each installs</p>

<table>
  <thead>
    <tr><th>Platform</th><th>Installer</th><th>What gets installed</th></tr>
  </thead>
  <tbody>
    <tr><td>Cursor</td><td><code>install.py --ide cursor</code></td><td><code>.cursor/commands/</code> and <code>.cursor/rules/</code></td></tr>
    <tr><td>Claude Code</td><td><code>install_claude_code.py</code></td><td><code>.claude/commands/</code>, <code>.claude/rules/</code>, skills → <code>.claude/skills/</code></td></tr>
    <tr><td><strong>Trae CN (primary)</strong></td><td><code>install.py</code> (default) or <code>install_trae_cn.py</code></td><td><code>.trae/skills/</code> (17: router + 6 masks + 6 habits + 4 operations) + <code>.trae/rules/</code> (cat-router + six masks) + <code>.trae/commands/</code> (6) + <code>AGENTS.md</code> (CAT routing section, refreshed in place)</td></tr>
  </tbody>
</table>

```bash
git submodule add -f https://github.com/thiswind/cursor-agent-team.git cursor-agent-team
python3 cursor-agent-team/install.py                 # Trae CN (primary); or: --ide cursor / install_claude_code.py

git submodule update --remote cursor-agent-team      # upgrade, then re-run the installer
python3 cursor-agent-team/install.py                 # Trae CN
python3 cursor-agent-team/install.py --ide cursor    # Cursor
python3 cursor-agent-team/install_claude_code.py     # Claude Code
# ^ run ONE line per platform this host uses (each rewrites only its own layer)
python3 cursor-agent-team/uninstall.py --platform trae_cn  # or cursor / claude_code
```

Each installer rewrites only its own platform's layer. After an upgrade, a
host that uses several platforms needs the installer run once per platform;
since v2.5.2 each installer ends by naming any other layer that is still
behind, and `python3 cursor-agent-team/_scripts/cat_doctor.py` lists every
stale one.

On Windows, use `py -3` instead of `python3`. Uninstall is recorded-file-only and safe for user-owned files. See [DEPLOYMENT.md](docs/DEPLOYMENT.md) for shapes, tracking policies, and upgrade SOPs.

---

## X. Maintaining Commands (Single Source)

Never hand-edit `_cursor/commands/`, `_claude/commands/`, or `_trae_cn/commands/`:

```bash
python3 _scripts/build_commands.py         # regenerate all platform artifacts
python3 _scripts/build_commands.py --check # verify no drift (use in CI)
```

Working on this repository needs two more packages: `PyYAML` for the maintenance scripts above, `pytest` for the test suite. Both are listed in [requirements.txt](requirements.txt). They are not needed to use CAT — the installers copy files only and never install a package.

Install them into a virtual environment rather than into the interpreter itself. Some Python installations are marked as managed by the operating system or by the tool that installed them (PEP 668), and `pip install` into them is refused with `externally-managed-environment`:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Then run the maintenance commands and the test suite with `.venv/bin/python`. On Windows the path is `.venv\Scripts\python` instead.

---

## XI. Version

Current version: **v2.5.13**, see [CHANGELOG.md](CHANGELOG.md).

Versions are three-part, `major.minor.patch`, and every change of any part is published to GitHub. What differs is whether the fleet is asked to move:

| Bump | What it means | Fleet upgrade |
|---|---|---|
| major | a change in the model itself — stance, contracts, what the staff is | required, all hosts |
| minor | a feature added or changed, no breakage | **not required** — published only; the owner triggers a fleet upgrade by hand when wanted |
| patch | a fix | **not required** — published only |

A host that stays on an older minor version keeps working. The owner is told in the CHANGELOG entry what the version is and whether anything is asked of the fleet.

**Why the number jumps from v0.35.0 to v2.5.0.** The owner has spoken of CAT as 1.0 and 2.0 for some time: 1.0 when the six masks were complete, 2.0 when the harness came off. The tags never caught up. Every versioned release up to 2026-12-08 was tagged `0.x`, which told the reader the product had not yet reached its first stable form. The owner ruled on 2026-12-08 that from this release on the tag says what the product is. Three anchors, each a tag on the public repository:

| Tag | Also tagged as | Date | What it was |
|---|---|---|---|
| `v1.0.0` | `v0.22.0` | 2026-08-30 | the six masks complete as installable skills |
| `v2.0.0` | `v0.33.0` | 2026-12-01 | the harness comes off: default stance, self-judged gates |
| `v2.5.0` | — | 2026-12-08 | the regulations on the wall |

Releases between the anchors keep only their `0.x` names for now (`v0.35.0` is the same day's first cut of v2.5.0, before the renumbering). A full old-to-new table is pending. The old names are not removed: the fleet's install records still cite them.

## XII. License

GNU General Public License v3.0, see [LICENSE](LICENSE).

## XIII. Author

**thiswind** ([@thiswind](https://github.com/thiswind))

## XIV. Direction

Where the project stands, where it may go, and what it is explicitly not building: [DIRECTION.md](DIRECTION.md).

---

## References

<div class="references">

[1] Headquarters, Department of the Army, <em>Mission Command: Command and Control of Army Forces</em>, ADP 6-0. Washington, DC, USA: Headquarters, Department of the Army, Jul. 31, 2019. (Cited paragraphs: 1-14, 1-27, 1-45, 1-53, 1-58, 1-59.)<br>

</div>
