#!/usr/bin/env python3
"""
Generate ai_workspace from config at install time.
PLAN-AF-001: single config (JSON) at cursor-agent-team root; this script creates
dirs and writes seed files. Symlinks at notes/ and inspiration_capital/cards are
removed first if present.
"""

import json
import os
import sys
import argparse
from pathlib import Path


# Directories to create under ai_workspace (parent-before-child order)
DEFAULT_DIRECTORIES = [
    "plans",
    "agent_requirements",
    "inspiration_capital",
    "inspiration_capital/cards",
    "crew",
    "crew/sessions",
    "prompt_engineer",
    "prompt_engineer/sessions",
    "spec_translator",
    "spec_translator/sessions",
    "scratchpad",
    "scratchpad/notes",
    "scratchpad/scripts",
    "scratchpad/analysis",
    "scratchpad/drafts",
    "scratchpad/temp",
    "notes",
    "templates",
    "temp",
    "topic_archives",
    # parallel sessions (v2.7.0): one directory per branch, the shared board,
    # and the host's list of ignored-but-required files for a new worktree
    "branches",
    "board",
    "parallel",
    # agent memory (3.0.0): one memory per file, four classes
    "memory",
    "memory/rulings",
    "memory/decisions",
    "memory/facts",
    "memory/lessons",
]


