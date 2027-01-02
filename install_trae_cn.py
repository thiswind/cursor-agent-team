#!/usr/bin/env python3
"""install_trae_cn.py - Install Cursor AI Agent Team Framework for Trae CN (primary host).

Trae CN is the first-class host since v0.29.0: development, testing and
adaptation target Trae CN first; Cursor and Claude Code are compatible
side-targets. The legacy TRAE SOLO adaptation was removed (its capabilities
were merged into Trae CN's unified Agent by upstream v3.3.56+).

Installs (all official Trae CN project-level contracts, docs.trae.cn):
  - .trae/skills/cursor-agent-team-*   (mask + operation skills)
  - .trae/rules/*.md                   (cat-router always-on + six mask rules)
  - .trae/commands/*.md                (slash commands)
  - AGENTS.md at project root          (memory file, IDE + traecli both read)
  - ai_workspace/                      (shared state layer)

Usage:
    python cursor-agent-team/install_trae_cn.py

Prerequisites:
    Use a pinned plain directory (default) or submodule. See docs/DEPLOYMENT.md.
"""

import os
import sys

_scripts_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_scripts")
sys.path.insert(0, _scripts_dir)
import _install_utils as u

SUBMODULE_NAME = "cursor-agent-team"

SKILL_FILES = [
    ("_skills/cursor-agent-team", ".trae/skills/cursor-agent-team"),
    ("_skills/cursor-agent-team-discuss", ".trae/skills/cursor-agent-team-discuss"),
    ("_skills/cursor-agent-team-crew", ".trae/skills/cursor-agent-team-crew"),
    ("_skills/cursor-agent-team-prompt_engineer", ".trae/skills/cursor-agent-team-prompt_engineer"),
    ("_skills/cursor-agent-team-spec_translator", ".trae/skills/cursor-agent-team-spec_translator"),
    ("_skills/cursor-agent-team-writer", ".trae/skills/cursor-agent-team-writer"),
    ("_skills/cursor-agent-team-workflow", ".trae/skills/cursor-agent-team-workflow"),
    ("_skills/cursor-agent-team-writes", ".trae/skills/cursor-agent-team-writes"),
    ("_skills/cursor-agent-team-closing", ".trae/skills/cursor-agent-team-closing"),
    # discipline layer (RFC-002 "picture C": standalone entry + mechanism in the masks), v0.32.0
    ("_skills/cursor-agent-team-need", ".trae/skills/cursor-agent-team-need"),
    ("_skills/cursor-agent-team-read", ".trae/skills/cursor-agent-team-read"),
    ("_skills/cursor-agent-team-search", ".trae/skills/cursor-agent-team-search"),
    ("_skills/cursor-agent-team-think", ".trae/skills/cursor-agent-team-think"),
    ("_skills/cursor-agent-team-write", ".trae/skills/cursor-agent-team-write"),
    ("_skills/cursor-agent-team-verify", ".trae/skills/cursor-agent-team-verify"),
    ("_skills/cursor-agent-team-doctor", ".trae/skills/cursor-agent-team-doctor"),
    ("_skills/cursor-agent-team-dispatch", ".trae/skills/cursor-agent-team-dispatch"),
    # parallel sessions (v2.7.0)
    ("_skills/cursor-agent-team-parallel", ".trae/skills/cursor-agent-team-parallel"),
    # agent memory (3.0.0)
    ("_skills/cursor-agent-team-memory", ".trae/skills/cursor-agent-team-memory"),
]

COMMAND_FILES = [
    ("_trae_cn/commands/discuss.md", ".trae/commands/discuss.md"),
    ("_trae_cn/commands/crew.md", ".trae/commands/crew.md"),
    ("_trae_cn/commands/prompt_engineer.md", ".trae/commands/prompt_engineer.md"),
    ("_trae_cn/commands/writer.md", ".trae/commands/writer.md"),
    ("_trae_cn/commands/workflow.md", ".trae/commands/workflow.md"),
    ("_trae_cn/commands/spec_translator.md", ".trae/commands/spec_translator.md"),
]

RULE_FILES = [
    ("_trae_cn/rules/cat-router.md", ".trae/rules/cat-router.md"),
    ("_trae_cn/rules/discussion-assistant.md", ".trae/rules/discussion-assistant.md"),
    ("_trae_cn/rules/crew-assistant.md", ".trae/rules/crew-assistant.md"),
    ("_trae_cn/rules/writer-assistant.md", ".trae/rules/writer-assistant.md"),
    ("_trae_cn/rules/prompt-engineer-assistant.md", ".trae/rules/prompt-engineer-assistant.md"),
    ("_trae_cn/rules/spec-translator-assistant.md", ".trae/rules/spec-translator-assistant.md"),
    ("_trae_cn/rules/workflow-assistant.md", ".trae/rules/workflow-assistant.md"),
]

