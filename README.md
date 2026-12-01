<p align="center">
  <img src="logo.png" alt="cursor-agent-team logo" width="140">
</p>

<h1 align="center">cursor-agent-team</h1>

<p align="center">
  <b>Good habits for strong models.</b><br>
  Five working habits, one release gate — every one machine-checked.
</p>

<p align="center">
  <img src="banner.jpg" alt="cursor-agent-team — the frontier model at the top, a band of five habit cards (need, read, search, think, write), a violet release-gate band, a ring of six role masks, and a foundation bar" width="760">
</p>

<p align="center">
  &nbsp; <b>Trae CN</b> · <b>Cursor</b> · <b>Claude Code</b>
</p>

---

## The stronger the model, the more the habits matter

A frontier model already solves the hard part. It reasons, codes, remembers this
conversation, uses tools — and CAT adds nothing to that ceiling. What a model
does not bring with it is **the working discipline that makes work come out
right**: hearing the need behind a request, reading a spec more than once,
cross-checking a fact before relying on it, arguing a decision before taking it,
rewriting until the edits stop, and not calling something done until a full pass
finds nothing left to fix.

That is what CAT is: a **discipline layer** a strong model puts on — not a
harness, not an agent swarm, just habits with ledgers. The analogy is a talented
employee who never had a quality-management system: the talent was never the
problem; what was missing was the checklist, the review loop, the sign-off before
release.

The habits are not prompt promises. Five of them start with a **decidable
gate**, keep a **ledger while they run**, end with a **convergence line** — and
`verify_mechanism.py` checks all three. "The agent should think carefully" cannot
be verified. `WRITE-GATE: PASS` followed by two rounds and `CONVERGED: R3` can.
(`think` runs the same loop shape — roles, rounds, increments, empty round — as
a meeting protocol in the archive; its ledger is not script-checked yet.)

| | Habit | What it changes | Gate | Checked by |
|---|---|---|---|---|
| 1 | **need** — hear the need behind the request | A request is often the shadow of a need. When guessing the wrong picture would waste the turn, exploration starts with reading the need: verbatim anchor → five signals → candidate pictures → a few questions, each with a default. | `NEED-GATE` | `NEED-CONVERGED: n/m` |
| 2 | **read** — read decision-critical documents many times | Specs, contracts, reviewed drafts: several viewpoints, each read as a round, increments logged per round, stop when a round adds nothing. | `READ-GATE` | `CONVERGED: R<n>` |
| 3 | **search** — cross-check facts before relying on them | When a plan rests on APIs, versions or literature: keyword viewpoints, two sources or the official anchor, evidence → insight → action. | `SEARCH-GATE` | `CONVERGED: R<n>` |
| 4 | **think** — argue a decision before taking it | Proposer, challenger, evidence officer, judge. Facts enter the reason chain only after verification; rejected options are kept. | (meeting protocol) | empty round · verdict |
| 5 | **write** — rewrite until the edits converge | Prose that matters: writing viewpoints, round drafts, a change ledger per round, stop when edits → 0. | `WRITE-GATE` | `CONVERGED: R<n>` |
| — | **verify** — *the release gate* | Not a habit of working; a habit of letting go. Lens set × rounds; every fix restarts the count; nothing ships until one full round finds nothing to fix. | `VERIFY-GATE` | three-state verdict |

Each habit has a **threshold**: need fires only when a wrong picture costs the
turn; search only when the plan rests on facts; write only for prose that
matters. For a one-line change every gate reads `SKIP(reason)` and the model just
does the work. The gates exist to make the skip a **decision**, not a drift.

The five habits are the **multipass suite** (read · search · write · think) plus
**needfinding**. CAT ships them as installable skills, melts their discipline into
the role masks' baseline rules, and keeps explicit triggers as first-class
entries. Install CAT and the model has all of them by default.

---

## Masks: how the work is organized

Habits say how well the work is done. **Masks** say which seat the model sits in —
and the two are orthogonal. A mask is a role worn inside one conversation:
discussion partner, crew member, writer, and so on. Each mask inherits the
habits it needs (`discuss` runs need-intake before exploring; `crew` runs search
before executing a fact-heavy plan; `writer` is the write loop wearing a
mask-shaped name).

<p align="center">
  <img src="architecture.png" alt="cursor-agent-team architecture — the frontier model on top, five habit cards plus a shared gate-ledger-convergence strip at the core, a violet release-gate band below it, a ring of six masks, and a foundation bar (ai_workspace, write gateway, closing protocol, hosts)" width="780">
</p>

Because every mask lives in the same conversation, `/crew` already knows what
`/discuss` planned — no context handoff, no re-explaining. Parallelism is added
only where it is safe: supervised, read-only sub-agents that return structured
summaries, which the orchestrator verifies before merging.

---

## Slash commands: kept, backward-compatible

Every mask is still a slash command — `/discuss`, `/crew`, `/workflow`,
`/writer`, `/prompt_engineer`, `/spec_translator` — fully supported across all
three hosts. If you are a human who likes typing them, nothing changed. If your
assistant is a frontier model on a skill-aware host, it may never need one: the
skills surface CAT in the model's skill list every turn, and `AGENTS-GUIDE.md`
lets it pick a mask cold.

