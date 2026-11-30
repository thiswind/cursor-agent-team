#!/usr/bin/env python3
"""Tests for closing_protocol.py step 6 — round-vs-commit audit (2026-11-30).

The 11-09 migration session shipped v0.26–v0.29 with zero topic-tree rounds
(13-day gap). Step 6 surfaces that pattern as a WARNING. Uses a throwaway git
repo so the test never touches the real workspace.
"""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import closing_protocol as cp  # noqa: E402


def _git(cwd, *a):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


def _make_host(tmp, commits):
    """Build host/cursor-agent-team/ with a tree that starts at round_a.
    commits: list of (files: dict[relpath->content], tree_round_or_None)."""
    host = os.path.join(tmp, "host")
    cat = os.path.join(host, "cursor-agent-team")
    os.makedirs(os.path.join(cat, "ai_workspace"))
    os.makedirs(os.path.join(cat, "_scripts"))
    tree = os.path.join(cat, "ai_workspace", "discussion_topics.md")
    open(tree, "w").write("# tree\n\n- round_a (seed)\n")
    open(os.path.join(cat, "VERSION"), "w").write("0.0.1\n")
    _git(host, "init", "-q")
    _git(host, "-c", "user.email=t@t", "-c", "user.name=t", "add", "-A")
    _git(host, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "seed")
    for files, rnd in commits:
        for rel, content in files.items():
            p = os.path.join(cat, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, "w").write(content)
        if rnd:
            with open(tree, "a") as f:
                f.write(f"- round_{rnd} (test)\n")
        _git(host, "add", "-A")
        _git(host, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "c")
    return host, cat


def _audit_on(host, cat):
    saved = (cp.PRODUCT, cp.WORKSPACE)
    cp.PRODUCT = type(cp.PRODUCT)(cat)
    cp.WORKSPACE = cp.PRODUCT / "ai_workspace"
    try:
        return cp.audit_round_vs_commits("1 day ago")
    finally:
        cp.PRODUCT, cp.WORKSPACE = saved


def test_product_commit_without_round_warns():
    with tempfile.TemporaryDirectory() as tmp:
        host, cat = _make_host(tmp, [({"_scripts/x.py": "print(1)\n"}, None)])
        ok, info = _audit_on(host, cat)
        assert ok is True  # warning-level, never fails the run
        assert isinstance(info, list) and "NO new topic-tree round" in info[0]


def test_product_commit_with_round_is_clean():
    with tempfile.TemporaryDirectory() as tmp:
        host, cat = _make_host(tmp, [({"_scripts/x.py": "print(1)\n"}, "b")])
        ok, info = _audit_on(host, cat)
        assert ok and isinstance(info, str) and "rounds added" in info


def test_state_only_commit_does_not_trigger():
    # notes/ and plans/ writes are legitimate without a round.
    with tempfile.TemporaryDirectory() as tmp:
        host, cat = _make_host(tmp, [({"ai_workspace/notes/n.md": "x\n",
                                       "ai_workspace/plans/INDEX.md": "y\n"}, None)])
        ok, info = _audit_on(host, cat)
        assert ok and isinstance(info, str) and "no product-path commits" in info


def test_top_level_md_counts_as_product():
    with tempfile.TemporaryDirectory() as tmp:
        host, cat = _make_host(tmp, [({"AGENTS-GUIDE.md": "# g\n"}, None)])
        ok, info = _audit_on(host, cat)
        assert ok and isinstance(info, list) and "NO new" in info[0]