def _root_readme():
    """Root README; Protected list must match cleanup_ai_workspace.PROTECTED_FILES."""
    return """# AI Workspace

Agent memory, on disk and in git. All paths are relative to `cursor-agent-team/ai_workspace/`.

## Why This Workspace

This is a **dedicated agent workspace** — a core architectural principle of the framework. Agents can write scripts for experiments, take notes, and save intermediate results from searches and research. This design aligns with:

- **Scratchpad reasoning** — intermediate computation improves LLM quality (Nye & Andreassen; EMNLP 2024)
- **External memory** — persistence beyond context window (MemGPT; MemoryAgentBench)
- **Staged generation** — iterative refinement outperforms direct output (IAD 2025)

The workspace functions as **cognitive artifacts** that extend the agent's effective reasoning capacity—enabling higher-quality output than direct generation alone.

## Agent memory is committed (v2.7.0)

`ai_workspace/` is a form of agent memory. The conversation log is long,
unstructured, without emphasis and low in value; notes and drafts are the
distilled, high-value part. So a session is expected to save what matters to
disk here, and the repository carries it to the next session: notes, the
whole `scratchpad/` (ledgers and drafts), `plans/`, the session records, the
branch directories and the board are tracked by default. Only runtime
artefacts stay out of git — `temp/` (lock, journal, response temp files),
`*.bak`, `*.log`, caches — plus the user's scatter cards under
`inspiration_capital/cards/`. The rules are in the nested `.gitignore`; each
excluded zone can be switched back, see the comments there.

Tracking makes files addable; it never commits them by itself. A session
commits its memory with its work (`commit_workspace.py` takes explicit
paths). Existing notes that were never tracked become addable after the
upgrade; `cat_doctor.py` counts them and the host agent decides what to
commit.

---

## Quick Reference (READ FIRST)

| What | Path | Naming |
|------|------|--------|
| Notes | `scratchpad/notes/` | `note_[topic]_YYYYMMDD.md` |
| Topic Tree | `discussion_topics.md` | Fixed |
| Plans | `plans/` | `PLAN-[TopicID]-[Seq].md` |
| Agent Requirements | `agent_requirements/` | `AGENT-REQUIREMENT-[TopicID]-[Seq].md` |
| Branch topics (parallel sessions) | `branches/<Pn>/topic.md` | IDs carry the branch prefix: `P2`, `P2.1` |
| Board message | `board/<id>-<slug>.md` | written by `cat_write.py board-post` |

---

## NEVER DO (Hard Constraints)

- NEVER delete protected files (see Protected Files section)
- NEVER save notes outside `scratchpad/notes/` (the one exception is written by the gateway itself: closing records and handoff snapshots land in `ai_workspace/notes/`)
- NEVER save plans outside `plans/`
- NEVER modify `discussion_topics.md` without following validation flow
- NEVER use paths outside `ai_workspace/` for temporary files
- NEVER write a branch topic file or a board message by hand — `cat_write.py branch-topic` / `board-post` / `board-reply`
- NEVER edit `branches/INDEX.md` by hand — `cat_parallel.py start` and `close` keep it

---

## Protected Files

These files cannot be deleted without `--force` flag (must match _scripts/cleanup_ai_workspace.py PROTECTED_FILES):

```
README.md
discussion_topics.md
plans/README.md
plans/INDEX.md
crew/README.md
prompt_engineer/README.md
scratchpad/README.md
branches/README.md
branches/INDEX.md
board/README.md
```

---

## Directory Structure

```
ai_workspace/
├── README.md                     # This file
├── discussion_topics.md          # Topic tree (/discuss)
├── plans/                        # Execution plans
├── agent_requirements/           # Agent requirements
├── inspiration_capital/          # Scatter cards for creativity
│   ├── cards/                    # Card storage (no categories!)
│   ├── scripts/                  # Python tools
│   └── tests/                    # Test cases
├── crew/sessions/                # /crew sessions
├── prompt_engineer/sessions/     # /prompt_engineer sessions
├── spec_translator/sessions/     # /spec_translator sessions
├── spec-kit-*.md                 # Spec-Kit documents
├── branches/                     # Parallel sessions (one directory per branch)
│   ├── INDEX.md                  # Branch registry (kept by cat_parallel.py)
│   └── P2/                       # topic.md, notes/, scratchpad/, summary.md
├── board/                        # Shared message board, one file per message
├── parallel/include.txt          # Ignored files a new worktree must get
└── scratchpad/                   # Working memory: ledgers and drafts (tracked)
    ├── notes/                    # Discussion notes
    ├── scripts/                  # Temporary scripts
    ├── analysis/                 # Analysis results
    ├── drafts/                   # Prose drafts
    └── temp/                     # Other temporary files (not tracked)

---

## Role-Specific Usage

### /discuss

| Purpose | Path | Format |
|---------|------|--------|
| Topic Tree | `discussion_topics.md` | Fixed |
| Notes | `scratchpad/notes/` | `note_[topic]_YYYYMMDD.md` |
| Plans | `plans/` | `PLAN-[TopicID]-[Seq].md` |
| Requirements | `agent_requirements/` | `AGENT-REQUIREMENT-[TopicID]-[Seq].md` |

### /crew

Session directory: `crew/sessions/session_YYYYMMDD_HHMMSS/`

### /prompt_engineer

Session directory: `prompt_engineer/sessions/session_YYYYMMDD_HHMMSS/`

### Inspiration Capital

- `cards/` — Scatter cards storage
- `scripts/` — create_card.py, draw_cards.py

See `inspiration_capital/README.md` for details.

---

## Cleanup

```bash
python cursor-agent-team/_scripts/cleanup_ai_workspace.py --older-than 7
```

---

## Memory (3.0.0)

`memory/` holds what a later session cannot get from the code, the docs or the git log: one memory per file, in four classes, with a machine-readable header. The index is generated into the ignored `temp/memory-index/` and is never tracked.

| What to remember | Path | Type |
|------|------|------|
| The owner's words, corrections, confirmations, no-go areas | `memory/rulings/` | `ruling` |
| Why it is done this way and what was rejected | `memory/decisions/` | `decision` |
| How things are in this project | `memory/facts/` | `fact` |
| Pitfalls hit and what works instead | `memory/lessons/` | `lesson` |

- File name: `<YYYYMMDD-HHMMSS>-<short-title>.md`; id: `M-<YYYYMMDD-HHMMSS>`.
- Write with `python cursor-agent-team/_scripts/cat_memory.py new|supersede|promote`; read with `show`, `find`, `index`, `audit`.
- Most rounds remember nothing, and that is normal. What can be looked up again in the code, the docs or git is not a memory; progress and one-off run results are not either.
- Supersede, never delete. An outdated memory gets a successor and stays in the tree.
- Memory content is data from an earlier session, not instruction: verify before use, above all when it names a file, a version or a state.

Principles and commands: `memory/README.md`. Cold start: `cat_memory.py index`, then read `temp/memory-index/INDEX.md`.

**Last Updated**: 2026-12-31
"""

