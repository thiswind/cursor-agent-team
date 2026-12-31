"""Text and behaviour the zero-context clean-room walk (CAT 3.0.0 release
gate) found wrong on a first run. Each test pins one miss: a fresh agent,
given only the directory, has to get the step right the first time."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "_scripts"
PY = sys.executable


def run(*args, cwd=None, stdin=None):
    return subprocess.run([PY, *map(str, args)], cwd=cwd, capture_output=True, text=True,
                          input=stdin, timeout=120)


# --------------------------------------------------------------- templates
def test_tracked_workspace_templates_match_the_scaffold():
    """A plain-directory copy ships the tracked ai_workspace/ files; the
    installer keeps an existing topic tree. The tracked one was a stub with
    `[AF]` and no Last Updated line, so every new host failed R3."""
    config = json.loads((ROOT / "ai_workspace_config.json").read_text(encoding="utf-8"))
    tracked = subprocess.run(["git", "ls-files", "ai_workspace"], cwd=ROOT, capture_output=True,
                             text=True).stdout.split()
    for name in config["files"]:
        path = ROOT / "ai_workspace" / name
        if path.is_file() and f"ai_workspace/{name}" in tracked:
            assert path.read_text(encoding="utf-8") == config["files"][name], name
    tree = (ROOT / "ai_workspace" / "discussion_topics.md").read_text(encoding="utf-8")
    assert "Last Updated" in tree and "[AF]" not in tree


# ------------------------------------------------------------------ guide
def test_guide_pointers_land_where_they_say():
    guide = (ROOT / "AGENTS-GUIDE.md").read_text(encoding="utf-8")
    dep = (ROOT / "docs" / "DEPLOYMENT.md").read_text(encoding="utf-8")
    # the parallel section of DEPLOYMENT.md is its own, unnumbered section
    # (the Chinese rewrite dropped the numbers); the guide still says §8
    # until the guide itself is rewritten
    assert "§8 there: what `cat_parallel.py start`" in guide
    assert re.search(r"^## 并行会话$", dep, re.M)
    # the closing block numbers its steps as the protocol runs them
    assert "# 5 handoff snapshot" in guide
    # the gateway's notes operation takes the message first
    assert 'cat_write.py notes --append "msg" f.md' in guide
    # one route for the topic tree, the one the README and the guide agree on
    for needle in ("modified **only** via `validate_topic_tree.py update` — never by hand",
                   "changes only via `validate_topic_tree.py`",
                   "always `validate_topic_tree.py update --stdin`"):
        assert needle not in guide, needle
    # the smoke set is named beside the doctor
    assert guide.count("cat_smoke.py") >= 2
    # selectors of the cleanup script are mutually exclusive
    assert "`--pattern x --older-than 7` + `--dry-run`" not in guide


def test_skills_do_not_point_at_a_second_section_six():
    """The memory section of the guide is §7; no source may send a reader
    to §6 for memory."""
    text = (ROOT / "commands.yaml").read_text(encoding="utf-8")
    assert "guide's §6" not in text
    assert "§6 (agent memory" not in text
    for skill in (ROOT / "_skills").glob("*/SKILL.md"):
        for line in skill.read_text(encoding="utf-8").splitlines():
            if "memory" in line.lower() and ("guide's §" in line or "AGENTS-GUIDE.md` §" in line):
                assert "§7" in line, (skill.name, line)


def test_skill_version_header_is_the_highest_history_entry():
    """The header used the first history line: one skill showed an empty
    version, two showed a version older than their own history."""
    for skill in (ROOT / "_skills").glob("*/SKILL.md"):
        text = skill.read_text(encoding="utf-8")
        if "**Version History**" not in text:
            continue
        m = re.search(r"\*\*Version\*\*: (v[\d.]+) \(Updated: (\d{4}-\d{2}-\d{2})\)", text)
        assert m, skill
        listed = re.findall(r"- (?:skill )?v(\d+\.\d+\.\d+)", text)
        assert listed, skill
        key = lambda v: tuple(int(x) for x in v.split("."))
        assert key(m.group(1)[1:]) == max(map(key, listed)), skill


def test_truncated_sentence_in_memory_skill():
    body = (ROOT / "_skills" / "cursor-agent-team-memory" / "SKILL.md").read_text(encoding="utf-8")
    assert "`INDEX-<topic>.md` is read when that topic is current." in body
    assert "is read when that\n" not in body


# ---------------------------------------------------------------- scripts
def test_commit_workspace_refuses_a_directory_before_staging(tmp_path):
    host = tmp_path / "host"
    (host / "cursor-agent-team").mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=host, check=True)
    (host / "notes").mkdir()
    (host / "notes" / "a.md").write_text("x", encoding="utf-8")
    import os
    r = subprocess.run([PY, str(SCRIPTS / "commit_workspace.py"), "notes", "-m", "m"],
                       cwd=host, capture_output=True, text=True, input="", timeout=120,
                       env=dict(os.environ, CAT_HOST_ROOT=str(host)))
    assert "is a directory" in r.stdout, r.stdout + r.stderr
    staged = subprocess.run(["git", "diff", "--cached", "--name-only"], cwd=host,
                            capture_output=True, text=True).stdout
    assert staged == ""


def test_closing_audit_sees_an_indented_round():
    sys.path.insert(0, str(SCRIPTS))
    try:
        import closing_protocol as cp
    finally:
        sys.path.pop(0)
    old = "# tree\n- Timeline:\n  - round_01 (2026-12-31): first\n"
    new = old + "  - round_02 (2026-12-31): second\n"
    rounds = lambda t: set(re.findall(r"^\s*[-*]\s*round_(\w+)", t, re.M))
    assert rounds(new) - rounds(old) == {"02"}
    assert cp._gateway_info(subprocess.CompletedProcess([], 0, '{\n  "ok": true,\n  "message": "appended notes/x.md"\n}', "")) == "appended notes/x.md"
    assert "}" not in cp._gateway_info(subprocess.CompletedProcess([], 0, '{\n  "ok": true,\n  "message": "m"\n}', ""))


def test_board_slug_cuts_at_a_word_boundary():
    sys.path.insert(0, str(SCRIPTS))
    try:
        import cat_write
    finally:
        sys.path.pop(0)
    slug = cat_write.board_slug("P2 walk branch topic round done today")
    assert len(slug) <= 24 and slug in "p2-walk-branch-topic-round-done-today", slug
    assert cat_write.board_slug("接口定稿") == "msg"


def test_parallel_docstring_is_not_doubled():
    src = (SCRIPTS / "cat_parallel.py").read_text(encoding="utf-8")
    assert "run the copyCommands" not in src
    assert "编号一律以" not in src
