<p align="center">
  <img src="assets/logo-en.png" alt="CAT" width="140">
</p>

<h1 align="center">CAT</h1>

<p align="center">
  <b>You set the objective. The model picks the route.</b><br>
  A layer of working discipline for strong models. Six habits loaded by default; every ledger can be machine-checked.
</p>

<p align="center">
  <img src="assets/banner-v3-en.svg" alt="CAT banner" width="760">
</p>

<p align="center">
  &nbsp; <b>Trae CN</b> · <b>Cursor</b> · <b>Claude Code</b> · <b>WorkBuddy</b>&nbsp; | &nbsp; <b>English</b> · <a href="README.zh-CN.md">简体中文</a>
</p>

---

## 1. What it is, and what it is not

**CAT (Cursor Agent Team) is a layer of working discipline.** Install it in a project and the agent working there carries a set of habits: hear the need before acting; read decision-critical documents more than once; cross-check external facts before relying on them; argue a decision before taking it; rewrite the text that matters until the edits run out; and before saying "done", audit the whole thing again and again until a full pass finds nothing left to fix.

It is not three things:

- **Not a framework that does the model's work.** It does not plan the model's steps, pick its tools or write its code. Frontier models already do that.
- **Not a pipeline that pins every step down.** There are no checkpoints to pass in order, no "you may not proceed until". Whether a habit runs this time is the model's own call.
- **Not a capability boost.** Reasoning, coding, tool use, memory: whatever the model brings, CAT adds none of it.

Then what is it for? **A strong model does not lack ability. It lacks the discipline that makes work come out right.** A capable person also knows to read before changing something, and still skips it when busy. So does a model. That is what CAT installs: the few rules every professional knows and still drops mid-task, loaded as default habits, with a ledger you can actually check.

<p align="center">
  <img src="assets/headquarters-v3-en.svg" alt="Structure diagram, drawn as a headquarters in three tiers: the person who issues the objective on top, six habits with their gate, ledger and convergence line in the middle, detached sub-agents at the bottom" width="820">
</p>
<p align="center"><b>Fig. 1.</b> The structure of CAT. The picture uses a military metaphor: its "commander" is you, its "staff" is the model, its "elements" are the sub-agents it dispatches.</p>

---

## 2. One line of authority: you set the why, it picks the how

Handing a strong model a task takes three things: **the objective, the end state, the no-go area**. The route is not yours to set.

```text
Objective:  make the methods section read as one argument, not a list.
End state:  a LaTeX draft I can send to my coauthors without apologizing; notation
            consistent with preliminaries.md; every citation backed by the PDF.
No-go:      leave the experiments directory alone.
```

CAT writes that line into its rules:

- **You decide why, and how far.** The goal, the acceptance bar and what must not be touched are yours to give.
- **It decides how.** Route, order of work, tools, verification: its choice, and its responsibility.
- **It asks only when the objective itself is ambiguous.** Checking in on the details of the how is not diligence.

---

## 3. Six habits: loaded by default, judged by the model, checked by machine

None of the six is a promise in a prompt; each has three parts. Three terms recur below: a **gate** is the one-line judgment made before the work starts, a **ledger** is the record left while the work runs, **convergence** is the stopping point where another round would add nothing.

| Part | What it does |
|---|---|
| **Gate line** | One line of judgment up front: is this habit worth running this time? `PASS` runs the procedure; `SKIP(reason)` skips it. |
| **Ledger** | The record kept while it runs: which viewpoints were read, what each round added, the chain of reasons behind a decision, the alternatives that were rejected. |
| **Convergence line** | The last line of the ledger: one more round would add nothing, so it stops. |

**`SKIP` is the normal verdict.** For a one-line change or an obvious small fix, running none of the six is a fine answer. A habit earns `PASS` only when a wrong guess is expensive, one missed line means rework, or the decision cannot be undone. Running all six to look diligent is ceremony, not discipline.

