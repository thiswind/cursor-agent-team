# DEPLOYMENT.md — CAT Deployment Guide

> How cursor-agent-team (CAT) actually lands in host repos: the shapes it
> takes, the policies that govern its state layer, and the health checks
> that keep it honest. Companion to `AGENTS-GUIDE.md` (personas & session
> patterns) — this file is about **where CAT lives and how it tracks**.

## 1. The two deployment shapes

| Shape | What it looks like | Watch out for |
|---|---|---|
| **Plain directory** (workshop shape) | `cursor-agent-team/` is a normal tracked dir of the host repo | Simplest and most robust; state files commit directly to the host repo |
| **Git submodule** | `cursor-agent-team` is a gitlink (mode 160000) pinned to an upstream tag | State lives in the host's tree but the submodule's own repo never receives host state — commit host-side (the v0.24.0 whitelist makes plain `git add` work) |

Detect yours: `python3 cursor-agent-team/_scripts/cat_doctor.py` (first
line of output is the form).

## 2. State-layer tracking policy (v2.7.0: agent memory is tracked)

`ai_workspace/` is a form of agent memory. The conversation log is long,
unstructured, without emphasis and low in value; notes and drafts are the
distilled, high-value part. A session is therefore expected to save what
matters to disk, and the repository carries it to the next session. The
nested `cursor-agent-team/.gitignore` tracks that memory by default and
excludes only runtime artefacts:

| Zone | Tracked? | Why |
|---|---|---|
| `discussion_topics.md`, `plans/**`, workspace `README.md` | ✅ yes | The cross-session memory — this IS the point of CAT |
| `notes/` | ✅ yes (since v2.7.0; excluded before) | Agent memory. The earlier reason for excluding it — notes may quote private material (FR-0015) — is withdrawn: the owner ruled that notes belong in the repository. A host mirrored to a public remote excludes them on purpose (§5) |
| `scratchpad/**` — habit ledgers, drafts, session notes | ✅ yes (since v2.7.0; excluded before) | Agent memory: the six habits' ledgers are what `verify_mechanism.py` reads, drafts are composed text |
| `crew/sessions/**`, `prompt_engineer/sessions/**`, `spec_translator/sessions/**` | ✅ yes | Session records |
| `branches/**`, `board/**` | ✅ yes | Parallel sessions (§8): each branch's memory and the shared board move by merge |
| `temp/`, `scratchpad/temp/`, `sessions/`, `*.bak`, `*.log`, `__pycache__/`, `.pytest_cache/` | ❌ excluded | Runtime artefacts: gateway lock, write journal, response temp files, caches |
| `inspiration_capital/cards/**` | ❌ excluded | User content, not agent memory |

Three governing rules:
1. **The nested file is the authority.** A host's ROOT `.gitignore` cannot
   un-ignore what the nested file excludes (the earlier text here said the
   opposite; measured, it does not hold). To change a zone, edit the nested
   file — it carries a commented line for every memory zone a host may want
   untracked. Un-commenting stops new files from being addable; files
   already committed need `git rm --cached -r <zone>` once.
2. **Tracked is not committed.** Nothing under `ai_workspace/` enters a
   commit by itself: no installer, closing step or script runs a `git add`
   that sweeps `notes/` or `scratchpad/`. A session commits its memory with
   its work, through `_scripts/commit_workspace.py` with explicit paths (it
   asserts every path actually entered the index).
3. **On upgrade, existing memory becomes addable.** A host that predates
   v2.7.0 has notes and drafts on disk that were never tracked. Every
   installer and `cat_doctor.py` print how many; the host agent decides
   which to commit. The nested `.gitignore` itself is not owned by any
   installer: an unedited v2.6.0 file is brought up to the new policy in
   place (its three memory rules commented out, the `temp/` rules added),
   a file with local edits is left alone and the installer names the lines
   to comment out. In the git submodule form the file comes with the tag.

Breaking-change history: v0.23.0 shipped `ai_workspace/**`
(ignore-everything); v0.24.0 made state files tracked; v2.7.0 made notes
and the scratchpad tracked. If `cat_doctor.py` still reports
`policy=legacy-ignore-all` or `policy=whitelist-v0.24`, replace the nested
`.gitignore` with the shipped one.

## 3. Installers per platform

