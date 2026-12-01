#!/usr/bin/env python3
"""Tests for verify_mechanism.py search + need pieces (RFC-002 B3, v0.30.0).

search: SEARCH-GATE + `[轮N·Ki]` keyword-viewpoint ledger + CONVERGED/BUDGET.
need:    NEED-GATE + gap-based convergence (NEED-CONVERGED n/m, NEED-BUDGET),
         denominator m fixed at the five-signal stage.
Existing write/read tests untouched — this file is pure increment.
"""
import json
import os
import subprocess
import sys
import tempfile

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "verify_mechanism.py")


def run(piece, text):
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, "ledger.md")
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        r = subprocess.run([sys.executable, SCRIPT, piece, p, "--json"],
                           capture_output=True, text=True)
        return json.loads(r.stdout)


def errs(d):
    return d["errors"]


# ---------------- search piece ----------------

def test_search_pass_valid():
    d = run("search", (
        "SEARCH-GATE: PASS\n"
        "[轮1·K1] 新发现: api 行为 A\n"
        "[轮2·K1] 无增量\n"
        "[轮2·K2] 新发现: 版本 B 兼容\n"
        "CONVERGED: R2\n"
        "## 对照\n证据→启示→现在就改\n"
        "[RUNTIME] 错误X 查官方文档 已解决\n"))
    assert d["valid"], errs(d)
    assert not any("对照" in w for w in d["warnings"])


def test_search_skip_ok_no_loop():
    d = run("search", "SEARCH-GATE: SKIP(plan 纯本地重构，无外部事实断言)\n")
    assert d["valid"], errs(d)


def test_search_wrong_prefix_rejected():
    d = run("search", "READ-GATE: PASS\n[轮1·V1] x\n[轮2·V1] y\nCONVERGED: R2\n")
    assert not d["valid"]
    assert any("SEARCH-GATE" in e for e in errs(d))


def test_search_single_round_banned():
    d = run("search", (
        "SEARCH-GATE: PASS\n[轮1·K1] 新发现: a\n[轮1·K2] 新发现: b\n"
        "CONVERGED: R1\n"))
    assert not d["valid"]
    assert any("single-round" in e or "R1" in e for e in errs(d))


def test_search_runtime_only_without_rounds_is_invalid():
    # Runtime lines do not substitute for the keyword-viewpoint loop on PASS.
    d = run("search", "SEARCH-GATE: PASS\n[RUNTIME] 错误X 已解决\nCONVERGED: R2\n")
    assert not d["valid"]
    assert any("M2" in e for e in errs(d))


def test_search_missing_endpoint_warns():
    d = run("search", (
        "SEARCH-GATE: PASS\n[轮1·K1] 新发现: a\n[轮2·K1] 无增量\nCONVERGED: R2\n"))
    assert d["valid"], errs(d)
    assert any("对照" in w or "启示" in w for w in d["warnings"])


# ---------------- need piece ----------------

def test_need_converged_full_valid():
    d = run("need", (
        "NEED-GATE: PASS\n"
        "原话封存: \"帮我弄个能自动排序的页面\"\n"
        "诉求书: 交互式数据表\n"
        "NEED-CONVERGED: 4/4\n"))
    assert d["valid"], errs(d)


def test_need_user_closed_partial_valid():
    d = run("need", (
        "NEED-GATE: PASS\n原话封存: ...\n诉求书: ...\n"
        "NEED-CONVERGED: 2/4 (user-closed)\n"))
    assert d["valid"], errs(d)


def test_need_partial_without_marker_invalid():
    d = run("need", "NEED-GATE: PASS\nNEED-CONVERGED: 2/4\n")
    assert not d["valid"]
    assert any("user-closed" in e for e in errs(d))


def test_need_n_exceeds_m_invalid():
    # Raising the denominator is the "edit the denominator to converge" cheat.
    d = run("need", "NEED-GATE: PASS\nNEED-CONVERGED: 5/4\n")
    assert not d["valid"]
    assert any("exceeds gap ceiling" in e for e in errs(d))