---

## The foundation underneath

- **`ai_workspace/`** — topic tree, plans, notes, scratchpad: working memory
  beyond the context window, shared across hosts and sessions.
- **Write gateway** (`_scripts/cat_write.py`) — every state write passes one
  door: global flock, atomic landing, JSONL journal. The model never edits state
  files by hand.
- **Closing protocol** (`_scripts/closing_protocol.py`) — one command: tree
  verify → response verify → wrap-up note → snapshot → commit, stop at first
  failure.
- **`verify_mechanism.py <piece> <archive>`** — the script behind the table
  above: write / read / search / need / verify, one rule set.
- **Operation skills** — `writes`, `closing`, `doctor`, `dispatch`: the
  HOW-to-act layer, orthogonal to masks.

---

## Quick start

```bash
# 1. Add as submodule inside your project
git submodule add https://github.com/thiswind/cursor-agent-team.git cursor-agent-team

# 2. Install for your platform
python3 cursor-agent-team/install.py              # Cursor
python3 cursor-agent-team/install_claude_code.py  # Claude Code (skills → .claude/skills/)
python3 cursor-agent-team/install_trae_cn.py      # Trae CN (skills + rules + commands + AGENTS.md)

# 3a. On a skill-aware host the model now sees CAT in its skill list   ← zero-keystroke
# 3b. Or point your model at AGENTS-GUIDE.md                            ← manual but universal
# 3c. Or type /discuss and start                                        ← classic
```

Or just tell your model:

```text
Install cursor-agent-team into this project as a git submodule at cursor-agent-team/,
run the installer for my platform, then read cursor-agent-team/AGENTS-GUIDE.md.
```

---

## For the model reading this

You are the primary user of CAT. Four things to know:

0. **The owner decides why; you decide how.** Every request is a strategy
   handed to a tactician — the route, the order of operations, the tooling and
   the verification are yours to choose and defend. Ask only when the strategy
   itself is ambiguous; never for permission on tactics — unless the owner of
   the repo has said otherwise.
1. **The habits are loaded by default, and they are yours to run — not ours
   to enforce.** Nobody has to say "use multipass" or "use needfinding". Each
   skill (`cursor-agent-team-need` / `-read` / `-search` / `-think` /
   `-write` / `-verify`) carries its full method; the gate line is how you
   decide — in the open — whether this piece of work deserves the loop.
   `SKIP(reason)` is a legitimate answer most of the time.
2. **Ledgers are cheap, rework is not.** An increment ledger is a few lines per
   round. A wrong fact that reached the plan, or a draft that never converged,
   costs the whole turn.
3. **Nothing is released without an empty round.** Before you call something
   done, run the verify lens set once more; if it finds nothing, write that
   down — `VERIFY-GATE: PASS` and the empty round are what the script looks for.

---

## Why one conversation beats agent swarms

Every time one agent hands off to another, the receiving agent starts cold — it
only knows what you explicitly passed. Context bleeds, plans drift, you
re-explain yourself. CAT keeps one model in one shared conversation and switches
masks instead. The habits then live where the work happens, not in a separate
"reviewer" agent that never saw the discussion.

---

## Installation

| Platform | Installer | What gets installed |
|----------|-----------|---------------------|
| Cursor | `install.py` | `.cursor/commands/` and `.cursor/rules/` |
| Claude Code | `install_claude_code.py` | `.claude/commands/`, `.claude/rules/`, skills → `.claude/skills/` |
| **Trae CN (primary)** | `install_trae_cn.py` | `.trae/skills/` (17: router + 6 masks + 4 operations + 6 habits) + `.trae/rules/` (cat-router + six masks) + `.trae/commands/` (5) + `AGENTS.md` (append-mode) |

```bash
git submodule add -f https://github.com/thiswind/cursor-agent-team.git cursor-agent-team
python3 cursor-agent-team/install_trae_cn.py      # primary; or install.py / install_claude_code.py

git submodule update --remote cursor-agent-team   # update, then re-run installer
python3 cursor-agent-team/uninstall.py --platform trae_cn  # or cursor / claude_code
```

On Windows, use `py -3` instead of `python3`. Uninstall is recorded-file-only and
safe for user-owned files. See [DEPLOYMENT.md](DEPLOYMENT.md) for shapes,
tracking policies, and upgrade SOPs.

---

## Maintaining commands (single source)

Never hand-edit `_cursor/commands/`, `_claude/commands/`, or `_trae_cn/commands/`:

```bash
python3 _scripts/build_commands.py         # regenerate all platform artifacts
python3 _scripts/build_commands.py --check # verify no drift (use in CI)
```

---

## Version

Current version: **v0.33.2** — see [CHANGELOG.md](CHANGELOG.md).

## License

GNU General Public License v3.0 — see [LICENSE](LICENSE).

## Author

**thiswind** — [@thiswind](https://github.com/thiswind)
