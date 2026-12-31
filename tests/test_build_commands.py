"""Tests for build_commands.py — single-source generation and drift check."""

import json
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

    def test_claude_frontmatter_present(self):
        """Claude Code shows `description` from the command frontmatter; a
        command without it is listed under a bare title only."""
        import yaml
        for rel, content in self.targets.items():
            if rel.startswith("_claude/commands/"):
                self.assertTrue(content.startswith("---\nname: "), f"{rel} missing frontmatter")
                fm = yaml.safe_load(content.split("---")[1])
                self.assertEqual(fm["name"], rel.rsplit("/", 1)[1][:-3])
                self.assertTrue(fm["description"].strip(), f"{rel} empty description")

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

    def test_master_skill_carries_owner_forced_gates(self):
        """CAT v2.5.0 (owner, 2026-12-08): the v2.0.0 stance left the gate
        judgement to the model — including whether to mention a gate at all.
        The owner's discomfort with that was not the skip; it was not being
        able to tell a judged SKIP from a gate never weighed. A trained
        professional still forgets a rule mid-task, so the regulations go
        back on the wall — not around the wrists. §1b reads them out on the
        owner's word, with no slash command of its own."""
        content = self.targets["_skills/cursor-agent-team/SKILL.md"]
        sec = content.split("## 1b. The regulations on the wall", 1)[1].split("## 2.", 1)[0]
        # §1b sits between the habit table and the cold-start order
        self.assertLess(content.index("## 1a."), content.index("## 1b."))
        self.assertLess(content.index("## 1b."), content.index("## 2. Cold-start"))
        # the 2.5 positioning: visible, not bound. Compare on whitespace-
        # normalised text so a re-wrap of the source cannot break the guard.
        flat = " ".join(sec.split())
        self.assertIn("go back on the wall, not around your wrists", flat)
        self.assertIn("still forgets one mid-task", flat)
        self.assertIn("You already work this way", flat)
        # the 2.0 'distrust' framing must not come back: the wall is for
        # everyone who knows the rules, not a remedy for one bad turn
        self.assertNotIn("does not trust", sec)
        # all six gates are named, in order, as the required first block
        pos = [sec.index(f"`{g}-GATE`") for g in
               ("NEED", "READ", "SEARCH", "THINK", "WRITE", "VERIFY")]
        self.assertEqual(pos, sorted(pos), "six gate names out of order in §1b")
        self.assertIn("before any tool call", sec)
        self.assertIn("SKIP(reason)", sec)
        # a skip must be justified by a feature of this request, not 'simple'
        self.assertIn("SKIP reason points at this request", sec)
        self.assertIn("feature of *this* request", sec)
        self.assertIn("Simple task", sec)
        self.assertIn("the gate reads `PASS`", sec)
        # reading the regulations out is not running six ceremonies
        self.assertIn("Six SKIPs is a legitimate answer", sec)
        self.assertIn("silent skip", sec)
        # the trigger is the owner's word, not a command
        self.assertIn("show the gates", sec)
        self.assertIn("read the regulations out", sec)
        self.assertNotIn("/cat`", content)
        # §6 tells the reader §1b exists from the slash-command angle too
        self.assertIn("§1b", content.split("## 6. Relation to slash commands", 1)[1])
        # the frontmatter is what a drifting session reads first
        fm = content.split("---")[1]
        self.assertIn("regulations on the wall", fm.lower())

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
        pat = re.compile(r"MDGuard|Le Naour|MoTM|BRITS|Khayati|Mind the Gap|/Users/thiswind|看板")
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

    def test_router_carries_the_owner_forced_gate_pointer(self):
        """v0.35.0: the router is injected every turn, so it is the layer a
        drifting session still sees. It must say that the gates become
        visible on the owner's word — and point at the master skill's §1b
        for the protocol rather than duplicating it."""
        body = self._body(self.CARRIERS[0])
        self.assertIn("When the owner asks to see the gates", body)
        for g in ("NEED-GATE", "READ-GATE", "SEARCH-GATE",
                  "THINK-GATE", "WRITE-GATE", "VERIFY-GATE"):
            self.assertIn(f"`{g}`", body, f"router pointer lacks {g}")
        self.assertIn("SKIP(reason)", body)
        self.assertIn("before any tool call", body)
        self.assertIn("Six SKIPs is a legitimate answer", body)
        self.assertIn("master routing skill §1b", body)
        # the 2.5 framing travels with the pointer: the wall is for a
        # professional who forgets, and the old trigger wording is gone
        self.assertIn("the wall is there because a professional still forgets",
                      " ".join(body.split()))
        self.assertIn("§1b (the regulations on the wall)", body)
        self.assertNotIn("force the router", body)
        # the pointer must not turn the default into ceremony
        self.assertIn("SKIP is the normal verdict", body)
        # and the frontmatter description — the first line a host shows —
        # carries it on the hosts that have frontmatter
        for carrier in self.CARRIERS[:2]:
            text = (self.ROOT / carrier).read_text(encoding="utf-8")
            self.assertIn("asks to see the gates", text.split("---")[1],
                          f"{carrier}: description lacks the owner-forced gates")

    def test_router_is_always_on_on_hosts_that_support_it(self):
        trae = (self.ROOT / self.CARRIERS[0]).read_text(encoding="utf-8")
        self.assertIn("alwaysApply: true", trae.split("---")[1])
        mdc = (self.ROOT / self.CARRIERS[1]).read_text(encoding="utf-8")
        self.assertIn("alwaysApply: true", mdc.split("---")[1])
        # Claude Code: plain markdown, no frontmatter (loaded as memory)
        claude = (self.ROOT / self.CARRIERS[2]).read_text(encoding="utf-8")
        self.assertFalse(claude.startswith("---"))

    def test_router_names_no_single_host_as_its_own(self):
        """One body goes to all three hosts, so it may not call itself the
        Trae CN router or point at `.trae/rules/` as the only place the
        masks live — a Claude-Code-only install has no `.trae/`."""
        for carrier in self.CARRIERS:
            text = " ".join((self.ROOT / carrier).read_text(encoding="utf-8").split())
            self.assertNotIn("CAT Router (Trae CN)", text, f"{carrier}: host-specific title")
            self.assertNotIn("live as sibling files in `.trae/rules/`", text,
                             f"{carrier}: masks pointer names one host only")
            for host_dir in (".trae/rules/", ".cursor/rules/", ".claude/commands/",
                             ".workbuddy/skills/"):
                self.assertIn(host_dir, text, f"{carrier}: masks pointer lacks {host_dir}")
            # v2.6.0 (clean-room round 1): every carrier names the fourth host
            for host in ("Trae CN", "Cursor", "Claude Code", "WorkBuddy"):
                self.assertIn(host, text, f"{carrier}: router does not name {host}")
            # Cursor installs commands and rules only — no skills directory
            self.assertNotIn(".cursor/skills/", text,
                             f"{carrier}: names a skills directory Cursor does not install")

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


