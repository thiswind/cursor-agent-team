#!/usr/bin/env python3
"""cat_smoke.py — a small fixed smoke set for CAT core paths (#12).

The doctor answers "is CAT installed correctly here?". This answers a
different question: "do the write gateway, the closing protocol and the
sub-agent return verifier still work on this version?" — by exercising
the paths the way they are really invoked, on a throwaway workspace.

Properties (the ones that matter, the list is a design choice):

  1. Fixed. Same tasks every run, so a failure is comparable across
     versions.
  2. No live model calls. Runs offline, in a few seconds.
  3. Throwaway workspace. A temp host is built in the real layout
     (host root = git repo, cursor-agent-team/ inside it) with a copy of
     _scripts/. The real ai_workspace/ is never touched — and the set
     asserts that at the end.
  4. The real invocation path. The closing protocol calls cat_write, which
     is where three argument defects lived since v0.24.0 behind a green
     test suite: --wait after the sub-command, the notes positional order
     reversed, and commit_workspace called with no paths.
  5. Negative cases. A gateway that accepts everything and a verifier
     that rejects nothing both look healthy on a happy-path run.

Exit codes: 0 all green, 1 any check failed, 2 the sandbox could not be
built.

Usage:
  python3 cat_smoke.py            # run the set
  python3 cat_smoke.py --verbose  # show each command and its tail
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PY = sys.executable or "python3"

GIT_ID = ["-c", "user.name=cat-smoke", "-c", "user.email=smoke@cat.local"]

COMPLIANT_RETURN = (
    "summary: read the layout\n"
    "files_changed: none\n"
    "verification: ran ls -1 _scripts (21 files) -> exit 0\n"
    "leftovers: none\n")

# Topic-tree fixtures follow the validator's real rules: R1 keeps every
# historical topic ID, R3 requires a "Last Updated" field, R2 forbids "...".
TREE_OK = ("# Discussion Topics\n\n"
           "**Last Updated**: 2026-12-08\n\n"
           "## Topic Index\n\n- A. smoke [active]\n\n"
           "### [A] smoke\n- Status: active\n")
# a valid next round: same topic kept (R1), a second one added
TREE_OK_R2 = TREE_OK.replace(
    "- A. smoke [active]\n",
    "- A. smoke [active]\n- B. smoke-two [active]\n").replace(
    "### [A] smoke\n- Status: active\n",
    "### [A] smoke\n- Status: active\n\n### [B] smoke-two\n- Status: active\n")
TREE_R2 = TREE_OK + "\n- round_x: before we did a, b ... and then z.\n"


# ---------------------------------------------------------------- sandbox ---

def _git(host, *a):
    return subprocess.run(["git", *GIT_ID, *a], cwd=str(host),
                          capture_output=True, text=True)


def build_sandbox(tmp: Path) -> Path:
    """Real host layout: <host>/ is the git repo, <host>/cursor-agent-team/
    the product. Everything the scripts derive from their own location
    (product root, workspace, strike ledger) resolves inside the sandbox,
    so no CAT_PRODUCT_ROOT override is needed and none is used."""
    host = tmp / "host"
    cat = host / "cursor-agent-team"
    shutil.copytree(SCRIPT_DIR, cat / "_scripts",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (cat / "ai_workspace" / "notes").mkdir(parents=True)
    (cat / "ai_workspace" / "plans").mkdir(parents=True)
    (host / "README.md").write_text("# smoke host\n", encoding="utf-8")
    for r in (_git(host, "init", "-q"), _git(host, "add", "-A"),
              _git(host, "commit", "-q", "-m", "init")):
        if r.returncode != 0:
            raise RuntimeError(f"sandbox git: {r.stderr.strip()}")
    return host


def install_layer(cat: Path, skill: str, script: str) -> Path:
    """Put a script where an installer puts it — <host>/.trae/skills/<skill>/
    scripts/ — i.e. in the HOST tree, alone in its directory, with no sibling
    script beside it. A check that runs only the _scripts/ copy never sees
    what a host agent's own call hits (issue #14)."""
    dst = cat.parent / ".trae" / "skills" / skill / "scripts" / script
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SCRIPT_DIR / script, dst)
    return dst


