#!/usr/bin/env python3
"""Verify Dispatch Return - Structured-return compliance checker (G5, part 2).

Checks a sub-agent's reply against the dispatch contract:
  1. all four fields present (summary/files_changed/verification/leftovers)
  2. verification field mentions a script/command (not empty words)
  3. two-strikes ledger: repeated non-compliance by the same agent is
     recorded under ai_workspace/temp/dispatch_strikes.json (warn at 1,
     recommend rejection at 2)

  python verify_dispatch_return.py --file reply.md --agent recon-1
  cat reply.md | python verify_dispatch_return.py --stdin --agent recon-1

Exit codes: 0 compliant, 1 non-compliant, 2 non-compliant AND two strikes.
"""

import argparse
import json
import os
import re
import sys
from pathlib import Path

FIELDS = ["summary", "files_changed", "verification", "leftovers"]
OPTIONAL_FIELDS = ["questions", "release_report"]   # headless needfinding (B3); release gate (B4)
QUESTIONS_MAX = 5


def _product_root() -> Path:
    """Locate the product tree this file belongs to, in every shipped form:
      <product>/_scripts/verify_dispatch_return.py                      (canonical)
      <product>/_skills/cursor-agent-team-dispatch/scripts/              (shipped copy)
      <host>/.trae|cursor|claude/skills/cursor-agent-team-dispatch/...   (installed copy)
    In the installed form the file lives in the HOST tree: the product is the
    cursor-agent-team/ child of the host root. Raises rather than writing the
    strikes ledger into the skill dir (same class as cat_write host #38)."""
    env_root = os.environ.get("CAT_PRODUCT_ROOT")
    if env_root:
        root = Path(env_root).expanduser().resolve()
        if (root / "ai_workspace").is_dir():
            return root
        raise SystemExit(f"verify_dispatch_return: CAT_PRODUCT_ROOT={env_root} has no ai_workspace/")
    for anc in Path(__file__).resolve().parents:
        if anc.name == "cursor-agent-team" and (anc / "ai_workspace").is_dir():
            return anc                                        # inside the product
        if any((anc / d).is_dir() for d in (".trae", ".cursor", ".claude")) or \
                (anc / ".git").exists():
            cat = anc / "cursor-agent-team"                   # candidate host root
            if (cat / "ai_workspace").is_dir():
                return cat
    raise SystemExit("verify_dispatch_return: cannot locate the product tree "
                     "(no cursor-agent-team/ai_workspace above this file); "
                     "set CAT_PRODUCT_ROOT")


PRODUCT_ROOT = _product_root()
STRIKES_PATH = PRODUCT_ROOT / "ai_workspace" / "temp" / "dispatch_strikes.json"
_PRODUCT_SCRIPTS = str(PRODUCT_ROOT / "_scripts")
if _PRODUCT_SCRIPTS not in sys.path:       # verify_mechanism lives only in _scripts/
    sys.path.insert(0, _PRODUCT_SCRIPTS)


def check_questions(text: str) -> list:
    """Optional `questions` field: each item must carry `default`; max 5 items.
    Violations are warnings (do not count as a strike) — the bundle is an
    add-on, not part of the four-field contract."""
    m = re.search(r"^\s*\*?\*?questions\*?\*?\s*[:：]\s*(.*?)"
                  r"(?=^\s*\*?\*?(?:summary|files_changed|verification|leftovers)"
                  r"\*?\*?\s*[:：]|\Z)", text, re.IGNORECASE | re.M | re.S)
    if not m:
        return []
    block = m.group(1)
    warnings = []
    # count items: "- " bullets or dict-ish "{gap_type" occurrences
    items = re.findall(r"^\s*[-*]\s+(?=\{|\w+\s*:)", block, re.M) or \
        re.findall(r"\{", block)
    n = len(items)
    if n > QUESTIONS_MAX:
        warnings.append(f"questions: {n} items > max {QUESTIONS_MAX} — digest "
                        "low-risk gaps yourself; surface only direction-steering ones")
    if n and "default" not in block:
        warnings.append("questions: an item lacks `default` — every item needs the "
                        "abductive best guess so the caller can accept without answering")
    return warnings


def check_fields(text: str) -> dict:
    missing, empty = [], []
    for f in FIELDS:
        m = re.search(rf"^\s*\*?\*?{f}\*?\*?\s*[:：]\s*(.*)$", text,
                      re.IGNORECASE | re.M)
        if not m:
            missing.append(f)
        elif not m.group(1).strip():
            empty.append(f)
    ok = not missing and not empty
    return {"ok": ok, "missing": missing, "empty": empty}