They share one method: **a change of viewpoint exposes what the last pass could not see; but no fixed set of viewpoints is complete, so the whole set is repeated for rounds, logging what each round adds, until a round adds nothing.** Reading, research, deciding, drafting and auditing all use it, with different viewpoints.

"Thought about it carefully" cannot be checked. This can: a decision ledger with a gate line, at least two roles speaking in each of two rounds, one explicit empty round, and a last line of `CONVERGED: R2`. That is what `verify_mechanism.py` checks; each habit's ledger has its own shape, and the checker knows all of them.

<p align="center"><b>Table 1.</b> The six habits</p>

| Habit | What it governs | When it runs |
|---|---|---|
| **need** | hearing the need behind the request | the request is vague enough that a wrong guess wastes the work |
| **read** | reading decision-critical documents many times | a spec, contract or reviewed draft is steering the work and one missed line means rework |
| **search** | cross-checking facts before relying on them | the plan rests on external facts: APIs, versions, literature |
| **think** | arguing a decision before taking it | the decision is irreversible, or contested |
| **write** | rewriting the text that matters until the edits run out | a passage a reader will judge |
| **verify** | auditing again before saying it is done | when "done" is about to be said |

<p align="center"><b>Table 2.</b> What each ledger records, and when it is finished</p>

| Habit | What the ledger records | Finished when |
|---|---|---|
| need | your words verbatim, the signals in the request, candidate pictures, questions with defaults | the pictures and questions converge into a brief |
| read | the viewpoint of this pass and what it saw that the last pass did not | a round adds nothing |
| search | keyword viewpoints, sources, the results of cross-checking | new keywords and new sources stop turning up new results |
| think | what the proposer, challenger, evidence officer and judge each said; the rejected alternatives | a round brings no new argument |
| write | every draft and the reason for every edit | a round of edits changes nothing |
| verify | every round and lens: what was checked, what was found, how it was fixed | after the last fix, one complete round finds nothing new |

---

## 4. The regulations on the wall: ask, and it reads them out

Section 3 leaves "run or skip" to the model. That has a cost. The regulations on the wall exist for it.

Leaving it to the model also includes **whether to mention the habit at all**. Most of the time that is right; an agent cannot report six gates after every sentence. But it leaves a hole: **a professional who knows the regulations still forgets one mid-task.** And a gate that was never mentioned looks exactly like a gate that was weighed and skipped.

What this does is not to bind the model's hands. It puts the regulations back on the wall:

- Day to day, the six habits are the model's own judgment, mentioned or not.
- Say "**show the gates**" (or "read the regulations out") and it must, before calling any tool, fill the first paragraph of its reply with six lines — `NEED-GATE` through `VERIFY-GATE`, one per habit — each one `PASS` or `SKIP(reason)`. The reason has to point at this request; "simple task" is not a reason.
- Six `SKIP`s is a correct answer. What is forbidden is a gate that goes unmentioned.

No checkpoints, no enforced pipeline, not one extra word day to day. When you want to see them, say either line above and it reads them out.

---

## 5. How you check it: read the ledger, do not re-walk the route

You do not have to retrace its route to know it did the work right. Read what it left behind. A **drift** is a departure from what it said it would do, without saying so; the three things below are how you spot one:

1. **The gate line.** The first line of every ledger. `SKIP(reason)` is a decision you may disagree with. A ledger missing where one should be, a gate line absent, is a drift.
2. **The convergence line and the release report.** `CONVERGED: R<n>` says which round it stopped on, and why: another round would add nothing. The release report says what was released, under what conditions, and what risk is left.
3. **Deviation records.** When it departs from the route it stated, by reordering phases, changing how it verified or narrowing the scope, it writes a `DEVIATION` line naming which part of your objective the change serves. A deviation you can follow is initiative; one you cannot is drift.

Dispatched work has one more rule: the `verification` field in a sub-agent's return is a **claim**, not evidence. Before merging, the agent that dispatched the work re-runs the key check itself. Two consecutive failures of the same kind take the task back; there is no third blind dispatch.