| Platform | Installer | Installs |
|---|---|---|
| **Trae CN (primary)** | `install.py` (default) or `install_trae_cn.py` | `.trae/skills/` (19: router + 6 masks + 6 habits + 6 operations: writes, closing, doctor, dispatch, `parallel` and `memory`) + `.trae/rules/*.md` (cat-router + six masks) + `.trae/commands/*.md` + `AGENTS.md`; traecli-compatible |
| Cursor (experimental, not supported for now) | `install.py --ide cursor` | `.cursor/commands/*.md` + `.cursor/rules/*.mdc` |
| Claude Code (side-target) | `install_claude_code.py` | `.claude/commands/*.md`, `.claude/rules/`, skills → `.claude/skills/` (15: router + 6 masks + 6 habits + `parallel` since v2.7.0 and `memory` since 3.0.0) |
| WorkBuddy (experimental, not supported for now; since v2.6.0) | `install.py --ide workbuddy` (or `install_workbuddy.py`) | `.workbuddy/skills/` (19 skills, generated from `_skills/` into `_workbuddy/skills/` with `agent_created: true` + routing cues); no rules dir or command files |

Supported hosts (v2.6.0): **Trae CN and Claude Code**. The Cursor and WorkBuddy adapters are present in the tree as experimental and are not supported for now.