class TestSkillReferencesResolve(unittest.TestCase):
    """v0.33.5 guard. The six habit skills were absorbed from the global
    multipass-* / needfinding skills in v0.32.0 with SKILL.md only — their
    bodies point at references/execution-template.md and (write)
    references/subagent-protocol.md, which were never copied into the product
    tree. Every reference dangled for a day and no test saw it because no test
    looked INSIDE a skill. Three layers here: static (product tree), post-install
    (fresh host, the installed copy), and a stale-name check for the rename."""

    ROOT = Path(__file__).resolve().parent.parent
    HABITS = ("need", "read", "search", "think", "write", "verify")

    # relative link  [text](path)  or backtick path  `references/x.md`
    LINK_RE = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
    TICK_RE = re.compile(r"`((?:\./)?references/[^`\s]+)`")

    def _relative_refs(self, text):
        refs = set(self.LINK_RE.findall(text)) | set(self.TICK_RE.findall(text))
        return [r for r in refs if not re.match(r"^[a-z]+://|^mailto:", r)]

    def _assert_skill_resolves(self, skill_dir, label):
        skill_dir = Path(skill_dir)
        for md in skill_dir.rglob("*.md"):
            for ref in self._relative_refs(md.read_text(encoding="utf-8")):
                target = (md.parent / ref).resolve()
                self.assertTrue(target.exists(), f"{label}: {md.name} points at '{ref}' which does not exist")

    def test_every_skill_reference_resolves_in_product_tree(self):
        skills = sorted(self.ROOT.glob("_skills/*/SKILL.md"))
        self.assertGreaterEqual(len(skills), 17)
        for sk in skills:
            self._assert_skill_resolves(sk.parent, f"product {sk.parent.name}")

    def test_habit_skills_ship_references(self):
        for h in self.HABITS:
            refs = self.ROOT / "_skills" / f"cursor-agent-team-{h}" / "references"
            self.assertTrue(refs.is_dir(), f"cursor-agent-team-{h}/references missing")
            self.assertGreaterEqual(len(list(refs.glob("*.md"))), 1, f"cursor-agent-team-{h}/references empty")
        self.assertTrue((self.ROOT / "_skills/cursor-agent-team-write/references/subagent-protocol.md").is_file())

    def test_habit_skills_carry_no_stale_global_names(self):
        for h in self.HABITS:
            for md in (self.ROOT / "_skills" / f"cursor-agent-team-{h}").rglob("*.md"):
                t = md.read_text(encoding="utf-8")
                for stale in re.findall(r"\bmultipass-[a-z]+|\bneedfinding\b", t):
                    self.fail(f"{md.relative_to(self.ROOT)} still names the global skill '{stale}'")
                for glued in re.findall(r"[A-Za-z]cursor-agent-team-(?:need|read|search|think|write|verify)", t):
                    self.fail(f"{md.relative_to(self.ROOT)} has a glued rename: '{glued}'")

    def test_installed_copy_references_resolve(self):
        """Fresh install into a temp host; the INSTALLED skill must resolve too.
        This is the layer the fleet actually reads."""
        import shutil, subprocess
        with tempfile.TemporaryDirectory() as td:
            project = Path(td) / "host"; project.mkdir(); (project / ".git").mkdir()
            source = project / "cursor-agent-team"
            shutil.copytree(self.ROOT, source, ignore=shutil.ignore_patterns(".git", "ai_workspace", "__pycache__", ".pytest_cache"))
            subprocess.run([sys.executable, str(source / "install_trae_cn.py")], cwd=project, check=True, capture_output=True, text=True)
            # "cursor-agent-team*" (no hyphen) so the master skill itself is included
            installed = sorted((project / ".trae/skills").glob("cursor-agent-team*/SKILL.md"))
            self.assertEqual(len(installed), 19, "installer did not land the full skill set")   # 17 + parallel (v2.7.0) + memory (3.0.0)
            for sk in installed:
                self._assert_skill_resolves(sk.parent, f"installed {sk.parent.name}")
            for h in self.HABITS:
                d = project / ".trae/skills" / f"cursor-agent-team-{h}" / "references"
                self.assertTrue(d.is_dir() and any(d.glob("*.md")), f"installed cursor-agent-team-{h} has no references/")


