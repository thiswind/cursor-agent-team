#!/usr/bin/env python3
"""install_claude_code.py - Install Cursor AI Agent Team Framework for Claude Code.

Usage:
    python3 cursor-agent-team/install_claude_code.py

Prerequisites:
    git submodule add https://github.com/thiswind/cursor-agent-team.git cursor-agent-team
"""

import os
import sys

_scripts_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_scripts")
sys.path.insert(0, _scripts_dir)
import _install_utils as u

SUBMODULE_NAME = "cursor-agent-team"

COMMAND_FILES = [
    ("_claude/commands/discuss.md", ".claude/commands/discuss.md"),
    ("_claude/commands/prompt_engineer.md", ".claude/commands/prompt_engineer.md"),
    ("_claude/commands/crew.md", ".claude/commands/crew.md"),
    ("_claude/commands/writer.md", ".claude/commands/writer.md"),
    ("_claude/commands/spec_translator.md", ".claude/commands/spec_translator.md"),
    ("_claude/commands/workflow.md", ".claude/commands/workflow.md"),
]

RULE_FILES = [
    ("_claude/rules/cat-router.md", ".claude/rules/cat-router.md"),
    ("_claude/rules/round-close.md", ".claude/rules/round-close.md"),
    ("_claude/rules/crew_assistant.md", ".claude/rules/crew_assistant.md"),
    ("_claude/rules/writer_assistant.md", ".claude/rules/writer_assistant.md"),
]

SKILL_DIRS = [
    ("_skills/cursor-agent-team", ".claude/skills/cursor-agent-team"),
    ("_skills/cursor-agent-team-discuss", ".claude/skills/cursor-agent-team-discuss"),
    ("_skills/cursor-agent-team-crew", ".claude/skills/cursor-agent-team-crew"),
    ("_skills/cursor-agent-team-prompt_engineer", ".claude/skills/cursor-agent-team-prompt_engineer"),
    ("_skills/cursor-agent-team-spec_translator", ".claude/skills/cursor-agent-team-spec_translator"),
    ("_skills/cursor-agent-team-writer", ".claude/skills/cursor-agent-team-writer"),
    ("_skills/cursor-agent-team-workflow", ".claude/skills/cursor-agent-team-workflow"),
    # discipline layer (RFC-002 "picture C"), v0.32.0
    ("_skills/cursor-agent-team-need", ".claude/skills/cursor-agent-team-need"),
    ("_skills/cursor-agent-team-read", ".claude/skills/cursor-agent-team-read"),
    ("_skills/cursor-agent-team-search", ".claude/skills/cursor-agent-team-search"),
    ("_skills/cursor-agent-team-think", ".claude/skills/cursor-agent-team-think"),
    ("_skills/cursor-agent-team-write", ".claude/skills/cursor-agent-team-write"),
    ("_skills/cursor-agent-team-verify", ".claude/skills/cursor-agent-team-verify"),
    # parallel sessions (v2.7.0): an operation skill the Claude Code layer
    # carries, because both layers support worktree branches
    ("_skills/cursor-agent-team-parallel", ".claude/skills/cursor-agent-team-parallel"),
    # agent memory (3.0.0): the one operation skill this layer installs
    ("_skills/cursor-agent-team-memory", ".claude/skills/cursor-agent-team-memory"),
]


def _load_owned_files(info_path):
    """Read the previously-installed file list so re-installs can overwrite
    owned files without touching user-added files (same pattern as
    install_trae_cn.py)."""
    import json
    try:
        with open(info_path, "r", encoding="utf-8") as f:
            return set(json.load(f).get("files", []))
    except (FileNotFoundError, ValueError):
        return set()


