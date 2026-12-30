# Scratchpad

Working archives under `cursor-agent-team/ai_workspace/scratchpad/`. Gitignored
by the v0.24 whitelist policy — these are process records, not shared state.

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
