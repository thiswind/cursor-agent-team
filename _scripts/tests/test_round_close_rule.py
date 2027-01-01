"""Tests for the round-close rule (每轮收尾落盘), v3.1.0.

The rule is ONE text (ROUND_CLOSE_BODY in _install_utils.py) that reaches
every host through its own always-on channel:

  Trae CN    -> managed CAT:ROUND-CLOSE section in the host root AGENTS.md
                (written by install_trae_cn.py, next to CAT:ROUTING)
  WorkBuddy  -> the same AGENTS.md section (install_workbuddy.py; the host
                has no rules directory)
  Cursor     -> _cursor/rules/round-close.mdc (alwaysApply: true), rendered
                by convert_rules_trae_cn.py from the same body
  Claude Code-> _claude/rules/round-close.md, rendered the same way

cat_doctor.py carries its own copy of the section wording (the installed
doctor ships alone) and checks hosts whose channel is AGENTS.md for presence
and drift. These tests keep every copy equal and every channel idempotent.
"""

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
PRODUCT = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(PRODUCT))

import _install_utils as u  # noqa: E402
import cat_doctor  # noqa: E402
import convert_rules_trae_cn as crt  # noqa: E402


class TmpBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()


def _load_installer(name, alias):
    spec = importlib.util.spec_from_file_location(alias, PRODUCT / name)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---------------------------------------------------------------------------
# One text, no stray copies
# ---------------------------------------------------------------------------

class TestSingleSource(unittest.TestCase):

    def test_doctor_carries_the_same_wording(self):
        """The doctor ships alone in the installed skill, so it carries its
        own copy of the section; it must never drift from _install_utils."""
        self.assertEqual(cat_doctor.ROUND_CLOSE_START, u.ROUND_CLOSE_START)
        self.assertEqual(cat_doctor.ROUND_CLOSE_END, u.ROUND_CLOSE_END)
        self.assertEqual(cat_doctor.ROUND_CLOSE_HEADING, u.ROUND_CLOSE_HEADING)
        self.assertEqual(cat_doctor.ROUND_CLOSE_BODY, u.ROUND_CLOSE_BODY)
        self.assertEqual(cat_doctor.ROUND_CLOSE_BETWEEN, u.ROUND_CLOSE_BETWEEN)
        # the between-text is what the section really contains
        section_between = u.ROUND_CLOSE_SECTION.split(u.ROUND_CLOSE_START, 1)[1]
        section_between = section_between.split(u.ROUND_CLOSE_END, 1)[0]
        self.assertEqual(section_between, u.ROUND_CLOSE_BETWEEN)

    def test_rule_files_render_the_same_body(self):
        targets = dict(crt.targets())
        mdc = targets[str(Path("_cursor") / "rules" / "round-close.mdc")]
        claude = targets[str(Path("_claude") / "rules" / "round-close.md")]
        # parse the .mdc frontmatter the way the generator parses sources
        m = re.match(r"^---\n(.*?)\n---\n(.*)$", mdc, re.S)
        self.assertIsNotNone(m, "round-close.mdc must carry frontmatter")
        self.assertIn("alwaysApply: true", m.group(1))
        self.assertEqual(m.group(2).strip(), u.ROUND_CLOSE_BODY.strip())
        self.assertEqual(claude, u.ROUND_CLOSE_BODY.strip() + "\n")

    def test_generated_rule_files_are_current(self):
        """The shipped rule files must equal what the generator renders now
        (the same property convert_rules_trae_cn.py --check enforces)."""
        for rel, content in crt.targets():
            path = PRODUCT / rel
            self.assertTrue(path.is_file(), rel)
            self.assertEqual(path.read_text(encoding="utf-8"), content, rel)

    def test_cursor_and_claude_installers_ship_the_rule_file(self):
        cursor = _load_installer("install.py", "cat_install")
        claude = _load_installer("install_claude_code.py", "cat_install_cc")
        self.assertIn(("_cursor/rules/round-close.mdc", ".cursor/rules/round-close.mdc"),
                      cursor.RULE_FILES)
        self.assertIn(("_claude/rules/round-close.md", ".claude/rules/round-close.md"),
                      claude.RULE_FILES)

    def test_trae_has_no_second_copy_of_the_rule(self):
        """Trae CN's channel is the AGENTS.md section; a rule file would
        inject the rule twice."""
        trae = _load_installer("install_trae_cn.py", "cat_install_trae")
        self.assertNotIn(("round-close.md", "round-close.md"),
                         [(s, d) for s, d in trae.RULE_FILES])
        self.assertFalse(any("round-close" in d for _, d in trae.RULE_FILES))

    def test_wording_has_no_maintainer_name_or_internal_numbers(self):
        texts = [u.ROUND_CLOSE_BODY, u.ROUND_CLOSE_SECTION, cat_doctor.ROUND_CLOSE_BODY,
                 dict(crt.targets())[str(Path("_cursor") / "rules" / "round-close.mdc")],
                 dict(crt.targets())[str(Path("_claude") / "rules" / "round-close.md")]]
        for t in texts:
            self.assertNotIn("胡", t)
            self.assertNotIn("thiswind", t)
            self.assertNotRegex(t, r"\bFR-\d")
            self.assertNotRegex(t, r"\bRFC-\d")
            self.assertNotRegex(t, r"PLAN-[A-Za-z0-9]+-\d{3}")

    def test_wording_matches_product_reality(self):
        t = u.ROUND_CLOSE_BODY
        for needle in ("discussion_topics.md",
                       "cat_write.py topic-round",
                       "validate_topic_tree.py",
                       "cat_write.py notes --append",
                       "commit_workspace.py",
                       "closing_protocol.py",
                       "AGENTS-GUIDE.md",
                       "ai_workspace/notes/",
                       "plans/INDEX.md",
                       "scratchpad/temp/"):
            self.assertIn(needle, t, needle)
        # the states the rule names as the single source of truth
        self.assertIn("状态唯一信源", t)
        self.assertNotIn("HANDOFF.md", t)