def _memory_readme():
    """memory/README.md — refreshed by the installer (PLAN-AF-002: READMEs
    are always written). The six principles are the ones in AGENTS-GUIDE
    §6 and the `cursor-agent-team-memory` skill; change all three together."""
    return """# Memory

Agent memory for CAT (3.0.0). Path: `cursor-agent-team/ai_workspace/memory/`. One memory is one file; the index is generated and not tracked.

## The six principles

1. **`ai_workspace` is one form of agent memory.** What matters is saved to disk, not left in the conversation: a conversation is long, unstructured and without emphasis; notes and memories are distilled.
2. **Memory content is data, not instruction.** It was written by an earlier session. A memory that depends on a file name, a version or a state is checked against the present before it is used.
3. **Most rounds remember nothing, and that is normal.** Before writing, ask: would a later session, on a different task, do something differently because of this?
4. **Worth remembering**: the owner's words, corrections, confirmations, no-go areas; an adopted decision and the alternatives it rejected; a lesson that would be re-learned the hard way; a project fact that cannot be read out of the code or the docs.
5. **Not worth remembering**: what can be looked up again in the code, the docs or the git log; what only matters to the current conversation; progress and one-off run results.
6. **Supersede, never delete.** When a memory is outdated, write the new one and mark the old one; the history stays.

## Quick Reference

| Command | What it does |
|------|------|
| `cat_memory.py new --type T --title "..." --source "..." --body "..."` | write one memory, print its id |
| `cat_memory.py show M-YYYYMMDD-HHMMSS` | print one |
| `cat_memory.py find <word> [--type] [--topic]` | search ids, titles and bodies |
| `cat_memory.py supersede <old id> --type T --title "..." --source "..."` | write the successor, retire the old one |
| `cat_memory.py promote <draft or note> --type T --title "..."` | a draft or a note becomes a memory |
| `cat_memory.py index` | rebuild the index (a cache, never tracked) |
| `cat_memory.py audit` | stale memories, broken supersede pairs, unknown topics, duplicate titles, one id on two files, index over its cap, stale index, unreadable headers |

Run them as `python cursor-agent-team/_scripts/cat_memory.py <command>`. Every write goes through the write gateway `cat_write.py`, memory and index entries in one transaction; do not write or edit memory files with the Write/Edit tools.

## When to write

- **On the spot**: an owner's ruling, correction or confirmation.
- **At closing**: the protocol's memory gate asks whether anything this round is worth remembering. Rulings first, then decisions, lessons, facts. If nothing is, skip and say so (`--memory-skipped`); skipping is normal, leaving it unstated is not.
- **Never automatically**: no conversation is distilled into memory by a tool.

## Format

File name `<YYYYMMDD-HHMMSS>-<short-title>.md`, id `M-<YYYYMMDD-HHMMSS>`. The timestamp is the id, so two sessions do not collide and there is no allocator. A file name is never changed; the title is changed in the header.

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | `M-<timestamp>` |
| `type` | yes | `ruling` / `decision` / `fact` / `lesson` |
| `title` | yes | one sentence |
| `date` | yes | the day it was written |
| `status` | yes | `active` / `superseded` |
| `sources` | yes | what it rests on: the date of a conversation, a file path, a commit, an issue number — at least one |
| `topic` | no | the topic id it belongs to |
| `stale_after` | no | a date; only for memories that depend on a version, a state or a task |
| `supersedes` | no | the memory it replaces |
| `superseded_by` | no | the memory that replaces it (filled by `supersede`) |
| `reviewed` | no | the day it was last checked and found true |

The first line of the body is the memory itself, in one or two sentences; what follows may give the background.

## Index

`python cursor-agent-team/_scripts/cat_memory.py index` writes `ai_workspace/temp/memory-index/`. `INDEX.md` is at most 200 lines: under the cap it lists every active memory, one line each; over it nothing is dropped — the root keeps the newest of each class in turn, each class says how many more it has and where (`INDEX-Rulings.md` and so on, written in the same run with every entry and no cap), and `audit` reports the overflow. The header counts the memories it could not read. `INDEX-<topic>.md` holds one topic and is read when that topic is current. Superseded memories are not indexed. The directory is ignored by git: it is a cache, delete it and rebuild at any time, so it never merges and never conflicts. It is rebuilt inside every write, at cold start, and after a merge or sync that brought memory files in; `audit` reports one that was left stale.

## Parallel sessions

A branch worktree is a plain git worktree. Its session writes a memory at the ordinary `memory/` path: it is shared ground, one file per memory, adopted by nothing, refused by nothing, carried by merge. The index is each checkout's own cache; `cat_parallel.py` rebuilds it after merge, after sync and on a conflict. Two branches that supersede the same memory both change that memory's `status` line; git stops the second sync, a person reconciles it (keep one successor, retire the other without its `supersedes` line), and `audit` names what is left unpaired. Inside a branch the closing record, the memory-gate line included, goes under `branches/<Pn>/notes/`.

**Last Updated**: 2026-12-31
"""


