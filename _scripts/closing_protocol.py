#!/usr/bin/env python3
"""Closing Protocol - One-command session wrap-up (G8).

Orchestrates the seven closing steps (the first five were prompt paragraphs,
AGENTS-GUIDE sec.4; step 4, the memory gate, came with agent memory in 3.0.0),
stopping at the first failure with a recovery hint:

  1. topic-tree round   : if --tree-file given, land it via validate_topic_tree
                          (skip if omitted); report uncommitted-checks hint
  2. verify             : if --verify-file given, run verify_response on it
  3. notes              : if --note given, append to notes/ (via cat_write)
  4. memory gate (3.0.0): was anything this round worth remembering? The
                          session answers in one of two ways: --memory ID...
                          (written with cat_memory.py) or --memory-skipped
                          REASON. Either answer is written to the closing
                          note (via cat_write). The gate is DECIDED before
                          any step runs: with no answer nothing has been
                          written when the protocol stops, so a rerun with
                          the answer writes no second note
  5. snapshot           : refresh the handoff snapshot note (create only if
                          --snapshot-title given)
  6. commit             : run commit_workspace.py (add -f + assert + commit);
                          the --memory files are committed with the rest
  7. round-audit        : warning only — product commits in the --audit-since
                          window that produced no new topic-tree round

Usage:
  python closing_protocol.py --tree-file /tmp/tree.md --note "did X" \
      --note-file project.md --verify-file response.md --verify-phases 4 \
      --commit-msg "feat: X"

Exit codes: 0 all ok, 1 any step failed (see output for recovery hint).
"""

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent


def _locate_product(script_dir: Path) -> Path:
    """cursor-agent-team/ root, from any install location (canonical _scripts/,
    _skills/<op>/scripts/, or <host>/.trae/skills/<op>/scripts/). Walk up to the
    nearest ancestor named cursor-agent-team that holds _scripts/ and
    ai_workspace/. CAT_PRODUCT_ROOT overrides. Refuses rather than guessing —
    the closing protocol must never run against a skill dir (host #38 FR)."""
    env_root = os.environ.get("CAT_PRODUCT_ROOT")
    if env_root:
        p = Path(env_root).expanduser().resolve()
        if (p / "_scripts").is_dir():
            return p
        raise SystemExit(f"closing_protocol: CAT_PRODUCT_ROOT={env_root} has no _scripts/")
    for anc in script_dir.parents:
        if anc.name == "cursor-agent-team" and (anc / "_scripts").is_dir() and (anc / "ai_workspace").is_dir():
            return anc                                      # inside the product
        if (anc / ".trae").is_dir() or (anc / ".claude").is_dir() or (anc / ".git").exists():
            # candidate host root (installed form lives in the HOST tree)
            cat = anc / "cursor-agent-team"
            if (cat / "_scripts").is_dir() and (cat / "ai_workspace").is_dir():
                return cat
    raise SystemExit(
        "closing_protocol: cannot locate cursor-agent-team/ from "
        f"{script_dir}; set CAT_PRODUCT_ROOT=<path to cursor-agent-team>")


PRODUCT = _locate_product(SCRIPT_DIR)
SCRIPTS = PRODUCT / "_scripts"             # the scripts this protocol calls live here
WORKSPACE = PRODUCT / "ai_workspace"
PY = sys.executable or "python3"


def run_step(name, fn):
    print(f"[closing] step {name} ...", flush=True)
    try:
        ok, info = fn()
    except Exception as e:
        ok, info = False, [f"exception: {e}"]
    if ok:
        print(f"[closing] step {name}: OK" + (f" — {info}" if info else ""))
    else:
        print(f"[closing] step {name}: FAILED")
        for i in ([info] if isinstance(info, str) else info):
            print(f"    {i}")
        print(f"[closing] STOPPED at step {name}. Fix the issue, re-run "
              f"from this step (earlier steps are already done).")
    return ok


def _gateway_info(r) -> str:
    """What the gateway says about a write: its `message`, not the last
    line of its pretty-printed JSON (which is a bare brace)."""
    try:
        d = json.loads(r.stdout)
    except (ValueError, AttributeError):
        return (r.stdout.strip() or r.stderr.strip() or f"exit {r.returncode}").splitlines()[-1]
    if isinstance(d, dict):
        if d.get("ok"):
            return str(d.get("message") or "ok")
        return "; ".join(str(e) for e in d.get("errors", [])) or f"exit {r.returncode}"
    return (r.stdout.strip() or r.stderr.strip() or f"exit {r.returncode}").splitlines()[-1]