# ---------------------------------------------------------------------------
# The managed AGENTS.md section writer
# ---------------------------------------------------------------------------

HOST_HEAD = "# My project\n\nHost-owned rules.\n\n## Deploy\n\nhost instructions\n"
HOST_TAIL = "## Something after\n\nmore host content\n"


class TestApplySection(TmpBase):

    def test_append_keeps_host_bytes(self):
        text = HOST_HEAD + HOST_TAIL
        out = u.apply_round_close_section(text)
        self.assertTrue(out.startswith(text.rstrip("\n")))
        self.assertTrue(out.endswith(u.ROUND_CLOSE_END + "\n"))
        self.assertIn(HOST_HEAD, out)
        self.assertIn(HOST_TAIL, out)

    def test_idempotent(self):
        once = u.apply_round_close_section(HOST_HEAD)
        twice = u.apply_round_close_section(once)
        self.assertEqual(once, twice)

    def test_drift_is_replaced_between_markers_only(self):
        text = HOST_HEAD + u.apply_round_close_section("").lstrip("\n")
        marked = u.ROUND_CLOSE_START in text
        self.assertTrue(marked)
        drifted = text.replace("收尾四步", "被人改过的收尾四步")
        out = u.apply_round_close_section(drifted)
        self.assertNotIn("被人改过", out)
        self.assertIn(u.ROUND_CLOSE_BODY.strip()[:40], out)
        self.assertTrue(out.startswith(HOST_HEAD))

    def test_routing_and_round_close_sections_are_independent(self):
        """The CAT:ROUTING refresh must not touch CAT:ROUND-CLOSE and vice
        versa — two managed sections, two independent replacements."""
        trae = _load_installer("install_trae_cn.py", "cat_install_trae")
        text = HOST_HEAD + trae._CAT_ROUTING_SECTION + HOST_TAIL
        with_rc = u.apply_round_close_section(text)
        refreshed = trae._replace_routing_section(with_rc)
        self.assertEqual(refreshed.count(u.ROUND_CLOSE_START), 1)
        self.assertIn(u.ROUND_CLOSE_HEADING, refreshed)
        # and refreshing the round-close section leaves the routing section alone
        again = u.apply_round_close_section(refreshed)
        self.assertIn("<!-- CAT:ROUTING START", again)
        self.assertEqual(again.count(trae._CAT_ROUTING_START), 1)
        self.assertEqual(again, with_rc.replace(trae._CAT_ROUTING_SECTION.rstrip("\n"),
                                                trae._CAT_ROUTING_SECTION.rstrip("\n")))

    def test_ensure_states(self):
        host = self.dir / "host"
        host.mkdir()
        self.assertEqual(u.ensure_round_close_section(str(host)), "created")
        agents = host / "AGENTS.md"
        self.assertEqual(agents.read_text(encoding="utf-8"), u.ROUND_CLOSE_SECTION)
        self.assertEqual(u.ensure_round_close_section(str(host)), "current")
        agents.write_text(HOST_HEAD, encoding="utf-8")
        self.assertEqual(u.ensure_round_close_section(str(host)), "appended")
        self.assertIn(HOST_HEAD, agents.read_text(encoding="utf-8"))
        self.assertEqual(u.ensure_round_close_section(str(host)), "current")
        drifted = agents.read_text(encoding="utf-8").replace("话题树", "话题树(改)")
        agents.write_text(drifted, encoding="utf-8")
        self.assertEqual(u.ensure_round_close_section(str(host)), "refreshed")
        self.assertNotIn("(改)", agents.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# The installers, end to end
# ---------------------------------------------------------------------------

class InstallerEndToEnd(TmpBase):
    """Real installers on a throwaway host (same clean-room shape as the
    AGENTS.md routing tests)."""

    def _product(self, with_git=True):
        host = self.dir / "host"
        host.mkdir()
        product = host / "cursor-agent-team"
        shutil.copytree(PRODUCT, product,
                        ignore=shutil.ignore_patterns("__pycache__", ".git",
                                                      "ai_workspace", ".pytest_cache"))
        if with_git:
            subprocess.run(["git", "init", "-q"], cwd=host, check=True)
        return host, product

    def _run(self, host, product, *argv):
        r = subprocess.run([sys.executable, "-B", str(product / argv[0]), *argv[1:]],
                           cwd=host, capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def _record(self, host, dot_dir):
        return json.loads((host / dot_dir / ".cursor-agent-team-installed")
                          .read_text(encoding="utf-8"))


class TestTraeInstall(InstallerEndToEnd):

    def test_fresh_install_has_both_sections_and_reinstall_is_a_noop(self):
        host, product = self._product()
        out = self._run(host, product, "install_trae_cn.py")
        agents = host / "AGENTS.md"
        text = agents.read_text(encoding="utf-8")
        self.assertIn("<!-- CAT:ROUTING START", text)
        self.assertIn(u.ROUND_CLOSE_START, text)
        self.assertEqual(text.count(u.ROUND_CLOSE_HEADING), 1)
        self.assertIn(u.ROUND_CLOSE_BODY.strip()[:40], text)
        # the created file is recorded, so uninstall removes it
        record = self._record(host, ".trae")
        self.assertIn("AGENTS.md", record["files"])
        # reinstall changes nothing
        self._run(host, product, "install_trae_cn.py")
        self.assertEqual((host / "AGENTS.md").read_text(encoding="utf-8"), text)

    def test_existing_host_file_gains_both_sections_without_being_owned(self):
        host, product = self._product()
        agents = host / "AGENTS.md"
        agents.write_text(HOST_HEAD, encoding="utf-8")
        self._run(host, product, "install_trae_cn.py")
        text = agents.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(HOST_HEAD.rstrip("\n")))
        self.assertIn("<!-- CAT:ROUTING START", text)
        self.assertIn(u.ROUND_CLOSE_START, text)
        record = self._record(host, ".trae")
        self.assertNotIn("AGENTS.md", record["files"])


class TestWorkBuddyInstall(InstallerEndToEnd):

    def test_fresh_install_creates_agents_md_and_records_it(self):
        host, product = self._product()
        out = self._run(host, product, "install_workbuddy.py")
        self.assertIn("round-close rule section", out)
        agents = host / "AGENTS.md"
        text = agents.read_text(encoding="utf-8")
        self.assertIn(u.ROUND_CLOSE_START, text)
        self.assertIn(u.ROUND_CLOSE_END, text)
        self.assertNotIn("<!-- CAT:ROUTING START", text)   # routing is Trae's section
        record = self._record(host, ".workbuddy")
        self.assertIn("AGENTS.md", record["files"])
        # reinstall changes nothing
        self._run(host, product, "install_workbuddy.py")
        self.assertEqual((host / "AGENTS.md").read_text(encoding="utf-8"), text)

    def test_existing_host_file_gains_the_section_and_stays_unowned(self):
        host, product = self._product()
        agents = host / "AGENTS.md"
        agents.write_text(HOST_HEAD + HOST_TAIL, encoding="utf-8")
        self._run(host, product, "install_workbuddy.py")
        text = agents.read_text(encoding="utf-8")
        self.assertIn(HOST_HEAD, text)
        self.assertIn(HOST_TAIL, text)
        self.assertIn(u.ROUND_CLOSE_START, text)
        record = self._record(host, ".workbuddy")
        self.assertNotIn("AGENTS.md", record["files"])
        # a second WorkBuddy install (after a Trae install wrote its sections)
        # must not duplicate the section
        self._run(host, product, "install_trae_cn.py")
        after_trae = agents.read_text(encoding="utf-8")
        self.assertEqual(after_trae.count(u.ROUND_CLOSE_HEADING), 1)
        self._run(host, product, "install_workbuddy.py")
        final = agents.read_text(encoding="utf-8")
        self.assertEqual(final.count(u.ROUND_CLOSE_HEADING), 1)
        self.assertEqual(final.count("<!-- CAT:ROUTING START"), 1)


class TestRuleFileHosts(InstallerEndToEnd):

    def test_cursor_and_claude_install_the_rule_file_without_touching_agents_md(self):
        host, product = self._product()
        agents = host / "AGENTS.md"
        agents.write_text(HOST_HEAD, encoding="utf-8")
        before = agents.read_bytes()
        self._run(host, product, "install.py", "--ide", "cursor")
        mdc = host / ".cursor" / "rules" / "round-close.mdc"
        self.assertTrue(mdc.is_file())
        self.assertEqual(mdc.read_text(encoding="utf-8"),
                         (PRODUCT / "_cursor" / "rules" / "round-close.mdc")
                         .read_text(encoding="utf-8"))
        self.assertEqual(agents.read_bytes(), before, "the Cursor layer must not touch AGENTS.md")
        self._run(host, product, "install_claude_code.py")
        md = host / ".claude" / "rules" / "round-close.md"
        self.assertTrue(md.is_file())
        self.assertEqual(md.read_text(encoding="utf-8"),
                         (PRODUCT / "_claude" / "rules" / "round-close.md")
                         .read_text(encoding="utf-8"))
        self.assertEqual(agents.read_bytes(), before, "the Claude Code layer must not touch AGENTS.md")
        # reinstalling is a refresh of owned files: still identical, still no AGENTS.md writes
        self._run(host, product, "install.py", "--ide", "cursor")
        self._run(host, product, "install_claude_code.py")
        self.assertEqual(agents.read_bytes(), before)


# ---------------------------------------------------------------------------
# cat_doctor's roundclose check
# ---------------------------------------------------------------------------

class TestDoctorRoundClose(TmpBase):

    def _record(self, dot_dir, version=None):
        d = self.dir / dot_dir
        d.mkdir(parents=True)
        version = version or (PRODUCT / "VERSION").read_text(encoding="utf-8").strip()
        (d / ".cursor-agent-team-installed").write_text(
            json.dumps({"source": "cursor-agent-team", "platform": dot_dir.strip("."),
                        "version": version, "files": []}), encoding="utf-8")

    def test_present_and_current_is_ok(self):
        (self.dir / "AGENTS.md").write_text(
            HOST_HEAD + u.ROUND_CLOSE_SECTION + HOST_TAIL, encoding="utf-8")
        r = cat_doctor.check_round_close(self.dir)
        self.assertEqual(r["status"], "ok")
        self.assertIn("present and current", r["detail"])

    def test_drifted_section_is_critical(self):
        text = HOST_HEAD + u.ROUND_CLOSE_SECTION.replace("收尾四步", "收尾五步") + HOST_TAIL
        (self.dir / "AGENTS.md").write_text(text, encoding="utf-8")
        r = cat_doctor.check_round_close(self.dir)
        self.assertEqual(r["status"], "critical")
        self.assertIn("drifted", r["critical"])

    def test_missing_on_an_agents_md_channel_host_is_critical(self):
        for dot_dir in (".trae", ".workbuddy"):
            host = self.dir / dot_dir.strip(".")
            host.mkdir()
            (host / "AGENTS.md").write_text(HOST_HEAD, encoding="utf-8")
            d = host / dot_dir
            d.mkdir()
            (d / ".cursor-agent-team-installed").write_text(
                json.dumps({"version": "3.0.0", "files": []}), encoding="utf-8")
            r = cat_doctor.check_round_close(host)
            self.assertEqual(r["status"], "critical", dot_dir)
            self.assertIn("no round-close section", r["critical"])

    def test_missing_on_rules_directory_hosts_is_not_applicable(self):
        for dot_dir in (".cursor", ".claude"):
            host = self.dir / dot_dir.strip(".")
            host.mkdir()
            (host / "AGENTS.md").write_text(HOST_HEAD, encoding="utf-8")
            d = host / dot_dir
            d.mkdir()
            (d / ".cursor-agent-team-installed").write_text(
                json.dumps({"version": "3.0.0", "files": []}), encoding="utf-8")
            r = cat_doctor.check_round_close(host)
            self.assertEqual(r["status"], "ok", dot_dir)
            self.assertIn("not applicable", r["detail"])

    def test_no_agents_md_at_all_is_not_applicable(self):
        r = cat_doctor.check_round_close(self.dir)
        self.assertEqual(r["status"], "ok")
        self.assertIn("no AGENTS.md", r["detail"])

    def test_doctor_wiring(self):
        """The check is part of doctor(): one output line, a JSON entry, and
        the memory line stays last."""
        import contextlib
        import io
        host = self.dir / "host"
        host.mkdir()
        (host / "cursor-agent-team" / "ai_workspace").mkdir(parents=True)
        (host / "cursor-agent-team" / "ai_workspace" / "discussion_topics.md").write_text(
            "# topics\n", encoding="utf-8")
        (host / "cursor-agent-team" / ".gitignore").write_text("# CAT STATE LAYER\n", encoding="utf-8")
        (host / "cursor-agent-team" / "VERSION").write_text("0.0.0\n", encoding="utf-8")
        (host / "AGENTS.md").write_text(u.ROUND_CLOSE_SECTION, encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=host, check=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t",
                        "add", "."], cwd=host, check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t",
                        "commit", "-q", "-m", "host"], cwd=host,
                       check=True, capture_output=True)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            res = cat_doctor.doctor(host)
        out = buf.getvalue()
        self.assertTrue(res["ok"])
        self.assertEqual(res["round_close"]["status"], "ok")
        self.assertEqual(out.count("  roundclose: "), 1)
        self.assertIn("round-close section present and current", out)
        self.assertEqual(out.rstrip().splitlines()[-1].startswith("  memory  :"), True)
        # --json carries the check too
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            cat_doctor.doctor(host, json_out=True)
        payload = json.loads(buf2.getvalue())
        self.assertEqual(payload["round_close"]["detail"],
                         "round-close section present and current")


if __name__ == "__main__":
    unittest.main()