def run(cat: Path, *script_args, cwd=None, stdin=None):
    """Invoke a script the way a caller would: by path, from a cwd."""
    cmd = [PY, "-B", str(cat / "_scripts" / script_args[0]), *script_args[1:]]
    r = subprocess.run(cmd, cwd=str(cwd or cat), input=stdin,
                       capture_output=True, text=True)
    return r.returncode, (r.stdout + "\n" + r.stderr).strip()


def last_json(text):
    """The last top-level JSON object in a script's output. cat_write and
    validate_topic_tree print pretty (multi-line) JSON, so look for the last
    line that opens a brace at column 0 and parse from there to the end."""
    starts = [i for i, l in enumerate(text.splitlines()) if l.startswith("{")]
    if not starts:
        return {}
    for i in reversed(starts):
        try:
            return json.loads("\n".join(text.splitlines()[i:]))
        except json.JSONDecodeError:
            continue
    return {}


# ----------------------------------------------------------------- checks ---
# Each check returns (name, ok, detail). Kept as plain functions so a new
# one is five lines and the order is the file order.

def closing_protocol_note(cat):
    """Would have caught: --wait after the sub-command; notes positional
    order reversed; commit_workspace called with no paths."""
    host = cat.parent
    rc, out = run(cat, "closing_protocol.py", "--note", "smoke: closing note")
    note = cat / "ai_workspace" / "notes" / "closing-log.md"
    ok = rc == 0 and note.is_file() and "smoke: closing note" in note.read_text(encoding="utf-8")
    # the closing commit holds that file and only that file
    committed = _git(host, "show", "--format=", "--name-only", "HEAD").stdout.split()
    ok = ok and committed == ["cursor-agent-team/ai_workspace/notes/closing-log.md"]
    return "closing_protocol --note (6 steps, commits only its note)", ok, out.splitlines()[-1] if out else ""


def closing_protocol_tree(cat):
    host = cat.parent
    tree_in = host / "tree.md"
    tree_in.write_text(TREE_OK, encoding="utf-8")
    rc, out = run(cat, "closing_protocol.py", "--tree-file", str(tree_in))
    ok = rc == 0 and (cat / "ai_workspace" / "discussion_topics.md").read_text(encoding="utf-8") == TREE_OK
    committed = _git(host, "show", "--format=", "--name-only", "HEAD").stdout.split()
    ok = ok and committed == ["cursor-agent-team/ai_workspace/discussion_topics.md"]
    return "closing_protocol --tree-file (6 steps, commits only the tree)", ok, out.splitlines()[-1] if out else ""


def gateway_topic_round(cat):
    new = cat.parent / "tree2.md"
    new.write_text(TREE_OK_R2, encoding="utf-8")
    rc, out = run(cat, "cat_write.py", "--wait", "30", "topic-round", "--strict", str(new))
    d = last_json(out)
    landed = (cat / "ai_workspace" / "discussion_topics.md").read_text(encoding="utf-8")
    ok = rc == 0 and d.get("success") is True and "smoke-two" in landed
    return "cat_write topic-round --strict (success:true, file changed)", ok, out.splitlines()[-1] if out else ""


def gateway_topic_round_negative(cat):
    before = (cat / "ai_workspace" / "discussion_topics.md").read_text(encoding="utf-8")
    bad = cat.parent / "tree_bad.md"
    bad.write_text(TREE_R2, encoding="utf-8")
    rc, out = run(cat, "cat_write.py", "--wait", "30", "topic-round", "--strict", str(bad))
    d = last_json(out)
    after = (cat / "ai_workspace" / "discussion_topics.md").read_text(encoding="utf-8")
    ok = rc != 0 and d.get("success") is False and "R2" in out and before == after
    return "cat_write topic-round rejects an R2 marker (file untouched)", ok, out.splitlines()[-1] if out else ""