def check_verification(text: str) -> dict:
    m = re.search(r"^\s*\*?\*?verification\*?\*?\s*[:：]\s*(.*)$", text,
                  re.IGNORECASE | re.M)
    val = m.group(1) if m else ""
    has_evidence = bool(re.search(
        r"(\.py\b|pytest|test_|exit|code|md5|diff|ls |cat |--)", val,
        re.IGNORECASE) or re.search(r"\b(OK|PASS|VALID)\b", val))
    return {"ok": has_evidence, "value": val[:100]}


def load_strikes() -> dict:
    if STRIKES_PATH.is_file():
        try:
            return json.loads(STRIKES_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def save_strikes(data: dict) -> None:
    STRIKES_PATH.parent.mkdir(parents=True, exist_ok=True)
    STRIKES_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                            encoding="utf-8")


def check_release_report(text: str) -> list:
    """Optional `release_report` field (B4): its body is fed to the verify piece of
    verify_mechanism (same rules, one source). Structural failures are ERRORS here —
    a release report that claims convergence without an empty round is worse than
    no report at all. Returns a list of error strings (empty = fine / absent)."""
    m = re.search(r"^\s*\*?\*?release_report\*?\*?\s*[:：]\s*(.*?)"
                  r"(?=^\s*\*?\*?(?:summary|files_changed|verification|leftovers|questions)"
                  r"\*?\*?\s*[:：]|\Z)", text, re.IGNORECASE | re.M | re.S)
    if not m:
        return []
    body = m.group(1).strip()
    if not body or body.lower() in ("none", "n/a", "-"):
        return []
    # verify_mechanism ships only in the product tree's _scripts/, which is on
    # sys.path since module load (the installed copy sits alone in its dir)
    import verify_mechanism as vm
    errors, warns = vm.check_archive("verify", body)
    for w in warns:
        print(f"  WARN release_report: {w}")
    return [f"release_report: {e}" for e in errors]


def main() -> int:
    p = argparse.ArgumentParser(
        description="Check sub-agent reply against the dispatch contract")
    p.add_argument("--file", help="reply text file")
    p.add_argument("--stdin", action="store_true")
    p.add_argument("--agent", required=True, help="agent identifier")
    p.add_argument("--no-strike", action="store_true",
                   help="check only; do not record a strike on failure")
    args = p.parse_args()

    if not args.stdin and not args.file:
        print("Error: provide --file PATH or --stdin", file=sys.stderr)
        return 1
    try:
        if args.stdin:
            text = sys.stdin.read()
        else:
            text = open(args.file, "r", encoding="utf-8").read()
    except OSError as e:
        print(f"Error: cannot read input: {e}", file=sys.stderr)
        return 1

    fields = check_fields(text)
    verif = check_verification(text)
    report_errors = check_release_report(text)
    compliant = fields["ok"] and verif["ok"] and not report_errors

    strikes = load_strikes()
    entry = strikes.setdefault(args.agent, {"count": 0, "history": []})

    if compliant:
        print(f"COMPLIANT: {args.agent} — all four fields + verification evidence")
        for w in check_questions(text):
            print(f"  WARN {w}")
        if entry["count"] > 0:
            print(f"  (note: {args.agent} has {entry['count']} prior strike(s))")
        # --no-strike means "touch no ledger at all" — a compliant run used
        # to append history regardless, so every test run grew the real
        # ai_workspace/temp/dispatch_strikes.json by three entries.
        if not args.no_strike:
            entry["history"].append({"ts": __import__("datetime").datetime.now()
                                     .isoformat(timespec="seconds"),
                                     "result": "compliant"})
            save_strikes(strikes)
        return 0

    print(f"NON-COMPLIANT: {args.agent}")
    for f in fields["missing"]:
        print(f"  missing field: {f}")
    for f in fields["empty"]:
        print(f"  empty field: {f}")
    if not verif["ok"]:
        print(f"  verification field lacks script/command evidence: {verif['value']!r}")
    for e in report_errors:
        print(f"  ERROR {e}")

    if not args.no_strike:
        entry["count"] += 1
        entry["history"].append({
            "ts": __import__("datetime").datetime.now()
            .isoformat(timespec="seconds"),
            "result": "non-compliant",
            "missing": fields["missing"] + fields["empty"]})
        save_strikes(strikes)
        if entry["count"] >= 2:
            print(f"  TWO STRIKES ({entry['count']}): reject this agent's "
                  "outputs for this task; re-dispatch per SUBAGENT-DISPATCH.md")
            return 2
        print("  strike recorded (1/2)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