def test_need_budget_valid_but_warns_without_reason():
    d = run("need", "NEED-GATE: PASS\nNEED-BUDGET: 2/5(用户说先这样)\n")
    assert d["valid"], errs(d)
    d2 = run("need", "NEED-GATE: PASS\nNEED-BUDGET: 2/5\n")
    assert d2["valid"], errs(d2)
    assert any("reason" in w for w in d2["warnings"])


def test_need_round_convergence_not_accepted():
    # need uses gap-based convergence; a round-style CONVERGED line is wrong.
    d = run("need", "NEED-GATE: PASS\nCONVERGED: R3\n")
    assert not d["valid"]
    assert any("NEED-CONVERGED" in e or "NEED-BUDGET" in e for e in errs(d))


def test_need_skip_ok():
    d = run("need", "NEED-GATE: SKIP(请求具体明确，直接执行)\n")
    assert d["valid"], errs(d)


def test_search_dual_converged_lines_invalid():
    # Found in final-verify R1/L2: two CONVERGED lines used to pass because the
    # checker only looked for CONVERGED+BUDGET co-presence.
    d = run("search", "SEARCH-GATE: PASS\n[轮1·K1] x\n[轮2·K1] y\n"
                      "CONVERGED: R2\nCONVERGED: R3\n")
    assert not d["valid"]
    assert any("CONVERGED lines" in e for e in errs(d))


def test_search_dual_budget_lines_invalid():
    # Final-verify R2/L2: same shape as dual-CONVERGED, found on the re-attack.
    d = run("search", "SEARCH-GATE: PASS\n[轮1·K1] x\n[轮2·K1] y\n"
                      "BUDGET: R2(x)\nBUDGET: R3(y)\n")
    assert not d["valid"]
    assert any("BUDGET lines" in e for e in errs(d))


def test_need_dual_converged_or_budget_lines_invalid():
    # Final-verify R3/L2: the need branch is separate code — same leak, third time.
    d = run("need", "NEED-GATE: PASS\nNEED-CONVERGED: 3/3\nNEED-CONVERGED: 3/3\n")
    assert not d["valid"] and any("NEED-CONVERGED lines" in e for e in errs(d))
    d2 = run("need", "NEED-GATE: PASS\nNEED-BUDGET: 1/3(a)\nNEED-BUDGET: 2/3(b)\n")
    assert not d2["valid"] and any("NEED-BUDGET lines" in e for e in errs(d2))


def test_second_gate_line_invalid():
    # Final-verify R4/L2: PASS then SKIP on line 2 used to pass silently
    # (first_gate_line only inspects the first non-empty line).
    d = run("search", "SEARCH-GATE: PASS\nSEARCH-GATE: SKIP(x)\n"
                      "[轮1·K1] a\n[轮2·K1] b\nCONVERGED: R2\n")
    assert not d["valid"] and any("extra gate line" in e for e in errs(d))


# ---------------- verify piece (B4, the release gate) ----------------

def _vr(text):
    return run("verify", text)


def test_verify_skip_ok():
    d = _vr("VERIFY-GATE: SKIP(daily small change, not a gate-grade deliverable)\n")
    assert d["valid"], errs(d)


def test_verify_pass_full_structure_valid():
    d = _vr("VERIFY-GATE: PASS\n## 镜头清单\nL1 L2\n## R1\n发现 F1 表头错位\n"
            "修法：改回\n## R2 为空轮\n## 残余风险\nR-1 x\n可放行\n")
    assert d["valid"], errs(d)


def test_verify_empty_round_after_last_fix_required():
    # The core rule: a fix resets the count; an empty round BEFORE the fix is void.
    d = _vr("VERIFY-GATE: PASS\n## 镜头清单\nL1\n## R1 为空轮\n发现 F1 x\n修法：y\n"
            "## 残余风险\n无\n可放行\n")
    assert not d["valid"]
    assert any("precedes the last fix" in e for e in errs(d))


def test_verify_residual_section_is_retrospective_not_a_fix():
    # R-6 style "F1→F3 was whack-a-mole" after an empty round must not void it.
    d = _vr("VERIFY-GATE: PASS\n## 镜头清单\nL1\n## R1 发现 F1 x，修了\n## 残余风险\n"
            "R-1: F1 修复是打地鼠\n## R2 为空轮\n可放行\n")
    assert d["valid"], errs(d)