def installed_gateway_topic_round(cat):
    """Would have caught: issue #14 — `import validate_topic_tree` raised
    ModuleNotFoundError from the installed copy (v0.24.0–v2.5.1), so the
    write gateway's main operation was unusable from the path every host
    agent is told to call."""
    installed = install_layer(cat, "cursor-agent-team-writes", "cat_write.py")
    new = cat.parent / "tree3.md"
    new.write_text(TREE_OK_R2, encoding="utf-8")
    cmd = [PY, "-B", str(installed), "--wait", "30", "topic-round", "--strict", str(new)]
    r = subprocess.run(cmd, cwd=str(cat), capture_output=True, text=True)
    out, rc = (r.stdout + "\n" + r.stderr).strip(), r.returncode
    d = last_json(out)
    landed = (cat / "ai_workspace" / "discussion_topics.md").read_text(encoding="utf-8")
    ok = rc == 0 and d.get("success") is True and "smoke-two" in landed
    ok = ok and "No module named" not in out and "Traceback" not in out
    return "cat_write topic-round from the INSTALLED copy (issue #14)", ok, out.splitlines()[-1] if out else ""


def gateway_notes(cat):
    rc, out = run(cat, "cat_write.py", "--wait", "30", "notes", "--append",
                  "smoke: a note", "smoke.md")
    note = cat / "ai_workspace" / "notes" / "smoke.md"
    ok = rc == 0 and last_json(out).get("ok") is True and "smoke: a note" in note.read_text(encoding="utf-8")
    return "cat_write notes --append MSG FILE (ok:true, lands in FILE)", ok, out.splitlines()[-1] if out else ""


def validator_accepts(cat):
    new = cat.parent / "tree_ok.md"
    new.write_text(TREE_OK_R2, encoding="utf-8")
    rc, out = run(cat, "validate_topic_tree.py", "validate", "--old",
                  str(cat / "ai_workspace" / "discussion_topics.md"), "--new", str(new))
    ok = rc == 0 and last_json(out).get("valid") is True
    return "validate_topic_tree accepts a clean tree", ok, out.splitlines()[-1] if out else ""


def validator_rejects_r2(cat):
    bad = cat.parent / "tree_r2.md"
    bad.write_text(TREE_R2, encoding="utf-8")
    rc, out = run(cat, "validate_topic_tree.py", "validate", "--old",
                  str(cat / "ai_workspace" / "discussion_topics.md"), "--new", str(bad))
    ok = rc != 0 and "R2" in out
    return "validate_topic_tree rejects an R2 marker", ok, out.splitlines()[-1] if out else ""


def dispatch_return_accepts(cat):
    rc, out = run(cat, "verify_dispatch_return.py", "--agent", "smoke-ok",
                  "--no-strike", "--stdin", stdin=COMPLIANT_RETURN)
    ok = rc == 0 and "COMPLIANT" in out
    return "verify_dispatch_return accepts a compliant return", ok, out.splitlines()[-1] if out else ""


def dispatch_return_rejects(cat):
    rc, out = run(cat, "verify_dispatch_return.py", "--agent", "smoke-bad",
                  "--no-strike", "--stdin", stdin="looks fine, changed nothing.\n")
    ok = rc in (1, 2) and "NON-COMPLIANT" in out and "missing field" in out
    return "verify_dispatch_return rejects free prose", ok, out.splitlines()[-1] if out else ""


def dispatch_no_strike_writes_nothing(cat):
    """--no-strike means "touch no ledger at all", on the compliant branch
    too. Until v2.5.1 a compliant run appended history regardless, so every
    test run grew ai_workspace/temp/dispatch_strikes.json by three entries.
    Both calls above carried --no-strike, so the ledger must not exist."""
    ledger = cat / "ai_workspace" / "temp" / "dispatch_strikes.json"
    ok = not ledger.exists()
    return "verify_dispatch_return --no-strike leaves no ledger file", ok, f"ledger exists: {ledger.stat().st_size} bytes" if ledger.exists() else ""