AGENTS_FILE = "_trae_cn/AGENTS.md.template"

_CAT_ROUTING_START = "<!-- CAT:ROUTING START (managed by cursor-agent-team/install_trae_cn.py — do not edit between the markers) -->"
_CAT_ROUTING_END = "<!-- CAT:ROUTING END -->"
_CAT_ROUTING_HEADING = "## CAT Routing (Cursor Agent Team)"
_CAT_ROUTING_SECTION = f"""{_CAT_ROUTING_START}
{_CAT_ROUTING_HEADING}

The CAT framework is installed in this repo (`cursor-agent-team/` + installed skills/rules under `.trae/`).

- **Default stance** (v0.33, owner's ruling 2026-12-01): the six working habits — need / read / search / think / write / verify — are **loaded by default**; evaluate each gate yourself, `SKIP(reason)` is the normal verdict. Nobody has to say "use multipass" or "use needfinding".
- **Delegation posture**: the owner decides *why* and *what*; you decide *how*. Ask only when the strategy itself is ambiguous, never for permission on tactics — unless the owner of this repo has said otherwise (one line in this file overrides it).
- **Masks organise, habits qualify**: six role masks (discuss / crew / writer / workflow / prompt_engineer / spec_translator) choose the seat; the habits decide how well you sit there.
- Authoritative sources: `.trae/rules/cat-router.md` (always on), `cursor-agent-team/AGENTS-GUIDE.md` §0–1, the installed master skill `.trae/skills/cursor-agent-team/SKILL.md` (installed from `cursor-agent-team/_skills/`, the product source).
- Shared state: `cursor-agent-team/ai_workspace/` (single source of truth; writes via `cat_write.py`).
{_CAT_ROUTING_END}
"""


def _replace_routing_section(existing: str) -> str:
    """Return `existing` with the CAT routing section replaced by the current one.
    Three shapes are handled:
      1. marker-delimited (v0.33.3+)  — replace between START and END
      2. legacy heading-only append (v0.20–v0.33.2) — replace only the known
         lines, leaving the host tail intact
      3. no section at all — caller appends
    Only the CAT section moves; everything the host wrote stays byte-identical."""
    import re
    u.validate_markers(existing, _CAT_ROUTING_START, _CAT_ROUTING_END)
    if _CAT_ROUTING_START in existing:
        pat = re.compile(re.escape(_CAT_ROUTING_START) + r".*?" + re.escape(_CAT_ROUTING_END), re.S)
        return pat.sub(lambda _m: _CAT_ROUTING_SECTION.rstrip("\n"), existing, count=1)
    if _CAT_ROUTING_HEADING in existing:
        # The last legacy bullet, not EOF, is the limit of our ownership.
        pat = re.compile(
            r"^" + re.escape(_CAT_ROUTING_HEADING) + r"[ \t]*\r?\n(?:\r?\n)*"
            r"The CAT framework is installed in this repo [^\r\n]*\r?\n"
            r"(?:\r?\n)*- Role-mask rules: [^\r\n]*\r?\n"
            r"- Skills: [^\r\n]*\r?\n- Shared state: [^\r\n]*", re.M)
        if existing.count(_CAT_ROUTING_HEADING) != 1 or not pat.search(existing):
            raise SystemExit("Review unmarked CAT routing in AGENTS.md before installing")
        return pat.sub(lambda _m: _CAT_ROUTING_SECTION.rstrip("\n"), existing, count=1)
    return existing


def _agents_text(submodule_dir, text):
    """Compose both managed sections before the single AGENTS.md replacement."""
    if text is None:
        with open(os.path.join(submodule_dir, AGENTS_FILE), encoding="utf-8") as template:
            text = template.read()
    u.validate_markers(text, u.ROUND_CLOSE_START, u.ROUND_CLOSE_END)
    u.validate_markers(text, _CAT_ROUTING_START, _CAT_ROUTING_END)
    if _CAT_ROUTING_START in text and u.ROUND_CLOSE_START in text:
        if (text.index(_CAT_ROUTING_START) < text.index(u.ROUND_CLOSE_END)
                and text.index(u.ROUND_CLOSE_START) < text.index(_CAT_ROUTING_END)):
            raise SystemExit("Overlapping CAT sections in AGENTS.md")
    updated = _replace_routing_section(text)
    if _CAT_ROUTING_START not in updated:
        updated += "\n" + _CAT_ROUTING_SECTION
    return u.apply_round_close_section(updated)