def step_tree(args):
    if not args.tree_file:
        uncommitted = (WORKSPACE / "temp" / "discussion_topics.md.new")
        hint = ("no --tree-file given — if you have pending topic-tree "
                f"changes, pass them; stale file exists: {uncommitted.exists()}")
        return True, hint
    r = subprocess.run(
        [PY, str(SCRIPTS / "cat_write.py"), "--wait", "30", "topic-round",
         args.tree_file] + (["--force"] if args.force else []),
        capture_output=True, text=True)
    ok = r.returncode == 0
    info = _gateway_info(r)
    return ok, info


def _branch_id() -> str:
    """Inside a parallel branch worktree (v2.7.0) the product sits in a worktree
    on branch cat/<Pn>-<name>; the closing record is then the branch's own and
    lives under branches/<Pn>/notes/, or merge would refuse it as a change to a
    main-line file. -> the branch number, or "" in the main checkout."""
    try:
        sys.path.insert(0, str(SCRIPTS))
        import cat_parallel as cp
        rule = cp.TOPIC_BRANCH_RE
    except Exception:
        rule = re.compile(r"^cat/(P[1-9][0-9]*)-(.+)$")
    r = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"],
                       capture_output=True, text=True, cwd=str(PRODUCT.parent))
    m = rule.match(r.stdout.strip()) if r.returncode == 0 else None
    return m.group(1) if m else ""


def _note_dir() -> Path:
    bid = _branch_id()
    return (WORKSPACE / "branches" / bid / "notes") if bid else (WORKSPACE / "notes")


def _note_gateway_args() -> list:
    bid = _branch_id()
    return ["--branch", bid] if bid else []


