#!/usr/bin/env python3
"""install_workbuddy.py - Install Cursor AI Agent Team Framework for WorkBuddy.

WorkBuddy is a fourth CAT host alongside Cursor, Claude Code and Trae CN.
WorkBuddy's native contract is project-level skills under
`.workbuddy/skills/<name>/SKILL.md` — there is no alwaysApply rules directory
and no standalone command file (`/<name>` invokes the skill directly). So this
installer installs skills only; the six working habits and six masks are all
skills, exactly as in the Claude Code path. Because that leaves no rules
channel for the round-close rule (每轮收尾落盘), the installer writes it as
the managed CAT:ROUND-CLOSE section of the host root AGENTS.md — the same
section the Trae CN installer writes, independent of any host content.

Cognitive artifacts (drafts, findings, handoff snapshots) are NOT written to
WorkBuddy's `.workbuddy/memory/` — they land in `cursor-agent-team/ai_workspace/`
and its topic tree so other host agents reading the same conversation do not
lose information. This policy is stated in every installed SKILL.md.

Usage:
    python3 cursor-agent-team/install_workbuddy.py

Prerequisites:
    git submodule add https://github.com/thiswind/cursor-agent-team.git cursor-agent-team
    python3 cursor-agent-team/_scripts/build_workbuddy.py   # generate _workbuddy/skills/
"""

import json
import os
import sys

_scripts_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_scripts")
sys.path.insert(0, _scripts_dir)
import _install_utils as u

SUBMODULE_NAME = "cursor-agent-team"

# Source is the generated WorkBuddy tree, not the host-agnostic _skills/ —
# the latter lacks agent_created: true and the WorkBuddy routing cues.
SKILL_DIRS_REL = "_workbuddy/skills"


def _discover_skill_dirs(submodule_dir):
    """Return [(src_rel, dst_rel), ...] for every generated WorkBuddy skill.

    Discovered at runtime so adding a skill to _skills/ needs no installer edit.
    """
    base = os.path.join(submodule_dir, SKILL_DIRS_REL)
    pairs = []
    if not os.path.isdir(base):
        return pairs
    for name in sorted(os.listdir(base)):
        if not os.path.isfile(os.path.join(base, name, "SKILL.md")):
            continue
        pairs.append((
            f"{SKILL_DIRS_REL}/{name}",
            f".workbuddy/skills/{name}",
        ))
    return pairs


def _load_owned_files(info_path):
    """Read previously-installed file list so re-installs overwrite only our files."""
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
    print("Cursor AI Agent Team Framework Installer (WorkBuddy)")
    print("=" * 42)
    print()

    print("Step 1: Checking environment...")
    ok, msg = u.check_environment(project_root, submodule_dir)
    if not ok:
        u.colored_print(f"Error: {msg}", "red")
        sys.exit(1)
    u.colored_print(f"OK: {msg}", "green")
    print()

    skill_pairs = _discover_skill_dirs(submodule_dir)
    if not skill_pairs:
        u.colored_print(
            "Error: no WorkBuddy skills found in _workbuddy/skills/. "
            "Run: python3 cursor-agent-team/_scripts/build_workbuddy.py", "red")
        sys.exit(1)

    print("Step 2: Creating directory structure...")
    u.ensure_dir(os.path.join(project_root, ".workbuddy", "skills"))
    u.ensure_dir(os.path.join(submodule_dir, "config"))
    u.colored_print("Directories created", "green")
    print()

    print("Step 2b: Generating ai_workspace from config...")
    ok, err = u.ensure_ai_workspace(submodule_dir)
    if ok is True:
        u.colored_print("ai_workspace generated", "green")
    elif ok is False:
        u.colored_print(f"Warning: ai_workspace generation failed: {err}", "yellow")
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

    print("Step 3: Copying WorkBuddy skills...")
    info_path = os.path.join(project_root, ".workbuddy", ".cursor-agent-team-installed")
    owned_files = _load_owned_files(info_path)
    installed, failed = u.copy_dirs(skill_pairs, submodule_dir, project_root,
                                    owned_files=owned_files)
    if failed:
        u.colored_print(f"Error: {len(failed)} skill(s) failed to copy", "red")
        sys.exit(1)
    u.colored_print(f"Skills copied ({len(skill_pairs)} skills)", "green")
    print()

    # Step 3b: the round-close rule (每轮收尾落盘). WorkBuddy has no rules
    # directory, so the rule's always-on channel on this host is the managed
    # CAT:ROUND-CLOSE section in the host root AGENTS.md — the same section the
    # Trae CN installer writes. A file the installer created is recorded and
    # removed on uninstall; an existing file only gains the marked section.
    print("Step 3b: Installing the round-close rule section in AGENTS.md...")
    agents_state = u.ensure_round_close_section(project_root)
    agents_created = agents_state == "created"
    u.colored_print({
        "created": "✓ AGENTS.md created with the round-close rule section",
        "appended": "✓ AGENTS.md round-close rule section appended (existing content kept)",
        "refreshed": "✓ AGENTS.md round-close rule section refreshed (host content kept)",
        "current": "✓ AGENTS.md round-close rule section already current",
    }[agents_state], "green")
    if agents_created:
        installed.append("AGENTS.md")
    print()

    print("Step 4: Recording installation information...")
    version = u.get_version(submodule_dir)
    u.write_install_info(info_path, version, "workbuddy", installed)
    u.colored_print("Installation information recorded", "green")
    print()

    # Same closing note as the other three installers (issue #16): each
    # installer rewrites only its own layer, so name the other hosts' layers
    # on this project that are still behind.
    u.print_other_platform_note(project_root, version, ".workbuddy", SUBMODULE_NAME)

    print("Step 5: Checking git tracking hints...")
    u.warn_if_ignored(project_root, SUBMODULE_NAME)
    print()

    print("=" * 42)
    u.colored_print("Installation completed successfully!", "green")
    print("=" * 42)
    print()
    print("Installed skills:")
    for src, dst in skill_pairs:
        print(f"  OK  {dst}")
    print()
    print(f"Version: {version}")
    print()
    print("WorkBuddy usage notes:")
    print("  1. Skills live in .workbuddy/skills/ — invoke with /<skill-name>.")
    print("     The master router is /cursor-agent-team; the six habits are")
    print("     cursor-agent-team-{need,read,search,think,write,verify}.")
    print("  2. Routing is via each SKILL.md description (no alwaysApply rules).")
    print("  3. Cognitive artifacts go to cursor-agent-team/ai_workspace/ and its")
    print("     topic tree — NEVER WorkBuddy .workbuddy/memory/.")
    print("  4. Sub-agent dispatch uses WorkBuddy's real Agent/team tools; CAT's")
    print("     concurrency cap and background-task detection were prompt-only.")
    print()


if __name__ == "__main__":
    main()