def main():
    script_path = os.path.abspath(__file__)
    submodule_dir = u.get_submodule_dir(script_path)
    project_root = u.get_project_root(script_path)

    print("=" * 42)
    print("Cursor AI Agent Team Framework Installer (Trae CN)")
    print("=" * 42)
    print()

    # Step 1: Environment check
    print("Step 1: Checking environment...")
    ok, msg = u.check_environment(project_root, submodule_dir)
    if not ok:
        u.colored_print(f"Error: {msg}", "red")
        sys.exit(1)
    u.colored_print(f"✓ {msg}", "green")
    print()

    # Step 2: Create directories
    layer = u.InstallLayer(project_root, submodule_dir, ".trae", "trae_cn",
                           COMMAND_FILES + RULE_FILES, SKILL_FILES,
                           agents=lambda text: _agents_text(submodule_dir, text))

    print("Step 2: Creating directory structure...")
    for d in (".trae/skills", ".trae/commands", ".trae/rules"):
        u.ensure_dir(os.path.join(project_root, d))
    u.ensure_dir(os.path.join(submodule_dir, "config"))
    u.colored_print("✓ Directories created", "green")
    print()

    # Step 2b: Generate ai_workspace from config (PLAN-AF-001; shared across hosts)
    print("Step 2b: Generating ai_workspace from config...")
    ok, err = u.ensure_ai_workspace(submodule_dir)
    if ok is True:
        u.colored_print("✓ ai_workspace generated", "green")
    elif ok is False:
        raise SystemExit(f"ai_workspace generation failed: {err}")
    else:
        u.colored_print("Step 2b: Skipped (no ai_workspace_config.json)", "yellow")
    print()

    # Step 2b2: v2.7.0 — ai_workspace is agent memory (notes/, scratchpad/ tracked).
    # The rules live in the nested .gitignore, which the installer does not own:
    # a pristine older file is brought up to the policy, an edited one is kept
    # and named. The note counts memory files not tracked yet; nothing is
    # committed by itself.
    print("Step 2b2: State layer policy (v2.7.0: agent memory is tracked)...")
    status, detail = u.state_layer_policy(submodule_dir)
    print(f"  {detail}")
    u.print_memory_note(project_root, submodule_dir)
    print()

    print("Step 3: Installing platform layer...")
    version = u.get_version(submodule_dir)
    installed = layer.install(version)
    u.colored_print("✓ Installation information recorded", "green")
    print()

    # Summary
    print("=" * 42)
    u.colored_print("Platform layer installed. Review state tracking above before closing.", "green")
    print("=" * 42)
    print()
    print("Installed items:")
    for item in installed:
        print(f"  ✅ {item}")
    print()
    print(f"Version: {version}")
    u.print_other_platform_note(project_root, version, ".trae", SUBMODULE_NAME)
    print()
    print("Next steps:")
    print()
    print("1. Open this project in Trae CN. First open asks to trust the")
    print("   project — project rules/skills take effect after trusting.")
    print("   Check: Settings > Rules & Memory shows .trae/rules/ entries;")
    print("   the Skills panel lists cursor-agent-team-* skills.")
    print()
    print("2. Slash commands are available in the chat input:")
    for src, _ in COMMAND_FILES:
        print(f"   /{os.path.splitext(os.path.basename(src))[0]}")
    print()
    print("3. Trae CLI (traecli) reads .trae/rules/, .trae/skills/ and")
    print("   AGENTS.md natively — no extra setup; trust the project on")
    print("   first CLI entry.")
    print()
    print("4. MCP servers are NOT installed by design — configure them in")
    print("   the GUI (Settings > MCP) or via .trae/mcp.json yourself.")
    print()
    u.print_git_tracking_note([
        ".trae/skills/",
        ".trae/rules/",
        ".trae/commands/",
        "AGENTS.md",
    ], submodule_dir)
    print()
    print("Note: The workspace at cursor-agent-team/ai_workspace/ is shared")
    print("      between Trae CN, Cursor, Claude Code and WorkBuddy.")
    print()


if __name__ == "__main__":
    main()
