#!/usr/bin/env python3
"""
Verify Mechanism - Closed-loop validation of marker protocol v2 (RFC-003).

Marker protocol v2 makes professionalism-mechanism activation machine-checkable
(same philosophy as phase_marker.py -> verify_response.py). Mechanism archives
(write drafts / read ledgers) must carry:

  M1  activation gate line: <PIECE>-GATE: PASS | SKIP(reason)   [first line]
  M2  structural section markers (per-piece required markers)
  M3  convergence line: CONVERGED: R<N> (N>=2) | BUDGET: R<N>(reason)

Checks (write piece):
  1. First non-empty line matches WRITE-GATE: PASS or WRITE-GATE: SKIP(...)
  2. On PASS: at least one `[轮1·V<i>]` ledger entry AND >=2 distinct rounds
     present in ledger entries (`[轮N·V...]`, N >= 2).
  3. Exactly one convergence line (CONVERGED: R<N> with N>=2, or BUDGET: R<N>).
     CONVERGED: R1 is INVALID (single-round stop is banned).
  4. On SKIP: no convergence line required.

Checks (read piece): archive is a directory (viewpoints.md + ledger.md) or a
single ledger file:
  1. READ-GATE: PASS | SKIP(...) as above (in ledger.md, first non-empty line)
  2. On PASS: >=2 distinct rounds in `[轮N·V...]` entries.
  3. Convergence line as above (in ledger.md).
  4. On PASS: 对照 marker present (`对照` heading or 对照表) — the mandatory
     read endpoint (warning-level in v1; see RFC-003 §7 open items).

Checks (search piece, RFC-002 B3): archive is the search ledger (file or dir
with ledger.md):
  1. SEARCH-GATE: PASS | SKIP(...) as above — evaluated for Pre-Execution
     Search only (Runtime Search stays gate-free but logs `[RUNTIME]` lines).
  2. On PASS: >=2 distinct rounds in `[轮N·K<i>]` entries (K = keyword
     viewpoint, mirrors V).
  3. Convergence line as above.
  4. On PASS: 对照 or 启示 marker present — evidence -> insight -> action.

Checks (need piece, RFC-002 B3): archive is the needfinding record:
  1. NEED-GATE: PASS | SKIP(...) as above.
  2. On PASS: convergence is gap-based, not round-based — exactly one of
     `NEED-CONVERGED: <n>/<m>` (n == m, or n < m with `(user-closed)`) or
     `NEED-BUDGET: <n>/<m>(reason)`. m is fixed at the five-signal stage;
     raising m afterwards is NOT allowed (use NEED-BUDGET instead).
  3. 原话封存 / 诉求书 present (warning-level).

Exit codes: 0 = valid, 1 = invalid or usage error.
JSON mode: --json prints {"valid":bool,"errors":[...],"warnings":[...]}.
"""

import argparse
import json
import os
import re
import sys

GATE_RE = re.compile(r"^(WRITE|READ|SEARCH|NEED)-GATE:\s*(PASS|SKIP)\s*(\([^)]*\))?\s*$")
ROUND_RE = re.compile(r"\[轮(\d+)·[VK](\d+)")   # V = viewpoint (write/read), K = keyword set (search)
CONVERGED_RE = re.compile(r"^CONVERGED:\s*R(\d+)\s*$", re.M)
BUDGET_RE = re.compile(r"^BUDGET:\s*R(\d+)\s*(\([^)]*\))?\s*$", re.M)
# need piece: convergence is "gaps closed / gaps found at signal stage", not rounds
NEED_CONVERGED_RE = re.compile(
    r"^NEED-CONVERGED:\s*(\d+)/(\d+)\s*(\(user-closed\))?\s*$", re.M)
NEED_BUDGET_RE = re.compile(r"^NEED-BUDGET:\s*(\d+)/(\d+)\s*(\([^)]*\))?\s*$", re.M)
GATE_PREFIX = {"write": "WRITE", "read": "READ", "search": "SEARCH", "need": "NEED"}


def first_gate_line(text: str):
    for ln in text.splitlines():
        s = ln.strip()
        if not s:
            continue
        m = GATE_RE.match(s)
        return m
    return None


