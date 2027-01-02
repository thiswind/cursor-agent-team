import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WriterReleaseTests(unittest.TestCase):
    def test_command_and_skill_inventory(self):
        self.assertTrue((ROOT / "_cursor/commands/writer.md").is_file())
        self.assertTrue((ROOT / "_claude/commands/writer.md").is_file())
        self.assertTrue((ROOT / "_claude/rules/crew_assistant.md").is_file())
        self.assertTrue((ROOT / "_claude/rules/writer_assistant.md").is_file())
        self.assertTrue((ROOT / "VERSION").is_file())
        self.assertTrue((ROOT / "_skills/cursor-agent-team-writer/SKILL.md").is_file())
        self.assertTrue((ROOT / "_trae_cn/commands/writer.md").is_file())
        self.assertTrue((ROOT / "commands.yaml").is_file())
        cursor = (ROOT / "_cursor/commands/writer.md").read_text()
        claude = (ROOT / "_claude/commands/writer.md").read_text()
        trae = (ROOT / "_trae_cn/commands/writer.md").read_text()
        for term in ("Draft", "Review", "Final", "scratchpad", "Phase 2",
                     "verify_response.py", "Generated from commands.yaml",
                     "Pre-compose sentence logic",
                     "insertion structures"):
            self.assertIn(term, cursor)
            self.assertIn(term, claude)
            self.assertIn(term, trae)

    def test_untagged_version_uses_authoritative_metadata(self):
        import sys
        sys.path.insert(0, str(ROOT / "_scripts"))
        import _install_utils as utils

        expected = "v" + (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(utils.get_version(str(ROOT)), expected)

    def test_changelog_covers_every_published_version(self):
        """2026-12-01 audit: [0.32.2] had silently vanished from HEAD — the
        v0.33.0 section was inserted with a replace() whose anchor line was not
        re-emitted. A CHANGELOG that drops a released version is a broken public
        record. Every tag of the form vX.Y.Z that exists in this checkout's git
        history must have a '## [X.Y.Z]' section, and VERSION must have one too.
        Skip silently when git/tags are unavailable (fresh export, no .git)."""
        import re, subprocess
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        sections = set(re.findall(r"^## \[(\d+\.\d+\.\d+)\]", text, re.M))
        version = (ROOT / "VERSION").read_text().strip()
        self.assertIn(version, sections, f"VERSION {version} has no CHANGELOG section")
        try:
            r = subprocess.run(["git", "-C", str(ROOT), "tag", "-l"], capture_output=True, text=True, timeout=30)
            tags = [t for t in r.stdout.split() if re.fullmatch(r"v\d+\.\d+\.\d+", t)]
        except (OSError, subprocess.SubprocessError):
            self.skipTest("git unavailable")
        if not tags:
            self.skipTest("no tags in this checkout")
        missing = sorted(t[1:] for t in tags if t[1:] not in sections)
        self.assertEqual(missing, [], f"published tags without a CHANGELOG section: {missing}")

    def test_changelog_sections_are_in_descending_order(self):
        import re
        text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        pairs = re.findall(r"^## \[(\d+\.\d+\.\d+)\] - (\S+)", text, re.M)
        keys = [tuple(int(x) for x in n.split(".")) for n, _ in pairs]
        self.assertEqual(keys, sorted(keys, reverse=True), f"CHANGELOG out of order: {[n for n, _ in pairs]}")
        # one historical duplicate number is allowed (0.14.0 draft 2026-03-06 vs the
        # 2026-04-08 release that reused it) and must carry an explicit note
        from collections import Counter
        dup = [n for n, c in Counter(n for n, _ in pairs).items() if c > 1]
        self.assertEqual(dup, ["0.14.0"], f"unexpected duplicate version sections: {dup}")
        self.assertIn("(duplicate number)", text)

    def test_installers_list_writer(self):
        self.assertIn("_cursor/commands/writer.md", (ROOT / "install.py").read_text())
        self.assertIn("_cursor/rules/writer_assistant.mdc", (ROOT / "install.py").read_text())
        self.assertIn("_claude/commands/writer.md", (ROOT / "install_claude_code.py").read_text())
        self.assertIn("_claude/rules/writer_assistant.md", (ROOT / "install_claude_code.py").read_text())
        self.assertIn("cursor-agent-team-writer", (ROOT / "install_trae_cn.py").read_text())

    def test_install_uninstall_fixtures_all_platforms(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            source = project / "cursor-agent-team"
            project.mkdir()
            (project / ".git").mkdir()
            shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns(".git", "ai_workspace", "__pycache__", ".pytest_cache"))
            (project / "unrelated.txt").write_text("keep")
            (project / "AGENTS.md").write_text("user-owned")
            writer_skill = project / ".trae/skills/cursor-agent-team-writer"
            writer_skill.mkdir(parents=True)
            (writer_skill / "user-content.md").write_text("preserve me")
            for platform, installer, args in (("cursor", "install.py", ["--ide", "cursor"]), ("claude_code", "install_claude_code.py", []), ("trae_cn", "install_trae_cn.py", [])):
                subprocess.run([sys.executable, str(source / installer)] + args, cwd=project, check=True, capture_output=True, text=True)
                record = project / {"cursor": ".cursor", "claude_code": ".claude", "trae_cn": ".trae"}[platform] / ".cursor-agent-team-installed"
                data = json.loads(record.read_text())
                self.assertTrue(any("writer" in item for item in data["files"]))
                subprocess.run([sys.executable, str(source / installer)], cwd=project, check=True, capture_output=True, text=True)
                subprocess.run([sys.executable, str(source / "uninstall.py"), "--platform", platform, "--yes"], cwd=project, check=True, capture_output=True, text=True)
                self.assertFalse(record.exists())
                self.assertTrue((project / "unrelated.txt").exists())
                self.assertEqual((writer_skill / "user-content.md").read_text(), "preserve me")
            # v0.26.0 contract: installers append a CAT routing section to a
            # foreign AGENTS.md without destroying its content (FR-0014)
            agents = (project / "AGENTS.md").read_text()
            self.assertTrue(agents.startswith("user-owned"))
            self.assertIn("CAT Routing (Cursor Agent Team)", agents)

    def test_uninstall_rejects_symlinked_recorded_path(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            outside = Path(td) / "outside"
            project.mkdir()
            outside.mkdir()
            (project / ".git").mkdir()
            source = project / "cursor-agent-team"
            shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns(".git", "ai_workspace", "__pycache__", ".pytest_cache"))
            (outside / "victim.txt").write_text("keep")
            (project / ".cursor").mkdir()
            (project / ".cursor" / "link").symlink_to(outside, target_is_directory=True)
            record = project / ".cursor" / ".cursor-agent-team-installed"
            record.write_text(json.dumps({"files": [".cursor/link/victim.txt"]}))
            subprocess.run(
                [sys.executable, str(source / "uninstall.py"), "--platform", "cursor", "--yes"],
                cwd=project, check=True, capture_output=True, text=True,
            )
            self.assertTrue((outside / "victim.txt").exists())

    def test_trae_conflicts_and_reinstall_preserve_ownership(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            project.mkdir()
            (project / ".git").mkdir()
            source = project / "cursor-agent-team"
            shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns(".git", "ai_workspace", "__pycache__", ".pytest_cache"))
            conflict = project / ".trae/skills/cursor-agent-team-discuss/SKILL.md"
            conflict.parent.mkdir(parents=True)
            conflict.write_text("user-owned")
            unrelated = project / "unrelated.txt"
            unrelated.write_text("unrelated")
            env = dict(os.environ, CAT_PRESERVE_UNRECORDED="1")
            subprocess.run([sys.executable, str(source / "install_trae_cn.py")], cwd=project, check=True, capture_output=True, text=True, env=env)
            # preserve mode: the pre-existing CAT skill file is kept as-is
            self.assertEqual(conflict.read_text(), "user-owned")
            record = project / ".trae/.cursor-agent-team-installed"
            first_record = json.loads(record.read_text())
            self.assertNotIn(".trae/skills/cursor-agent-team-discuss/SKILL.md", first_record["files"])

            # A skill name alone cannot authorize replacement. After the
            # owner reconciles it, identical bytes can safely be recorded.
            result = subprocess.run([sys.executable, str(source / "install_trae_cn.py")],
                                    cwd=project, capture_output=True, text=True,
                                    env=dict(os.environ, CAT_PRESERVE_UNRECORDED=""))
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(conflict.read_text(), "user-owned")
            shutil.copyfile(source / "_skills/cursor-agent-team-discuss/SKILL.md", conflict)
            subprocess.run([sys.executable, str(source / "install_trae_cn.py")], cwd=project, check=True, capture_output=True, text=True)
            self.assertNotEqual(conflict.read_text(), "user-owned")
            first_record = json.loads(record.read_text())
            self.assertIn(".trae/skills/cursor-agent-team-discuss/SKILL.md", first_record["files"])

            writer_skill = project / ".trae/skills/cursor-agent-team-writer/SKILL.md"
            writer_rel = ".trae/skills/cursor-agent-team-writer/SKILL.md"
            self.assertIn(writer_rel, first_record["files"])
            user_extra = writer_skill.parent / "extra.md"
            user_extra.write_text("extra")
            obsolete = project / ".trae/skills/cursor-agent-team-writer/obsolete.md"
            first_record["files"].append(".trae/skills/cursor-agent-team-writer/obsolete.md")
            record.write_text(json.dumps(first_record))
            subprocess.run([sys.executable, str(source / "install_trae_cn.py")], cwd=project, check=True, capture_output=True, text=True)
            second_record = json.loads(record.read_text())
            self.assertIn(writer_rel, second_record["files"])
            self.assertNotIn(".trae/skills/cursor-agent-team-writer/obsolete.md", second_record["files"])
            obsolete.write_text("created after the obsolete record")
            subprocess.run([sys.executable, str(source / "uninstall.py"), "--platform", "trae_cn", "--yes"], cwd=project, check=True, capture_output=True, text=True)
            self.assertFalse(writer_skill.exists())
            self.assertTrue(user_extra.exists())
            self.assertTrue(obsolete.exists())
            self.assertTrue(unrelated.exists())

    def test_trae_install_rejects_destination_symlink(self):
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "project"
            outside = Path(td) / "outside"
            project.mkdir()
            outside.mkdir()
            (project / ".git").mkdir()
            source = project / "cursor-agent-team"
            shutil.copytree(ROOT, source, ignore=shutil.ignore_patterns(".git", "ai_workspace", "__pycache__", ".pytest_cache"))
            (project / ".trae/skills").mkdir(parents=True)
            (project / ".trae/skills/cursor-agent-team-writer").symlink_to(outside, target_is_directory=True)
            result = subprocess.run([sys.executable, str(source / "install_trae_cn.py")], cwd=project, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((outside / "SKILL.md").exists())


if __name__ == "__main__":
    unittest.main()