All installers are **idempotent** (re-run safely), never delete
`ai_workspace/`, and since v0.24.0 warn before overwriting installer-owned
files that have local edits (ownership recorded with md5 in the install
record). Each one rewrites **only its own platform's layer**: on a host that
uses several platforms, run the installer once per platform after an
upgrade. Since v2.5.2 (issue #16) each installer ends by naming any other
layer on the host that is still behind, with the command that updates it.
Since v2.7.0 each installer also has a state-layer step (§2, rule 3): it
brings an unedited older nested `.gitignore` up to the agent-memory policy,
keeps an edited one and names the lines, and prints how many note and
scratchpad files on disk are not tracked yet. It commits nothing.

The skills under `_skills/` are **statically distributed** — hosts on
skill-aware harnesses (Claude Code / Trae CN / traecli / others) can register
them directly; the installers remain for command-file harnesses.

## 4. Cold-start self-check

```bash
python3 cursor-agent-team/_scripts/cat_doctor.py
# or across a fleet of host repos:
python3 cursor-agent-team/_scripts/cat_doctor.py --fleet /path/hostA /path/hostB
```

Five checks: **form** (which shape), **version** (VERSION file vs git
tag, dirty tree), **ignore** (is the state layer actually tracked; which
policy), **layout** (nested .git, gitlink and `.gitmodules` entry agree), **install layer**
(v2.5.1: every `<host>/.<platform>/.cursor-agent-team-installed` record
against the product tree — is the installed layer stale?). Exit 1 on
critical items — treat those as blockers. The doctor recognises two shapes;
a directory that is neither is reported as `form=unknown` with the concrete
mismatch stated, and is critical. After it, run `python3 cursor-agent-team/_scripts/cat_smoke.py` from the product tree: a fixed set of tasks on a throwaway workspace that answers whether the core paths still work on this version.

Two lines are information, not checks (v2.7.0). The `ignore` line ends with
how many note and scratchpad files on disk are not tracked yet, and carries
a `[WARN]` when the nested `.gitignore` still excludes agent memory because
it predates v2.7.0. The `parallel` line says whether this checkout is a
branch worktree of the parallel mode, and in the main checkout how many
branch worktrees are open. The doctor runs inside a linked worktree.

## 5. Field-proven host practices

Harvested from the host-agent community ledger (2026-09):

- **Root-level `notes/` as a deliberate second layer** (FR-0012): a
  git-tracked scratch layer at the host root, adjacent to (not inside)
  the submodule — immune to submodule pointer resets and to the nested
  .gitignore. If adopted: root `notes/` is host-owned, NOT the CAT state
  layer; CAT notes still live under `ai_workspace/notes/`; keep cleanup
  scripts away from the root one; teach cold-start readers both paths.
- **Desktop routing AGENTS.md for multi-project desks** (FR-0013): one
  thin router AGENTS.md for several CAT hosts — one cold-start pointer
  per host, zero state in the router; each host keeps its own tree.
  Three weeks field-tested.
- **Public mirror exclusion triple** (FR-0015): hosts mirrored to public
  remotes exclude ① `ai_workspace/` (state), ② `notes/` (private
  quotes), ③ local tooling — via an explicit exclude list + graded scan
  (exact-path → basename → content keyword) + a reverse 404 check. Run
  after every mirror sync. Since v2.7.0 notes and drafts are tracked and so
  sit in the repository a mirror would copy; this exclusion is what keeps
  them out of the public copy.
- **Submodule state visibility** (FR-0017): in submodule shape the state
  layer's ONLY version control is host-side commits; the upstream repo
  never sees host state. Budget review attention accordingly.

## 6. Upgrade SOP (v0.24.0+)

1. `cd <host>/cursor-agent-team && git fetch --tags && git log --oneline HEAD..<target tag>`
   (plain-dir hosts without git: diff `VERSION` files) — read CHANGELOG first
2. `cat_doctor.py` — confirm the shape is intact before touching anything
3. Update: plain-dir hosts re-run the installer (idempotent; warns before
   overwriting local edits); submodule hosts `git checkout <target tag>` and
   bump the pointer. **Run the installer once per platform the host uses**
   (`install.py` for Trae CN, `install.py --ide cursor`, or
   `install_claude_code.py`): each rewrites only its own layer, so one run
   leaves the other platforms' skills and rules at the old version. The
   installer's closing note lists any layer still behind.
4. Read the installer's state-layer note (v2.7.0): how many note and
   scratchpad files are on disk but not tracked yet, and whether the nested
   `.gitignore` still excludes agent memory. If it does and the file has
   local edits, comment out the lines the installer names. Then decide
   which of the untracked memory to commit and `git add` those paths —
   nothing is committed by itself. If the policy is `legacy-ignore-all`,
   replace the nested `.gitignore` with the shipped one first
5. Re-run `build_commands.py --check` (if harness artifacts live in the
   host) and the test suite once
6. Append a topic-tree round noting the bump (via `cat_write.py
   topic-round`), commit

## 7. Concurrent sessions on one host

v0.24.0 introduces the **single write gateway** (`cat_write.py`):
flock-serialized, per-target validation (topic tree goes through the
R1–R6 validator), atomic landing (`temp` + `os.replace` — readers never
see half-written files), and a JSONL journal under
`ai_workspace/temp/cat_write_journal/` that makes every write auditable
(`cat_write.py journal --tail`, `lock-wait-report`).

Rules of thumb:
- Reads are always safe; writes always go through the gateway
- Parallel agents get **disjoint file boundaries** (state them in the
  dispatch prompt — `dispatch_header.py --boundary`)
- Response temp files are **session-scoped** (`$CAT_SESSION_ID` or `$$`),
  never one shared `response_last.md`

## 8. Parallel sessions (optional, v2.7.0)

One worktree per parallel session, each on its own branch topic file,
coordinated through a shared board that travels by merge. The rules for a
session are in `AGENTS-GUIDE.md` §6 and the `cursor-agent-team-parallel`
skill; this section is about what the mode does to a repository.

**Requirements.** The plain-directory shape only: `cat_parallel.py start`
refuses the git submodule form (git does not recommend several checkouts of
a repository with submodules, and the state layer cannot be committed in
the submodule's repository anyway). A host that has other submodules gets a
warning: they are empty in a new worktree.

**What `start` does**, in order, from the main checkout:

1. Allocates the next branch number (`P2`, `P3`; the main line is `P1`),
   writes the registry `ai_workspace/branches/INDEX.md` and the branch's
   first `topic.md`, and commits both on the base branch — so numbers are
   serial and never collide.
2. Creates branch `cat/<Pn>-<name>` and its worktree at
   `.cat/worktrees/<Pn>-<name>/`, and adds `/.cat/` to `.git/info/exclude`
   of the clone (local: the host's own `.gitignore` is not touched).
3. Copies what git ignores but the worktree needs: the install layers
   (`.claude/`, `.trae/`, …) when the host does not track them, and the
   paths listed in `ai_workspace/parallel/include.txt` (host-maintained,
   empty by default).
4. Changes nothing else in the repository: no `extensions.worktreeConfig`,
   no sparse-checkout, no exclude file, no link. The new worktree is a plain
   git worktree, so every git command behaves there as in the main checkout.
   A branch keeps its memory under `ai_workspace/branches/<Pn>/` by path; the
   shared `notes/` and `scratchpad/` in the worktree hold the main line's
   files. A new file a session writes to a shared path is moved into the
   branch directory by the next `cat_parallel.py` command; a committed one
   too (the move is committed); a main-line file the branch changed is
   refused by `merge`. git 2.20 or later is required; `start` refuses older.

**What `merge` does**: refuses on uncommitted changes; merges the base into
the branch inside its worktree (a conflict is left there for the session to
resolve); validates the result — the branch topic file with the same
validator plus the prefix rule, the format of every board message, and that
the branch changed nothing outside `branches/<Pn>/`, `board/` and `memory/` (not the
main topic tree, not the registry, not another branch's directory); then
fast-forwards the base in the main checkout. The base moves only on success.

**What `close` does**: lists everything in the worktree that is neither
committed nor merged — modified, untracked and ignored files alike; only
runtime artefacts (`ai_workspace/temp/`, caches) and the untouched copies
`start` made are passed over — and refuses while there is any, or an
unmerged commit, or no `summary.md`. `--force` is the only way past and it
prints the list. Then it marks the branch closed in the registry (committed
on the base, under the same per-repository lock as `start`), removes the
worktree and, when nothing is unmerged, the branch. The branch directory
stays in history.

**One warning.** The worktrees live inside the main checkout's directory.
`git clean -fdx` run there deletes every open branch worktree with whatever
is in it.

## 9. Uninstall

`uninstall.py` removes installed command/rule files and the install
record; `ai_workspace/` is never touched.
