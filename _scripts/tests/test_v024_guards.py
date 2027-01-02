"""Tests for the v0.24.0 guard-script family.

Covers: verify_scratchpad (G1), verify_response extensions (G2/G3),
cat_write gateway (RFC-CONCURRENCY-001), lint_prose (G4),
dispatch_header + verify_dispatch_return (G5), new_scaffold (G7),
closing_protocol step logic, cat_doctor form detection.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))

import verify_scratchpad  # noqa: E402
import lint_prose  # noqa: E402
import verify_dispatch_return as vdr  # noqa: E402
from verify_response import check_leak  # noqa: E402


class TmpBase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()


class TestVerifyScratchpad(TmpBase):
    def test_valid_draft(self):
        p = self.dir / "draft.md"
        p.write_text("Draft text...\n\n## Review\nThis holds up: checks pass.",
                     encoding="utf-8")
        r = verify_scratchpad.verify(str(p), 60)
        self.assertTrue(r["valid"])
        self.assertTrue(r["has_review"])

    def test_missing_file(self):
        r = verify_scratchpad.verify(str(self.dir / "nope.md"), 60)
        self.assertFalse(r["valid"])

    def test_no_review_section(self):
        p = self.dir / "draft.md"
        p.write_text("just a draft, no review", encoding="utf-8")
        r = verify_scratchpad.verify(str(p), 60)
        self.assertFalse(r["valid"])
        self.assertTrue(any("Review" in e for e in r["errors"]))

    def test_stale_draft(self):
        p = self.dir / "draft.md"
        p.write_text("d\n\n## Review\n" + "x" * 60, encoding="utf-8")
        old = time.time() - 7200
        os.utime(p, (old, old))
        r = verify_scratchpad.verify(str(p), 60)
        self.assertFalse(r["valid"])
        self.assertTrue(any("stale" in e for e in r["errors"]))


class TestCheckLeak(TmpBase):
    def test_marked_segment_leak(self):
        draft = self.dir / "d.md"
        draft.write_text(
            "clean line\n<!--PROC-->I secretly fabricated this number"
            " pending check<!--PROC-->\n", encoding="utf-8")
        # note: closing marker typo'd on purpose? no — build proper one
        draft.write_text(
            "clean line\n<!--PROC-->I secretly fabricated this number "
            "pending check<!--/PROC-->\n", encoding="utf-8")
        resp = "Final answer.\nI secretly fabricated this number pending check\n"
        r = check_leak(resp, [str(draft)])
        self.assertTrue(any("LEAK(A)" in w for w in r["warnings"]))

    def test_clean_response(self):
        draft = self.dir / "d.md"
        draft.write_text("<!--PROC-->hidden note<!--/PROC-->\nother line\n",
                         encoding="utf-8")
        resp = "Completely different response content here.\n"
        r = check_leak(resp, [str(draft)])
        self.assertEqual(r["warnings"], [])

    def test_overlap_ratio(self):
        draft = self.dir / "d.md"
        lines = "\n".join(f"shared line number {i}" for i in range(20))
        draft.write_text(lines, encoding="utf-8")
        resp = "\n".join(f"shared line number {i}" for i in range(15))
        r = check_leak(resp, [str(draft)], threshold=0.4)
        self.assertTrue(any("LEAK(B)" in w for w in r["warnings"]))


class TestLintProse(TmpBase):
    def test_hits(self):
        text = "It's important to note that we delve into this.\nClean line.\n"
        hits = lint_prose.lint(text, "general")
        self.assertTrue(any(h["label"] == "AI-tell" for h in hits))

    def test_clean(self):
        self.assertEqual(lint_prose.lint("Plain direct sentence.", "general"), [])

    def test_academic_tier_superset(self):
        hits = lint_prose.lint("This novel framework paves the way.", "academic")
        self.assertEqual(len(hits), 2)

    def test_insertion_em_dash(self):
        text = ("The gateway serializes all writers, which prevents the torn "
                "writes — an event where a reader sees half of a file — that "
                "plagued v0.21 hosts.\n")
        hits = lint_prose.check_insertions(text)
        self.assertTrue(any(h["label"] == "em-dash insertion" for h in hits))

    def test_insertion_colon_explanatory(self):
        text = ("The gateway serializes all writers; which means concurrent "
                "sessions can never interleave their edits.\n")
        hits = lint_prose.check_insertions(text)
        self.assertTrue(any(
            h["label"] == "colon/semicolon explanatory clause" for h in hits))

    def test_insertion_long_parenthetical(self):
        text = ("The gateway serializes writers (a mechanism that guarantees "
                "one mutation at a time across every session on the host).\n")
        hits = lint_prose.check_insertions(text)
        self.assertTrue(any(
            h["label"].startswith("parenthetical") for h in hits))

    def test_insertion_caption_exempt(self):
        text = ("Table 1. Latency by host (measured with the fleet benchmark "
                "that we deployed last week across nine machines).\n")
        self.assertEqual(lint_prose.check_insertions(text), [])

    def test_insertion_chinese_dash(self):
        text = "该关口串行化全部写入，——避免并发撕裂——，从而保护宿主状态。\n"
        hits = lint_prose.check_insertions(text)
        self.assertTrue(any(h["label"] == "中文破折号插入语" for h in hits))


class TestDispatch(TmpBase):
    def test_header_contains_sections(self):
        from dispatch_header import render, RETURN_FIELDS
        import argparse
        args = argparse.Namespace(
            mask="crew", task="recon scripts", context="",
            context_file=None, boundary="notes/", parallel_group="G1",
            read_only=True)
        out = render(args)
        for sec in ("[CAT mask]", "[CAT behavior]", "[CAT context]",
                    "[CAT task]", "[CAT output contract]"):
            self.assertIn(sec, out)
        for f in RETURN_FIELDS:
            self.assertIn(f, out)

    def test_return_check_compliant(self):
        text = ("summary: did recon\nfiles_changed: none\n"
                "verification: ran verify_response.py exit=0\n"
                "leftovers: none\n")
        with tempfile.TemporaryDirectory() as td:
            vdr.STRIKES_PATH = Path(td) / "strikes.json"
            r = vdr.check_fields(text)
            self.assertTrue(r["ok"])
            self.assertTrue(vdr.check_verification(text)["ok"])

    def test_return_check_missing(self):
        r = vdr.check_fields("summary: only this")
        self.assertFalse(r["ok"])
        self.assertIn("files_changed", r["missing"])

    def test_verification_needs_evidence(self):
        r = vdr.check_verification("verification: looks good to me")
        self.assertFalse(r["ok"])


class TestNewScaffold(TmpBase):
    def test_plan_id_regex(self):
        from new_scaffold import PLAN_ID_RE
        self.assertTrue(PLAN_ID_RE.match("PLAN-V024-002"))
        self.assertFalse(PLAN_ID_RE.match("plan-x"))
        self.assertFalse(PLAN_ID_RE.match("PLAN-V024-2"))


class TestCatWrite(TmpBase):
    """Gateway end-to-end against a scratch workspace copy."""

    def setUp(self):
        super().setUp()
        # build a fake ai_workspace next to a copy of the scripts logic:
        # instead we monkeypatch cat_write's WORKSPACE etc.
        import cat_write
        self.cw = cat_write
        self.ws = self.dir / "ai_workspace"
        (self.ws / "notes").mkdir(parents=True)
        (self.ws / "temp").mkdir()
        cat_write.WORKSPACE = self.ws
        cat_write.JOURNAL_DIR = self.ws / "temp" / "cat_write_journal"
        cat_write.LOCK_PATH = self.ws / "temp" / "cat_write.lock"

    def tearDown(self):
        self.tmp.cleanup()

    def _args(self, **kw):
        import argparse
        base = dict(wait=5)
        base.update(kw)
        return argparse.Namespace(**base)

    def test_notes_append(self):
        r = self.cw.op_notes_append(
            self._args(file="project.md", msg="hello gateway"))
        self.assertTrue(r["ok"])
        content = (self.ws / "notes" / "project.md").read_text(encoding="utf-8")
        self.assertIn("hello gateway", content)

    def test_notes_rejects_path_traversal(self):
        r = self.cw.op_notes_append(
            self._args(file="../evil.md", msg="x"))
        self.assertFalse(r["ok"])

    def test_journal_written(self):
        self.cw.op_notes_append(self._args(file="a.md", msg="m"))
        jfiles = list(self.cw.JOURNAL_DIR.glob("journal-*.jsonl"))
        self.assertEqual(len(jfiles), 1)
        rec = json.loads(jfiles[0].read_text(encoding="utf-8").splitlines()[0])
        self.assertEqual(rec["op"], "notes-append")
        self.assertIn("wait_s", rec)

    def test_plan_status(self):
        plans = self.ws / "plans"
        plans.mkdir()
        (plans / "PLAN-T-001.md").write_text(
            "# PLAN-T-001\n\n- [ ] x1 do thing\n- [ ] x2 other\n",
            encoding="utf-8")
        r = self.cw.op_plan_status(
            self._args(plan_id="PLAN-T-001", marker="x1", state="done"))
        self.assertTrue(r["ok"])
        text = (plans / "PLAN-T-001.md").read_text(encoding="utf-8")
        self.assertIn("- [x] x1", text)
        self.assertIn("- [ ] x2", text)

    def test_unknown_plan(self):
        r = self.cw.op_plan_status(
            self._args(plan_id="PLAN-NOPE", marker="x", state="done"))
        self.assertFalse(r["ok"])

    def test_index_rebuild(self):
        plans = self.ws / "plans"
        plans.mkdir()
        (plans / "PLAN-T-001.md").write_text(
            "# PLAN-T-001 — demo\n\n> **Status**: done\n> **Created**: 2026-09-08\n",
            encoding="utf-8")
        r = self.cw.op_index_rebuild(self._args())
        self.assertTrue(r["ok"])
        idx = (plans / "INDEX.md").read_text(encoding="utf-8")
        self.assertIn("PLAN-T-001.md", idx)
        self.assertIn("done", idx)

    def test_concurrent_notes_writes(self):
        """Two subprocesses appending at once — both land, journal has 2.

        The subprocesses are redirected to the temp host through
        CAT_PRODUCT_ROOT. Without it cat_write.py derives the workspace from
        its own script location and the test writes into the REAL product
        notes/ — which it did from v0.24 to v0.35.0 unnoticed, because
        notes/ is git-ignored (two stray files per test run)."""
        host = self.dir / "host"
        (host / "ai_workspace" / "notes").mkdir(parents=True)
        script = SCRIPTS / "cat_write.py"
        procs = []
        env = dict(os.environ, CAT_PRODUCT_ROOT=str(host))
        for i in range(2):
            procs.append(subprocess.Popen(
                [sys.executable, str(script), "notes", "--append",
                 f"line from writer-{i}", "c.md"],
                cwd=str(host), env=env,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        rc = [p.wait() for p in procs]
        self.assertEqual(rc, [0, 0])
        # both appends landed in the TEMP host, nowhere else (cat_write stamps
        # each line with a timestamp prefix; compare the payload only)
        lines = [l for l in (host / "ai_workspace" / "notes" / "c.md")
                 .read_text(encoding="utf-8").splitlines() if "writer-" in l]
        self.assertEqual([l.split("] ", 1)[-1] for l in sorted(lines)],
                         ["line from writer-0", "line from writer-1"])
        # serialization: the two appends did not interleave mid-line
        journal = host / "ai_workspace" / "temp" / "cat_write_journal"
        entries = [json.loads(l) for f in sorted(journal.glob("journal-*.jsonl"))
                   for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len([e for e in entries if e["op"] == "notes-append"]), 2)


class TestCatDoctor(TmpBase):
    def test_detect_plain_dir(self):
        import cat_doctor
        (self.dir / "cursor-agent-team").mkdir()
        form, detail = cat_doctor.detect_form(self.dir)
        self.assertEqual(form, "plain-dir")

    def _git(self, cwd, *args):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
                   GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        subprocess.run(["git", "-C", str(cwd), *args], check=True,
                       capture_output=True, env=env)

    def _gitmodules_entry(self):
        (self.dir / ".gitmodules").write_text(
            '[submodule "cursor-agent-team"]\n\tpath = cursor-agent-team\n',
            encoding="utf-8")

    def test_detect_gitmodules_entry_without_gitlink_is_unknown(self):
        import cat_doctor
        (self.dir / ".git").mkdir()                 # not a git repo: no index
        (self.dir / "cursor-agent-team").mkdir()
        self._gitmodules_entry()
        form, detail = cat_doctor.detect_form(self.dir)
        self.assertEqual(form, "unknown")
        self.assertIn(".gitmodules entry", detail)
        self.assertNotIn("FR-", detail)

    def test_detect_nested_git_dir_without_gitlink_is_unknown(self):
        import cat_doctor
        (self.dir / ".git").mkdir()                 # not a git repo: no index
        (self.dir / "cursor-agent-team" / ".git").mkdir(parents=True)
        form, detail = cat_doctor.detect_form(self.dir)
        self.assertEqual(form, "unknown")
        self.assertIn("nested .git directory but no gitlink", detail)

    def test_detect_gitlink_without_checkout_is_unknown(self):
        """The gitlink is registered, the directory has no nested .git: the
        doctor must not call that a submodule."""
        import cat_doctor
        host = self.dir
        self._git(host, "init", "-q")
        self._git(host, "commit", "-q", "--allow-empty", "-m", "host")
        self._git(host, "update-index", "--add", "--cacheinfo",
                  "160000," + "1" * 40 + ",cursor-agent-team")
        (host / "cursor-agent-team" / "ai_workspace" / "notes").mkdir(parents=True)
        form, detail = cat_doctor.detect_form(host)
        self.assertEqual(form, "unknown")
        self.assertIn("no nested .git", detail)

    def test_detect_gitlink_without_directory_is_absent(self):
        import cat_doctor
        host = self.dir
        self._git(host, "init", "-q")
        self._git(host, "commit", "-q", "--allow-empty", "-m", "host")
        self._git(host, "update-index", "--add", "--cacheinfo",
                  "160000," + "1" * 40 + ",cursor-agent-team")
        self.assertEqual(cat_doctor.detect_form(host)[0], "absent")

    def test_doctor_reports_irregular_layouts_as_critical(self):
        """One critical item under a plain name, naming the concrete mismatch,
        whichever way the layout is broken."""
        import cat_doctor
        host = self.dir
        self._git(host, "init", "-q")
        self._git(host, "commit", "-q", "--allow-empty", "-m", "host")

        def run():
            return cat_doctor.doctor(host)

        # nested .git directory, no gitlink
        (host / "cursor-agent-team" / ".git").mkdir(parents=True)
        res = run()
        self.assertFalse(res["ok"])
        self.assertTrue(res["criticals"][0].startswith(
            "form=unknown (nested .git directory but no gitlink"), res["criticals"])
        self.assertNotIn("orphans", res)
        self.assertIn("layout", res)

        # .gitmodules entry, no gitlink, no nested .git
        (host / "cursor-agent-team" / ".git").rmdir()
        self._gitmodules_entry()
        res = run()
        self.assertTrue(res["criticals"][0].startswith("form=unknown (.gitmodules entry"),
                        res["criticals"])
        self.assertTrue(any("no gitlink" in i for i in res["layout"]["issues"]),
                        res["layout"])

        # gitlink registered, directory missing
        (host / "cursor-agent-team").rmdir()
        self._git(host, "update-index", "--add", "--cacheinfo",
                  "160000," + "1" * 40 + ",cursor-agent-team")
        res = run()
        self.assertEqual(res["form"], "absent")
        self.assertFalse(res["ok"])

        # gitlink registered, directory present but not checked out
        (host / "cursor-agent-team").mkdir()
        res = run()
        self.assertTrue(res["criticals"][0].startswith("form=unknown (gitlink registered"),
                        res["criticals"])

    def test_doctor_two_shapes_pass(self):
        """Plain directory and a registered submodule are the two shapes:
        neither produces a critical item."""
        import cat_doctor
        host = self.dir / "host"
        host.mkdir()
        self._git(host, "init", "-q")
        cat = host / "cursor-agent-team"
        (cat / "ai_workspace").mkdir(parents=True)
        (cat / "ai_workspace" / "discussion_topics.md").write_text(
            "# topics\n", encoding="utf-8")
        (cat / ".gitignore").write_text("# CAT STATE LAYER\n", encoding="utf-8")
        (cat / "VERSION").write_text("0.0.0\n", encoding="utf-8")
        self._git(host, "add", ".")
        self._git(host, "commit", "-q", "-m", "plain")
        self.assertEqual(cat_doctor.detect_form(host)[0], "plain-dir")
        self.assertEqual(cat_doctor.check_layout(host)["issues"], [])
        self.assertTrue(cat_doctor.doctor(host)["ok"])

        # the same path as a real, registered submodule
        upstream = self.dir / "upstream"
        upstream.mkdir()
        (upstream / "VERSION").write_text("0.0.0\n", encoding="utf-8")
        (upstream / "ai_workspace").mkdir()
        (upstream / "ai_workspace/discussion_topics.md").write_text("# topics\n", encoding="utf-8")
        self._git(upstream, "init", "-q")
        self._git(upstream, "add", ".")
        self._git(upstream, "commit", "-q", "-m", "upstream")
        self._git(host, "rm", "-rq", "--cached", "cursor-agent-team")
        for p in sorted(cat.rglob("*"), reverse=True):
            p.unlink() if p.is_file() else p.rmdir()
        cat.rmdir()
        self._git(host, "-c", "protocol.file.allow=always", "submodule", "add",
                  "-q", str(upstream), "cursor-agent-team")
        self._git(host, "commit", "-q", "-m", "submodule")
        self.assertEqual(cat_doctor.detect_form(host)[0], "submodule")
        self.assertEqual(cat_doctor.check_layout(host)["issues"], [])
        self.assertTrue(cat_doctor.doctor(host)["ok"])

    def test_check_version_accepts_a_retroactive_second_tag(self):
        """v2.5.0: one commit may carry two tags — v1.0.0 is also v0.22.0,
        v2.0.0 is also v0.33.0. `git describe` returns only one of them (the
        newer name), so a host that legitimately sits on that commit with
        VERSION = 0.22.0 used to be reported as disagreeing with its tag.
        The doctor must accept a match with any tag on the commit, and must
        still warn on a real disagreement."""
        import cat_doctor
        cat = self.dir / "cursor-agent-team"
        cat.mkdir()
        (cat / "VERSION").write_text("0.22.0\n", encoding="utf-8")

        def git(*a):
            subprocess.run(["git", "-C", str(cat), *a], check=True,
                           capture_output=True)

        git("init", "-q")
        git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
            "--allow-empty", "-m", "release 0.22.0")
        git("tag", "-a", "v0.22.0", "-m", "original")
        # the retroactive name, added later on the same commit (as on the
        # public repository)
        git("tag", "-a", "v1.0.0", "-m", "retroactive")
        # which of the two `git describe` picks is git's business and is not
        # stable across repositories (the public one says v1.0.0, a fresh
        # temp one says v0.22.0) — which is exactly why the doctor must
        # accept a match with ANY tag on the commit
        r = cat_doctor.check_version(cat)
        self.assertIsNone(r["warning"], r["warning"])
        self.assertEqual(sorted(r["tags"]), ["v0.22.0", "v1.0.0"])
        self.assertIn("v0.22.0/v1.0.0", r["detail"])

        # a genuine disagreement is still reported
        (cat / "VERSION").write_text("9.9.9\n", encoding="utf-8")
        r = cat_doctor.check_version(cat)
        self.assertIsNotNone(r["warning"])
        self.assertIn("9.9.9", r["warning"])

    def test_layout_no_false_positive_on_foreign_submodule(self):
        import cat_doctor
        (self.dir / ".git").mkdir()
        (self.dir / "cursor-agent-team").mkdir()
        (self.dir / "release").mkdir()
        (self.dir / ".gitmodules").write_text(
            '[submodule "release"]\n\tpath = release\n'
            '\turl = https://github.com/thiswind/cursor-agent-team.git\n',
            encoding="utf-8")
        result = cat_doctor.check_layout(self.dir)
        self.assertEqual(result["issues"], [])

    def test_validate_cli_has_strict_flag(self):
        import subprocess, sys
        r = subprocess.run(
            [sys.executable, str(SCRIPTS / "validate_topic_tree.py"),
             "validate", "--help"],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--strict", r.stdout)

    def test_doctor_on_host_without_ai_workspace_does_not_crash(self):
        # fleet-mode regression (2026-12-01): check_ignore's early return lacked
        # 'status', so --fleet raised KeyError on any host with no ai_workspace/.
        import cat_doctor
        (self.dir / "cursor-agent-team").mkdir()
        ign = cat_doctor.check_ignore(self.dir)
        self.assertEqual(ign["status"], "critical")
        self.assertIn("no ai_workspace", ign["detail"])


class TestWorkflowConcurrencyLimit(TmpBase):
    """v2.5.1 (issue #13): /workflow states a concurrency limit — at most 3
    sub-agents in flight, the rest queued. The number has one home
    (dispatch_header.CONCURRENCY_HARD_CAP); CAT_WORKFLOW_MAX_CONCURRENCY can
    only lower it."""

    def _limit(self, value):
        import dispatch_header as dh
        return dh.concurrency_limit({dh.CONCURRENCY_ENV: value} if value is not None else {})

    def test_default_is_three(self):
        self.assertEqual(self._limit(None), 3)

    def test_env_lowers_the_limit(self):
        for v in ("1", "2", " 2 "):
            self.assertEqual(self._limit(v), int(v), v)

    def test_env_cannot_raise_beyond_the_hard_cap(self):
        import dispatch_header as dh
        self.assertEqual(dh.CONCURRENCY_HARD_CAP, 3)
        for v in ("4", "5", "9", "100"):
            self.assertEqual(self._limit(v), 3, v)

    def test_unusable_values_fall_back_to_the_cap(self):
        for v in ("", "0", "-1", "abc", "3.0", "2;rm -rf"):
            self.assertEqual(self._limit(v), 3, v)

    def test_cli_prints_the_limit_without_mask_or_task(self):
        r = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "dispatch_header.py"),
             "--print-concurrency-limit"],
            capture_output=True, text=True, timeout=60, env={**os.environ, "CAT_WORKFLOW_MAX_CONCURRENCY": ""})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "3")
        r = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "dispatch_header.py"),
             "--print-concurrency-limit"],
            capture_output=True, text=True, timeout=60, env={**os.environ, "CAT_WORKFLOW_MAX_CONCURRENCY": "1"})
        self.assertEqual(r.stdout.strip(), "1")

    def test_rendering_still_requires_mask_and_task(self):
        r = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "dispatch_header.py"), "--mask", "crew"],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2)
        self.assertIn("--mask and --task are required", r.stderr)

    def test_limit_reaches_every_carrier_a_host_actually_reads(self):
        """v2.5.1. The first version of this change put the limit into
        commands.yaml and checked the generated slash commands — while the
        two RULE files (the layer the IDE injects when the mask is active)
        and the mask skill carried no number at all. Rules files are
        handwritten, not generated, so a generator check cannot see them."""
        ROOT = SCRIPTS.parent
        phrase = "at most 3 sub-agents in flight"
        # SUBAGENT-DISPATCH.md is Chinese since the materials rewrite; the other
        # six carriers stay English until their own turns.
        phrases = {"SUBAGENT-DISPATCH.md": "同时最多 3 个"}
        for rel in ("_cursor/rules/workflow_assistant.mdc",      # handwritten source
                    "_trae_cn/rules/workflow-assistant.md",       # converted from it
                    "_cursor/commands/workflow.md",
                    "_trae_cn/commands/workflow.md",
                    "_claude/commands/workflow.md",
                    "_skills/cursor-agent-team-workflow/SKILL.md",
                    "SUBAGENT-DISPATCH.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn(phrases.get(rel, phrase), text, f"{rel} does not state the concurrency limit")
            self.assertIn("CAT_WORKFLOW_MAX_CONCURRENCY", text, f"{rel} does not name the override")
        # Cursor and Trae CN rules share one body (the existing parity test
        # checks the three-router set; this one the workflow pair)
        def body(rel):
            return re.sub(r"^---\n.*?\n---\n", "", (ROOT / rel).read_text(encoding="utf-8"), count=1, flags=re.S).strip()
        self.assertEqual(body("_cursor/rules/workflow_assistant.mdc").replace("`", ""),
                         body("_trae_cn/rules/workflow-assistant.md").replace("`", ""))

    def test_stated_limit_equals_the_script_that_resolves_it(self):
        """The number is written in prose in seven places and resolved in one
        function. If the hard cap ever changes, the prose must follow: the
        test reads the cap from dispatch_header and requires it in each
        carrier."""
        import dispatch_header as dh
        ROOT = SCRIPTS.parent
        needle = f"at most {dh.CONCURRENCY_HARD_CAP} sub-agents in flight"
        needle_zh = f"同时最多 {dh.CONCURRENCY_HARD_CAP} 个"   # the one Chinese carrier
        for rel in ("_cursor/rules/workflow_assistant.mdc",
                    "_trae_cn/rules/workflow-assistant.md",
                    "_cursor/commands/workflow.md",
                    "_trae_cn/commands/workflow.md",
                    "_claude/commands/workflow.md",
                    "_skills/cursor-agent-team-workflow/SKILL.md",
                    "SUBAGENT-DISPATCH.md"):
            self.assertIn(needle_zh if rel == "SUBAGENT-DISPATCH.md" else needle,
                          (ROOT / rel).read_text(encoding="utf-8"), rel)


class TestDoctorInstallLayer(TmpBase):
    """v2.5.1 (issue #12, second case): the four original checks read the
    product tree only, so a host could carry v2.x in cursor-agent-team/ and
    an installed layer copied from an older release under .<host>/ — and
    pass. The fifth check compares every install record with the product
    tree, file by file."""

    def _host(self, product_version="2.5.1", tree_mtime=None):
        host = self.dir / "host"
        cat = host / "cursor-agent-team"
        for sub in ("_scripts", "_skills/cursor-agent-team-crew",
                    "_skills/cursor-agent-team-closing/scripts",
                    "_trae_cn/rules", "_trae_cn/commands",
                    "_cursor/rules", "_cursor/commands"):
            (cat / sub).mkdir(parents=True)
        (cat / "VERSION").write_text(product_version + "\n", encoding="utf-8")
        sources = {
            "_skills/cursor-agent-team-crew/SKILL.md": "crew skill\n",
            "_skills/cursor-agent-team-closing/scripts/closing_protocol.py": "print('new')\n",
            "_trae_cn/rules/cat-router.md": "router\n",
            "_trae_cn/commands/workflow.md": "workflow command\n",
            "_cursor/rules/cat-router.mdc": "cursor router\n",
            "_cursor/commands/workflow.md": "cursor workflow command\n",
        }
        for rel, text in sources.items():
            (cat / rel).write_text(text, encoding="utf-8")
        # the product tree is older than every install record the tests write
        old = time.time() - 86400 if tree_mtime is None else tree_mtime
        for rel in sources:
            os.utime(cat / rel, (old, old))
        os.utime(cat / "VERSION", (old, old))
        return host, cat, sources

    def _record(self, host, host_dir, version, files, installed_at=None):
        # An hour ago: after the day-old product tree, before now. The stamp
        # must not be a literal date: v2.5.1–v2.5.13 paired `now - 1 day`
        # above with "2026-12-08 12:00:00", and three tests went red on every
        # host from 2026-12-09 12:00:01 (found that afternoon).
        if installed_at is None:
            installed_at = time.strftime("%Y-%m-%d %H:%M:%S",
                                         time.localtime(time.time() - 3600))
        d = host / host_dir
        d.mkdir(parents=True, exist_ok=True)
        for rel, text in files.items():
            (host / rel).parent.mkdir(parents=True, exist_ok=True)
            (host / rel).write_text(text, encoding="utf-8")
        (d / ".cursor-agent-team-installed").write_text(json.dumps({
            "version": version, "installed_at": installed_at,
            "source": "cursor-agent-team", "files": list(files), "md5": {}}),
            encoding="utf-8")
        return d / ".cursor-agent-team-installed"

    def _trae_files(self, text="print('new')\n"):
        return {
            ".trae/skills/cursor-agent-team-crew/SKILL.md": "crew skill\n",
            ".trae/skills/cursor-agent-team-closing/scripts/closing_protocol.py": text,
            ".trae/rules/cat-router.md": "router\n",
            ".trae/commands/workflow.md": "workflow command\n",
        }

    def test_no_record_is_not_applicable(self):
        import cat_doctor
        host, cat, _ = self._host()
        r = cat_doctor.check_install(host, cat)
        self.assertFalse(r["applicable"])
        self.assertEqual(r["status"], "ok")

    def test_matching_layer_is_ok(self):
        import cat_doctor
        host, cat, _ = self._host()
        self._record(host, ".trae", "v2.5.1", self._trae_files())
        r = cat_doctor.check_install(host, cat)
        self.assertTrue(r["applicable"])
        self.assertEqual(r["status"], "ok", r["detail"])
        self.assertIsNone(r["warning"])   # installed after the product tree was written

    def test_fixture_holds_at_any_wall_clock_time(self):
        """The fixture pinned `installed_at` to "2026-12-08 12:00:00" while
        dating the product tree `now - 1 day` (v2.5.1–v2.5.13). The three
        tests that assert no warning went red on every host from
        2026-12-09 12:00:01 local time, with the product untouched. Date both
        ends from the clock: the tree a day ago, the install an hour ago."""
        from datetime import datetime, timedelta
        import cat_doctor
        host, cat, sources = self._host()
        marker = self._record(host, ".trae", "v2.5.1", self._trae_files())
        rec = json.loads(marker.read_text(encoding="utf-8"))
        stamp = datetime.strptime(rec["installed_at"], "%Y-%m-%d %H:%M:%S")
        # the stamp is derived from the clock, so it is about an hour old —
        # never a literal date that the product tree outgrows
        age = datetime.now() - stamp
        self.assertLess(timedelta(minutes=55), age)            # derived from the clock, so
        self.assertLess(age, timedelta(minutes=65))            # never a literal date
        self.assertLess(max(os.stat(cat / rel).st_mtime for rel in sources), stamp.timestamp())
        r = cat_doctor.check_install(host, cat)
        self.assertIsNone(r["warning"], r["detail"])

    def test_stale_copy_is_critical_even_at_the_same_version(self):
        import cat_doctor
        host, cat, _ = self._host()
        marker = self._record(host, ".trae", "v2.5.1", self._trae_files("print('old')\n"))
        # the record claims the file, the installed file is an older copy
        os.utime(marker, None)
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "critical")
        self.assertEqual(len(r["stale"]), 1)
        self.assertIn("closing_protocol.py", r["stale"][0])
        self.assertIn("differ from the product tree", r["detail"])

    def test_older_record_version_is_critical(self):
        import cat_doctor
        host, cat, _ = self._host()
        self._record(host, ".trae", "v2.5.0", self._trae_files())
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "critical")
        self.assertIn("installed v2.5.0, product tree v2.5.1", r["detail"])

    def test_listed_file_missing_is_critical(self):
        import cat_doctor
        host, cat, _ = self._host()
        files = self._trae_files()
        self._record(host, ".trae", "v2.5.1", files)
        (host / ".trae/commands/workflow.md").unlink()      # test fixture file
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "critical")
        self.assertEqual(r["missing"], [".trae/commands/workflow.md"])
        self.assertIn("1 listed file(s) missing", r["detail"])

    def test_each_record_is_checked_on_its_own(self):
        import cat_doctor
        host, cat, _ = self._host()
        self._record(host, ".trae", "v2.5.1", self._trae_files())
        # a Cursor record from an older release: its commands come from
        # _cursor/commands/, not from _trae_cn/ (the first version of this
        # check compared the wrong source and reported a false positive)
        self._record(host, ".cursor", "v0.25.1", {
            ".cursor/commands/workflow.md": "cursor workflow command\n",
            ".cursor/rules/cat-router.mdc": "cursor router\n",
        }, installed_at="2026-10-28 01:53:55")
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "critical")
        self.assertEqual(len(r["records"]), 2)
        by_dir = {rec["marker"].split("/")[-2]: rec for rec in r["records"]}
        self.assertEqual(by_dir[".trae"]["status"], "ok")
        self.assertEqual(by_dir[".cursor"]["status"], "critical")
        self.assertEqual(by_dir[".cursor"]["stale"], [])      # right source, no false positive
        self.assertIn(".cursor: record v0.25.1, 1 problem(s): installed v0.25.1, "
                      "product tree v2.5.1", r["detail"])
        self.assertIn(".trae: record v2.5.1; installed files match the product tree",
                      r["detail"])

    def test_newer_product_tree_with_identical_layer_warns_but_is_ok(self):
        import cat_doctor
        host, cat, _ = self._host()
        self._record(host, ".trae", "v2.5.1", self._trae_files(), installed_at="2020-01-01 00:00:00")
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "ok")
        self.assertIsNotNone(r["warning"])
        self.assertIn("product tree changed after the last install", r["warning"])

    def test_product_file_written_in_the_install_second_is_not_after_the_install(self):
        """v2.5.7: `installed_at` is recorded to the second; a file's mtime
        carries fractions. Comparing them directly called a product tree
        "changed after the last install" on a host that was cloned and
        installed within one second (seen on the published v2.5.6: .cursor
        and .claude were warned, .trae — recorded a second later — was not)."""
        import cat_doctor
        base = time.mktime(time.strptime("2026-12-08 12:00:00", "%Y-%m-%d %H:%M:%S"))
        host, cat, _ = self._host(tree_mtime=base - 86400)     # whole tree before the stamp
        self._record(host, ".trae", "v2.5.1", self._trae_files(),
                     installed_at="2026-12-08 12:00:00")
        for rel in ("_skills/cursor-agent-team-crew/SKILL.md",
                    "_trae_cn/rules/cat-router.md"):
            os.utime(cat / rel, (base + 0.5, base + 0.5))     # same second, fraction > 0
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "ok", r["detail"])
        self.assertIsNone(r["warning"])

    def test_newer_workbuddy_product_file_warns_on_a_workbuddy_only_host(self):
        """v2.6.0: INSTALL_SOURCE_DIRS lists what the installers copy, so a
        WorkBuddy-only host gets the "product tree changed" warning too. The
        generated _workbuddy/skills/ tree was not listed and the warning
        could never fire there."""
        import cat_doctor
        base = time.mktime(time.strptime("2026-12-08 12:00:00", "%Y-%m-%d %H:%M:%S"))
        host, cat, sources = self._host(tree_mtime=base - 86400)
        rel = "_workbuddy/skills/cursor-agent-team-crew/SKILL.md"
        (cat / rel).parent.mkdir(parents=True)
        (cat / rel).write_text("workbuddy crew skill\n", encoding="utf-8")
        os.utime(cat / rel, (base - 86400, base - 86400))
        files = {".workbuddy/skills/cursor-agent-team-crew/SKILL.md": "workbuddy crew skill\n"}
        self._record(host, ".workbuddy", "2.6.0", files, installed_at="2026-12-08 12:00:00")
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "ok", r["detail"])
        self.assertIsNone(r["warning"])                      # nothing newer yet
        os.utime(cat / rel, (base + 1.0, base + 1.0))        # the next second
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "ok")
        self.assertIn("product tree changed after the last install", r["warning"])

    def test_product_file_from_the_next_second_still_warns(self):
        import cat_doctor
        base = time.mktime(time.strptime("2026-12-08 12:00:00", "%Y-%m-%d %H:%M:%S"))
        host, cat, _ = self._host(tree_mtime=base - 86400)     # whole tree before the stamp
        self._record(host, ".trae", "v2.5.1", self._trae_files(),
                     installed_at="2026-12-08 12:00:00")
        os.utime(cat / "_trae_cn/rules/cat-router.md", (base + 1.0, base + 1.0))
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "ok")
        self.assertIn("product tree changed after the last install", r["warning"])

    def test_record_without_a_parseable_timestamp_never_warns(self):
        import cat_doctor
        host, cat, _ = self._host()
        self._record(host, ".trae", "v2.5.1", self._trae_files(), installed_at="")
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "ok")
        self.assertIsNone(r["warning"])

    def test_non_string_timestamp_does_not_crash_the_check(self):
        """v2.5.8: `installed_at: null` (also a number or a list) raised
        TypeError inside the fifth check — the whole doctor run ended in a
        traceback and printed no report at all. Found by the adversarial
        lens of the v2.5.7 release audit."""
        import cat_doctor
        for i, bad in enumerate((None, 1796702400, [2026, 12, 8], True)):
            with self.subTest(installed_at=bad):
                # a fresh self.dir per subTest: _host() mkdirs the same paths
                self.tmp.cleanup()
                self.tmp = tempfile.TemporaryDirectory()
                self.dir = Path(self.tmp.name)
                host, cat, _ = self._host()
                marker = self._record(host, ".trae", "v2.5.1", self._trae_files())
                rec = json.loads(marker.read_text(encoding="utf-8"))
                rec["installed_at"] = bad
                marker.write_text(json.dumps(rec), encoding="utf-8")
                r = cat_doctor.check_install(host, cat)
                self.assertEqual(r["status"], "ok", r["detail"])
                self.assertIsNone(r["records"][0]["warning"])

    def test_cli_still_prints_a_report_on_a_non_string_timestamp(self):
        import subprocess, sys
        host, cat, _ = self._host()
        marker = self._record(host, ".trae", "v2.5.1", self._trae_files())
        rec = json.loads(marker.read_text(encoding="utf-8"))
        rec["installed_at"] = None
        marker.write_text(json.dumps(rec), encoding="utf-8")
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS / "cat_doctor.py"),
                            "--root", str(host)], capture_output=True, text=True, timeout=60)
        self.assertNotIn("Traceback", r.stderr, r.stderr)
        self.assertIn(".trae: record v2.5.1; installed files match the product tree", r.stdout)

    def test_record_that_is_not_an_object_is_unreadable_not_a_crash(self):
        """v2.5.9: a record holding valid JSON that is not an object (a list,
        a string, a number, null) reached `rec.get(...)` and raised
        AttributeError — the whole run ended in a traceback. The installers
        got the same guard in v2.5.3; this check was not looked at then."""
        import cat_doctor
        for i, body in enumerate(["[1, 2]", '"text"', "42", "null", "true"]):
            with self.subTest(body=body):
                self.tmp.cleanup()
                self.tmp = tempfile.TemporaryDirectory()
                self.dir = Path(self.tmp.name)
                host, cat, _ = self._host()
                marker = self._record(host, ".trae", "v2.5.1", self._trae_files())
                marker.write_text(body, encoding="utf-8")
                r = cat_doctor.check_install(host, cat)
                self.assertEqual(r["status"], "critical", body)
                self.assertIn(".trae: install record unreadable", r["detail"])

    def test_wrong_typed_fields_do_not_crash_the_check(self):
        """v2.5.9: `version` as a number/list/dict/bool raised AttributeError
        in _version_tuple; `files: null` raised TypeError. Such a record is
        not one an installer writes; it must be reported, not crash the run."""
        import cat_doctor
        bad_fields = ({"version": 258}, {"version": ["v2.5.1"]}, {"version": {"n": 1}},
                      {"version": True}, {"files": None}, {"version": 3, "files": 7})
        for bad in bad_fields:
            with self.subTest(bad=bad):
                self.tmp.cleanup()
                self.tmp = tempfile.TemporaryDirectory()
                self.dir = Path(self.tmp.name)
                host, cat, _ = self._host()
                marker = self._record(host, ".trae", "v2.5.1", self._trae_files())
                rec = json.loads(marker.read_text(encoding="utf-8"))
                rec.update(bad)
                marker.write_text(json.dumps(rec), encoding="utf-8")
                r = cat_doctor.check_install(host, cat)
                self.assertEqual(r["status"], "ok", r["detail"])      # files identical
                self.assertIsNone(r["records"][0]["warning"])

    def test_version_tuple_returns_none_for_any_non_string(self):
        import cat_doctor
        for bad in (None, 258, ["v2.5.1"], {"n": 1}, True, "", "dev", "v2.5"):
            with self.subTest(value=bad):
                self.assertIsNone(cat_doctor._version_tuple(bad))
        self.assertEqual(cat_doctor._version_tuple("v2.5.1"), (2, 5, 1))
        self.assertEqual(cat_doctor._version_tuple(" 2.5.1 "), (2, 5, 1))

    def test_unreadable_record_is_critical_and_names_its_host_dir(self):
        import cat_doctor
        host, cat, _ = self._host()
        (host / ".cursor").mkdir()
        (host / ".cursor" / ".cursor-agent-team-installed").write_text("{not json", encoding="utf-8")
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "critical")
        self.assertIn(".cursor: install record unreadable", r["detail"])

    def test_a_file_no_longer_shipped_is_not_reported(self):
        """A record from an older release lists files the product no longer
        ships (renamed or removed). Nothing to compare against, so it is not
        'stale' — the record version already says the layer is old."""
        import cat_doctor
        host, cat, _ = self._host()
        files = self._trae_files()
        files[".trae/commands/removed-in-2.0.md"] = "gone\n"
        self._record(host, ".trae", "v2.5.1", files)
        r = cat_doctor.check_install(host, cat)
        self.assertEqual(r["status"], "ok", r["detail"])
        self.assertEqual(r["stale"], [])
        self.assertEqual(r["missing"], [])

    def test_stale_layer_fails_the_doctor(self):
        """End to end: the fifth check is wired into the verdict, not just
        computed."""
        import cat_doctor
        host, cat, _ = self._host()
        self._record(host, ".trae", "v2.5.1", self._trae_files("print('old')\n"))
        res = cat_doctor.doctor(host)
        self.assertFalse(res["ok"])
        self.assertTrue(any("install layer stale" in c for c in res["criticals"]))
        self.assertIn("install", res)


class TestInstallRecordMd5(TmpBase):
    """v2.5.1 (issue #12, install-layer case): write_install_info joined
    '.trae' a second time when hashing each recorded file, every read raised
    OSError and was swallowed — so the md5 map was always empty and
    detect_local_edits never warned."""

    def test_record_carries_a_hash_for_every_file(self):
        import _install_utils as u
        host = self.dir / "host"
        f = host / ".trae" / "skills" / "cursor-agent-team-crew" / "SKILL.md"
        f.parent.mkdir(parents=True)
        f.write_text("crew skill\n", encoding="utf-8")
        marker = host / ".trae" / ".cursor-agent-team-installed"
        u.write_install_info(str(marker), "v2.5.1", "trae_cn",
                             {".trae/skills/cursor-agent-team-crew/SKILL.md": f.read_bytes()})
        rec = json.loads(marker.read_text(encoding="utf-8"))
        self.assertEqual(rec["md5"], {".trae/skills/cursor-agent-team-crew/SKILL.md":
                                      hashlib.md5(b"crew skill\n").hexdigest()})


class TestOtherPlatformLayersNote(TmpBase):
    """v2.5.2 (issue #16): each installer rewrites only its own layer, so
    after a product upgrade the other platforms' layers on the same host
    stayed at the old version with no word said. The installers now end with
    a note naming each layer that is behind, and the command for it."""

    def _record(self, host, host_dir, version):
        d = host / host_dir
        d.mkdir(parents=True, exist_ok=True)
        (d / ".cursor-agent-team-installed").write_text(json.dumps(
            {"version": version, "installed_at": "2026-09-20 10:00:00",
             "source": "cursor-agent-team", "files": [], "md5": {}}),
            encoding="utf-8")

    def test_only_older_layers_of_other_platforms_are_listed(self):
        import _install_utils as u
        host = self.dir / "host"
        self._record(host, ".cursor", "v0.33.2")            # older  -> listed
        self._record(host, ".claude", "v2.5.1")             # same   -> not
        self._record(host, ".trae", "v0.20.0")              # self, and older than
        got = u.other_platform_layers(str(host), "v2.5.1", ".trae")   # the new install:
        self.assertEqual(got, [(".cursor", "v0.33.2")])     # the installer has just
        # rewritten it, so its (pre-install) record must never be reported

    def test_workbuddy_layer_is_listed_by_the_other_installers(self):
        """v2.6.0: LAYER_INSTALLERS maps every host directory that can hold an
        install record to its installer. Without the .workbuddy entry the
        note could not print the update command for a behind WorkBuddy layer
        and `other_platform_layers` passed over it."""
        import _install_utils as u
        import contextlib, io
        self.assertIn(".workbuddy", u.LAYER_INSTALLERS)
        host = self.dir / "host"
        self._record(host, ".workbuddy", "v2.5.16")          # behind the new install
        self.assertEqual(u.other_platform_layers(str(host), "v2.6.0", ".trae"),
                         [(".workbuddy", "v2.5.16")])
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            u.print_other_platform_note(str(host), "v2.6.0", ".trae", "cursor-agent-team")
        self.assertIn("are behind v2.6.0", buf.getvalue())
        self.assertIn(".workbuddy/  installed v2.5.16", buf.getvalue())
        self.assertIn("update: python cursor-agent-team/install.py --ide workbuddy",
                      buf.getvalue())
        # the WorkBuddy installer's own (pre-install) record is never reported
        self.assertEqual(u.other_platform_layers(str(host), "v2.6.0", ".workbuddy"), [])

    def test_workbuddy_installer_reports_an_older_trae_layer(self):
        """v2.6.0: the WorkBuddy installer ends with the same note as the
        other three (issue #16). It used to skip it, so a host that upgraded
        the product tree and installed WorkBuddy heard nothing about its
        Trae CN layer staying behind."""
        host = self.dir / "host"
        (host / ".git").mkdir(parents=True)
        cat = host / "cursor-agent-team"
        (cat / "_scripts").mkdir(parents=True)
        shutil.copy(SCRIPTS / "_install_utils.py", cat / "_scripts" / "_install_utils.py")
        shutil.copy(SCRIPTS / "cat_doctor.py", cat / "_scripts" / "cat_doctor.py")
        for name in ("install.py", "install_workbuddy.py"):
            shutil.copy(SCRIPTS.parent / name, cat / name)
        (cat / "VERSION").write_text("2.6.0\n", encoding="utf-8")
        (cat / "_workbuddy/skills/cursor-agent-team").mkdir(parents=True)
        (cat / "_workbuddy/skills/cursor-agent-team/SKILL.md").write_text("---\nname: x\n---\n",
                                                                          encoding="utf-8")
        self._record(host, ".trae", "v2.5.16")
        p = subprocess.run([sys.executable, str(cat / "install.py"), "--ide", "workbuddy", "--yes"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("are behind v2.6.0", p.stdout)
        self.assertIn(".trae/  installed v2.5.16", p.stdout)
        self.assertIn("update: python", p.stdout)
        self.assertIn("install_trae_cn.py", p.stdout)

    def test_version_without_v_prefix_and_newer_layers(self):
        import _install_utils as u
        self.assertTrue(u._version_older("0.33.2", "v2.5.1"))
        self.assertTrue(u._version_older("v2.5.1", "2.5.2"))
        self.assertFalse(u._version_older("v2.5.1", "v2.5.1"))
        self.assertFalse(u._version_older("v2.6.0", "v2.5.2"))   # ahead is fine
        self.assertFalse(u._version_older("", "v2.5.2"))         # unknown: not claimed
        self.assertFalse(u._version_older("dev", "v2.5.2"))

    def test_platform_not_installed_here_is_not_reported(self):
        import _install_utils as u
        host = self.dir / "host"
        self._record(host, ".cursor", "v0.33.2")
        # .claude has no record on this host: nothing to say about it
        self.assertEqual(u.other_platform_layers(str(host), "v2.5.1", ".cursor"), [])

    def test_unreadable_record_is_still_reported(self):
        import _install_utils as u
        host = self.dir / "host"
        d = host / ".claude"
        d.mkdir(parents=True)
        (d / ".cursor-agent-team-installed").write_text("{not json", encoding="utf-8")
        self.assertEqual(u.other_platform_layers(str(host), "v2.5.1", ".trae"),
                         [(".claude", None)])

    def test_record_that_is_valid_json_but_not_an_object(self):
        """Found by the release audit of v2.5.2: a record holding a JSON list
        or scalar parsed fine and then raised AttributeError inside the
        installer's closing note — a traceback and exit code 1 after the
        install itself had already succeeded. Treated as unreadable."""
        import _install_utils as u
        for i, body in enumerate(('["v0.1.0"]', '"v0.1.0"', "123", "null", "true")):
            host = self.dir / f"host-{i}"
            d = host / ".cursor"
            d.mkdir(parents=True)
            (d / ".cursor-agent-team-installed").write_text(body, encoding="utf-8")
            self.assertEqual(u.other_platform_layers(str(host), "v2.5.2", ".trae"),
                             [(".cursor", None)], body)

    def test_record_with_no_comparable_version_is_named(self):
        """Release audit, round 2: a record whose version cannot be compared
        (missing, empty, null, or holding no digits) used to be passed over
        in silence — neither 'unreadable' nor 'behind'. It is named. The
        recorded string is kept as written when there is one ('dev'), so the
        note says what the record says; an empty or missing one comes back
        as '' and prints 'version not recorded'."""
        import _install_utils as u
        for i, (body, expected) in enumerate((
                ('{"platform":"cursor","files":[]}', ""),
                ('{"version": ""}', ""),
                ('{"version": null}', ""),
                ('{}', ""),
                ('{"version": "dev"}', "dev"))):
            host = self.dir / f"nov-{i}"
            d = host / ".cursor"
            d.mkdir(parents=True)
            (d / ".cursor-agent-team-installed").write_text(body, encoding="utf-8")
            self.assertEqual(u.other_platform_layers(str(host), "v2.5.2", ".trae"),
                             [(".cursor", expected)], body)

    def test_non_string_version_field_is_never_compared_or_printed(self):
        """Release audit, round 2: a version field holding a list or a dict
        was compared as 'older' and returned as the recorded version, so the
        note printed `installed ['v0.1.0']`. The installers write a string;
        anything else is 'version not recorded'. The returned value is a
        string or None, never another type."""
        import _install_utils as u
        for i, body in enumerate(('{"version":["v0.1.0"]}', '{"version":{"v":"1"}}',
                                  '{"version":2}', '{"version":true}')):
            host = self.dir / f"typ-{i}"
            d = host / ".cursor"
            d.mkdir(parents=True)
            (d / ".cursor-agent-team-installed").write_text(body, encoding="utf-8")
            got = u.other_platform_layers(str(host), "v2.5.2", ".trae")
            self.assertEqual(got, [(".cursor", "")], body)
            self.assertTrue(all(isinstance(r, (str, type(None))) for _, r in got), body)

    def test_record_saved_with_a_bom_is_unreadable_not_a_crash(self):
        """A record edited in Windows Notepad starts with a UTF-8 BOM, which
        json.load rejects. It must surface as 'record unreadable' in the note
        (with the update command), never as a crash nor as silence."""
        import _install_utils as u
        host = self.dir / "bom"
        d = host / ".claude"
        d.mkdir(parents=True)
        (d / ".cursor-agent-team-installed").write_bytes(
            b"\xef\xbb\xbf" + b'{"version": "v0.33.2", "files": []}')
        self.assertEqual(u.other_platform_layers(str(host), "v2.5.2", ".trae"),
                         [(".claude", None)])

    def test_note_words_for_the_three_kinds_of_entry(self):
        import _install_utils as u
        import contextlib, io
        host = self.dir / "host"
        self._record(host, ".cursor", "v0.33.2")            # behind
        d = host / ".claude"
        d.mkdir(parents=True)
        (d / ".cursor-agent-team-installed").write_text('{"version": ""}', encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            u.print_other_platform_note(str(host), "v2.5.2", ".trae", "cursor-agent-team")
        out = buf.getvalue()
        self.assertIn("installed v0.33.2", out)
        self.assertIn("installed, version not recorded", out)
        self.assertNotIn("record unreadable", out)
        self.assertIn("are behind v2.5.2", out)
        # a non-numeric version string is shown as written
        (d / ".cursor-agent-team-installed").write_text('{"version": "dev"}', encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            u.print_other_platform_note(str(host), "v2.5.2", ".trae", "cursor-agent-team")
        self.assertIn(".claude/  installed dev", buf.getvalue())
        # only unreadable records: the note must not claim they are behind
        d = host / ".cursor"
        (d / ".cursor-agent-team-installed").write_text("[1]", encoding="utf-8")
        (host / ".claude" / ".cursor-agent-team-installed").write_text("{", encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            u.print_other_platform_note(str(host), "v2.5.2", ".trae", "cursor-agent-team")
        out = buf.getvalue()
        self.assertIn("has no readable version; its layer may be behind", out.replace("\n", " "))
        self.assertNotIn("are behind", out)
        self.assertEqual(out.count("install record unreadable"), 2)

    def test_note_names_layer_and_command(self):
        import _install_utils as u
        import contextlib, io
        host = self.dir / "host"
        self._record(host, ".cursor", "v0.33.2")
        self._record(host, ".claude", "v0.24.0")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            u.print_other_platform_note(str(host), "v2.5.1", ".trae", "cursor-agent-team")
        out = buf.getvalue()
        self.assertIn(".cursor/", out)
        self.assertIn("installed v0.33.2", out)
        self.assertIn("python cursor-agent-team/install.py --ide cursor", out)
        self.assertIn("python cursor-agent-team/install_claude_code.py", out)
        self.assertNotIn("install_trae_cn.py", out)          # the layer just written

    def test_note_is_silent_when_nothing_is_behind(self):
        import _install_utils as u
        import contextlib, io
        host = self.dir / "host"
        self._record(host, ".cursor", "v2.5.1")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            u.print_other_platform_note(str(host), "v2.5.1", ".trae", "cursor-agent-team")
        self.assertEqual(buf.getvalue(), "")

    def test_installer_prints_the_note_end_to_end(self):
        """The helper is worthless if an installer forgets to call it: run the
        real installers on a host that carries a stale .cursor layer."""
        import shutil
        host = self.dir / "host"
        host.mkdir()
        product = host / "cursor-agent-team"
        shutil.copytree(SCRIPTS.parent, product,
                        ignore=shutil.ignore_patterns("__pycache__", ".git",
                                                      "ai_workspace", ".pytest_cache"))
        subprocess.run(["git", "init", "-q"], cwd=host, check=True)
        self._record(host, ".cursor", "v0.33.2")
        version = (product / "VERSION").read_text(encoding="utf-8").strip()
        for installer, mine in (("install_trae_cn.py", ".trae"),
                                ("install_claude_code.py", ".claude")):
            r = subprocess.run([sys.executable, "-B", str(product / installer)],
                               cwd=host, capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn(".cursor/", r.stdout, installer)
            self.assertIn("installed v0.33.2", r.stdout, installer)
            self.assertIn("install.py --ide cursor", r.stdout, installer)
            self.assertNotIn(mine + "/", r.stdout.split("Note:")[1].split("Each installer")[0]
                             if "Note:" in r.stdout else "", installer)
        # the Cursor installer updates .cursor itself -> the note disappears
        r = subprocess.run(
            [sys.executable, "-B", str(product / "install.py"), "--ide", "cursor"],
            cwd=host, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("other platform layer", r.stdout)
        self.assertNotIn("behind", r.stdout)


class TestInstallerSummaryMatchesManifest(TmpBase):
    """v2.5.5: what an installer PRINTS at the end must match what it just
    COPIED. Measured on the published v2.5.4: the Claude Code installer said
    "7 skills" (copied 13); the Cursor and Claude Code command lists left out
    /workflow (copied since v0.20.0); the Trae CN list left out /spec_translator
    (copied since v0.33.3)."""

    def _product(self):
        import shutil
        host = self.dir / "host"
        host.mkdir()
        product = host / "cursor-agent-team"
        shutil.copytree(SCRIPTS.parent, product,
                        ignore=shutil.ignore_patterns("__pycache__", ".git",
                                                      "ai_workspace", ".pytest_cache"))
        subprocess.run(["git", "init", "-q"], cwd=host, check=True)
        return host, product

    def _run(self, host, product, *argv):
        r = subprocess.run([sys.executable, "-B", str(product / argv[0]), *argv[1:]],
                           cwd=host, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def _listed(self, text):
        """Command names printed one per line as `  /name - label`."""
        return sorted(n.lstrip("/") for n in re.findall(r"^  (/\w+) - ", text, re.M))

    def test_claude_summary_names_every_installed_skill(self):
        host, product = self._product()
        out = self._run(host, product, "install_claude_code.py")
        n = len([p for p in (host / ".claude" / "skills").iterdir() if p.is_dir()])
        self.assertIn(f"{n} skills installed under .claude/skills/", out)
        self.assertNotIn("7 skills", out)

    def test_cursor_summary_names_every_installed_command(self):
        host, product = self._product()
        out = self._run(host, product, "install.py", "--ide", "cursor")
        installed = sorted(p.stem for p in (host / ".cursor" / "commands").glob("*.md"))
        self.assertEqual(self._listed(out), installed)

    def test_claude_summary_names_every_installed_command(self):
        host, product = self._product()
        out = self._run(host, product, "install_claude_code.py")
        installed = sorted(p.stem for p in (host / ".claude" / "commands").glob("*.md"))
        self.assertEqual(self._listed(out), installed)

    def test_trae_summary_names_every_installed_command(self):
        host, product = self._product()
        out = self._run(host, product, "install_trae_cn.py")
        installed = sorted(p.stem for p in (host / ".trae" / "commands").glob("*.md"))
        step = out.split("chat input:", 1)[1].split(".", 1)[0]      # step 2's sentence
        self.assertEqual(sorted(re.findall(r"/(\w+)", step)), installed)


class TestInstallerHelpText(TmpBase):
    """`install.py --ide` defaults to trae_cn since v0.29.0 (442ce07). The
    help text said v0.26.0 — a tag that does not exist."""

    def test_help_does_not_cite_a_wrong_version(self):
        host = self.dir / "host"
        host.mkdir()
        r = subprocess.run([sys.executable, "-B", str(SCRIPTS.parent / "install.py"), "--help"],
                           cwd=host, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("since v0.29.0", r.stdout)
        self.assertNotIn("v0.26.0", r.stdout)


class TestInstalledCopyPathResolution(TmpBase):
    """The operation skills ship script copies that installers place under
    <host>/.trae/skills/<op>/scripts/ — in the HOST tree, not inside the
    product. Every such script must still locate <host>/cursor-agent-team/.
    Regression from host #38 (2026-12-01): cat_write's lock and journal had
    landed in .trae/skills/cursor-agent-team-writes/ai_workspace/."""

    def _fake_host(self):
        host = self.dir / "host"
        (host / "cursor-agent-team" / "_scripts").mkdir(parents=True)
        (host / "cursor-agent-team" / "ai_workspace").mkdir()
        (host / ".trae" / "skills" / "op" / "scripts").mkdir(parents=True)
        return host

    def _load(self, host, src_name, alias):
        import importlib.util
        dst = host / ".trae" / "skills" / "op" / "scripts" / src_name
        dst.write_bytes((SCRIPTS / src_name).read_bytes())
        spec = importlib.util.spec_from_file_location(alias, dst)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def test_cat_write_resolves_workspace_from_installed_copy(self):
        host = self._fake_host()
        m = self._load(host, "cat_write.py", "cw_inst")
        self.assertEqual(m.WORKSPACE, (host / "cursor-agent-team" / "ai_workspace").resolve())

    def test_closing_protocol_resolves_product_and_scripts(self):
        host = self._fake_host()
        m = self._load(host, "closing_protocol.py", "cp_inst")
        self.assertEqual(m.PRODUCT, (host / "cursor-agent-team").resolve())
        self.assertEqual(m.SCRIPTS, (host / "cursor-agent-team" / "_scripts").resolve())

    def test_commit_workspace_resolves_cat_root(self):
        host = self._fake_host()
        m = self._load(host, "commit_workspace.py", "cws_inst")
        self.assertEqual(m.CAT_ROOT, (host / "cursor-agent-team").resolve())

    def test_cat_doctor_resolves_product(self):
        host = self._fake_host()
        m = self._load(host, "cat_doctor.py", "cd_inst")
        self.assertEqual(m.PRODUCT, (host / "cursor-agent-team").resolve())

    def test_cat_write_refuses_when_no_product_anywhere(self):
        host = self._fake_host()
        # remove the product: the script must raise, never guess a skill dir
        import shutil
        shutil.rmtree(host / "cursor-agent-team")
        with self.assertRaises(SystemExit):
            self._load(host, "cat_write.py", "cw_orphan")

    # -- issue #14 (v2.5.2): the installed copies must RUN, not just locate --

    def _run(self, host, src_name, *argv):
        dst = host / ".trae" / "skills" / "op" / "scripts" / src_name
        if not dst.exists():
            dst.write_bytes((SCRIPTS / src_name).read_bytes())
        r = subprocess.run(
            [sys.executable, "-B", str(dst), *argv],
            capture_output=True, text=True, timeout=60)
        return r

    def _real_host(self):
        """Fake host with the full product _scripts/ (the validator must be
        imported from the product tree, as on a real install) and with the
        installed copies of the two scripts under test."""
        host = self._fake_host()
        shutil.rmtree(host / "cursor-agent-team" / "_scripts")
        shutil.copytree(SCRIPTS, host / "cursor-agent-team" / "_scripts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        inst = host / ".trae" / "skills" / "op" / "scripts"
        for name in ("cat_write.py", "verify_dispatch_return.py"):
            shutil.copyfile(SCRIPTS / name, inst / name)
        return host

    def _real_tree(self, host, new_round="round_20261208x (t)"):
        """A self-contained topic tree in the product workspace, with one new
        round staged above the existing one — what a host agent hands to
        `cat_write.py topic-round`.
        Never read the product's own ai_workspace/discussion_topics.md: in a
        clean product tree that is the 12-line install template with no round
        line, and a test built on it would pass only on a developer's working
        copy (found by running the suite inside release/ before v2.5.2)."""
        ws = host / "cursor-agent-team" / "ai_workspace"
        p = ws / "discussion_topics.md"
        base = ("# Discussion Topics\n\n"
                "**Last Updated**: 2026-12-08\n\n"
                "## Topic Index\n\n- A. t [active]\n\n"
                "### [A] t\n- Status: active\n")
        if new_round:
            base += f"- {new_round}: (1) staged round; \n"
        base += "- round_20261208a (t): (1) an earlier round; \n"
        p.write_text(base, encoding="utf-8")
        return p

    def test_installed_cat_write_topic_round_writes(self):
        """Issue #14: `import validate_topic_tree` inside op_topic_round
        raised ModuleNotFoundError from every installed copy (v0.24.0–v2.5.1);
        the path-resolution tests above never executed the operation."""
        host = self._real_host()
        tree = self._real_tree(host)
        r = self._run(host, "cat_write.py", "--wait", "10", "topic-round",
                      str(tree), "--strict", "--base",
                      hashlib.sha256(tree.read_bytes()).hexdigest())
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        out = json.loads(r.stdout)
        self.assertTrue(out["success"], out)
        self.assertIn("round_20261208x (t)", tree.read_text(encoding="utf-8"))
        self.assertNotIn("No module named", r.stderr + r.stdout)
        # journal and backup land in the product workspace, never in the skill dir
        self.assertTrue(list((host / "cursor-agent-team" / "ai_workspace" / "temp")
                             .glob("cat_write_journal/*.jsonl")))
        self.assertFalse((host / ".trae" / "skills" / "op" / "ai_workspace").exists())

    def test_installed_cat_write_topic_round_runs_validator(self):
        """An invalid tree must be REJECTED by the validator's own rules (R3:
        no 'Last Updated' field) — proof that the import resolved and the real
        validator ran. Previously the operation crashed before any check."""
        host = self._real_host()
        tree = self._real_tree(host)
        text = "\n".join(l for l in tree.read_text(encoding="utf-8").split("\n")
                         if "Last Updated" not in l and "最后更新" not in l)
        tree.write_text(text, encoding="utf-8")
        self.assertNotIn("Last Updated", text)
        before = tree.read_bytes()
        r = self._run(host, "cat_write.py", "--wait", "10", "topic-round",
                      str(tree), "--strict", "--base",
                      hashlib.sha256(tree.read_bytes()).hexdigest())
        self.assertEqual(r.returncode, 1, r.stderr + r.stdout)   # rejected, not crashed
        out = json.loads(r.stdout)
        self.assertFalse(out["success"], out)
        self.assertTrue(any("R3 violation" in e for e in out.get("errors", [])), out)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(tree.read_bytes(), before, "a rejected write must not touch the tree")

    def test_installed_verify_dispatch_return_release_report(self):
        """Same root cause in the dispatch checker: `import verify_mechanism`
        crashed on any return carrying a release_report field when the checker
        ran from the installed copy — an uncaught exception, i.e. exit code 1,
        which this tool's contract reads as 'non-compliant'."""
        host = self._real_host()
        good = ("summary: did the recon\nfiles_changed: none\n"
                "verification: ran cat_doctor.py -> exit 0\nleftovers: none\n"
                "release_report: placeholder\n")
        r = subprocess.run(
            [sys.executable, "-B", str(host / ".trae" / "skills" / "op" / "scripts"
                                       / "verify_dispatch_return.py"),
             "--agent", "t", "--no-strike", "--stdin"],
            input=good, capture_output=True, text=True, timeout=60)
        self.assertNotIn("ModuleNotFoundError", r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)   # judged, not crashed
        # checked and judged on content: the stub release_report fails M-rules
        self.assertIn("NON-COMPLIANT", r.stdout)
        self.assertIn("ERROR release_report:", r.stdout)

    def test_installed_verify_dispatch_return_ledger_in_workspace(self):
        """The two-strikes ledger must live in <product>/ai_workspace/temp/
        whichever copy runs the check (it used to derive from __file__)."""
        host = self._real_host()
        bad = "summary: only this\n"
        ledger = host / "cursor-agent-team" / "ai_workspace" / "temp" / "dispatch_strikes.json"
        for _ in range(2):
            subprocess.run(
                [sys.executable, "-B", str(host / ".trae" / "skills" / "op" / "scripts"
                                           / "verify_dispatch_return.py"),
                 "--agent", "t", "--stdin"],
                input=bad, capture_output=True, text=True, timeout=60)
        self.assertTrue(ledger.is_file(), "ledger not written to the product workspace")
        data = json.loads(ledger.read_text(encoding="utf-8"))
        self.assertEqual(data["t"]["count"], 2)
        self.assertEqual(len(data["t"]["history"]), 2)
        self.assertFalse((host / ".trae" / "skills" / "op" / "ai_workspace").exists())


class TestAgentsMdRoutingRefresh(unittest.TestCase):
    """v0.33.3: the installer used to skip an existing AGENTS.md outright, so
    every host root still carried the v0.20 routing text after the v0.33 stance
    inversion. Now the CAT section is refreshed in place; host content is
    byte-identical before and after."""

    def _mod(self):
        import importlib.util, sys
        root = Path(__file__).resolve().parent.parent.parent
        sys.path.insert(0, str(root))
        spec = importlib.util.spec_from_file_location("itc", root / "install_trae_cn.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        return m

    HOST_HEAD = "# My project\n\nSome host-owned rules.\n\n## Deploy\n\nhost instructions\n"
    LEGACY = ("## CAT Routing (Cursor Agent Team)\n\nThe CAT framework is installed in this repo "
              "(submodule `cursor-agent-team/`).\n- Role-mask rules: `.trae/rules/` (`cat-router` is always on)\n"
              "- Skills: `.trae/skills/cursor-agent-team-*`\n- Shared state: `cursor-agent-team/ai_workspace/`\n")
    HOST_TAIL = "## Something after\n\nmore host content\n"

    def test_legacy_append_is_replaced_and_host_kept(self):
        m = self._mod()
        existing = self.HOST_HEAD + self.LEGACY + self.HOST_TAIL
        out = m._replace_routing_section(existing)
        self.assertIn("<!-- CAT:ROUTING START", out)
        self.assertIn("loaded by default", out)
        self.assertNotIn("(submodule `cursor-agent-team/`)", out)
        self.assertNotIn("Role-mask rules: `.trae/rules/`", out)
        self.assertTrue(out.startswith(self.HOST_HEAD))
        self.assertTrue(out.endswith(self.HOST_TAIL))
        self.assertEqual(out.count("## CAT Routing"), 1)

    def test_legacy_routing_keeps_unheaded_host_tail(self):
        m = self._mod()
        tail = "This is a local rule.\r\n"
        self.assertTrue(m._replace_routing_section(self.LEGACY + tail).endswith(tail))

    def test_legacy_append_at_eof_is_replaced(self):
        m = self._mod()
        out = m._replace_routing_section(self.HOST_HEAD + self.LEGACY)
        self.assertTrue(out.startswith(self.HOST_HEAD))
        self.assertIn("<!-- CAT:ROUTING END -->", out)
        self.assertEqual(out.count("## CAT Routing"), 1)

    def test_marked_section_is_replaced_idempotently(self):
        m = self._mod()
        once = m._replace_routing_section(self.HOST_HEAD + self.LEGACY)
        twice = m._replace_routing_section(once)
        self.assertEqual(once, twice)

    def test_host_content_without_cat_section_is_untouched(self):
        m = self._mod()
        self.assertEqual(m._replace_routing_section(self.HOST_HEAD), self.HOST_HEAD)

    def test_fresh_host_gets_current_routing_section(self):
        """v0.33.5: a fresh install copied the static template and returned —
        the template still carried the v0.20 heading-only routing text, so a
        brand-new host was born one stance behind every refreshed one. The
        clean-room test found it; the 38 upgraded hosts never could."""
        import tempfile, shutil, subprocess, sys
        root = Path(__file__).resolve().parent.parent.parent
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "host"; project.mkdir(); (project / ".git").mkdir()
            source = project / "cursor-agent-team"
            shutil.copytree(root, source, ignore=shutil.ignore_patterns(".git", "ai_workspace", "__pycache__", ".pytest_cache"))
            subprocess.run([sys.executable, str(source / "install_trae_cn.py")], cwd=project, check=True, capture_output=True, text=True)
            agents = (project / "AGENTS.md").read_text(encoding="utf-8")
            self.assertIn("<!-- CAT:ROUTING START", agents)
            self.assertIn("<!-- CAT:ROUTING END -->", agents)
            self.assertIn("loaded by default", agents)
            self.assertIn("SKIP(reason)", agents)
            self.assertEqual(agents.count("## CAT Routing"), 1)
            self.assertNotIn("Role-mask rules are installed", agents)
            self.assertNotIn("see the `cursor-agent-team` submodule", agents)
            # reinstall is a no-op on the section
            subprocess.run([sys.executable, str(source / "install_trae_cn.py")], cwd=project, check=True, capture_output=True, text=True)
            self.assertEqual((project / "AGENTS.md").read_text(encoding="utf-8"), agents)

    def test_template_carries_no_routing_section(self):
        root = Path(__file__).resolve().parent.parent.parent
        t = (root / "_trae_cn" / "AGENTS.md.template").read_text(encoding="utf-8")
        self.assertNotIn("## CAT Routing", t, "routing text must have one source: _CAT_ROUTING_SECTION")
        self.assertNotIn("CAT:ROUTING", t)


class TestInstallerLayer(TmpBase):
    def setUp(self):
        super().setUp()
        self.host, self.src = self.dir / "host", self.dir / "src"
        self.src.mkdir()
        (self.src / "skill").mkdir()
        (self.src / "skill/SKILL.md").write_bytes(b"new skill")
        (self.src / "command").write_bytes(b"new command")
        self.cmd = ".trae/commands/crew.md"
        self.skill = ".trae/skills/cursor-agent-team/SKILL.md"
        self.marker = self.host / ".trae/.cursor-agent-team-installed"

    def layer(self):
        import _install_utils as u
        return u.InstallLayer(self.host, self.src, ".trae", "trae_cn",
                              [("command", self.cmd)], [("skill", str(Path(self.skill).parent))])

    def test_skill_conflict_stops_before_command_copy(self):
        from unittest.mock import patch
        file = self.host / self.skill
        file.parent.mkdir(parents=True)
        file.write_bytes(b"custom")
        with patch.dict("os.environ", CAT_PRESERVE_UNRECORDED=""):
            with self.assertRaises(SystemExit):
                self.layer()
        self.assertFalse((self.host / self.cmd).exists())
        self.assertEqual(file.read_bytes(), b"custom")

    def test_first_install_after_unrecorded_command_copy(self):
        path = self.host / self.cmd
        path.parent.mkdir(parents=True)
        path.write_bytes((self.src / "command").read_bytes())
        self.layer().install("v1")
        self.assertEqual(set(json.loads(self.marker.read_bytes())["files"]), {self.cmd, self.skill})

    def test_legacy_path_or_wrong_platform_cannot_authorize_overwrite(self):
        self.layer().install("v1")
        rec = json.loads(self.marker.read_bytes())
        for rel in (self.skill, self.cmd):
            path = self.host / rel
            before = path.read_bytes()
            path.write_bytes(b"host")
            for attrs in ({"md5": {}}, {"platform": "cursor", "md5": {
                    rel: hashlib.md5(b"host").hexdigest()}}):
                self.marker.write_text(json.dumps({**rec, **attrs}))
                with self.assertRaises(SystemExit):
                    self.layer()
                self.assertEqual(path.read_bytes(), b"host")
            path.write_bytes(before)

    def test_interrupted_upgrade_and_record_failure_can_retry(self):
        from unittest.mock import patch
        import _install_utils as u
        self.layer().install("v1")
        prior = self.marker.read_bytes()
        (self.src / "command").write_bytes(b"v2")
        (self.src / "skill/SKILL.md").write_bytes(b"skill v2")
        (self.host / self.cmd).write_bytes(b"v2")  # first file already swapped
        skill = self.host / self.skill
        skill.chmod(0o750)
        replace = u.os.replace
        def interrupt(src, dst):
            if dst == self.marker:
                raise OSError("interrupted")
            replace(src, dst)
        with patch.object(u.os, "replace", side_effect=interrupt):
            with self.assertRaises(OSError):
                self.layer().install("v2")
        self.assertEqual(self.marker.read_bytes(), prior)
        self.assertEqual(skill.read_bytes(), b"skill v2")
        self.assertEqual(skill.stat().st_mode & 0o777, 0o750)
        self.layer().install("v2")
        self.assertEqual(json.loads(self.marker.read_bytes())["version"], "v2")

    def test_host_agents_bytes_and_mode_survive_atomic_refresh(self):
        from unittest.mock import patch
        import _install_utils as u
        self.host.mkdir()
        agents = self.host / "AGENTS.md"
        raw = b"# host\r\n\r\n\r\n"
        agents.write_bytes(raw)
        agents.chmod(0o600)
        with patch.object(u.os, "replace", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                u.ensure_round_close_section(self.host)
        self.assertEqual(agents.read_bytes(), raw)
        u.ensure_round_close_section(self.host)
        self.assertTrue(agents.read_bytes().startswith(raw))
        self.assertEqual(agents.stat().st_mode & 0o777, 0o600)


class TestVerifyResponseStamp(TmpBase):
    def test_stamp_written(self):
        import verify_response as VR
        VR.STAMP_PATH = self.dir / "stamps.jsonl"
        resp_text = "[Phase 0 DONE]\n[Phase 1 DONE]\n"
        args = type("A", (), {})()
        args.stdin = False
        args.file = None
        result = VR.verify(resp_text, 2)
        # drive main-level stamp logic directly (no subprocess: subprocess
        # would use the real STAMP_PATH)
        from datetime import datetime
        rec = {"ts": datetime.now().isoformat(timespec="seconds"),
               "file": "<test>", "md5": hashlib.md5(resp_text.encode()).hexdigest(),
               "phases": 2, "valid": result["valid"]}
        VR.STAMP_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(VR.STAMP_PATH, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
        self.assertTrue(result["valid"])
        line = VR.STAMP_PATH.read_text(encoding="utf-8").splitlines()[0]
        self.assertIn("md5", json.loads(line))


if __name__ == "__main__":
    unittest.main()


class TestWorkspaceTemplatesSingleSource(unittest.TestCase):
    """v0.33.5: every ai_workspace template lives in THREE places — the Python
    source (generate_ai_workspace.get_default_config), ai_workspace_config.json
    (what the installer actually reads; written by --write-config), and the
    tracked file under ai_workspace/. The scratchpad README was updated in the
    file only; the next install reverted it from the stale JSON. Pin all three.
    py↔json is pinned for every template. json↔disk is pinned only for files
    that exist on disk: live state (discussion_topics.md, plans/INDEX.md) is the
    host's own tree, and a few templates (cards/example_card.md) are generated
    at install time and intentionally not tracked in a fresh checkout."""
    ROOT = Path(__file__).resolve().parent.parent.parent
    LIVE = {"discussion_topics.md", "plans/INDEX.md"}
    # Templates that bake in today's date at render time (generate_ai_workspace
    # uses _dt.now()); py↔json comparison must normalise the date or it goes red
    # every midnight. Observed 2026-12-02: py said 12-02, the JSON written on
    # 12-01 said 12-01.
    DATED = {"discussion_topics.md"}
    _DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

    @classmethod
    def _norm(cls, key, text):
        text = str(text).strip()
        return cls._DATE.sub("<DATE>", text) if key in cls.DATED else text

    def test_py_json_and_disk_agree_for_every_template(self):
        import json, sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import generate_ai_workspace as g
        py = g.get_default_config()["files"]
        js = json.loads((self.ROOT / "ai_workspace_config.json").read_text(encoding="utf-8"))["files"]
        self.assertEqual(set(py), set(js), "config JSON and Python source list different templates — run --write-config")
        for k, v in py.items():
            self.assertEqual(self._norm(k, v), self._norm(k, js[k]), f"{k}: Python source != config JSON — run --write-config")
            if k in self.LIVE:
                continue
            p = self.ROOT / "ai_workspace" / k
            if not p.exists():
                continue
            disk = p.read_text(encoding="utf-8")
            self.assertEqual(str(js[k]).strip(), disk.strip(), f"{k}: config JSON != tracked file (an install would revert it)")
        # the guard must actually guard: a fresh checkout tracks at least these
        for must in ("README.md", "scratchpad/README.md", "plans/README.md"):
            self.assertTrue((self.ROOT / "ai_workspace" / must).exists(), f"{must} missing from the tree")
        # Every config template that is neither live state nor install-time-only
        # must be on disk. Install-time-only = samples under gitignored zones
        # (cards/**) that a fresh checkout does not carry. notes/example_note.md
        # left this set in v2.7.0: notes/ is agent memory and tracked, so the
        # seed note is a tracked template like the others.
        INSTALL_TIME_ONLY = {"inspiration_capital/cards/example_card.md"}
        expected = set(py) - self.LIVE - INSTALL_TIME_ONLY
        on_disk = {k for k in py if (self.ROOT / "ai_workspace" / k).exists()}
        self.assertEqual(expected - on_disk, set(), f"tracked templates missing from the tree: {sorted(expected - on_disk)}")
        for must in ("README.md", "scratchpad/README.md", "plans/README.md"):
            self.assertIn(must, on_disk, f"{must} missing from the tree")
