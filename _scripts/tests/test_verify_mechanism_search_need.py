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