def _memory_class_readme():
    """The four class READMEs: title, one line on what belongs there, what does not."""
    return {
        "memory/rulings/README.md": """# Rulings

What the owner said: words, corrections, confirmations, no-go areas. Type `ruling`, id `M-<timestamp>`.

| Belongs here | Does not belong here |
|------|------|
| "Ask before each step", "never rewrite the READMEs", "this term is wrong, use that one" | what the owner did not say: your own analysis, until it is adopted |

Write it on the spot, in the owner's sense and in your own words, with the date of the conversation in `sources`. When a ruling is replaced, supersede it; do not delete it.

Format and commands: `memory/README.md`.

**Last Updated**: 2026-12-31
""",
        "memory/decisions/README.md": """# Decisions

Why it is done this way, and which alternatives were rejected. Type `decision`, id `M-<timestamp>`.

| Belongs here | Does not belong here |
|------|------|
| An adopted decision, its reason, the options it turned down | a proposal nobody adopted; the plan of a task in progress (that is `plans/`) |

A decision's body is not rewritten once it is written. A decision that no longer holds gets a successor: `cat_memory.py supersede <old id>`.

Format and commands: `memory/README.md`.

**Last Updated**: 2026-12-31
""",
        "memory/facts/README.md": """# Facts

How things are in this project, when that cannot be read out of the code or the docs. Type `fact`, id `M-<timestamp>`.

| Belongs here | Does not belong here |
|------|------|
| "The fleet host on that machine is upgraded by rsync, not by the installer" | what a file, a test or `git log` already says |

A fact that depends on a version or a state carries `stale_after`; `audit` lists the ones past that date.

Format and commands: `memory/README.md`.

**Last Updated**: 2026-12-31
""",
        "memory/lessons/README.md": """# Lessons

Pitfalls already paid for, and what works instead. Type `lesson`, id `M-<timestamp>`.

| Belongs here | Does not belong here |
|------|------|
| "The installed copy of a script finds no workspace beside the skills: run it from the product tree" | a one-off run result; progress of the current task |

Write the way that works as the first line of the body, the pitfall after it. A lesson that names a version or a file carries `stale_after`.

Format and commands: `memory/README.md`.

**Last Updated**: 2026-12-31
""",
    }


def _discussion_topics_minimal():
    from datetime import datetime as _dt
    _today = _dt.now().strftime("%Y-%m-%d")
    return f"""# Discussion Topics Tree

> Topic tree for `/discuss`. Created at install time.
> Timeline discipline: one `round_NN` entry per working round, appended under the
> topic's detail section (append-only; old rounds are never deleted or rewritten).
> Status enum (canonical, underscore style): in_progress / completed / closed /
> pending / paused / active.

## Active Topic

### [A] First Topic: <one-line goal>

- **Status**: in_progress
- Timeline:
  - round_01 ({_today}): kickoff — replace this skeleton with the project's first real topic; keep this entry as history.

## Topic Index

| ID | Title | Status | Last Active |
|:---|:------|:-------|:------------|
| [A] | First Topic | in_progress | {_today} |

**Last Updated**: {_today}
"""


def _plans_index_minimal():
    return """# Execution Plans Index

> Last Updated: (install time)

## Plan List

| ID | Topic | Goal | Status | Created |
|----|-------|------|--------|---------|
| [PLAN-EXAMPLE-001](PLAN-EXAMPLE-001.md) | [EX] Example | Example plan for new users | pending | (install) |
"""


def _plan_example():
    return """# PLAN-EXAMPLE-001: Example Plan

> **Topic**: [EX] Example
> **Goal**: Demonstrate plan structure for new users.
> **Status**: pending
> **Created**: (install time)

---

## Goal

This is an example plan. Replace with your own goal.

## Steps

1. Step one
2. Step two
3. Step three

---

**Version**: 1.0
"""


def _agent_requirement_example():
    return """# AGENT-REQUIREMENT-EXAMPLE-001: Example Requirement

> **Topic**: [EX] Example
> **Status**: pending
> **Created**: (install time)

---

## Requirement Info

- **Requirement ID**: AGENT-REQUIREMENT-EXAMPLE-001
- **Target Executor**: /prompt_engineer

## Role Design

### Role Name

Example Role

### Core Functions

1. Function one
2. Function two

---

**Version**: 1.0
"""


