"""Tests for build_commands.py — single-source generation and drift check."""

import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "_scripts"))

import build_commands as bc  # noqa: E402


class TestSourceIntegrity(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import yaml
        with open(bc.SOURCE_PATH, "r", encoding="utf-8") as f:
            cls.commands = yaml.safe_load(f)["commands"]

    def test_six_commands_defined(self):
        self.assertEqual(
            set(self.commands.keys()),
            {"discuss", "crew", "prompt_engineer", "spec_translator", "writer", "workflow"},
        )

    def test_phase_lists_consistent_with_declared_phases(self):
        for name, cmd in self.commands.items():
            ns = [p["n"] for p in cmd["phase_list"]]
            self.assertEqual(ns, list(range(cmd["phases"])),
                             f"{name}: phase_list {ns} != 0..{cmd['phases']-1}")

    def test_platforms_are_known(self):
        for name, cmd in self.commands.items():
            for p in cmd["platforms"]:
                self.assertIn(p, {"cursor", "claude", "trae"}, f"{name}: unknown platform {p}")

    def test_trae_platforms_have_skills(self):
        for name, cmd in self.commands.items():
            if "trae" in cmd["platforms"]:
                self.assertIsNotNone(cmd.get("skill"), f"{name}: trae platform requires skill")

    def test_every_command_has_history_and_usage(self):
        for name, cmd in self.commands.items():
            self.assertTrue(cmd["history"], f"{name}: empty history")
            self.assertTrue(cmd["usage"], f"{name}: empty usage")
            self.assertTrue(cmd["hard_constraints"], f"{name}: empty hard_constraints")


class TestGeneration(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import yaml
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out_dir = cls.tmp.name
        doc = yaml.safe_load(open(bc.SOURCE_PATH))
        cls.targets = dict(bc.all_targets(doc["commands"], doc.get("master_skill")))
        for rel, content in cls.targets.items():
            path = os.path.join(cls.out_dir, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_expected_artifact_matrix(self):
        # 6 cursor + 6 claude + 6 trae commands + 6 mask skills + 1 master = 25
        # (trae spec_translator added v0.33.3 — was a product gap since v0.20)
        self.assertEqual(len(self.targets), 25)
        self.assertIn("_cursor/commands/spec_translator.md", self.targets)
        self.assertIn("_claude/commands/spec_translator.md", self.targets)
        self.assertIn("_trae_cn/commands/spec_translator.md", self.targets)
        self.assertIn("_skills/cursor-agent-team-spec_translator/SKILL.md", self.targets)
        self.assertIn("_cursor/commands/workflow.md", self.targets)
        self.assertIn("_claude/commands/workflow.md", self.targets)
        self.assertIn("_trae_cn/commands/workflow.md", self.targets)
        self.assertIn("_skills/cursor-agent-team-workflow/SKILL.md", self.targets)
        self.assertIn("_skills/cursor-agent-team/SKILL.md", self.targets)
        self.assertNotIn("_trae_cn/skills/cursor-agent-team-workflow/SKILL.md", self.targets)

    def test_all_artifacts_carry_generated_header(self):
        for rel, content in self.targets.items():
            self.assertIn("Generated from commands.yaml", content, f"{rel} missing header")

    def test_all_artifacts_embed_verification_step(self):
        for rel, content in self.targets.items():
            self.assertIn("verify_response.py", content, f"{rel} missing verification step")

    def test_all_artifacts_embed_marker_contract(self):
        for rel, content in self.targets.items():
            self.assertIn("phase_marker.py", content, f"{rel} missing marker contract")

    def test_cursor_and_trae_use_python_not_python3(self):
        for rel, content in self.targets.items():
            if rel.startswith(("_cursor/", "_trae_cn/")):
                self.assertNotIn("python3 ", content, f"{rel} should use `python`")
                self.assertIn("python ", content)

    def test_claude_uses_python3_and_arguments(self):
        for rel, content in self.targets.items():
            if rel.startswith("_claude/commands/"):
                self.assertIn("$ARGUMENTS", content)
                self.assertIn("python3 cursor-agent-team/_scripts/phase_marker.py 0 true", content)

    def test_claude_each_phase_has_end_marker_call(self):
        discuss = self.targets["_claude/commands/discuss.md"]
        for n in range(4):
            self.assertIn(f"phase_marker.py {n} true", discuss)

    def test_marker_counts_match_phase_counts(self):
        cases = {"discuss": 4, "crew": 4, "prompt_engineer": 5, "spec_translator": 5, "writer": 4}
        for name, n in cases.items():
            content = self.targets[f"_cursor/commands/{name}.md"]
            self.assertIn(f"must contain all {n} markers", content)

    def test_trae_frontmatter_present(self):
        for rel, content in self.targets.items():
            if rel.startswith("_trae_cn/commands/"):
                self.assertTrue(content.startswith("---\nname: "), f"{rel} missing frontmatter")


class TestFrontierSkills(unittest.TestCase):
    """v0.22.0: host-agnostic skills under _skills/ (6 masks + master)."""

    @classmethod
    def setUpClass(cls):
        import yaml
        doc = yaml.safe_load(open(bc.SOURCE_PATH))
        cls.commands = doc["commands"]
        cls.master = doc.get("master_skill")
        cls.targets = dict(bc.all_targets(doc["commands"], doc.get("master_skill")))

    def skill_paths(self):
        return {rel: c for rel, c in self.targets.items() if rel.startswith("_skills/")}

    def test_seven_skills_generated(self):
        paths = self.skill_paths()
        self.assertEqual(len(paths), 7)
        self.assertIn("_skills/cursor-agent-team/SKILL.md", paths)
        for mask in ("discuss", "crew", "prompt_engineer", "spec_translator", "writer", "workflow"):
            self.assertIn(f"_skills/cursor-agent-team-{mask}/SKILL.md", paths)

    def test_skills_have_valid_frontmatter(self):
        import yaml
        for rel, content in self.skill_paths().items():
            self.assertTrue(content.startswith("---\n"), f"{rel} must start with frontmatter")
            fm = content.split("---")[1]
            meta = yaml.safe_load(fm)
            self.assertIn("name", meta, f"{rel} frontmatter missing name")
            self.assertIn("description", meta, f"{rel} frontmatter missing description")
            self.assertTrue(meta["description"].strip(), f"{rel} empty description")

    def test_skills_embed_trigger_self_check_and_ssot_pointers(self):
        for rel, content in self.skill_paths().items():
            self.assertIn("Trigger self-check", content, f"{rel} missing trigger self-check")
            self.assertIn("AGENTS-GUIDE.md", content, f"{rel} missing SSOT pointer")
            self.assertIn("cursor-agent-team/", content)

    def test_mask_skills_point_at_their_command_and_rules(self):
        pairs = {
            "discuss": ["discussion_assistant.mdc"],
            "crew": ["crew_assistant.mdc"],
            "prompt_engineer": ["prompt_engineer_assistant.mdc"],
            "spec_translator": ["spec_translator_assistant.mdc"],
            "writer": ["crew_assistant.mdc", "writer_assistant.mdc"],
            "workflow": ["workflow_assistant.mdc"],
        }
        for mask, rules in pairs.items():
            content = self.targets[f"_skills/cursor-agent-team-{mask}/SKILL.md"]
            self.assertIn(f"_cursor/commands/{mask}.md", content, f"{mask}: no command pointer")
            for rf in rules:
                self.assertIn(rf, content, f"{mask}: missing rules pointer {rf}")

    def test_master_skill_has_mask_table_and_hard_rules(self):
        content = self.targets["_skills/cursor-agent-team/SKILL.md"]
        for mask in ("discuss", "crew", "prompt_engineer", "spec_translator", "writer", "workflow"):
            self.assertIn(f"`{mask}`", content, f"master: mask {mask} missing from table")
        self.assertIn("Cold-start reading order", content)
        self.assertIn("validate_topic_tree.py", content)

    def test_master_skill_declares_stance_and_subagent_control(self):
        """v0.33.0: default stance (habits loaded by default, SKIP the normal
        verdict, owner-why/agent-how) — replaces the v0.22.1 'optional toolbox'
        autonomy — plus the unchanged sub-agent control mode."""
        content = self.targets["_skills/cursor-agent-team/SKILL.md"]
        self.assertIn("default stance", content)
        self.assertIn("loaded by default", content)
        self.assertIn("SKIP is the normal verdict", content)
        self.assertIn("owner decides *why* and *what*; you decide *how*", content)
        self.assertIn("Sub-agent control mode", content)
        self.assertIn("[CAT mask]", content)
        self.assertIn("[CAT behavior]", content)
        self.assertIn("[CAT output contract]", content)
        self.assertIn("SUBAGENT-DISPATCH.md", content)
        fm = content.split("---")[1]
        self.assertIn("loaded by default", fm)
        self.assertIn("owner-decides-why / agent-decides-how", fm)

    def test_mask_skills_distinguish_masks_from_habits(self):
        """v0.33.0: mask skills say masks are chosen by task shape AND that the
        habits are loaded by default — so 'your call' is never misread as
        applying to the habits."""
        for rel, content in self.skill_paths().items():
            if rel == "_skills/cursor-agent-team/SKILL.md":
                continue
            self.assertIn("chosen by task shape", content,
                          f"{rel} missing mask-selection statement")
            self.assertIn("loaded by default", content,
                          f"{rel} missing habits-loaded-by-default pointer")

    def test_skills_use_python_not_python3(self):
        for rel, content in self.skill_paths().items():
            self.assertNotIn("python3 ", content, f"{rel} should use `python`")
            self.assertIn("python ", content)


if __name__ == "__main__":
    unittest.main()


class TestDisciplineShells(unittest.TestCase):
    """v0.32.0 (RFC-002 picture C, the half B1-B3 never did): five habits +
    one release gate ship as standalone skills WITH full text (RFC-002 §5 SSOT)."""

    DISCIPLINE = ["need", "read", "search", "think", "write", "verify"]

    def test_six_shells_exist_with_frontmatter(self):
        root = Path(__file__).resolve().parent.parent
        for d in self.DISCIPLINE:
            p = root / "_skills" / f"cursor-agent-team-{d}" / "SKILL.md"
            self.assertTrue(p.exists(), f"missing {p}")
            t = p.read_text(encoding="utf-8")
            self.assertTrue(t.startswith("---\nname: cursor-agent-team-" + d + "\n"), d)
            self.assertIn('description: "', t.split("---")[1])
            self.assertGreater(len(t.splitlines()), 80, f"{d} shell too thin to be the SSOT")

    def test_shells_carry_no_private_case_material(self):
        root = Path(__file__).resolve().parent.parent
        pat = re.compile(r"MDGuard|Le Naour|MoTM|BRITS|Khayati|Mind the Gap|/Users/thiswind|看板|车主")
        for d in self.DISCIPLINE:
            t = (root / "_skills" / f"cursor-agent-team-{d}" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIsNone(pat.search(t), f"private residue in {d}: {pat.search(t)}")

    def test_installers_list_all_six(self):
        root = Path(__file__).resolve().parent.parent
        for inst, prefix in (("install_trae_cn.py", ".trae"), ("install_claude_code.py", ".claude")):
            src = (root / inst).read_text(encoding="utf-8")
            for d in self.DISCIPLINE:
                self.assertIn(f'"_skills/cursor-agent-team-{d}", "{prefix}/skills/cursor-agent-team-{d}"', src,
                              f"{inst} lacks {d}")

    def test_installers_ship_every_command_the_yaml_targets(self):
        """Product gap closed v0.33.3: spec_translator had platforms [cursor, claude]
        only, so no Trae command was generated — and installers list commands by
        hand. Any command whose platforms include a host must be in that host's
        installer, or it is generated but never installed."""
        import yaml
        root = Path(__file__).resolve().parent.parent
        data = yaml.safe_load((root / "commands.yaml").read_text(encoding="utf-8"))
        cmds = data["commands"]
        cmds = cmds.values() if isinstance(cmds, dict) else cmds
        trae_src = (root / "install_trae_cn.py").read_text(encoding="utf-8")
        for c in cmds:
            if "trae" in (c.get("platforms") or []):
                self.assertIn(f'"_trae_cn/commands/{c["name"]}.md"', trae_src,
                              f"install_trae_cn.py lacks command {c['name']}")
                self.assertTrue((root / f"_trae_cn/commands/{c['name']}.md").is_file(),
                                f"_trae_cn/commands/{c['name']}.md not generated")


class TestRouterStance(unittest.TestCase):
    """v0.33.0 (owner's directive 2026-12-01): the always-on router carries the
    default stance — habits loaded by default, SKIP the normal verdict,
    owner-why/agent-how — and ONE body serves all three hosts."""

    ROOT = Path(__file__).resolve().parent.parent
    CARRIERS = ["_trae_cn/rules/cat-router.md", "_cursor/rules/cat-router.mdc",
                "_claude/rules/cat-router.md"]

    def _body(self, rel):
        t = (self.ROOT / rel).read_text(encoding="utf-8")
        return re.sub(r"^---\n.*?\n---\n", "", t, count=1, flags=re.S).strip()

    def test_three_carriers_share_one_body(self):
        bodies = [self._body(c) for c in self.CARRIERS]
        self.assertEqual(bodies[0], bodies[1])
        self.assertEqual(bodies[1], bodies[2])

    def test_router_carries_the_stance(self):
        body = self._body(self.CARRIERS[0])
        for needle in ("default stance", "loaded by default", "SKIP is the normal verdict",
                       "owner decides *why* and *what*; you decide *how*",
                       "cursor-agent-team-need", "cursor-agent-team-verify",
                       "before you call something **done**"):
            self.assertIn(needle, body, f"router lacks: {needle}")
        # the old v0.22.1 stance must be gone
        self.assertNotIn("optional toolbox", body)
        self.assertNotIn("not a per-turn obligation", body)

    def test_router_is_always_on_on_hosts_that_support_it(self):
        trae = (self.ROOT / self.CARRIERS[0]).read_text(encoding="utf-8")
        self.assertIn("alwaysApply: true", trae.split("---")[1])
        mdc = (self.ROOT / self.CARRIERS[1]).read_text(encoding="utf-8")
        self.assertIn("alwaysApply: true", mdc.split("---")[1])
        # Claude Code: plain markdown, no frontmatter (loaded as memory)
        claude = (self.ROOT / self.CARRIERS[2]).read_text(encoding="utf-8")
        self.assertFalse(claude.startswith("---"))

    def test_installers_ship_the_router(self):
        cursor = (self.ROOT / "install.py").read_text(encoding="utf-8")
        self.assertIn('("_cursor/rules/cat-router.mdc", ".cursor/rules/cat-router.mdc")', cursor)
        claude = (self.ROOT / "install_claude_code.py").read_text(encoding="utf-8")
        self.assertIn('("_claude/rules/cat-router.md", ".claude/rules/cat-router.md")', claude)
        trae = (self.ROOT / "install_trae_cn.py").read_text(encoding="utf-8")
        self.assertIn("cat-router", trae)

    def test_router_matches_generator_no_drift(self):
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import convert_rules_trae_cn as cv
        generated = dict(cv.targets())
        for rel in self.CARRIERS:
            self.assertEqual(generated[rel], (self.ROOT / rel).read_text(encoding="utf-8"),
                             f"{rel} drifts from convert_rules_trae_cn.py")


class TestVerifyGateHooks(unittest.TestCase):
    """v0.33.3 (RFC-002 B4, mask level): crew reports 'done' only after a
    VERIFY-GATE; writer calls Final done only after a VERIFY-GATE. Both reach
    every platform artifact (rules + slash commands on cursor/claude/trae)."""

    ROOT = Path(__file__).resolve().parent.parent

    def test_crew_and_writer_rules_carry_verify_gate(self):
        for rel in ("_cursor/rules/crew_assistant.mdc", "_trae_cn/rules/crew-assistant.md",
                    "_cursor/rules/writer_assistant.mdc", "_trae_cn/rules/writer-assistant.md"):
            t = (self.ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("VERIFY-GATE", t, rel)
            self.assertIn("verify_mechanism.py verify", t, rel)
            self.assertIn("empty round", t.lower(), rel)
            self.assertIn("可放行", t, rel)

    def test_crew_and_writer_commands_carry_verify_gate(self):
        for plat in ("_cursor/commands", "_claude/commands", "_trae_cn/commands"):
            for cmd in ("crew.md", "writer.md"):
                t = (self.ROOT / plat / cmd).read_text(encoding="utf-8")
                self.assertIn("VERIFY-GATE", t, f"{plat}/{cmd}")
                self.assertIn("verify_mechanism.py verify", t, f"{plat}/{cmd}")

    def test_verify_gate_binds_to_release_grade_not_size(self):
        t = (self.ROOT / "_cursor/rules/crew_assistant.mdc").read_text(encoding="utf-8")
        self.assertIn("release grade", t)
        self.assertIn("SKIP(理由)", t)