class TestHabitSkillsStateMachineContract(unittest.TestCase):
    """v0.33.5 guard, born from two clean-room runs. The checker existed for all
    six pieces, but two skills (write, need) never mentioned it and two more
    (read, verify) stated the contract incompletely — a cold agent following the
    installed text literally failed the checker on the first run every time.
    The rule now: a habit skill's own text (SKILL.md + references) must carry
    every token the checker enforces for that piece, and the master skill's
    promise 'each habit's first paragraph carries its threshold' must be true."""

    ROOT = Path(__file__).resolve().parent.parent
    # piece -> tokens the checker enforces that the skill text MUST name
    CONTRACT = {
        "need":     ("NEED-GATE", "NEED-CONVERGED", "NEED-BUDGET", "verify_mechanism.py need"),
        "read":     ("READ-GATE", "CONVERGED: R<n>", "BUDGET: R<n>", "verify_mechanism.py read"),
        "search":   ("SEARCH-GATE", "CONVERGED: R<n>", "BUDGET: R<n>", "verify_mechanism.py search"),
        "think":    ("THINK-GATE", "CONVERGED: R<n>", "BUDGET: R<n>", "verify_mechanism.py think"),
        "write":    ("WRITE-GATE", "CONVERGED: R<n>", "BUDGET: R<n>", "verify_mechanism.py write"),
        "verify":   ("VERIFY-GATE", "verify_mechanism.py verify", "空轮"),
    }
    ARCHIVE_DIR = {"need": "scratchpad/needs", "read": "scratchpad/reads", "search": "scratchpad/searches",
                   "think": "scratchpad/thinks", "write": "scratchpad/writes", "verify": "scratchpad/verify"}

    def _texts(self, piece):
        d = self.ROOT / "_skills" / f"cursor-agent-team-{piece}"
        return {p: p.read_text(encoding="utf-8") for p in d.rglob("*.md")}

    def test_every_habit_names_its_machine_contract(self):
        for piece, tokens in self.CONTRACT.items():
            corpus = "\n".join(self._texts(piece).values())
            for tok in tokens:
                self.assertIn(tok, corpus, f"cursor-agent-team-{piece} does not state '{tok}' — the checker enforces it")

    def test_every_habit_names_its_archive_location(self):
        for piece, d in self.ARCHIVE_DIR.items():
            corpus = "\n".join(self._texts(piece).values())
            self.assertIn(d, corpus, f"cursor-agent-team-{piece} never says where its archive goes ({d})")

    def test_first_paragraph_carries_a_threshold(self):
        for piece in self.CONTRACT:
            t = self._texts(piece)[self.ROOT / "_skills" / f"cursor-agent-team-{piece}" / "SKILL.md"]
            body = t.split("---", 2)[2]              # after frontmatter
            paras = [p for p in body.split("\n\n") if p.strip()]
            first = paras[1] if paras[0].startswith("#") else paras[0]   # skip H1
            self.assertIn("门槛", first, f"cursor-agent-team-{piece}: first paragraph has no 门槛 line (master skill promises it)")

    def test_read_template_lists_all_four_checks(self):
        t = (self.ROOT / "_skills/cursor-agent-team-read/references/execution-template.md").read_text(encoding="utf-8")
        for tok in ("READ-GATE", "CONVERGED: R<n>", "BUDGET: R<n>", "对照"):
            self.assertIn(tok, t)

    def test_verify_template_starts_with_gate_line(self):
        t = (self.ROOT / "_skills/cursor-agent-team-verify/references/execution-template.md").read_text(encoding="utf-8")
        block = t.split("```markdown", 1)[1]
        first = [l for l in block.splitlines() if l.strip()][0]
        self.assertEqual(first, "VERIFY-GATE: PASS")