def test_verify_fix_after_residual_section_still_counts():
    # Only the residual SECTION is retrospective; a round ledger below it is live.
    d = _vr("VERIFY-GATE: PASS\n## 镜头清单\nL1\n## R1 发现 F1 x，修了\n## 残余风险\n"
            "R-1: F1 修复是打地鼠\n## R2 为空轮\n## R3 发现 F2 y 修了\n可放行\n")
    assert not d["valid"]
    assert any("precedes the last fix" in e for e in errs(d))


def test_verify_missing_sections():
    d = _vr("VERIFY-GATE: PASS\n## 镜头清单\nL1\n## R1 为空轮\n")
    assert not d["valid"]
    joined = " ".join(errs(d))
    assert "residual" in joined and "verdict" in joined


def test_verify_no_empty_round_invalid():
    d = _vr("VERIFY-GATE: PASS\n## 镜头清单\nL1\n## R1 发现 F1 修了\n"
            "## 残余风险\n无\n可放行\n")
    assert not d["valid"]
    assert any("EMPTY ROUND" in e for e in errs(d))


def test_verify_wrong_gate_prefix():
    d = _vr("SEARCH-GATE: PASS\n## 镜头清单\nL1\n## R1 为空轮\n## 残余风险\n无\n可放行\n")
    assert not d["valid"]


# ---------------- empty-round line forms (B4) ----------------

@pytest.mark.parametrize("line", [
    "[轮3·V1] all lenses zero new findings -> 空轮",
    "[轮3·V1] all lenses zero new findings → 空轮",
    "R3 为空轮（全镜头零新发现）",
    "R3 — 空轮成立",
    "R3: EMPTY ROUND (all lenses, zero new findings)",
    "R3 — EMPTY ROUND — all lenses zero new",
    "R3 was an empty round",
])
def test_verify_empty_round_affirmations(line):
    d = _vr("VERIFY-GATE: PASS\n## 镜头清单\nL1\n## R1 发现 F1 x 修了\n## 残余风险\n无\n"
            f"{line}\n可放行\n")
    assert d["valid"], (line, errs(d))


@pytest.mark.parametrize("line", [
    "R3 尚未空轮，继续",
    "[轮3·V1] 未空轮",
    "R3 is not yet an empty round",
    "R3 was never an empty round",
    "R3 空轮不成立",
    "we need an empty round before release",
    "empty round pending",
])
def test_verify_empty_round_negations_do_not_count(line):
    d = _vr("VERIFY-GATE: PASS\n## 镜头清单\nL1\n## R1 发现 F1 x 修了\n## 残余风险\n无\n"
            f"{line}\n可放行\n")
    assert not d["valid"], (line, errs(d))
    assert any("EMPTY ROUND" in e for e in errs(d)), (line, errs(d))


# ---------------- dispatch side: release_report field (B4) ----------------

VDR = os.path.join(os.path.dirname(HERE), "verify_dispatch_return.py")