---

## 6. Dispatch and state: sub-agents, masks, the document tree

Small tasks the model does itself. For a large one it dispatches sub-agents, giving each three things; miss one and the return drifts:

- **A mask.** A persona file, a rules file and an output contract. Six ship with CAT: `discuss`, `crew`, `writer`, `prompt_engineer`, `spec_translator` and `workflow`. If the task needs a role that does not exist, it writes one and dispatches with that.
- **Minimal sufficient input.** File paths and a few sentences, never the whole conversation. Sub-agents start from zero on purpose: their contexts stay isolated.
- **A structured return.** Exactly four fields: `summary`, `files_changed`, `verification`, `leftovers`. A free-form return cannot be merged and cannot be audited.

When the task is vague and the sub-agent cannot ask you, it writes down its questions as a set of at most five, each with a default answer, and gets on with the certain parts.

Anything that must outlive the session lives on disk under `ai_workspace/`: the topic tree, plans, notes, drafts. It is one shared state, the same for the model and its sub-agents, and whoever picks the work up reads it rather than relying on anyone's memory. While sub-agents run in parallel, no two of them hold write access to the same file, and only the dispatching agent writes the topic tree. The topic tree, plan checkboxes and note appends go through one script, `cat_write.py`: one lock, a temp file replaced into place, a journal line per write; a new topic tree also passes the validator before it lands.

Independent sessions can also run in parallel with a git worktree each, each on its own branch topic file, coordinated through a shared board that travels by merge (`cat_parallel.py start`). It is optional: one session keeps working in the main checkout and nothing changes for it. The rules are in `AGENTS-GUIDE.md` §6. What a later session cannot read out of the code, the docs or the git log is kept in `ai_workspace/memory/`, one memory per file (`_scripts/cat_memory.py`); the rules are in `AGENTS-GUIDE.md` §7.

A new session can run `python3 cursor-agent-team/_scripts/cat_context.py` to rebuild a short [project brief](docs/PROJECT-CONTEXT.md). Follow the source references to check progress, risks and next steps. When switching models or hosts, keep [observations](docs/FIELD-EVIDENCE.md) in the usual closing note.

On Trae CN, Cursor and Claude Code each mask is also a slash command, for when you want to address one directly: `/crew`, `/discuss`, `/writer`, `/prompt_engineer`, `/spec_translator`, `/workflow`. On WorkBuddy the same masks are skills invoked directly as `/cursor-agent-team-<mask>`.

---

## 7. Install

Use Git and Python 3.10 or later in the host repository. **Supported hosts are Trae CN and Claude Code**; the Cursor and WorkBuddy adapters stay in the tree as experimental and are not supported for now. The installers use the Python standard library. Use macOS, Linux or WSL for the write gateway and handoff, which require `fcntl`. Choose a release tag containing `vendor_cat.py` and run the entire block. Any failed step stops the installation.

```bash
# From the host root, set CAT_TAG first (e.g. CAT_TAG=v4.0.0 after publication).
# CAT_IDE can be trae_cn, claude_code, cursor or workbuddy.
(
  set -eu
  git clone https://github.com/thiswind/cursor-agent-team.git ../cat-product
  CAT_SHA=$(git -C ../cat-product rev-parse --verify "refs/tags/${CAT_TAG:?}^{commit}")
  git -C ../cat-product checkout --detach "$CAT_SHA"
  HEAD_SHA=$(git -C ../cat-product rev-parse --verify HEAD)
  [ "$HEAD_SHA" = "$CAT_SHA" ]
  python3 ../cat-product/_scripts/vendor_cat.py "$CAT_SHA"
  python3 cursor-agent-team/install.py --ide "${CAT_IDE:-trae_cn}"
)
```

Or just tell your model:

```text
Follow the deployment guide to resolve the release tag, verify HEAD and import
the commit into cursor-agent-team/ as a plain directory. Only then run my host
installer and read cursor-agent-team/AGENTS-GUIDE.md. Stop on any failure.
```