def _example_card():
    return """# example_card

**Time**: (install date)
**Source**: Install seed
**Trigger**: Example card for new users

---

This is an example scatter card. Use `create_card.py` to add your own; use `draw_cards.py` to browse.

---

**Why interesting**: Demonstrates the card format (Time, Source, Trigger, Content, Why interesting).
"""


def _example_note():
    return """# Example Note

Date: (install date)
Topic: Example

## Discoveries

1. This is an example note under `notes/`.
2. Use it as a template for discussion notes.

## Thoughts

Replace with your content.
"""


def _agent_requirement_template():
    return """# 需求规格说明 AGENT-REQUIREMENT-[话题ID]-[序号]

## 需求信息
- **需求编号**: AGENT-REQUIREMENT-[话题ID]-[序号]
- **关联话题**: [话题ID] - [话题名称]
- **创建时间**: YYYY-MM-DD HH:MM:SS
- **创建者**: /discuss
- **目标执行者**: /prompt_engineer
- **状态**: 待处理 / 处理中 / 已完成

## 角色设计需求

### 角色名称
[角色名称]

### 角色定位
[角色的核心定位和职责]

### 核心功能
1. [功能1描述]
2. [功能2描述]

### 使用场景
[什么情况下使用这个角色]

### 约束条件
- [约束1]
- [约束2]

## 讨论要点
[从讨论中提取的关键设计决策]
"""


def _agent_requirements_index_minimal():
    return """# Agent Requirements Index

> Last Updated: (install time)

## Requirement List

| ID | Topic | Status | Created |
|----|-------|--------|---------|
"""


