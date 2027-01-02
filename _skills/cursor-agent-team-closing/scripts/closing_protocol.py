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
  6. commit             : use commit_workspace.py (private index, verified tree);
                          the --memory files are committed with the rest
  7. round-audit        : warning only — product commits in the --audit-since
                          window that produced no new topic-tree round

Usage:
  python closing_protocol.py --tree-file /tmp/tree.md --tree-base "$BASE" --note "did X" \
      --note-file project.md --verify-file response.md --verify-phases 4 \
      --memory-skipped "no new decisions" --commit-msg "feat: X"

Exit codes: 0 all ok, 1 any step failed (see output for recovery hint).
"""

import argparse
import hashlib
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
        print(f"[closing] STOPPED at step {name}. Earlier writes may remain on disk. "
              "Inspect HEAD, staging and those files before retrying. Save only confirmed paths.")
    return ok


def _gateway_info(r) -> str:
    """What the gateway says about a write: its `message`, not the last
    line of its pretty-printed JSON (which is a bare brace)."""
    try:
        d = json.loads(r.stdout)
    except (ValueError, AttributeError):
        return (r.stdout.strip() or r.stderr.strip() or f"exit {r.returncode}").splitlines()[-1]
    if isinstance(d, dict):
        if d.get("ok", d.get("success")):
            return str(d.get("message") or "ok")
        return "; ".join(str(e) for e in d.get("errors", [])) or f"exit {r.returncode}"
    return (r.stdout.strip() or r.stderr.strip() or f"exit {r.returncode}").splitlines()[-1]


def step_tree(args):
    if args.tree_file and not args.tree_base:
        return False, "missing --tree-base: run cat_write.py topic-read NEW_DRAFT and reapply changes"
    if not args.tree_file:
        uncommitted = (WORKSPACE / "temp" / "discussion_topics.md.new")
        hint = ("no --tree-file given — if you have pending topic-tree "
                f"changes, pass them; stale file exists: {uncommitted.exists()}")
        return True, hint
    bid = args.bid
    op = ["branch-topic", "--branch", bid] if bid else ["topic-round"]
    r = subprocess.run(
        [PY, str(SCRIPTS / "cat_write.py"), "--wait", "30"] + op +
        [args.tree_file, "--base", args.tree_base] + (["--force"] if args.force else []),
        capture_output=True, text=True)
    if r.returncode == 0:
        receipt = json.loads(r.stdout)
        args.owned[args.tree_path] = receipt["after"]
        args.owned.update({Path(p): h for p, h in receipt.get("archives", {}).items()})
    return r.returncode == 0, _gateway_info(r)


def _branch_id() -> str:
    import cat_write
    bid = cat_write._current_branch_id()
    return "" if bid == "main" else bid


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
    return _append(args, args.note)


def _append(args, text):
    r = subprocess.run(
        [PY, str(SCRIPTS / "cat_write.py"), "--wait", "30", "notes",
         "--append", text, args.note_file, "--base", args.note_base] + _note_gateway_args(),
        capture_output=True, text=True)
    if r.returncode == 0:
        args.note_base = json.loads(r.stdout)["after"]
        args.owned[args.note_path] = args.note_base
    return r.returncode == 0, _gateway_info(r)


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
    if not _ok:
        return False, line
    note_file = args.note_file or "closing-log.md"
    if _last_note_lines(note_file, 2) and _last_note_lines(note_file, 1)[0] == line:
        return True, "skipped (this gate line is already the last line of the closing note)"
    return _append(args, line)


def step_snapshot(args):
    if args.summary is not None:
        import cat_write
        args.owned[args.summary_path] = cat_write.create_summary(args.bid, args.summary)
    if not args.snapshot_title:
        return True, "wrote summary.md" if args.summary else "skipped (no --snapshot-title)"
    notes = _note_dir()                 # the branch's own notes inside a branch worktree
    notes.mkdir(parents=True, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    existing = sorted(notes.glob(f"{today}-snapshot*.md"))
    for old in existing:                     # a rerun reuses the snapshot it already wrote
        try:
            if old.read_text(encoding="utf-8").partition("\n")[0].strip() == f"# {args.snapshot_title}".strip():
                if not args.no_commit:
                    _require_clean(args.root, old)
                return True, f"reused {old.relative_to(PRODUCT.parent)} (already written by an earlier run)"
        except (OSError, UnicodeDecodeError):
            continue
    number = max((int(m[1]) for f in existing if
                  (m := re.search(r"-snapshot-(\d+)\.md$", f.name))), default=0) + 1
    path = notes / f"{today}-snapshot-{number:02d}.md"
    body = (
        f"# {args.snapshot_title}\n\n"
        f"> Handoff snapshot written by closing_protocol.py — {datetime.now().isoformat(timespec='seconds')}\n\n"
        "## What this session did\n\n- (fill in 3-5 bullets; this snapshot is the one state file you\n"
        "  rewrite with your own tools: the gateway appends, it does not edit a note in place)\n\n"
        "## Where things stand\n\n- topic tree: \n- plans: \n\n"
        "## Next session should\n\n- \n"
    )
    if not args.no_commit:
        _require_clean(args.root, path)
        import commit_workspace as cw
        cw.require_addable(args.root, [str(path.relative_to(args.root))])
    with path.open("x", encoding="utf-8") as stream:
        stream.write(body)
    args.owned[path] = hashlib.sha256(body.encode()).hexdigest()
    return True, f"wrote {path.relative_to(PRODUCT.parent)}"


def _head_bytes(root, path):
    import commit_workspace as cw
    if path.resolve() != path:
        raise ValueError(f"cannot attribute a linked path: {path}")
    name = str(path.relative_to(root))
    cw.require_unstaged(root, [name])
    if not cw.head(root) or not cw.git(root, "ls-tree", "-z", "HEAD", "--", name):
        return None
    return cw.git(root, "cat-file", "blob", "HEAD:" + name)


def _require_clean(root, path):
    import commit_workspace as cw
    old = _head_bytes(root, path)
    if (old != (path.read_bytes() if path.exists() else None)
            or cw.git(root, "diff", "--name-only", "-z", "--", str(path.relative_to(root)))):
        raise ValueError(f"pre-existing edits in {path}. Review and save them separately, then retry.")


def _memory_claims(args):
    """Only explicit active IDs with matching gateway bytes. A supersede
    also owns the exact retirement of its predecessor, never its other edits."""
    import cat_memory as cm
    import commit_workspace as cw
    if not args.memory:
        return
    history = {}
    for journal in sorted((WORKSPACE / "temp/cat_write_journal").glob("journal-*.jsonl")):
        with journal.open(encoding="utf-8") as stream:
            for line in stream:
                entry = json.loads(line)
                if entry.get("op") == "memory" and entry.get("outcome") in ("ok", "unverified"):
                    for rel in entry.get("receipts", {}):
                        history.setdefault(rel, []).append(entry)
    records = cm.load_all(WORKSPACE)

    def claim(rec, retirement=None):
        """Walk the latest contiguous gateway changes back to HEAD or creation.
        Only the very transaction creating a successor may claim a retirement."""
        old = _head_bytes(args.root, rec.path)
        base = hashlib.sha256(old).hexdigest() if old is not None else "missing"
        wanted = current = cw.digest(rec.path)
        if wanted == "missing":
            raise ValueError(f"memory disappeared: {rec.rel}")
        if current == base and retirement is None:
            return
        for entry in reversed(history.get(rec.rel, [])):
            prior = entry.get("bases", {}).get(rec.rel)
            if entry["outcome"] != "ok" or not prior or entry["receipts"][rec.rel] != current:
                break
            if retirement is not None:
                if entry is not retirement:
                    break
                retirement = None
            elif entry["label"] == "supersede" and prior == "missing":
                prev = cm.find_by_id(rec.fields.get("supersedes"), records)
                if (not prev or prev.status != "superseded" or prev.id == rec.id
                        or prev.fields.get("superseded_by") != rec.id):
                    raise ValueError(f"cannot identify the superseded memory for {rec.id}")
                claim(prev, entry)
            elif entry["label"] not in ("new", "promote", "promote-fill"):
                break
            if prior == base:
                args.owned[rec.path] = wanted
                return
            if prior == "missing":
                break
            current = prior
        raise ValueError(f"unverified memory edits: {rec.rel}. Review and commit separately.")

    for mid in args.memory:
        rec = cm.find_by_id(mid, records)
        if not rec or not rec.active:
            raise ValueError(f"memory ownership changed: {mid}")
        claim(rec)


def prepare_commit(args):
    import commit_workspace as cw
    args.owned = {}
    if not args.note_file or Path(args.note_file).name != args.note_file or args.note_file.startswith("."):
        raise ValueError("--note-file must be a bare file name")
    args.bid = bid = _branch_id()
    if args.summary is not None:
        from _parallel_validation import has_summary
        if not bid or not has_summary(args.summary):
            raise ValueError("--summary requires a branch and a non-heading body")
        args.summary_path = WORKSPACE / "branches" / bid / "summary.md"
        if args.summary_path.exists() or args.summary_path.resolve() != args.summary_path:
            raise ValueError("summary.md already exists or is linked. Review and commit it separately.")
    args.tree_path = (WORKSPACE / "branches" / bid / "topic.md" if bid
                      else WORKSPACE / "discussion_topics.md")
    args.note_path = _note_dir() / args.note_file
    args.note_base = cw.digest(args.note_path)
    if args.no_commit:
        return
    args.root = cw.repository(PRODUCT)
    if args.root not in (PRODUCT, PRODUCT.parent):
        raise ValueError("unexpected Git owner. Use --no-commit for disk only.")
    args.start_head = cw.head(args.root)
    cw.require_ready(args.root)
    _require_clean(args.root, args.note_path)
    if args.tree_file:
        _require_clean(args.root, args.tree_path)
    if args.summary is not None:
        _require_clean(args.root, args.summary_path)
    _memory_claims(args)
    targets = [args.note_path, *args.owned]
    if args.tree_file:
        targets.append(args.tree_path)
    if args.summary is not None:
        targets.append(args.summary_path)
    cw.require_addable(args.root, [str(p.relative_to(args.root)) for p in targets])


def step_commit(args):
    if args.no_commit:
        return True, "skipped (--no-commit, disk only)"
    import commit_workspace as cw
    if cw.head(args.root) != args.start_head:
        return False, "HEAD changed during closing. Review the files before committing."
    msg = args.commit_msg or f"chore: CAT session closing {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    info = cw.commit_files(args.root, args.owned, msg, expected_head=args.start_head)
    if args.root == PRODUCT:
        info += " (product repository only, parent pointer unchanged)"
    return True, info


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
    host = PRODUCT if (PRODUCT / ".git").exists() else PRODUCT.parent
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
        _, files = git("show", "--format=", "--name-only", "-z", sha)
        prefix = "" if host == PRODUCT else str(PRODUCT.relative_to(host)) + "/"
        rel = [f[len(prefix):] for f in files.split("\0") if f and f.startswith(prefix)]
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
    p.add_argument("--tree-base", help="base from cat_write.py topic-read (required with --tree-file)")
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
    p.add_argument("--summary", help="create this branch's final summary.md with the given body")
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

    try:
        prepare_commit(args)
    except Exception as exc:
        print(f"[closing] NOT STARTED: unable to establish commit scope: {exc}. No automatic save. --no-commit is disk only.")
        print(json.dumps({"closing": "not-started", "steps": {"6/7": "blocked"}}))
        return 1
    report = {}
    for name, fn in steps:
        ok = run_step(name, fn)
        report[name.split()[0]] = "ok" if ok else "FAILED"
        if not ok:
            print(json.dumps({"closing": "stopped", "steps": report},
                             ensure_ascii=False))
            return 1
    if args.bid:
        print(f"[closing] {args.bid}: commit any remaining owned files and summary.md, "
              "sync, verify, review and merge --reviewed SHA before close.")
    print(json.dumps({"closing": "complete", "steps": report,
                      "storage": "disk-only" if args.no_commit else str(args.root)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