def installed_dispatch_return_release_report(cat):
    """Same root cause as issue #14, one script over: `import
    verify_mechanism` inside the release_report branch crashed when the
    checker ran from the installed copy — an uncaught exception whose exit
    code 1 this tool's contract reads as "non-compliant"."""
    installed = install_layer(cat, "cursor-agent-team-dispatch", "verify_dispatch_return.py")
    text = COMPLIANT_RETURN + "release_report: VERIFY-GATE: PASS\n"
    cmd = [PY, "-B", str(installed), "--agent", "smoke-inst", "--no-strike", "--stdin"]
    r = subprocess.run(cmd, cwd=str(cat), input=text, capture_output=True, text=True)
    out, rc = (r.stdout + "\n" + r.stderr).strip(), r.returncode
    # the stub report is judged on content (NON-COMPLIANT with release_report
    # errors) — not killed by a traceback before any check ran
    ok = rc == 1 and "NON-COMPLIANT" in out and "release_report" in out
    ok = ok and "No module named" not in out and "Traceback" not in out
    return "verify_dispatch_return with release_report from the INSTALLED copy", ok, out.splitlines()[-1] if out else ""


def phase_markers(cat):
    resp = cat.parent / "response.md"
    # the real marker grammar is [Phase N DONE], numbered from 0
    resp.write_text("did a\n\n[Phase 0 DONE]\ndid b\n\n[Phase 1 DONE]\ndid c\n\n[Phase 2 DONE]\n",
                    encoding="utf-8")
    rc, out = run(cat, "verify_response.py", "--phases", "3", "--file", str(resp))
    ok = rc == 0
    return "verify_response: 3 markers present, in order", ok, out.splitlines()[-1] if out else ""


def real_workspace_untouched(real_ws, t_start):
    """Nothing under the REAL product's ai_workspace/ was written while the
    set ran: no file carries an mtime from inside the run window, and no
    file appeared. This is the check that the sandbox is a sandbox — the
    v0.24 notes test and the dispatch ledger both leaked here for months
    because nothing looked."""
    written = [str(p.relative_to(real_ws)) for p in real_ws.rglob("*")
               if p.is_file() and p.stat().st_mtime_ns >= t_start]
    ok = not written
    return "real ai_workspace/ untouched by the whole set", ok, ", ".join(written[:5]) or ""


CHECKS = (closing_protocol_note, closing_protocol_tree, gateway_topic_round,
          gateway_topic_round_negative, installed_gateway_topic_round,
          gateway_notes, validator_accepts,
          validator_rejects_r2, dispatch_return_accepts,
          dispatch_return_rejects, dispatch_no_strike_writes_nothing,
          installed_dispatch_return_release_report, phase_markers)


# ------------------------------------------------------------------- main ---

def main() -> int:
    ap = argparse.ArgumentParser(description="CAT core-path smoke set (throwaway workspace, no model calls)")
    ap.add_argument("--verbose", action="store_true", help="print each check's last output line")
    args = ap.parse_args()

    real = SCRIPT_DIR.parent
    if not (real / "ai_workspace").is_dir():
        print(f"ERROR: {real} has no ai_workspace/ — run the copy in cursor-agent-team/_scripts/")
        return 2
    real_ws = real / "ai_workspace"
    t_start = time.time_ns()

    with tempfile.TemporaryDirectory(prefix="cat-smoke-") as tmp:
        try:
            host = build_sandbox(Path(tmp))
        except Exception as e:
            print(f"ERROR: could not build the sandbox: {e}")
            return 2
        cat = host / "cursor-agent-team"
        results = []
        for fn in CHECKS:
            try:
                name, ok, detail = fn(cat)
            except Exception as e:  # a crash is a failure, not an abort
                name, ok, detail = fn.__name__, False, f"exception: {e}"
            results.append((name, ok, detail))
        results.append(real_workspace_untouched(real_ws, t_start))

    width = max(len(n) for n, _, _ in results)
    failed = 0
    for name, ok, detail in results:
        mark = "ok  " if ok else "FAIL"
        print(f"[{mark}] {name}")
        if args.verbose or not ok:
            if detail:
                print(f"         {detail[:200]}")
        failed += 0 if ok else 1
    print(f"\nsmoke: {len(results) - failed}/{len(results)} passed"
          + ("" if not failed else f" — {failed} FAILED"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