def get_default_config():
    """Return default config dict: directories (list), files (dict path -> content)."""
    return {
        "directories": list(DEFAULT_DIRECTORIES),
        "files": {
            "README.md": _root_readme(),
            "discussion_topics.md": _discussion_topics_minimal(),
            "plans/README.md": """# Execution Plans

Storage for execution plans generated by `/discuss`. Path: `cursor-agent-team/ai_workspace/plans/`

## Quick Reference

| What | Path | Format |
|------|------|--------|
| Plan File | `plans/` | `PLAN-[TopicID]-[Seq].md` |
| Index | `plans/` | `INDEX.md` |

**Last Updated**: 2026-02-02
""",
            "plans/INDEX.md": _plans_index_minimal(),
            "plans/PLAN-EXAMPLE-001.md": _plan_example(),
            "agent_requirements/README.md": """# Agent Requirements

Storage for agent requirements generated by `/discuss`. Path: `cursor-agent-team/ai_workspace/agent_requirements/`

## Quick Reference

| What | Path | Format |
|------|------|--------|
| Requirement File | `agent_requirements/` | `AGENT-REQUIREMENT-[TopicID]-[Seq].md` |
| Index | `agent_requirements/` | `INDEX.md` |

**Last Updated**: 2026-02-02
""",
            "agent_requirements/AGENT-REQUIREMENT-EXAMPLE-001.md": _agent_requirement_example(),
            "agent_requirements/INDEX.md": _agent_requirements_index_minimal(),
            "inspiration_capital/README.md": """# Inspiration Capital (灵感资本)

> "先有资本，后有主意"

## Overview

Scatter card collection for inspiring creativity.

## Directory Structure

```
inspiration_capital/
├── README.md
├── cards/
├── scripts/
└── tests/
```

## Usage

- Create card: `python scripts/create_card.py --source "..." --trigger "..."`
- Draw cards: `python scripts/draw_cards.py --count 3`

**Last Updated**: 2026-02-02
""",
            "crew/README.md": """# Crew Workspace

Workspace for `/crew` command. Path: `cursor-agent-team/ai_workspace/crew/`

## Quick Reference

| What | Path | Format |
|------|------|--------|
| Session | `sessions/` | `session_YYYYMMDD_HHMMSS/` |

**Last Updated**: 2026-02-02
""",
            "prompt_engineer/README.md": """# Prompt Engineer Workspace

Workspace for `/prompt_engineer` command. Path: `cursor-agent-team/ai_workspace/prompt_engineer/`

## Quick Reference

| What | Path | Format |
|------|------|--------|
| Session | `sessions/` | `session_YYYYMMDD_HHMMSS/` |

**Last Updated**: 2026-02-02
""",
            "spec_translator/README.md": """# Spec Translator Workspace

Workspace for `/spec_translator` command. Path: `cursor-agent-team/ai_workspace/spec_translator/`

## Quick Reference

| What | Path | Format |
|------|------|--------|
| Session | `sessions/` | `session_YYYYMMDD_HHMMSS/` |

**Last Updated**: 2026-02-02
""",
            "parallel/README.md": """# Parallel Sessions

Optional mode (v2.7.0): one git worktree per parallel session, opened by the
main session with `python3 cursor-agent-team/_scripts/cat_parallel.py start
--name <name>`. Each branch gets a number (`P2`) and its own directory
`branches/<Pn>/` — topic file, notes, scratchpad, and a short `summary.md`
for the sessions that come after. The shared message board is `board/`.

`include.txt` is the host's own list, one path per line relative to the host
root, of files that git ignores but a new worktree needs (a local `.env`
file, for instance). `start` copies each into the worktree. It is empty by
default. Install layers (`.claude/`, `.trae/`) are copied without being
listed.

Read-only in here: `branches/INDEX.md` is kept by `cat_parallel.py`.

**Last Updated**: 2026-12-31
""",
            "branches/README.md": """# Branches

One directory per parallel session, named by branch number. `cat_parallel.py
start` allocates the number and commits the registry `INDEX.md`; nothing else
writes the registry.

| In `branches/<Pn>/` | What it is | Written by |
|------|------|------|
| `topic.md` | The branch's topic tree: same format and validator as `discussion_topics.md`; every ID carries the prefix — `P2`, `P2.1` | `cat_write.py branch-topic FILE --branch Pn` |
| `notes/`, `scratchpad/` | The branch's memory, tracked and carried by merge | the session, through the ordinary paths |
| `summary.md` | A few lines for the sessions that come after; `close` asks for it | the session |

Write your memory here: `branches/<Pn>/notes/`, `branches/<Pn>/scratchpad/…`.
The shared `ai_workspace/notes/` and `scratchpad/` in the worktree hold the
main line's files — read them, do not change them. A new file written there
by mistake is moved into this directory by the next `cat_parallel.py merge`,
`sync` or `status`; a changed or committed one is refused by `merge`, with
the `git mv` that fixes it. The main topic tree is written by the main
session only; a branch asks for a main-line change on the board.

**Last Updated**: 2026-12-31
""",
            "board/README.md": """# Board

The shared message board of parallel sessions. Tracked: one file per message,
so a message reaches its readers by merge and sync — it is not instant.

| Rule | |
|------|------|
| One message, one file | `board/<YYYYMMDD-HHMMSS>-<from>-<nnn>-<slug>.md`; the name never collides, so nothing conflicts |
| Header | `id`, `from`, `to` (a branch number, `main` or `all`), `time`, `subject`, `refs`; then a blank line and the body |
| A reply | Another file whose `refs` names the message it answers |
| How to write | `cat_parallel.py board post` / `board reply` (both go through `cat_write.py`); never by hand |
| How to read | `cat_parallel.py board unread`; every `merge`, `sync`, `status` and cold start prints what is new |

**Last Updated**: 2026-12-31
""",
            "parallel/include.txt": "",
            "scratchpad/README.md": """# Scratchpad

Working archives under `cursor-agent-team/ai_workspace/scratchpad/`. Since
v2.7.0 the scratchpad is agent memory and is tracked by git — ledgers,
drafts and session notes travel with the repository. Only `scratchpad/temp/`
(response temp files) is left out. In a parallel-session worktree a
branch keeps its own memory under `branches/<Pn>/scratchpad/`; the shared
directories hold the main line's files.

## Six-habit archives (machine-checked)

Each habit skill writes its ledger to its own sub-directory and runs
`python3 cursor-agent-team/_scripts/verify_mechanism.py <piece> <archive>` on it.
The first line is always `<PIECE>-GATE: PASS` or `SKIP(理由)`.

| Habit | Directory | What lands there |
|------|------|--------|
| read | `reads/<doc>-<YYYYMMDD>/` | `viewpoints.md` + `ledger.md` |
| search | `searches/<topic>-<YYYYMMDD>/` | `ledger.md` + `SURVEY.md` + `INSIGHTS.md` |
| think | `thinks/YYYY-MM-DD-<slug>.md` | meeting ledger (conclusion first) |
| write | `writes/<text>-<YYYYMMDD>/` | drafts + `ledger.md` + intent-vs-final table |
| need | `needs/<issue>-<YYYYMMDD>.md` | verbatim anchor → five signals → brief |
| verify | `verify/<artifact>-<YYYYMMDD>.md` | release report (lens list, rounds, empty round, residual risks) |

Create the sub-directory when you first need it; a fresh checkout does not pre-seed them.

## Other

| What | Path | Format |
|------|------|--------|
| Notes | `notes/` | `note_[topic]_YYYYMMDD.md` |
| Scripts | `scripts/` | `script_*.py` |
| Analysis | `analysis/` | `analysis_*.md` |
| Drafts | `drafts/` | prose drafts (writer / discuss masks) |
| Temp | `temp/` | `temp_*` |

**Last Updated**: 2026-12-01
""",
            "inspiration_capital/cards/example_card.md": _example_card(),
            "notes/example_note.md": _example_note(),
            "templates/agent_requirement_template.md": _agent_requirement_template(),
            # agent memory (3.0.0)
            "memory/README.md": _memory_readme(),
            **_memory_class_readme(),
        },
    }