def check_archive(piece: str, text: str) -> tuple[list, list]:
    errors, warnings = [], []

    m = first_gate_line(text)
    if not m:
        errors.append("M1: no gate line (expected '<PIECE>-GATE: PASS|SKIP(reason)' "
                      "as first non-empty line)")
        return errors, warnings
    prefix, verdict = m.group(1), m.group(2)
    expected = GATE_PREFIX[piece]
    if prefix != expected:
        errors.append(f"M1: gate prefix '{prefix}-GATE' does not match piece "
                      f"'{piece}' (expected {expected}-GATE)")
    # A second gate-shaped line after the first is a self-contradiction
    # (PASS then SKIP). first_gate_line only looks at the first; scan the rest.
    extra_gates = [ln.strip() for ln in text.splitlines()[1:]
                   if GATE_RE.match(ln.strip())]
    if extra_gates:
        errors.append(f"M1: {len(extra_gates)} extra gate line(s) after the "
                      f"first (archive must carry exactly one {expected}-GATE)")

    if verdict == "SKIP":
        if not (m.group(3) and m.group(3).strip("()")):
            warnings.append("M1: SKIP without a reason string")
        if CONVERGED_RE.search(text) or BUDGET_RE.search(text):
            errors.append("M3: convergence line present on a SKIP gate "
                         "(SKIP path writes no loop archive)")
        if NEED_CONVERGED_RE.search(text) or NEED_BUDGET_RE.search(text):
            errors.append("M3: need convergence line present on a SKIP gate")
        if ROUND_RE.search(text):
            warnings.append("M2: ledger entries present on SKIP gate "
                            "(expected direct single-pass)")
        return errors, warnings

    if piece == "need":
        return _check_need(text, errors, warnings)

    rounds = sorted({int(n) for n, _ in ROUND_RE.findall(text)})
    convs = CONVERGED_RE.findall(text)
    conv = CONVERGED_RE.search(text)
    budget = BUDGET_RE.search(text)

    if True:
        if len(convs) > 1:
            errors.append(f"M3: {len(convs)} CONVERGED lines present (exactly "
                          "one convergence line required)")
        budgets = BUDGET_RE.findall(text)
        if len(budgets) > 1:
            errors.append(f"M3: {len(budgets)} BUDGET lines present (exactly "
                          "one convergence line required)")
        if not rounds:
            errors.append("M2: no ledger entries found ([轮N·V...] markers)")
        elif rounds[-1] < 2:
            errors.append(f"M2/M3: only round(s) {rounds} present — single-round "
                          "stop is banned (at least round 2 required)")
        if conv and budget:
            errors.append("M3: both CONVERGED and BUDGET lines present "
                          "(exactly one required)")
        if not conv and not budget:
            errors.append("M3: no convergence line (expected 'CONVERGED: R<N>' "
                          "with N>=2 or 'BUDGET: R<N>(reason)')")
        if conv:
            n = int(conv.group(1))
            if n < 2:
                errors.append(f"M3: CONVERGED: R{n} invalid — N must be >= 2")
            elif rounds and n > rounds[-1]:
                errors.append(f"M3: CONVERGED: R{n} exceeds max ledger round "
                              f"R{rounds[-1]}")
        if budget:
            n = int(budget.group(1))
            if not budget.group(2):
                warnings.append("M3: BUDGET line lacks a ruling reason")
            if n < 2:
                errors.append(f"M3: BUDGET: R{n} invalid — N must be >= 2")
        # Warnings (v1 lenient, RFC-003 §7)
        if piece == "write" and "## 对照" not in text and "对照" not in text:
            warnings.append("M2: no 对照 section found (intent-vs-draft "
                            "alignment recommended)")
        if piece == "read" and "对照" not in text:
            warnings.append("M2: no 对照 endpoint in read ledger (mandatory "
                            "read endpoint; escalate after exp4 evidence)")
        if piece == "search" and "对照" not in text and "启示" not in text:
            warnings.append("M2: no 对照/启示 endpoint in search ledger "
                           "(evidence -> insight -> action is the mandatory endpoint)")
        if piece == "search" and "[RUNTIME]" in text and verdict == "PASS":
            pass  # runtime-search lines are legal inside a PASS archive
    return errors, warnings