def main():
    script_path = os.path.abspath(__file__)
    submodule_dir = u.get_submodule_dir(script_path)
    project_root = u.get_project_root(script_path)

    print("=" * 42)
    print("Cursor AI Agent Team Framework Installer (Claude Code)")
    print("=" * 42)
    print()

    print("Step 1: Checking environment...")
    ok, msg = u.check_environment(project_root, submodule_dir)
    if not ok:
        u.colored_print(f"Error: {msg}", "red")
        sys.exit(1)
    u.colored_print(f"✓ {msg}", "green")
    print()

    print("Step 2: Creating directory structure...")
    u.ensure_dir(os.path.join(project_root, ".claude", "commands"))
    u.ensure_dir(os.path.join(project_root, ".claude", "rules"))
    u.ensure_dir(os.path.join(project_root, ".claude", "skills"))
    u.ensure_dir(os.path.join(submodule_dir, "config"))
    u.colored_print("✓ Directories created", "green")
    print()

    print("Step 2b: Generating ai_workspace from config...")
    ok, err = u.ensure_ai_workspace(submodule_dir)
    if ok is True:
        u.colored_print("✓ ai_workspace generated", "green")
    elif ok is False:
        u.colored_print(f"Warning: ai_workspace generation failed: {err}", "yellow")
        print("  (Install continues; you may need to run generate_ai_workspace.py manually.)")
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

    print("Step 3: Copying Claude Code commands and rules...")
    installed, failed = u.copy_files(COMMAND_FILES + RULE_FILES, submodule_dir, project_root)
    if failed:
        u.colored_print(f"Error: {len(failed)} file(s) failed to copy", "red")
        sys.exit(1)
    u.colored_print("✓ Commands and rules copied", "green")
    print()

    print("Step 3b: Copying frontier-agent skills...")
    info_path = os.path.join(project_root, ".claude", ".cursor-agent-team-installed")
    owned_files = _load_owned_files(info_path)
    installed_skills, failed_skills = u.copy_dirs(
        SKILL_DIRS, submodule_dir, project_root, owned_files=owned_files
    )
    if failed_skills:
        u.colored_print(f"Error: {len(failed_skills)} skill(s) failed to copy", "red")
        sys.exit(1)
    installed += installed_skills
    u.colored_print("✓ Frontier-agent skills copied (.claude/skills/)", "green")
    print()

    print("Step 4: Recording installation information...")
    version = u.get_version(submodule_dir)
    info_path = os.path.join(project_root, ".claude", ".cursor-agent-team-installed")
    u.write_install_info(info_path, version, "claude_code", installed)
    u.colored_print("✓ Installation information recorded", "green")
    print()

    print("Step 5: Checking git tracking hints...")
    u.warn_if_ignored(project_root, SUBMODULE_NAME)
    print()

    print("=" * 42)
    u.colored_print("Installation completed successfully!", "green")
    print("=" * 42)
    print()
    print("Installed items:")
    for item in installed:
        print(f"  ✅ {item}")
    print()
    print(f"Version: {version}")
    u.print_other_platform_note(project_root, version, ".claude", SUBMODULE_NAME)
    u.print_command_summary(COMMAND_FILES,
                            "You can now use the following mask commands in Claude Code:")
    print("Claude Code adaptation note:")
    print("  These commands are mask-style slash commands in one shared conversation context.")
    print("  They intentionally do not install isolated subagents by default.")
    print()
    print("Frontier-agent path (since v0.22.0):")
    skill_names = [os.path.basename(dst) for _, dst in SKILL_DIRS]
    print(f"  {len(skill_names)} skills installed under .claude/skills/:")
    print("  " + ", ".join(skill_names))
    print("  A frontier agent that auto-discovers skills can run CAT without slash commands.")
    print()
    u.print_git_tracking_note([
        ".gitmodules",
        SUBMODULE_NAME,
        ".claude/commands/",
        ".claude/rules/",
        ".claude/skills/",
    ])
    print()
    print("Persona System:")
    print(f"  To enable persona, edit: {SUBMODULE_NAME}/config/persona_config.yaml")
    print("  Set 'enabled: true' and provide the absolute path to your persona.yaml")
    print(f"  Check status: python3 {SUBMODULE_NAME}/_scripts/persona_output.py --check")
    print()


if __name__ == "__main__":
    main()