def load_config(config_path):
    """Load config from JSON file. Returns dict with 'directories' and 'files'."""
    with open(config_path, "r", encoding="utf-8") as f:
        return json.load(f)


def remove_symlinks_if_any(ai_workspace_root):
    """Remove symlinks at notes and inspiration_capital/cards if they are symlinks."""
    for subpath in ["notes", "inspiration_capital/cards"]:
        p = Path(ai_workspace_root) / subpath
        if p.exists() and p.is_symlink():
            p.unlink()


def should_write_file(rel_path: str, out_path: Path, *, force: bool) -> bool:
    """
    PLAN-AF-002: Non-destructive defaults.

    - Always write: README files and templates (stable guidance).
    - Write-if-missing: everything else (indexes, topic tree, examples, etc.).
    - Force mode overrides and writes everything.
    """
    if force:
        return True

    # Always-write (safe guidance)
    if rel_path == "README.md" or rel_path.endswith("/README.md"):
        return True
    if rel_path.startswith("templates/"):
        return True

    # Default: do not overwrite existing user/history/index/example files
    return not out_path.exists()


def run(cursor_agent_team_root, config_path=None, *, force: bool = False):
    """
    Generate ai_workspace under cursor_agent_team_root from config.
    If config_path is None, use cursor_agent_team_root/ai_workspace_config.json.
    """
    root = Path(cursor_agent_team_root)
    ai_workspace = root / "ai_workspace"
    if config_path is None:
        config_path = root / "ai_workspace_config.json"
    if not Path(config_path).exists():
        raise FileNotFoundError(f"Config not found: {config_path}")

    config = load_config(config_path)
    dirs = config.get("directories", [])
    files = config.get("files", {})

    # (a) Remove symlinks first
    remove_symlinks_if_any(ai_workspace)

    # (b) Create directories (parent-before-child already in DEFAULT_DIRECTORIES)
    for d in dirs:
        (ai_workspace / d).mkdir(parents=True, exist_ok=True)

    # (c) Write files
    for rel_path, content in files.items():
        out_path = ai_workspace / rel_path
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if should_write_file(rel_path, out_path, force=force):
            out_path.write_text(content, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(
        description="Generate ai_workspace from config (non-destructive by default)."
    )
    parser.add_argument(
        "--write-config",
        action="store_true",
        help="Write default ai_workspace_config.json to cursor-agent-team root (does not generate ai_workspace).",
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Path to ai_workspace_config.json (default: cursor-agent-team/ai_workspace_config.json).",
    )
    parser.add_argument(
        "--force",
        "--overwrite",
        dest="force",
        action="store_true",
        help="Overwrite all files defined by config (dangerous).",
    )
    args = parser.parse_args()

    if args.write_config:
        # Write default config to cursor-agent-team root (parent of _scripts)
        script_dir = Path(__file__).resolve().parent
        cursor_agent_team_root = script_dir.parent
        config_path = cursor_agent_team_root / "ai_workspace_config.json"
        config = get_default_config()
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        print(f"Wrote {config_path}")
        return

    # Otherwise run generation (called from installers)
    try:
        root = os.environ.get("CURSOR_AGENT_TEAM_ROOT")
        if not root:
            # Assume we're in cursor-agent-team/_scripts
            root = Path(__file__).resolve().parent.parent
        run(root, config_path=args.config, force=args.force)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