def _last_note_lines(note_file: str, n: int) -> list:
    """The last n non-empty lines of the closing note, newest last."""
    path = _note_dir() / note_file
    if not path.is_file():
        return []
    lines = [re.sub(r"^- \[[^\]]*\] ", "", l.strip())          # drop the gateway's "[stamp] "
             for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    return lines[-n:]


def gate_precheck(args) -> list:
    """Decide the memory gate BEFORE any step writes anything: a pure check
    of the arguments plus the existence (and uniqueness, and active state)
    of the ids. -> [] when the gate is answered, else the errors."""
    sys.path.insert(0, str(SCRIPTS))
    try:
        import cat_memory as cm
    except Exception as e:  # pragma: no cover
        return [f"cat_memory.py could not be imported: {e}"]
    _ok, line = cm.gate_line(args.memory, args.memory_skipped, WORKSPACE)
    return [] if _ok else line


def step_verify(args):
    if not args.verify_file:
        return True, "skipped (no --verify-file)"
    r = subprocess.run(
        [PY, str(SCRIPTS / "verify_response.py"),
         "--phases", str(args.verify_phases), "--file", args.verify_file,
         "--stamp"],
        capture_output=True, text=True)
    ok = r.returncode == 0
    return ok, _gateway_info(r)


def step_note(args):
    if not args.note:
        return True, "skipped (no --note)"
    note_file = args.note_file or "closing-log.md"
    if args.note.strip() in _last_note_lines(note_file, 2):     # itself, or itself + the gate line
        return True, "skipped (this note is already the last line: a rerun writes nothing twice)"
    # cat_write notes: --append MSG FILE (message first, then the target file)
    r = subprocess.run(
        [PY, str(SCRIPTS / "cat_write.py"), "--wait", "30", "notes",
         "--append", args.note, note_file] + _note_gateway_args(),
        capture_output=True, text=True)
    ok = r.returncode == 0
    return ok, _gateway_info(r)


def step_memory(args):
    """Step 4 (agent memory, 3.0.0). The gate has to be answered; the answer
    does not have to be a memory. Rulings first, then decisions, lessons,
    facts. Skipping is normal and is written down as skipped."""
    sys.path.insert(0, str(SCRIPTS))
    try:
        import cat_memory as cm
    except Exception as e:  # pragma: no cover
        return False, [f"cat_memory.py could not be imported: {e}"]
    _ok, line = cm.gate_line(args.memory, args.memory_skipped, WORKSPACE)
    note_file = args.note_file or "closing-log.md"
    if _last_note_lines(note_file, 2) and _last_note_lines(note_file, 1)[0] == line:
        return True, "skipped (this gate line is already the last line of the closing note)"
    r = subprocess.run(
        [PY, str(SCRIPTS / "cat_write.py"), "--wait", "30", "notes",
         "--append", line, note_file] + _note_gateway_args(),
        capture_output=True, text=True)
    return r.returncode == 0, _gateway_info(r)


def step_snapshot(args):
    if not args.snapshot_title:
        return True, "skipped (no --snapshot-title)"
    notes = _note_dir()                 # the branch's own notes inside a branch worktree
    notes.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    existing = sorted(notes.glob(f"{today}-snapshot*.md"))
    for old in existing:                     # a rerun reuses the snapshot it already wrote
        try:
            if old.read_text(encoding="utf-8").splitlines()[0].strip() == f"# {args.snapshot_title}".strip():
                args.snapshot_path = old
                return True, f"reused {old.relative_to(PRODUCT.parent)} (already written by an earlier run)"
        except (OSError, UnicodeDecodeError):
            continue
    path = notes / f"{today}-snapshot-{len(existing) + 1:02d}.md"
    body = (
        f"# {args.snapshot_title}\n\n"
        f"> Handoff snapshot written by closing_protocol.py — {datetime.now().isoformat(timespec='seconds')}\n\n"
        "## What this session did\n\n- (fill in 3-5 bullets; this snapshot is the one state file you\n"
        "  rewrite with your own tools: the gateway appends, it does not edit a note in place)\n\n"
        "## Where things stand\n\n- topic tree: \n- plans: \n\n"
        "## Next session should\n\n- \n"
    )
    path.write_text(body, encoding="utf-8")
    args.snapshot_path = path
    return True, f"wrote {path.relative_to(PRODUCT.parent)}"


def _uncommitted(path) -> bool:
    """Is this file (relative to the host root) new or changed?"""
    r = subprocess.run(["git", "status", "--porcelain", "--", str(path)],
                       capture_output=True, text=True, cwd=str(PRODUCT.parent))
    return r.returncode != 0 or bool(r.stdout.strip())


def _memory_uncommitted() -> list:
    """Memory files that are new or changed, as paths relative to the host
    root (what commit_workspace.py takes). File by file on purpose: the
    helper asserts per path, and a directory path does not pass that."""
    if not (WORKSPACE / "memory").is_dir():
        return []
    r = subprocess.run(
        ["git", "status", "--porcelain", "-z", "--untracked-files=all", "--",
         str(WORKSPACE / "memory")],
        capture_output=True, text=True, cwd=str(PRODUCT.parent))
    if r.returncode != 0:
        return []
    # git prints them relative to the host root, which is the form the helper takes
    return [entry[3:] for entry in r.stdout.split("\0") if entry.strip()]


def step_commit(args):
    if args.no_commit:
        return True, "skipped (--no-commit)"
    # commit_workspace.py takes explicit paths and touches nothing else, so
    # hand it exactly what this protocol wrote: the topic tree (if a round was
    # landed) and the note (if one was appended), relative to the host root.
    # (From the protocol's first release, v0.24.0, it was called with no
    # paths at all and the step always failed on argparse — hidden behind
    # the --wait defect, which failed one step earlier.)
    written = []
    if args.tree_file:
        written.append((WORKSPACE / "discussion_topics.md").relative_to(PRODUCT.parent))
    if args.note or args.memory or args.memory_skipped:      # the note, or the gate line, or both
        written.append((_note_dir() / (args.note_file or "closing-log.md")).relative_to(PRODUCT.parent))
    # v2.7.0: notes are agent memory and tracked, so the handoff snapshot
    # written in step 4 is committed with the round (it stayed untracked before)
    if getattr(args, "snapshot_path", None):
        written.append(args.snapshot_path.relative_to(PRODUCT.parent))
    # memory files are tracked state (3.0.0): a ruling written on the spot
    # during the round is committed with the round, whether or not --memory names it
    written += _memory_uncommitted()
    # a rerun of a closing whose lines were already written leaves nothing new to commit
    written = [w for w in written if _uncommitted(w)]
    if not written:
        return True, ("skipped (nothing written this round: no --tree-file, no --note, "
                      "no --snapshot-title, no --memory)")
    msg = args.commit_msg or f"chore: CAT session closing {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    r = subprocess.run(
        [PY, str(SCRIPTS / "commit_workspace.py")] + [str(w) for w in written] + ["-m", msg],
        capture_output=True, text=True,
        cwd=str(PRODUCT.parent))
    ok = r.returncode == 0
    tail = (r.stdout.strip().splitlines() or [r.stderr.strip()])
    info = tail[-1] if tail else ""
    return ok, info


# Product paths whose change without a topic-tree round is a state gap.
# plans/ and notes/ are excluded on purpose: checkbox ticks and note appends
# are legitimate light-weight state writes that need no round of their own.
PRODUCT_PATHS = ("_scripts/", "_trae_cn/", "_cursor/", "_claude/",
                 "SUBAGENT-DISPATCH.md", "AGENTS-GUIDE.md")


