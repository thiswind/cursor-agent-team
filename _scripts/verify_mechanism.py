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

Checks (think piece, v0.33.3): archive is the meeting ledger:
  1. THINK-GATE: PASS | SKIP(...) as above.
  2. On PASS: at least one round with ≥2 distinct roles speaking (`## R<n>`
     headings, `[R<n>·<role>]` speech labels); single-round stop banned.
  3. Convergence line as above (CONVERGED: R<n>, n>=2, optional parenthetical).
  4. CONVERGED requires an empty-round affirmation; the empty round may be a
     single-voice sweep ([R<n>·全体]) — every round before it needs ≥2 roles.
  5. Verdict heading and fact-status markers ([实证]/[记忆]/[未核实]) — warning-level.
  'deliberation' is an alias of 'think'.

Exit codes: 0 = valid, 1 = invalid or usage error.
JSON mode: --json prints {"valid":bool,"errors":[...],"warnings":[...]}.
"""

import argparse
import json
import os
import re
import sys

# A parenthetical on a marker line: ASCII (...) or full-width （...）. The skills
# are written in Chinese and a Chinese-writing agent naturally types full-width
# parens; the third clean-room run failed THINK on exactly that (v0.33.5).
# One level of nested parentheses inside a full-width reason is accepted too
# (v2.6.0 clean-room, round 3): a SEARCH gate line whose reason carried an
# inner （…） was reported as "no gate line", which sent the author looking for
# a missing line rather than at its punctuation. Deeper nesting still fails.
# Capturing, named `note` at each use site so group numbers never shift again.
# The two ends may mix widths (SKIP(…）): the skill writes the reason between
# ASCII parens and a Chinese-writing agent closes with a full-width one
# (v2.6.0 clean-room). One level of nesting is accepted, in either width.
_P = r"(?P<note>[(（](?:[^)）\n]|[(（][^)）\n]*[)）])*[)）])"

GATE_RE = re.compile(r"^(WRITE|READ|SEARCH|NEED)-GATE:\s*(PASS|SKIP)\s*" + _P + r"?\s*$")
ROUND_RE = re.compile(r"\[轮(\d+)·[VK](\d+)")   # V = viewpoint (write/read), K = keyword set (search)
CONVERGED_RE = re.compile(r"^CONVERGED:\s*R(\d+)\s*" + _P + r"?\s*$", re.M)
BUDGET_RE = re.compile(r"^BUDGET:\s*R(\d+)\s*" + _P + r"?\s*$", re.M)
# need piece: convergence is "gaps closed / gaps found at signal stage", not rounds
NEED_CONVERGED_RE = re.compile(
    r"^NEED-CONVERGED:\s*(\d+)/(\d+)\s*(?P<note>\(user-closed\)|（user-closed）)?\s*$", re.M)
NEED_BUDGET_RE = re.compile(r"^NEED-BUDGET:\s*(\d+)/(\d+)\s*" + _P + r"?\s*$", re.M)
GATE_PREFIX = {"write": "WRITE", "read": "READ", "search": "SEARCH", "need": "NEED"}
# verify piece is different in kind: it audits a RELEASE REPORT, not a gate ledger.
VERIFY_GATE_RE = re.compile(r"^VERIFY-GATE:\s*(PASS|SKIP)\s*" + _P + r"?\s*$")
# The empty-round line must be an AFFIRMATION ("... -> 空轮", "R3 为空轮", "empty round"),
# optionally followed by a parenthetical. A trailing 'not yet empty' / '尚未空轮' /
# '未空轮' is a negation and must NOT count. Line-anchored; no leading wildcard,
# so the regex cannot backtrack across the document.
EMPTY_ROUND_RE = re.compile(
    r"^(?:[^\n]*?(?:→|->|—|:|：)\s*空轮"
    r"|[^\n]*?为空轮"
    r"|[^\n]*?空轮成立"
    r"|[^\n]*?(?:EMPTY[ -]ROUND|empty round)\s*(?:[—:–-]\s*[^\n]*)?"
    r"|[^\n]*?(?:was|is)\s+(?:an?\s+)?empty round\b[^\n]*)"
    # The declaration may carry markdown emphasis and a trailing explanation
    # (v2.6.0 clean-room): anything after 空轮 on the line is prose, as long as
    # the line is not a negation.
    r"[^\n]*",
    re.I | re.M)
NEGATED_EMPTY_RE = re.compile(
    r"(?:尚未|还没|未|不是|非|不成立|不算|待|not yet|never|isn't|wasn't|pending|"
    r"we\s+need|need\s+(?:an?\s+)?|no\s+(?:new\s+)?)\s*(?:an?\s+)?(?:为)?\s*"
    r"(?:空轮|empty[ -]round)"
    r"|空轮\s*(?:不成立|未成立|未达|失败)"
    r"|(?:need|needs|require|await|pending|before)\s+(?:an?\s+)?empty[ -]round"
    # ... and a negation that follows the declaration on the same line
    r"|(?:空轮|empty[ -]round)[^\n]*?(?:pending|不成立|不算)",
    re.I)
VERDICT_RE = re.compile(r"(可放行|附条件放行|不放行|RELEASE|CONDITIONAL RELEASE|DO NOT RELEASE)", re.I)
RESIDUAL_RE = re.compile(r"(残余风险|Residual|residual risk)", re.I)
# ... or as one prose line that starts with 镜头 / Lens (v2.6.0 clean-room:
# a real lens list written as "镜头：A / B / C" was rejected for its shape).
LENSES_RE = re.compile(r"(镜头清单|lens list|Lens set|镜头集|镜头（构角）|镜头集（构角）)"
                       r"|^[^\w\n]*(?:镜头|lens(?:es)?)\s*[:：]", re.I | re.M)
# A fix entry: a table row or bullet that names a finding AND says it was fixed.
# Deliberately broad; the empty-round line itself never matches (it carries no F-id).
FIX_RE = re.compile(r"^[^\n]*\bF[-_]?\d+\b[^\n]*(?:修|fix|reverted|回退|→)", re.I | re.M)
FIX_RE_ALT = re.compile(r"^[^\n]*(?:修复台账|\*\*Fix|修法[:：]|\| *修)[^\n]*$", re.M)
# A line that IS an empty-round declaration and only mentions a finding id to
# say there was no new fix ("F1 已在上一轮处理，无新修复 → 空轮") is not a fix
# entry (v2.6.0 clean-room). An affirmative fix phrase on that line still counts.
NO_NEW_FIX_RE = re.compile(r"(无新修复|无新增修复|零新修复|没有(?:新)?修复|no new fixes?|no new fix)", re.I)
RETRO_FIX_RE = re.compile(r"(已修|已修复|已处理|修好|修完|已改|was fixed|is fixed|fixed above)")
AFFIRM_FIX_RE = re.compile(r"(修复[:：]|修复后|已修|修了|修好|修完|回退|\bfix(?:ed)?\b)", re.I)


def _is_fix_line(line: str) -> bool:
    # The verdict line ("可放行：… 唯一发现 F1 已修 …") looks back at earlier
    # rounds; only a fix-action shape on it counts (v2.6.0 clean-room).
    if VERDICT_RE.search(line) and RETRO_FIX_RE.search(line):
        return False
    if not NO_NEW_FIX_RE.search(line):
        return True
    return bool(AFFIRM_FIX_RE.search(line))
# think piece (v0.33.3): the archive is a MEETING ledger. Rounds are `## R<n>`
# headings or `[R<n>·<role>]` speech labels; a round is real only if ≥2 roles spoke.
# Convergence is round-based like write/read/search; the empty-round rule is shared.
THINK_GATE_RE = re.compile(r"^THINK-GATE:\s*(PASS|SKIP)\s*" + _P + r"?\s*$")
THINK_ROUND_RE = re.compile(r"(?:^##\s*R(\d+)\b|\[R(\d+)·[^\]]+\])", re.M)
THINK_ROLE_RE = re.compile(r"\[R(\d+)·([^\]]+)\]")
THINK_SPEAKER_RE = re.compile(r"^\*\*\[R(\d+)·([^\]]+)\]", re.M)
THINK_VERDICT_RE = re.compile(r"(^|\n)#{1,3}\s*(?:Verdict|Decision|结论|裁决|裁定)", re.I)
FACT_MARK_RE = re.compile(r"\[(?:实证|记忆|未核实|核实|fact|mem)", re.I)


def _note(m):
    """The parenthetical of a marker-line match, without its parens (either width)."""
    if m is None or "note" not in m.groupdict():
        return None
    return (m.group("note") or "").strip().strip("()（）").strip()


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

    if piece == "verify":
        return _check_verify(text, errors, warnings)
    if piece in ("think", "deliberation"):
        return _check_think(text, errors, warnings)

    m = first_gate_line(text)
    if not m:
        first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
        errors.append("M1: no gate line. The first non-empty line must be exactly  "
                      f"{GATE_PREFIX[piece]}-GATE: PASS  or  {GATE_PREFIX[piece]}-GATE: SKIP(reason)  "
                      "(parentheses ASCII or full-width, but the pair must close on "
                      f"the same line). Found:  " + first[:120])
        return errors, warnings
    prefix, verdict = m.group(1), m.group(2)
    expected = GATE_PREFIX[piece]
    if prefix != expected:
        errors.append(f"M1: gate prefix '{prefix}-GATE' does not match piece "
                      f"'{piece}' (expected {expected}-GATE)")
    # A second gate-shaped line after the first is a self-contradiction
    # (PASS then SKIP). first_gate_line only looks at the first; scan the rest.
    # Scan after the first NON-EMPTY line, not after line 0: a file that
    # starts with a blank line reported its own gate line as an extra one
    # (v2.6.0, found while checking the ledger skeleton against the checker).
    lines = text.splitlines()
    first = next(i for i, ln in enumerate(lines) if ln.strip())
    extra_gates = [ln.strip() for ln in lines[first + 1:]
                   if GATE_RE.match(ln.strip())]
    if extra_gates:
        errors.append(f"M1: {len(extra_gates)} extra gate line(s) after the "
                      f"first (archive must carry exactly one {expected}-GATE)")

    if verdict == "SKIP":
        if not (_note(m) and _note(m).strip()):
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
            errors.append("M3: no convergence line. The human "
                          "round-end paragraph does not count. Add one line of its "
                          "own, starting at column 0 (no #, -, > or indent), usually "
                          "the last line of ledger.md:  CONVERGED: R<N>  (N = number of "
                          "the last round you ran, at least 2) — or "
                          "BUDGET: R<N>(reason) if you stopped early")
        if conv:
            n = int(conv.group(1))
            if n < 2:
                errors.append(f"M3: CONVERGED: R{n} invalid — N must be >= 2")
            elif rounds and n > rounds[-1]:
                errors.append(f"M3: CONVERGED: R{n} exceeds max ledger round "
                              f"R{rounds[-1]}")
        if budget:
            n = int(budget.group(1))
            if not _note(budget):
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
        errors.append("M3: no need convergence line. Saying in prose that the gaps "
                      "are closed does not count, nor does a heading. Add one line "
                      "of its own, starting at column 0 (no #, -, > or indent), the "
                      "last line of the ledger: NEED-CONVERGED: <n>/<m>   for "
                      "example  NEED-CONVERGED: 3/3   (m = gap count fixed at the "
                      "five-signal stage) — or NEED-BUDGET: <n>/<m>(reason) if you "
                      "stopped early")
        return errors, warnings
    mobj = conv or budget
    n, m = int(mobj.group(1)), int(mobj.group(2))
    if m < 1:
        errors.append("M3: need gap ceiling m must be >= 1 (fixed at the "
                      "five-signal stage)")
    if n > m:
        errors.append(f"M3: NEED n={n} exceeds gap ceiling m={m} — raise m via "
                      "NEED-BUDGET, never by editing the denominator")
    if conv and n < m and not _note(conv):
        errors.append(f"M3: NEED-CONVERGED: {n}/{m} is not closed (n<m) and "
                      "is not marked (user-closed) — use NEED-BUDGET if you "
                      "stopped early")
    if budget and not _note(budget):
        warnings.append("M3: NEED-BUDGET line lacks a reason")
    if "诉求书" not in text and "原话" not in text:
        warnings.append("M2: no 原话封存 / 诉求书 found (needfinding archive "
                        "should carry both)")
    return errors, warnings


def _check_think(text: str, errors: list, warnings: list) -> tuple[list, list]:
    """think piece (v0.33.3): the archive is a meeting ledger — roles × rounds,
    facts verified before entering the reason chain, convergence when a round adds
    no new argument. Shape (taken from real archives, 2026-11-30/12-01):
        THINK-GATE: PASS (reason)                  ← first non-empty line
        ## R1  /  **[R1·提案人]**  …               ← rounds; a round is real
        ## R2  …                                   if ≥2 distinct roles spoke
        ## Verdict  CONVERGED: R3  … empty round   ← exactly one convergence line
    A 'think' that stops at R1, where only one voice argues, or that converges
    without an empty round is a monologue dressed as a meeting."""
    first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    m = THINK_GATE_RE.match(first)
    if not m:
        errors.append("M1: no gate line (expected 'THINK-GATE: PASS|SKIP(reason)' "
                      "as first non-empty line)")
        return errors, warnings
    verdict, reason = m.group(1), _note(m)
    if verdict == "SKIP":
        if not reason:
            warnings.append("M1: SKIP without a reason string")
        if CONVERGED_RE.search(text) or BUDGET_RE.search(text):
            errors.append("M3: convergence line present on a SKIP gate "
                          "(SKIP path writes no meeting ledger)")
        return errors, warnings
    if not reason:
        warnings.append("M1: PASS without a reason string (why was this decision "
                        "worth a meeting?)")

    # rounds: from headings and speech labels; a round counts only with ≥2 roles
    rounds = {}
    for mm in THINK_ROUND_RE.finditer(text):
        rounds.setdefault(int(mm.group(1) or mm.group(2)), set())
    for mm in THINK_SPEAKER_RE.finditer(text):
        rounds.setdefault(int(mm.group(1)), set()).add(mm.group(2).strip())
    real_rounds = sorted(n for n, roles in rounds.items() if len(roles) >= 2)
    if not real_rounds:
        errors.append("M2: no round with ≥2 distinct roles found (expected "
                      "'## R<n>' headings and '[R<n>·<role>]' speech labels)")
    elif real_rounds[-1] < 2:
        errors.append(f"M2/M3: only round(s) {real_rounds} present — single-round "
                      "stop is banned (a meeting needs at least round 2)")

    convs = CONVERGED_RE.findall(text)
    budget = BUDGET_RE.search(text)
    conv = CONVERGED_RE.search(text)
    if len(convs) > 1:
        errors.append(f"M3: {len(convs)} CONVERGED lines present (exactly one required)")
    if len(BUDGET_RE.findall(text)) > 1:
        errors.append("M3: more than one BUDGET line (exactly one required)")
    if conv and budget:
        errors.append("M3: both CONVERGED and BUDGET lines present (exactly one required)")
    if not conv and not budget:
        errors.append("M3: no convergence line. A verdict section and an empty-round line do not count. Add one line of its own, starting at column 0, as the last line of the archive:  CONVERGED: R<n>  (n = the empty round, at least 2)  or  BUDGET: R<n>(reason)  (expected 'CONVERGED: R<n>' with n>=2 "
                      "or 'BUDGET: R<n>(ruling reason)')")
    if conv:
        n = int(conv.group(1))
        if n < 2:
            errors.append(f"M3: CONVERGED: R{n} invalid — n must be >= 2")
    if budget and not _note(budget):
        warnings.append("M3: BUDGET line lacks a ruling reason")

    # empty round: the convergence must be *because* a round added nothing.
    # The empty round is by nature a one-voice sweep ("[R3·全体] nothing new"),
    # so it is allowed to have a single role — every round BEFORE it needs ≥2.
    empties = [mm.group(0) for mm in EMPTY_ROUND_RE.finditer(text)
               if not NEGATED_EMPTY_RE.search(mm.group(0))]
    if conv and not empties:
        errors.append("M4: CONVERGED claimed but no empty-round line found "
                      "(expected an affirmation such as 'R3 … → 空轮' or "
                      "'R3 was an empty round'); a meeting that merely stops "
                      "has not converged")
    if conv:
        n = int(conv.group(1))
        all_rounds = sorted(rounds)
        if real_rounds and n > real_rounds[-1]:
            # allowed only if n is the declared empty round AND n is the last round
            one_voice_ok = bool(empties) and all_rounds and all_rounds[-1] == n and n in rounds
            if not one_voice_ok:
                errors.append(f"M3: CONVERGED: R{n} exceeds the last real round "
                              f"R{real_rounds[-1]} (only the declared empty round "
                              "may be a single-voice round)")

    # verdict section
    if not THINK_VERDICT_RE.search(text):
        warnings.append("M5: no Verdict/Decision heading found (the meeting must "
                        "end with a ruling, not with the last speaker)")
    # fact-check discipline: unverified facts must be marked; marked facts must exist
    if not FACT_MARK_RE.search(text):
        warnings.append("M6: no fact-status markers ([实证]/[记忆]/[未核实]) found — "
                        "the evidence officer's loop leaves no trace")
    return errors, warnings


def _check_verify(text: str, errors: list, warnings: list) -> tuple[list, list]:
    """verify piece (RFC-002 B4, the sixth habit = the release gate): the archive
    is a RELEASE REPORT. Structure checked (multipass-verify §七):
      1. VERIFY-GATE line: PASS (audit ran) | SKIP(reason) (not release-grade work)
      2. on PASS: lens list, round ledger, EMPTY-ROUND PROOF, residual risks, verdict
      3. the empty-round proof must come AFTER the last fix entry — 'one full empty
         round after the last fix' is the only accepted convergence evidence
    Gate prefix: the gate line is VERIFY-GATE, so check_archive's prefix match is
    bypassed by returning early here (we never reach the GATE_RE branch)."""
    lines = text.strip().splitlines()
    m = VERIFY_GATE_RE.match(lines[0]) if lines else None
    if not m:
        errors.append("M1: first line must be 'VERIFY-GATE: PASS' or "
                      "'VERIFY-GATE: SKIP(reason)'")
        return errors, warnings
    verdict = m.group(1)
    if verdict == "SKIP":
        if not (_note(m) and _note(m).strip()):
            warnings.append("M1: SKIP without a reason string")
        if VERDICT_RE.search(text):
            warnings.append("M2: verdict present on a SKIP gate (no audit ran)")
        return errors, warnings

    # structural sections
    if not LENSES_RE.search(text):
        errors.append("M2: no lens list found (镜头清单 / Lens set)")
    if not RESIDUAL_RE.search(text):
        errors.append("M2: no residual-risk section (残余风险 / Residual) — "
                      "silent swallowing of known gaps is forbidden")
    vd = VERDICT_RE.search(text)
    if not vd:
        errors.append("M3: no release verdict. Add a line of its own containing "
                      "one of the three words exactly:  放行结论：可放行   (or "
                      "附条件放行（条件：…） or 不放行（原因：…）); a paraphrase "
                      "such as 可以发布 does not count")

    # empty-round proof after the last fix: any fix-shaped line (names a finding
    # id AND a fix word, or a fix-ledger heading) resets the count; the empty
    # round must be declared below the LAST such line. Lines INSIDE the
    # residual-risk section are retrospective (R-6: "F1→F3 was whack-a-mole") and
    # are NOT fix actions — but only that section (up to the next heading);
    # a round ledger placed after it is still a ledger.
    def _section_end(start: int) -> int:
        nxt = re.search(r"^#{1,6}\s", text[start:], re.M)
        return start + nxt.start() if nxt else len(text)

    excluded = []
    for rm in RESIDUAL_RE.finditer(text):
        line_start = text.rfind("\n", 0, rm.start()) + 1
        excluded.append((line_start, _section_end(rm.end())))
    def _on_empty_round_line(start: int) -> bool:
        end = text.find("\n", start)
        line = text[text.rfind("\n", 0, start) + 1:end if end != -1 else len(text)]
        if not any(not NEGATED_EMPTY_RE.search(em.group(0))
                   for em in EMPTY_ROUND_RE.finditer(line)):
            return False
        # The empty-round line may name the findings it re-checked ("回归 F1/F2
        # … 零修复 → 空轮", v2.6.0 clean-room round 20) — that is not a fix entry.
        # An affirmative fix action on it ("F1 修复后复验 → 空轮") still is.
        return not AFFIRM_FIX_RE.search(line)

    fix_positions = [mm.end() for rx in (FIX_RE, FIX_RE_ALT)
                     for mm in rx.finditer(text)
                     if not any(a <= mm.start() < b for a, b in excluded)
                     and not _on_empty_round_line(mm.start())
                     and _is_fix_line(mm.group(0))]
    last_fix = max(fix_positions) if fix_positions else 0
    empties = [mm.start() for mm in EMPTY_ROUND_RE.finditer(text)
               if not NEGATED_EMPTY_RE.search(mm.group(0))]
    if not empties:
        errors.append("M3: no EMPTY ROUND proof — convergence is only proven by one "
                      "full zero-finding round, written down as one line that ends "
                      "with  → 空轮   for example:  第 3 轮：全镜头跑满，无新发现 → 空轮")
    elif not any(e > last_fix for e in empties):
        culprit = text[:last_fix].rstrip().splitlines()[-1].strip() if last_fix else ""
        errors.append("M3: the empty-round proof precedes the last fix entry — "
                      "every fix resets the convergence count; a fresh empty round "
                      "must come AFTER it. The line read as a fix:  " + culprit[:160]
                      + "  — move the empty-round line below it, and keep finding "
                      "ids such as F2 away from fix words on lines after the empty "
                      "round line (regression look-back goes under 残余风险)")
    return errors, warnings


def read_piece_text(path: str) -> tuple[str, str]:
    """Resolve archive (dir with ledger.md, or single file) -> (name, text).
    Directory fallback: the first .md whose first non-empty line is ANY piece's
    gate line (the original check used only GATE_RE, which has no VERIFY/THINK,
    so a verify/think directory could never resolve)."""
    if os.path.isdir(path):
        ledger = os.path.join(path, "ledger.md")
        if not os.path.isfile(ledger):
            cands = [os.path.join(path, f) for f in sorted(os.listdir(path))
                     if f.endswith(".md")]
            for c in cands:
                with open(c, encoding="utf-8") as fh:
                    t = fh.read()
                if first_gate_line(t) or VERIFY_GATE_RE.match(_first_line(t) or "") or THINK_GATE_RE.match(_first_line(t) or ""):
                    return os.path.basename(c), t
            raise SystemExit(f"error: no ledger.md or gate-bearing .md in {path}")
        with open(ledger, encoding="utf-8") as fh:
            return "ledger.md", fh.read()
    # A path given without its extension ("…/2026-12-31-topic" for
    # "…/2026-12-31-topic.md") resolves to the file instead of failing
    # (v2.6.0 clean-room: the think skill writes "<档案>" as the argument).
    if not os.path.isfile(path) and os.path.isfile(path + ".md"):
        path = path + ".md"
    with open(path, encoding="utf-8") as fh:
        return os.path.basename(path), fh.read()


def _first_line(text: str):
    for ln in text.splitlines():
        if ln.strip():
            return ln.strip()
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("piece", choices=["write", "read", "search", "need", "verify", "think", "deliberation"],
                    help="mechanism piece ('deliberation' = alias of 'think')")
    ap.add_argument("archive", help="process archive: a file, or a directory "
                                    "resolved to its ledger.md (else the first .md "
                                    "carrying a gate line) — for every piece")
    ap.add_argument("--json", action="store_true", dest="as_json")
    args = ap.parse_args()

    try:
        # every piece resolves through read_piece_text: a directory (the shape
        # all six skills name as the archive root) is accepted for write too,
        # not only for read/search/need/think (v0.33.5, third clean-room run)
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