What lands on each host:

| Host | Where |
|---|---|
| Trae CN | `.trae/skills/`, `.trae/rules/`, `.trae/commands/`, plus one routing block in the host root's `AGENTS.md` |
| Cursor | `.cursor/commands/`, `.cursor/rules/` |
| Claude Code | `.claude/skills/`, `.claude/commands/`, `.claude/rules/` |
| WorkBuddy | `.workbuddy/skills/` (19 skills: master router + six masks + six habits + operation skills), each with `agent_created: true` and WorkBuddy routing cues |

Every installer also lands the closing rule itself: Trae CN and WorkBuddy write the managed `CAT:ROUND-CLOSE` section into the host root's `AGENTS.md`, and Cursor and Claude Code install the same text as a `round-close` rule file, so the closing discipline ships as a product rule rather than guide prose.

Each installer rewrites only its own host's layer. WorkBuddy has no `alwaysApply` rules directory and no standalone command files — routing is via each skill's `description`, and `/<skill-name>` invokes the skill directly. WorkBuddy's cognitive artifacts land in `cursor-agent-team/ai_workspace/` and its topic tree, **never** in `.workbuddy/memory/`, so other host agents reading the same conversation do not lose information.

The WorkBuddy skills under `_workbuddy/skills/` are generated from the host-agnostic `_skills/` and shipped in the repo. If you build CAT from a source checkout where they are missing, run `python3 cursor-agent-team/_scripts/build_workbuddy.py` once before the WorkBuddy installer (and use `--check` as the drift gate).

By default the host repository owns the product, `.cat-revision` and reviewed project memory. Check who can read the repository before committing. An optional submodule stores state on a private local branch and does not support parallel sessions.

**Upgrading from 3.x**. Read a fresh draft with `topic-read` and pass its baseline as `--base` when writing the topic tree or `--tree-base` when closing with a tree file. For a plain directory without `.cat-revision`, verify the original product commit before passing it to `--previous`. Back up local data and customizations. Follow the [deployment guide](docs/DEPLOYMENT.md) to export the new pinned commit and rerun each installed layer. Keep the existing workspace intact. Preserve and reconcile local differences if the previous installation record cannot confirm the files are unchanged. After an interruption, retry with the same commit.

**Health check**: `python3 cursor-agent-team/_scripts/cat_doctor.py`. It checks six things: deployment form, version, ignore policy, layout consistency, whether each host's installed layer matches the product tree, and whether the host root's `AGENTS.md` carries the managed closing-rule section matching the product text. Run it after an upgrade; it names any layer still behind.

Uninstall: `python3 cursor-agent-team/uninstall.py --platform trae_cn` (or `cursor`, `claude_code`, `workbuddy`). It touches only the files on the install record.

Deployment forms and tracking policy: [DEPLOYMENT.md](docs/DEPLOYMENT.md).

---

## 8. Working on this repository

The command and rule files are generated from `commands.yaml`; do not edit the generated files by hand. Run these two maintenance commands inside the product directory:

```bash
cd cursor-agent-team
python3 _scripts/build_commands.py          # regenerate
python3 _scripts/build_commands.py --check  # generated files match the source
```

The maintenance scripts need `PyYAML`, the test suite needs `pytest`; both are listed in [requirements.txt](requirements.txt). You do not need them to use CAT. Install them into a virtual environment: some Python installations are marked as managed by the operating system or by the tool that installed them (PEP 668), and a plain `pip install` into them is refused. Run these two from the product directory's root, the one you `cd` into above; if that shell is still open, just run them:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

Then run the maintenance commands and the test suite with `.venv/bin/python`. On Windows that path is `.venv\Scripts\python`.

The current version is in [VERSION](VERSION); release-by-release notes are in [CHANGELOG.md](CHANGELOG.md). For where the project is headed, see [DIRECTION.md](DIRECTION.md).