def audit_round_vs_commits(since: str = "12 hours ago") -> tuple[bool, list]:
    """Step 6 (RFC-002 follow-up, 2026-11-30): commits that touched product
    paths but produced no new topic-tree round are a state gap — the 11-09
    migration session shipped v0.26–v0.29 with zero rounds (13-day gap).
    Warning-level: the closing session decides, the script only surfaces it."""
    import re
    host = PRODUCT.parent
    def git(*a):
        r = subprocess.run(["git", *a], capture_output=True, text=True, cwd=str(host))
        return r.returncode, r.stdout.strip()
    rc, log = git("log", "--since", since, "--format=%H", "--",
                  str(PRODUCT.relative_to(host)))
    if rc or not log:
        return True, "no product commits in window"
    shas = log.split()
    product_shas = []
    for sha in shas:
        _, files = git("show", "--format=", "--name-only", sha)
        rel = [f.replace(str(PRODUCT.relative_to(host)) + "/", "", 1)
               for f in files.split() if f.startswith(str(PRODUCT.relative_to(host)))]
        if any(p.startswith(PRODUCT_PATHS) or
               (p.count("/") == 0 and p.endswith(".md")) for p in rel):
            product_shas.append(sha)
    if not product_shas:
        return True, "no product-path commits in window"
    tree = WORKSPACE / "discussion_topics.md"
    first = product_shas[-1]
    _, old_tree = git("show", f"{first}^:{tree.relative_to(host)}")
    def rounds(t):
        return set(re.findall(r"^\s*[-*]\s*round_(\w+)", t, re.M))
    new_r = rounds(tree.read_text(encoding="utf-8") if tree.exists() else "")
    old_r = rounds(old_tree) if old_tree else set()
    added = new_r - old_r
    if added:
        return True, f"{len(product_shas)} product commits, rounds added: {sorted(added)[:3]}"
    return True, [f"WARNING: {len(product_shas)} product commits since {since} "
                  f"({product_shas[0][:7]}..{product_shas[-1][:7]}) but NO new "
                  f"topic-tree round — the 11-09 gap pattern. Land a round or "
                  f"decide explicitly why not."]


def step_round_audit(args):
    ok, info = audit_round_vs_commits(args.audit_since)
    return ok, info


def main() -> int:
    p = argparse.ArgumentParser(description="One-command session wrap-up (seven steps)")
    p.add_argument("--tree-file", help="new topic-tree content file to land via validator")
    p.add_argument("--force", action="store_true", help="pass --force to the topic-tree update")
    p.add_argument("--verify-file", help="response file to verify (with --stamp)")
    p.add_argument("--verify-phases", type=int, default=4)
    p.add_argument("--note", help="closing note text to append to notes/")
    p.add_argument("--note-file", default="closing-log.md",
                   help="notes file name (default closing-log.md)")
    p.add_argument("--memory", action="append", metavar="ID",
                   help="memory id(s) recorded this round (cat_memory.py new / supersede / promote)")
    p.add_argument("--memory-skipped", dest="memory_skipped", metavar="REASON",
                   help="nothing worth remembering this round; REASON goes into the closing note")
    p.add_argument("--snapshot-title", help="title for a handoff snapshot note")
    p.add_argument("--commit-msg", help="commit message for step 6")
    p.add_argument("--no-commit", action="store_true", help="skip step 6")
    p.add_argument("--audit-since", default="12 hours ago",
                   help="window for the round-vs-commit audit (step 7)")
    args = p.parse_args()

    steps = [
        ("1/7 topic-tree", lambda: step_tree(args)),
        ("2/7 verify", lambda: step_verify(args)),
        ("3/7 note", lambda: step_note(args)),
        ("4/7 memory", lambda: step_memory(args)),
        ("5/7 snapshot", lambda: step_snapshot(args)),
        ("6/7 commit", lambda: step_commit(args)),
        ("7/7 round-audit", lambda: step_round_audit(args)),
    ]
    # The memory gate is decided first, before any step writes anything: a
    # session that has not answered it stops with nothing written, and the
    # rerun with the answer does not write the note twice.
    gate_errors = gate_precheck(args)
    if gate_errors:
        for e in gate_errors:
            print(f"    {e}")
        print("[closing] NOT STARTED: the memory gate is not answered and nothing was written. "
              "Fix: cat_memory.py new --type ... --title ... --source ... --body ..., then pass "
              "--memory <id>; or --memory-skipped \"REASON\".")
        print(json.dumps({"closing": "not-started", "steps": {"4/7 memory": "undecided"}},
                         ensure_ascii=False))
        return 1

    report = {}
    for name, fn in steps:
        ok = run_step(name, fn)
        report[name.split()[0]] = "ok" if ok else "FAILED"
        if not ok:
            print(json.dumps({"closing": "stopped", "steps": report},
                             ensure_ascii=False))
            return 1
    print(json.dumps({"closing": "complete", "steps": report},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