def _check_need(text: str, errors: list, warnings: list) -> tuple[list, list]:
    """need piece: five-signal stage fixes m (gap ceiling); convergence is n/m.
    Raising m after the signal stage is not allowed — use NEED-BUDGET instead."""
    convs = NEED_CONVERGED_RE.findall(text)
    budgets = NEED_BUDGET_RE.findall(text)
    conv = NEED_CONVERGED_RE.search(text)
    budget = NEED_BUDGET_RE.search(text)
    if len(convs) > 1:
        errors.append(f"M3: {len(convs)} NEED-CONVERGED lines present (exactly "
                      "one required)")
    if len(budgets) > 1:
        errors.append(f"M3: {len(budgets)} NEED-BUDGET lines present (exactly "
                      "one required)")
    if conv and budget:
        errors.append("M3: both NEED-CONVERGED and NEED-BUDGET present "
                      "(exactly one required)")
    if not conv and not budget:
        errors.append("M3: no need convergence line (expected "
                      "'NEED-CONVERGED: <n>/<m>' or 'NEED-BUDGET: <n>/<m>(reason)')")
        return errors, warnings
    mobj = conv or budget
    n, m = int(mobj.group(1)), int(mobj.group(2))
    if m < 1:
        errors.append("M3: need gap ceiling m must be >= 1 (fixed at the "
                      "five-signal stage)")
    if n > m:
        errors.append(f"M3: NEED n={n} exceeds gap ceiling m={m} — raise m via "
                      "NEED-BUDGET, never by editing the denominator")
    if conv and n < m and not conv.group(3):
        errors.append(f"M3: NEED-CONVERGED: {n}/{m} is not closed (n<m) and "
                      "is not marked (user-closed) — use NEED-BUDGET if you "
                      "stopped early")
    if budget and not budget.group(3):
        warnings.append("M3: NEED-BUDGET line lacks a reason")
    if "诉求书" not in text and "原话" not in text:
        warnings.append("M2: no 原话封存 / 诉求书 found (needfinding archive "
                        "should carry both)")
    return errors, warnings


def read_piece_text(path: str) -> tuple[str, str]:
    """Resolve read archive (dir with ledger.md, or single file) -> (name, text)."""
    if os.path.isdir(path):
        ledger = os.path.join(path, "ledger.md")
        if not os.path.isfile(ledger):
            # fall back: any .md in dir containing the gate line
            cands = [os.path.join(path, f) for f in sorted(os.listdir(path))
                     if f.endswith(".md")]
            for c in cands:
                with open(c, encoding="utf-8") as fh:
                    t = fh.read()
                if first_gate_line(t):
                    return os.path.basename(c), t
            raise SystemExit(f"error: no ledger.md or gate-bearing .md in {path}")
        with open(ledger, encoding="utf-8") as fh:
            return "ledger.md", fh.read()
    with open(path, encoding="utf-8") as fh:
        return os.path.basename(path), fh.read()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("piece", choices=["write", "read", "search", "need", "deliberation"],
                    help="mechanism piece")
    ap.add_argument("archive", help="process archive: drafts file (write) or "
                                    "ledger file/dir (read/search/need)")
    ap.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args()

    if args.piece == "deliberation":
        print("note: deliberation piece markers are checked by its own "
              "protocol (RFC-001 v2); this script covers write/read/search/need",
              file=sys.stderr)
        return 1

    try:
        if args.piece == "write":
            with open(args.archive, encoding="utf-8") as fh:
                text = fh.read()
        else:
            _, text = read_piece_text(args.archive)
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1

    errors, warnings = check_archive(args.piece, text)
    if args.as_json:
        print(json.dumps({"valid": not errors, "errors": errors,
                          "warnings": warnings}, ensure_ascii=False, indent=2))
    else:
        for w in warnings:
            print(f"WARN  {w}")
        for e in errors:
            print(f"ERROR {e}")
        print("valid" if not errors else "invalid")
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