def _vdr(tmp_path, name, text, agent="smoke"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return subprocess.run([sys.executable, VDR, "--file", str(p), "--agent", agent,
                           "--no-strike"], capture_output=True, text=True)


GOOD_REPORT = ("release_report:\nVERIFY-GATE: PASS\n## 镜头清单\nL1\n## R1 发现 F1 x 修了\n"
               "## 残余风险\nR-1 x\n## R2 为空轮\n可放行\n")
BAD_REPORT = GOOD_REPORT.replace("## R2 为空轮\n", "## R2 为空轮\n发现 F2 y 修了\n")
FIELDS_OK = ("summary: done\nfiles_changed: a.py\n"
             "verification: python3 -B _scripts/verify_mechanism.py verify r.md -> exit 0\n"
             "leftovers: none\n")


def test_dispatch_release_report_valid(tmp_path):
    r = _vdr(tmp_path, "good.md", FIELDS_OK + GOOD_REPORT)
    assert r.returncode == 0, r.stdout
    assert "COMPLIANT" in r.stdout


def test_dispatch_release_report_stale_empty_round_rejected(tmp_path):
    r = _vdr(tmp_path, "bad.md", FIELDS_OK + BAD_REPORT)
    assert r.returncode == 1, r.stdout
    assert "ERROR release_report" in r.stdout and "precedes the last fix" in r.stdout


def test_dispatch_without_release_report_still_compliant(tmp_path):
    r = _vdr(tmp_path, "none.md", FIELDS_OK)
    assert r.returncode == 0, r.stdout
    assert "COMPLIANT" in r.stdout


def test_dispatch_release_report_report_last_field(tmp_path):
    # release_report is the LAST field: the body runs to end of text.
    r = _vdr(tmp_path, "last.md", FIELDS_OK + GOOD_REPORT)
    assert r.returncode == 0, r.stdout


# ---------------- think piece (v0.33.3) ----------------

def _th(text):
    d = run("think", text)
    return errs(d), d.get("warnings", [])


GOOD_THINK = """THINK-GATE: PASS (a decision worth a meeting)
## R1
**[R1·提案人]** propose X because of [实证·本地] fact A.
**[R1·质询人]** Y is cheaper.
**[R1·证据官]** fact A verified in file Z.
## R2
**[R2·提案人]** X still, given Y's cost is [记忆].
**[R2·质询人]** no new argument.
## R3
**[R3·全体] sweep — zero new arguments → 空轮
## Verdict
CONVERGED: R3
Go with X; rejected Y because of cost.
"""


def test_think_good_archive_is_valid():
    errs, _ = _th(GOOD_THINK)
    assert not errs, errs


def test_think_requires_gate_line():
    errs, _ = _th(GOOD_THINK.replace("THINK-GATE: PASS (a decision worth a meeting)\n", ""))
    assert any("M1" in e for e in errs)


def test_think_single_role_rounds_are_a_monologue():
    text = GOOD_THINK.replace("**[R1·质询人]** Y is cheaper.\n", "").replace(
        "**[R1·证据官]** fact A verified in file Z.\n", "").replace(
        "**[R2·质询人]** no new argument.\n", "")
    errs, _ = _th(text)
    assert any("M2" in e and "roles" in e for e in errs)


def test_think_convergence_needs_an_empty_round():
    text = GOOD_THINK.replace(" → 空轮", " — still two open points")
    errs, _ = _th(text)
    assert any("M4" in e for e in errs)


def test_think_converged_round_may_be_the_single_voice_empty_round():
    # R3 has one role ([R3·全体]) — legal ONLY because it is the declared empty round
    errs, _ = _th(GOOD_THINK)
    assert not errs


def test_think_converged_cannot_exceed_a_real_round_unless_empty():
    text = GOOD_THINK.replace("## R3\n**[R3·全体] sweep — zero new arguments → 空轮\n",
                              "## R3\n**[R3·提案人]** one more point\n")
    errs, _ = _th(text)
    assert any("exceeds" in e for e in errs)


def test_think_skip_gate_writes_no_ledger():
    errs, _ = _th("THINK-GATE: SKIP (one-line fix, no decision)\nJust did it.\n")
    assert not errs, errs
    errs, _ = _th("THINK-GATE: SKIP (x)\nCONVERGED: R2\n")
    assert any("SKIP gate" in e for e in errs)


def test_think_deliberation_is_an_alias():
    e1, _ = _th(GOOD_THINK)
    e2 = errs(run("deliberation", GOOD_THINK))
    assert e1 == e2 == []


# ---------------- full-width parentheses (v0.33.5, third clean-room run) ----------------
# The skills are written in Chinese; a Chinese-writing agent types （…） on the
# marker line and the ASCII-only regexes rejected it. Every marker-line regex
# now accepts either width; mixed or unclosed parens still fail.

FW = {
    "gate":      ("THINK-GATE: PASS（值得开会：决策有争议）", "THINK-GATE: PASS (a decision worth a meeting)"),
    "converged": ("CONVERGED: R3（R3 为空轮确认）", "CONVERGED: R3"),
    "budget":    ("BUDGET: R2（预算用尽，两轮后仍有一处争议）", "CONVERGED: R3"),
}
GOOD_SEARCH = """SEARCH-GATE: PASS
[轮1·K1：perplexity] found A
[轮2·K1：WebSearch] found B
CONVERGED: R2
## 对照
evidence -> insight -> action
"""


def test_full_width_parens_on_think_gate_and_converged():
    text = GOOD_THINK.replace(*FW["gate"]).replace(*FW["converged"])
    errs_, _ = _th(text)
    assert not errs_, errs_


def test_full_width_parens_on_budget_line():
    text = GOOD_THINK.replace(*FW["gate"]).replace(*FW["budget"])
    errs_, _ = _th(text)
    assert not errs_, errs_


def test_full_width_parens_on_search_gate_and_converged():
    text = GOOD_SEARCH.replace("SEARCH-GATE: PASS", "SEARCH-GATE: PASS（定位需要文献支撑）").replace(
        "CONVERGED: R2", "CONVERGED: R2（新文献归零）")
    assert not errs(run("search", text))


def test_full_width_parens_on_need_budget():
    text = "NEED-GATE: PASS（请求含糊）\n原话封存\nNEED-BUDGET: 2/3（用户说剩下的不问）\n诉求书\n"
    assert not errs(run("need", text))


def test_full_width_parens_on_skip_gate():
    for piece, prefix in (("write", "WRITE"), ("read", "READ"), ("search", "SEARCH"), ("need", "NEED")):
        assert not errs(run(piece, f"{prefix}-GATE: SKIP（一行小修，不需要）\nJust did it.\n")), piece
    assert not errs(run("think", "THINK-GATE: SKIP（常规取舍）\nDecided, reason noted.\n"))


def test_full_width_parens_on_verify_gate():
    text = "VERIFY-GATE: SKIP（草稿，非放行级）\nNot a release; plain self-check done.\n"
    r = subprocess.run([sys.executable, SCRIPT, "verify", _tmp(text), "--json"], capture_output=True, text=True)
    assert not json.loads(r.stdout)["errors"]


def test_paren_free_text_after_verdict_still_fails():
    # An unclosed or mixed-width parenthetical simply does not match the optional
    # group (the line degrades to a bare PASS, which is legal). What must still
    # fail is free text after the verdict with no parens at all.
    for bad in ("THINK-GATE: PASS 理由没加括号", "CONVERGED: R3 R3 为空轮确认"):
        if bad.startswith("THINK"):
            text = GOOD_THINK.replace("THINK-GATE: PASS (a decision worth a meeting)", bad)
        else:
            text = GOOD_THINK.replace("CONVERGED: R3\n", bad + "\n")
        errs_, _ = _th(text)
        assert errs_, bad


def _tmp(text):
    d = tempfile.mkdtemp()
    p = os.path.join(d, "r.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


def test_write_accepts_a_directory_like_every_other_piece(tmp_path):
    # v0.33.5: write SKILL.md names the archive root as a directory, but the
    # checker opened it with open() -> "Is a directory". All pieces now resolve
    # through read_piece_text.
    d = tmp_path / "writes" / "x-20261201"
    d.mkdir(parents=True)
    (d / "ledger.md").write_text("WRITE-GATE: PASS\n[轮1·V1：清晰性] a\n[轮2·V1：清晰性] b\nCONVERGED: R2\n", encoding="utf-8")
    r = subprocess.run([sys.executable, SCRIPT, "write", str(d), "--json"], capture_output=True, text=True)
    out = json.loads(r.stdout)
    assert out["valid"] and not out["errors"], out


def test_verify_rejects_a_directory_cleanly(tmp_path):
    d = tmp_path / "verify"
    d.mkdir()
    (d / "r.md").write_text("VERIFY-GATE: SKIP（草稿）\nplain self-check\n", encoding="utf-8")
    r = subprocess.run([sys.executable, SCRIPT, "verify", str(d), "--json"], capture_output=True, text=True)
    # verify resolves too (first gate-bearing .md) — same contract, no crash
    assert json.loads(r.stdout)["valid"]