class TestGateLineAcceptsOneNestedParenthesis(unittest.TestCase):
    ROOT = Path(__file__).resolve().parent.parent

    """v2.6.0 clean-room, round 3: a SEARCH gate line whose reason carried an
    inner full-width pair — PASS（本地池（离线）替代网查） — was rejected as
    "no gate line". The reason is free prose; one level of nesting is normal
    Chinese punctuation. Deeper nesting and an unclosed reason still fail."""

    def test_one_level_passes_on_every_gate(self):
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import verify_mechanism as vm
        reason = "（本地池（离线）替代网查）"
        for regex, prefix in ((vm.GATE_RE, "SEARCH"), (vm.GATE_RE, "READ"),
                              (vm.GATE_RE, "WRITE"), (vm.GATE_RE, "NEED"),
                              (vm.THINK_GATE_RE, "THINK"), (vm.VERIFY_GATE_RE, "VERIFY")):
            for verdict in ("PASS", "SKIP"):
                line = f"{prefix}-GATE: {verdict}{reason}"
                self.assertRegex(line, regex, f"{prefix} rejects: {line}")
        self.assertRegex("CONVERGED: R2（第二轮（末轮）归零）", vm.CONVERGED_RE)
        self.assertRegex("BUDGET: R2（轮次（预算）用尽）", vm.BUDGET_RE)

    def test_malformed_reason_still_fails(self):
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import verify_mechanism as vm
        for bad in ("SEARCH-GATE: PASS（未闭合", "SEARCH-GATE: PASS（a（b（c）d）e）",
                    "SEARCH-GATE: PASS（a（b（c）d）e）"):
            self.assertIsNone(vm.GATE_RE.match(bad), bad)

    def test_mixed_width_parentheses_and_one_ascii_nest_pass(self):
        """v2.6.0 clean-room, round 9: SKIP(reason） — opened ASCII, closed
        full-width — was reported as having no gate line."""
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import verify_mechanism as vm
        self.assertRegex("NEED-GATE: SKIP(请求已经具体）", vm.GATE_RE)
        self.assertRegex("NEED-GATE: SKIP（request is concrete)", vm.GATE_RE)
        self.assertRegex("SEARCH-GATE: PASS(a(b)c)", vm.GATE_RE)
        self.assertEqual(vm._note(vm.GATE_RE.match("NEED-GATE: SKIP(请求已经具体）")), "请求已经具体")

    def test_empty_round_line_tolerates_bold_and_trailing_prose(self):
        """v2.6.0 clean-room, round 10: '**[R3·全体] 全镜头扫一遍 → 空轮**：重扫…'
        was rejected as having no empty-round line (line-end anchored regex)."""
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import verify_mechanism as vm
        line = "**[R3·全体] 全镜头扫一遍 → 空轮**：重扫原子性、依赖、用户反馈三点，无新论点。"
        self.assertTrue(any(not vm.NEGATED_EMPTY_RE.search(m.group(0)) for m in vm.EMPTY_ROUND_RE.finditer(line)))
        for neg in ("第 3 轮 尚未空轮，继续", "第 3 轮 空轮不成立", "empty round pending",
                    "we need an empty round before release", "第 3 轮 未空轮"):
            self.assertFalse(any(not vm.NEGATED_EMPTY_RE.search(m.group(0))
                                 for m in vm.EMPTY_ROUND_RE.finditer(neg)), neg)

    def test_verdict_line_looking_back_at_a_fix_is_not_a_fix(self):
        """v2.6.0 clean-room, round 10: the conclusion line named the earlier
        fix ('…唯一发现 F1 已修') and voided the empty round before it."""
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import verify_mechanism as vm
        report = ("VERIFY-GATE: PASS\n# r\n## 镜头清单\n- a\n### 第 1 轮\n- F1 措辞：修复：改了\n"
                  "### 第 2 轮\n- 全镜头跑满 → 空轮\n放行结论：可放行。唯一发现 F1 已修复并经空轮回归。\n## 残余风险\n- x\n")
        errs, _ = vm.check_archive("verify", report)
        self.assertEqual(errs, [], errs)
        bad = report.replace("放行结论：可放行。唯一发现 F1 已修复并经空轮回归。", "放行结论：可放行。F2 修复：再改一处")
        errs, _ = vm.check_archive("verify", bad)
        self.assertTrue(any("precedes the last fix" in e for e in errs), errs)

    def test_archive_path_without_extension_resolves(self):
        import tempfile, subprocess, sys
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "2026-12-31-topic.md"
            p.write_text("THINK-GATE: SKIP(理由)\n", encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", str(self.ROOT / "_scripts" / "verify_mechanism.py"), "think", str(p)[:-3], "--json"], capture_output=True, text=True)
            self.assertTrue(json.loads(r.stdout)["valid"], r.stdout)

    def test_empty_round_line_saying_no_new_fix_is_not_a_fix(self):
        """v2.6.0 clean-room, round 9: the empty-round line itself carried
        'F1 … 无新修复 → 空轮' and was read as a fix after the empty round."""
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import verify_mechanism as vm
        head = "VERIFY-GATE: PASS\n# r\n放行结论：可放行\n## 镜头清单\n- a\n### 第 1 轮\n- F1 措辞：修复：改了\n"
        tail = "## 残余风险\n- x\n"
        errs, _ = vm.check_archive("verify", head + "第 2 轮：F1 在上一轮处理，本轮无新修复 → 空轮\n" + tail)
        self.assertEqual(errs, [], errs)
        errs, _ = vm.check_archive("verify", head + "第 2 轮：全镜头跑满 → 空轮\n第 3 轮：F1 修复后复验 → 空轮\n" + tail)
        self.assertTrue(any("precedes the last fix" in e for e in errs), errs)
        errs, _ = vm.check_archive("verify", head + "第 2 轮：全镜头跑满 → 空轮\n- F2 又修了一处\n" + tail)
        self.assertTrue(any("precedes the last fix" in e for e in errs), errs)


class TestTemplatesPassTheirOwnChecker(unittest.TestCase):
    """v0.33.5. A template that says 'copy this shape' must itself pass the
    checker it is copied for. The think template carried the pre-v0.33.3 body
    shape (### 第 1 轮, bare **提案人**) and the verify template lacked the gate
    line — both failed when a cold agent copied them literally."""

    ROOT = Path(__file__).resolve().parent.parent
    CHECKER = ROOT / "_scripts" / "verify_mechanism.py"

    def _block(self, piece):
        t = (self.ROOT / "_skills" / f"cursor-agent-team-{piece}" / "references" / "execution-template.md").read_text(encoding="utf-8")
        return t.split("```markdown", 1)[1].split("```", 1)[0]

    def test_think_template_block_is_valid(self):
        import subprocess, tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "t.md"; p.write_text(self._block("think"), encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", str(self.CHECKER), "think", str(p), "--json"], capture_output=True, text=True)
            self.assertTrue(json.loads(r.stdout)["valid"], r.stdout)

    def _skeleton(self, piece, marker):
        t = (self.ROOT / "_skills" / f"cursor-agent-team-{piece}" / "references" / "execution-template.md").read_text(encoding="utf-8")
        i = t.index(marker)
        return t[i:].split("```markdown", 1)[1].split("```", 1)[0]

    def test_need_ledger_skeleton_passes(self):
        """v2.6.0 clean-room: three first-run misses wrote the NEED-CONVERGED
        line as a heading or in prose. The template now carries a skeleton; the
        skeleton itself must pass the checker it is copied for."""
        import subprocess, tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "n.md"; p.write_text(self._skeleton("need", "## 零、账本骨架"), encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", str(self.CHECKER), "need", str(p), "--json"], capture_output=True, text=True)
            self.assertTrue(json.loads(r.stdout)["valid"], r.stdout)

    def test_read_ledger_skeleton_passes(self):
        """v2.6.0 clean-room: two first-run misses left the machine CONVERGED
        line out of ledger.md."""
        import subprocess, tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ledger.md"; p.write_text(self._skeleton("read", "## 一·B、ledger.md 骨架"), encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", str(self.CHECKER), "read", str(Path(td)) if False else str(p), "--json"], capture_output=True, text=True)
            out = json.loads(r.stdout)
            self.assertTrue(out["valid"], r.stdout)

    def test_footer_parser_reads_every_history_head_shape(self):
        """v2.6.0 clean-room: four generated files printed a blank Version
        footer because their history head carried a 'CAT vX' label or no date."""
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import build_commands as bc
        self.assertEqual(bc.parse_history_head("v1.2.0 (2026-08-16): x"), ("v1.2.0", "2026-08-16"))
        self.assertEqual(bc.parse_history_head("v1.3.0 (CAT v2.5.0, 2026-12-08): x"), ("v1.3.0", "2026-12-08"))
        self.assertEqual(bc.parse_history_head("skill v1.3.0 (CAT v2.5.0, 2026-12-08): x"), ("v1.3.0", "2026-12-08"))
        self.assertEqual(bc.parse_history_head("no version here"), ("", ""))

    def test_checker_messages_quote_the_line_to_write(self):
        """A first-run miss is read once, under time pressure: the message must
        say the exact line to add."""
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import verify_mechanism as vm
        errs, _ = vm.check_archive("read", "READ-GATE: PASS\n\n[轮1·V1：a] x\n[轮2·V1：b] y\n")
        self.assertTrue(any("CONVERGED: R<N>" in e and "column 0" in e for e in errs), errs)
        errs, _ = vm.check_archive("need", "NEED-GATE: PASS\n\n## 原话封存\n## 诉求书\n缺口都关了。\n")
        self.assertTrue(any("NEED-CONVERGED: <n>/<m>" in e for e in errs), errs)
        errs, _ = vm.check_archive("verify", "VERIFY-GATE: PASS\n# r\n## 镜头清单\n- a\n## 残余风险\n- x\n")
        self.assertTrue(any("放行结论：可放行" in e for e in errs), errs)

    def test_gate_line_after_a_leading_blank_line_is_not_extra(self):
        """v2.6.0: the extra-gate scan started at line 0, so a ledger whose
        first line was blank was told its own gate line was a duplicate."""
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import verify_mechanism as vm
        errs, _ = vm.check_archive("need", "\nNEED-GATE: PASS\n\n## 原话封存\n## 诉求书\n\nNEED-CONVERGED: 2/2\n")
        self.assertEqual(errs, [])
        errs, _ = vm.check_archive("need", "NEED-GATE: PASS\nNEED-GATE: SKIP(x)\nNEED-CONVERGED: 2/2\n")
        self.assertTrue(any("extra gate line" in e for e in errs), errs)

    def test_think_skeleton_block_in_skill_text_passes(self):
        """v2.6.0 clean-room, round 12: two agents wrote the think verdict and
        the empty-round line but no CONVERGED line. SKILL.md now carries the
        skeleton; it must pass the checker as written."""
        import subprocess, tempfile, sys
        t = (self.ROOT / "_skills" / "cursor-agent-team-think" / "SKILL.md").read_text(encoding="utf-8")
        fence = chr(96) * 3
        block = "THINK-GATE: PASS(为什么值得开会)" + t[t.index(fence + chr(10) + "THINK-GATE: PASS"):].split(fence, 2)[1].rstrip() + chr(10)
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "2026-12-31-topic.md"; p.write_text(block, encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", str(self.ROOT / "_scripts" / "verify_mechanism.py"), "think", str(p), "--json"], capture_output=True, text=True)
            self.assertTrue(json.loads(r.stdout)["valid"], r.stdout)

    def _skill_skeleton(self, piece):
        t = (self.ROOT / "_skills" / f"cursor-agent-team-{piece}" / "SKILL.md").read_text(encoding="utf-8")
        fence = chr(96) * 3
        gate = {"write": "WRITE-GATE", "search": "SEARCH-GATE", "think": "THINK-GATE"}[piece]
        return t[t.index(fence + chr(10) + gate):].split(fence, 2)[1].rstrip() + chr(10)

    def test_write_and_search_skeletons_pass(self):
        """v2.6.0 clean-room, round 14: a write ledger ended with its 对照表 and
        no CONVERGED line. SKILL.md now carries skeletons for write and search
        as well; each must pass the checker as written."""
        import subprocess, tempfile, sys
        for piece in ("write", "search"):
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "ledger.md"; p.write_text(self._skill_skeleton(piece), encoding="utf-8")
                r = subprocess.run([sys.executable, "-B", str(self.ROOT / "_scripts" / "verify_mechanism.py"), piece, str(Path(td)), "--json"], capture_output=True, text=True)
                self.assertTrue(json.loads(r.stdout)["valid"], f"{piece}: {r.stdout}")

    def _template_block(self, piece):
        t = (self.ROOT / "_skills" / f"cursor-agent-team-{piece}" / "references" / "execution-template.md").read_text(encoding="utf-8")
        return t.split("```markdown", 1)[1].split("```", 1)[0]

    def test_think_template_block_ends_with_the_convergence_line(self):
        """v2.6.0 clean-room, round 17: the think skeleton in SKILL.md was read
        and not copied. The template the agent copies to start the archive must
        itself end with the machine convergence line, as read and need do."""
        block = self._template_block("think")
        self.assertEqual(block.rstrip().splitlines()[-1], "CONVERGED: R3")
        self.assertIn("## Verdict", block)

    def test_read_and_need_template_blocks_end_with_the_convergence_line(self):
        read = (self.ROOT / "_skills" / "cursor-agent-team-read" / "references" / "execution-template.md").read_text(encoding="utf-8")
        i = read.index("## 一·B、ledger.md 骨架")
        read_block = read[i:].split("```markdown", 1)[1].split("```", 1)[0]
        self.assertEqual(read_block.rstrip().splitlines()[-1], "CONVERGED: R2")
        self.assertEqual(self._template_block("need").rstrip().splitlines()[-1], "NEED-CONVERGED: 3/3")

    def test_verify_empty_round_line_naming_findings_is_not_a_fix_entry(self):
        """v2.6.0 clean-room, round 20: the agent folded the regression
        look-back into the empty-round line itself. That line is not a fix."""
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import verify_mechanism as vm
        nl = chr(10)
        head = "VERIFY-GATE: PASS\n# r\n## 镜头清单\n- a\n### 第 1 轮\n- 发现 F1 → 修：改了\n### 第 2 轮（空轮）\n"
        tail = "## 残余风险\n- R-1\n放行结论：可放行\n"
        merged = ("- 全镜头重跑 + 回归 F1/F2：F1 句已替换、无残留；F2 数字一致；"
                  "其余镜头扫描无新发现、零修复 → 空轮")
        self.assertEqual(vm.check_archive("verify", head + merged + nl + tail)[0], [])
        # a real fix entry on its own line AFTER an empty round still resets the count
        late = merged + nl + "- 发现 F3 → 修：又改了一处" + nl
        errs, _ = vm.check_archive("verify", head + late + tail)
        self.assertTrue(any("precedes the last fix entry" in e for e in errs), errs)

    def test_verify_texts_forbid_finding_ids_on_the_empty_round_line(self):
        """The rule is said where the agent writes: SKILL.md and the template."""
        skill = self.ROOT / "_skills" / "cursor-agent-team-verify" / "SKILL.md"
        for p in (skill, skill.parent / "references" / "execution-template.md"):
            t = p.read_text(encoding="utf-8")
            self.assertRegex(t, r"空轮行[^\n]*F<n>", str(p))

    def test_writer_command_names_rule_directory(self):
        for d in ("_claude", "_cursor", "_trae_cn"):
            f = next((self.ROOT / d / "commands").glob("writer*"))
            t = f.read_text(encoding="utf-8")
            self.assertNotRegex(t, r"(?<![/\w])writer_assistant\.mdc", str(f))
            self.assertIn("cursor-agent-team/_cursor/rules/writer_assistant.mdc", str(t))

    def test_verify_skeleton_has_nothing_after_the_empty_round_but_risk_and_verdict(self):
        """v2.6.0 clean-room, round 22: a parenthetical slot I had put inside the
        skeleton after the empty-round line invited "回归复核 F1/F3 修复 …",
        which the checker reads as a fix after the empty round."""
        t = (self.ROOT / "_skills" / "cursor-agent-team-verify" / "SKILL.md").read_text(encoding="utf-8")
        fence = chr(96) * 3
        block = t[t.index(fence + chr(10) + "VERIFY-GATE: PASS"):].split(fence, 2)[1]
        after = block[block.index("→ 空轮" + chr(10)) + len("→ 空轮" + chr(10)):].strip().splitlines()
        self.assertEqual([l.strip() for l in after if l.strip()],
                         ["## 残余风险", "- R-1 …", "放行结论：可放行"])

    def test_master_skill_cold_start_matches_guide_on_handoff(self):
        """v2.6.0 clean-room, round 22: the master skill still listed the
        project-root HANDOFF.md as a reading-order item; the guide retired it."""
        t = (self.ROOT / "_skills" / "cursor-agent-team" / "SKILL.md").read_text(encoding="utf-8")
        i = t.index("## 2. Cold-start reading order")
        i = t.index("3. ", i)
        line3 = t[i:t.index(chr(10), i)]
        self.assertIn("HANDOFF.md` is retired", line3)
        self.assertNotIn("current state snapshot", t)

    def test_verify_skeleton_in_skill_text_passes(self):
        """v2.6.0 clean-room, round 18: verify was the one habit without an
        inline skeleton. The skeleton in SKILL.md must pass the checker."""
        import subprocess, tempfile, sys
        t = (self.ROOT / "_skills" / "cursor-agent-team-verify" / "SKILL.md").read_text(encoding="utf-8")
        fence = chr(96) * 3
        block = t[t.index(fence + chr(10) + "VERIFY-GATE: PASS"):].split(fence, 2)[1].rstrip() + chr(10)
        self.assertEqual(block.rstrip().splitlines()[-1], "放行结论：可放行")
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "r.md"; p.write_text(block, encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", str(self.ROOT / "_scripts" / "verify_mechanism.py"), "verify", str(p), "--json"], capture_output=True, text=True)
            self.assertTrue(json.loads(r.stdout)["valid"], r.stdout)

    def test_verify_lens_list_accepted_as_heading_or_prose_line(self):
        """v2.6.0 clean-room, round 18: a real lens list written as one prose
        line starting with 镜头 was rejected. Accept it; no list still fails."""
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import verify_mechanism as vm
        base = "VERIFY-GATE: PASS\n# r\n%s\n### 第 1 轮\n- x\n第 2 轮：全镜头跑满，无新发现 → 空轮\n## 残余风险\n- a\n放行结论：可放行\n"
        for lenses in ("镜头：冷启动全旅程 / 恶意对抗 / 首读走查", "- 镜头：a、b、c", "Lenses: first read, adversarial",
                       "## 镜头清单（第 0 步构角）\n- a"):
            errs, _ = vm.check_archive("verify", base % lenses)
            self.assertEqual(errs, [], (lenses, errs))
        errs, _ = vm.check_archive("verify", base % "本轮按几个角度各查了一遍。")
        self.assertTrue(any("no lens list" in e for e in errs), errs)

    def test_verify_template_block_is_valid(self):
        import subprocess, tempfile
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "v.md"; p.write_text(self._block("verify"), encoding="utf-8")
            r = subprocess.run([sys.executable, "-B", str(self.CHECKER), "verify", str(p), "--json"], capture_output=True, text=True)
            self.assertTrue(json.loads(r.stdout)["valid"], r.stdout)

    def test_verify_template_block_has_no_fix_shaped_text_after_empty_round(self):
        """Fourth clean-room probe: a warning paragraph INSIDE the copy block read
        'F3 修复后重跑 …' — fix-shaped by the checker's own rule, placed after the
        empty round, excused only by an incidental '残余风险区' keyword. The block
        must stay clean: nothing after the empty-round line may match FIX_RE."""
        import sys
        sys.path.insert(0, str(self.ROOT / "_scripts"))
        import verify_mechanism as vm
        block = self._block("verify")
        lines = block.splitlines()
        idx = next(i for i, l in enumerate(lines) if vm.EMPTY_ROUND_RE.match(l.strip()) and not vm.NEGATED_EMPTY_RE.search(l))
        # residual section starts at the heading; everything between empty round and it is what an author copies verbatim
        res = next((i for i in range(idx, len(lines)) if lines[i].strip().startswith("## ") and "残余" in lines[i]), len(lines))
        between = "\n".join(lines[idx + 1:res])
        self.assertFalse(vm.FIX_RE.search(between), f"fix-shaped text between empty round and residual section:\n{between}")
        self.assertFalse(vm.FIX_RE_ALT.search(between), between)
