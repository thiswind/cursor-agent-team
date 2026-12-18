#!/usr/bin/env python3
"""Dispatch Header - Render the CAT sub-agent dispatch template (G5, part 1).

Prints a ready-to-paste dispatch prompt built from the SUBAGENT-DISPATCH.md
contract ([Role]/[Context]/[Task]/[Output Contract]). Machine-generated =
machine-compliant: the four sections and the structured-return fields are
always present.

  python dispatch_header.py --mask crew --task "recon scripts" \
      [--context-file ctx.md] [--boundary "ai_workspace/notes"] \
      [--parallel-group G1] [--read-only] > dispatch_prompt.txt
  python dispatch_header.py --print-concurrency-limit   # -> 3

The /workflow concurrency limit: at most 3 sub-agents in flight at once
(CAT_WORKFLOW_MAX_CONCURRENCY lowers it; a higher value has no effect).

Exit codes: 0 ok, 1 usage error.
"""

import argparse
import os
import sys

MASKS = ["discuss", "crew", "prompt_engineer", "spec_translator",
         "writer", "workflow"]

RETURN_FIELDS = ["summary", "files_changed", "verification", "leftovers"]
OPTIONAL_RETURN_FIELDS = ["questions", "release_report"]   # needfinding headless bundle (RFC-002 B3); release gate (B4)
ANSWER_PROTOCOLS = {
    "batch": "write the question bundle, continue on the certain parts; "
             "the caller reviews `questions` at the sync point and back-fills",
    "auto":   "the caller pre-accepts every `default`; the bundle is "
             "informational — proceed without waiting",
    "block":  "write the bundle and stop; only for sequential dispatch where "
              "someone will answer",
}
DEFAULT_ANSWER_PROTOCOL = "batch"

# /workflow concurrency limit (issue #13, v2.5.1): the most sub-agents that
# may be in flight at one time. The limit is the same for every host, so a
# mask prompt states it once and a script resolves it — the number has one
# home and a host can lower it without editing generated files.
CONCURRENCY_HARD_CAP = 3
CONCURRENCY_ENV = "CAT_WORKFLOW_MAX_CONCURRENCY"


def concurrency_limit(env=None) -> int:
    """Sub-agents allowed in flight at once: the hard cap, lowered by
    CAT_WORKFLOW_MAX_CONCURRENCY when it names a positive whole number.
    Values above the cap and unparseable values fall back to the cap."""
    raw = (os.environ if env is None else env).get(CONCURRENCY_ENV, "").strip()
    try:
        want = int(raw) if raw else CONCURRENCY_HARD_CAP
    except ValueError:
        return CONCURRENCY_HARD_CAP
    return want if 0 < want <= CONCURRENCY_HARD_CAP else CONCURRENCY_HARD_CAP


def render_question_clause(protocol: str) -> str:
    return (
        "- Headless needfinding (no AskUserQuestion): if the task is vague enough "
        "that guessing wrong wastes the work, emit a question bundle in the optional "
        "`questions` field — list of {gap_type, question, options, default, blocking}, "
        "at most 5 items, every item with a `default`, `blocking: true` only when the "
        "main path cannot proceed without it.\n"
        f"- ANSWER-PROTOCOL: {protocol} — {ANSWER_PROTOCOLS[protocol]}\n"
        "- Release gate: if the task ships something whose public mistake costs rework "
        "or trust, audit it before returning (lens set × rounds, fix on sight, restart "
        "the count after every fix) and attach the report as the optional "
        "`release_report` field — first line `VERIFY-GATE: PASS`, lens list, round ledger, "
        "an EMPTY ROUND after the last fix, residual risks, verdict. Check it with "
        "`python cursor-agent-team/_scripts/verify_mechanism.py verify <report>`.\n"
    )


def render(args) -> str:
    role = f"[CAT mask] Your role: {args.mask} ({'/'.join(MASKS)})"
    behavior = ("[CAT behavior] Read cursor-agent-team/_claude/commands/"
                f"{args.mask}.md (or _cursor/rules/{args.mask}_assistant.mdc); "
                "follow its persona and flow")
    ctx = "[CAT context] " + (args.context or "")
    if args.context_file:
        try:
            with open(args.context_file, "r", encoding="utf-8") as f:
                ctx += "\n" + f.read().rstrip()
        except OSError as e:
            print(f"Error: cannot read context file: {e}", file=sys.stderr)
            raise SystemExit(1)
    task = "[CAT task] " + args.task
    if args.boundary:
        task += f"\n  File boundary (write ONLY within): {args.boundary}"
    if args.read_only:
        task += "\n  READ-ONLY: write nothing; report findings only."
    if args.parallel_group:
        task += (f"\n  Parallel group: {args.parallel_group} — other agents "
                 "work on disjoint paths; do not touch anything outside your boundary.")
    output = (
        "[CAT output contract]\n"
        "- Write outputs under cursor-agent-team/ai_workspace/ (notes/scratchpad/"
        "plans as the mask directs)\n"
        "- On stage completion run: python cursor-agent-team/_scripts/"
        "phase_marker.py <N> true\n"
        "- Self-verify with verify_response.py before responding\n"
        "- Final reply MUST be structured with exactly these fields:\n"
        + "".join(f"    {f}: <...>\n" for f in RETURN_FIELDS)
        + render_question_clause(getattr(args, "answer_protocol", None)
                                 or DEFAULT_ANSWER_PROTOCOL)
        + "- Report pointers, not dumps"
    )
    return "\n\n".join([role, behavior, ctx, task, output])


def main() -> int:
    p = argparse.ArgumentParser(
        description="Render the CAT sub-agent dispatch template")
    p.add_argument("--mask", choices=MASKS,
                   help="required unless --print-concurrency-limit")
    p.add_argument("--task", help="one-line task description; required unless --print-concurrency-limit")
    p.add_argument("--context", default="", help="one-line context")
    p.add_argument("--context-file", help="file with fuller context")
    p.add_argument("--boundary", help="write boundary for this agent")
    p.add_argument("--parallel-group", help="parallel group id (e.g. G1)")
    p.add_argument("--read-only", action="store_true")
    p.add_argument("--answer-protocol", choices=sorted(ANSWER_PROTOCOLS),
                   default=DEFAULT_ANSWER_PROTOCOL,
                   help="how the caller answers a headless question bundle "
                        "(default: batch)")
    p.add_argument("--print-concurrency-limit", action="store_true", dest="print_limit",
                   help="print the resolved /workflow concurrency limit and exit")
    args = p.parse_args()
    if args.print_limit:
        print(concurrency_limit())
        return 0
    if not args.mask or not args.task:
        p.error("--mask and --task are required")
    print(render(args))
    return 0


if __name__ == "__main__":
    sys.exit(main())
