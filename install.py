#!/usr/bin/env python3
"""install.py - Install Cursor AI Agent Team Framework (cross-platform).

Usage:
    python cursor-agent-team/install.py [--ide trae_cn|cursor|claude_code|workbuddy] [--yes]

    --ide selects the target host. The default (trae_cn, the primary host
    since v0.29.0) dispatches to install_trae_cn.py; cursor / claude_code /
    workbuddy dispatch to their dedicated installer entrypoints (side-targets).

Prerequisites:
    git submodule add https://github.com/thiswind/cursor-agent-team.git cursor-agent-team
"""

import argparse
import os
import subprocess
import sys

_scripts_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_scripts")
sys.path.insert(0, _scripts_dir)
import _install_utils as u

SUBMODULE_NAME = "cursor-agent-team"

IDE_DISPATCH = {
    "claude_code": "install_claude_code.py",
    "trae_cn": "install_trae_cn.py",
    "workbuddy": "install_workbuddy.py",
}

COMMAND_FILES = [
    ("_cursor/commands/discuss.md", ".cursor/commands/discuss.md"),
    ("_cursor/commands/prompt_engineer.md", ".cursor/commands/prompt_engineer.md"),
    ("_cursor/commands/crew.md", ".cursor/commands/crew.md"),
    ("_cursor/commands/writer.md", ".cursor/commands/writer.md"),
    ("_cursor/commands/spec_translator.md", ".cursor/commands/spec_translator.md"),
    ("_cursor/commands/workflow.md", ".cursor/commands/workflow.md"),
]

RULE_FILES = [
    ("_cursor/rules/cat-router.mdc", ".cursor/rules/cat-router.mdc"),
    ("_cursor/rules/round-close.mdc", ".cursor/rules/round-close.mdc"),
    ("_cursor/rules/discussion_assistant.mdc", ".cursor/rules/discussion_assistant.mdc"),
    ("_cursor/rules/prompt_engineer_assistant.mdc", ".cursor/rules/prompt_engineer_assistant.mdc"),
    ("_cursor/rules/crew_assistant.mdc", ".cursor/rules/crew_assistant.mdc"),
    ("_cursor/rules/writer_assistant.mdc", ".cursor/rules/writer_assistant.mdc"),
    ("_cursor/rules/spec_translator_assistant.mdc", ".cursor/rules/spec_translator_assistant.mdc"),
    ("_cursor/rules/workflow_assistant.mdc", ".cursor/rules/workflow_assistant.mdc"),
    ("_cursor/rules/tts_speech_rules.mdc", ".cursor/rules/tts_speech_rules.mdc"),
    ("_cursor/rules/gleaning.mdc", ".cursor/rules/gleaning.mdc"),
    ("_cursor/rules/wandering.mdc", ".cursor/rules/wandering.mdc"),
    ("_cursor/rules/persona_input_layer.mdc", ".cursor/rules/persona_input_layer.mdc"),
    ("_cursor/rules/persona_output_layer.mdc", ".cursor/rules/persona_output_layer.mdc"),
    ("_cursor/rules/persona_definition.mdc", ".cursor/rules/persona_definition.mdc"),
    ("_cursor/rules/history_context_handler.mdc", ".cursor/rules/history_context_handler.mdc"),
    ("_cursor/rules/social_media_policy.mdc", ".cursor/rules/social_media_policy.mdc"),
]


def install_cursor():
    script_path = os.path.abspath(__file__)
    submodule_dir = u.get_submodule_dir(script_path)
    project_root = u.get_project_root(script_path)

    print("=" * 42)
    print("Cursor AI Agent Team Framework Installer")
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
    print("Step 2: Creating directory structure...")
    u.ensure_dir(os.path.join(project_root, ".cursor", "commands"))
    u.ensure_dir(os.path.join(project_root, ".cursor", "rules"))
    u.ensure_dir(os.path.join(submodule_dir, "config"))
    u.colored_print("✓ Directories created", "green")
    print()

    # Step 2b: Generate ai_workspace from config (PLAN-AF-001)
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

    # Step 2c: Ownership protection — detect host edits to owned files
    info_path = os.path.join(project_root, ".cursor", ".cursor-agent-team-installed")
    if os.path.isfile(info_path):
        owned, edited = u.detect_local_edits(info_path, project_root)
        if edited:
            u.colored_print(
                f"Warning: {len(edited)} installer-owned file(s) have LOCAL "
                "edits that re-installing would overwrite:", "yellow")
            for rel in edited:
                print(f"    {rel}")
            print("  Back them up now (they will be overwritten in Step 3).")
            print()

    # Step 3: Copy files
    print("Step 3: Copying files...")
    all_files = COMMAND_FILES + RULE_FILES
    installed, failed = u.copy_files(all_files, submodule_dir, project_root)
    if failed:
        u.colored_print(f"Error: {len(failed)} file(s) failed to copy", "red")
        sys.exit(1)
    u.colored_print("✓ Files copied", "green")
    print()

    # Step 4: Installation record
    print("Step 4: Recording installation information...")
    version = u.get_version(submodule_dir)
    info_path = os.path.join(project_root, ".cursor", ".cursor-agent-team-installed")
    u.write_install_info(info_path, version, "cursor", installed)
    u.colored_print("✓ Installation information recorded", "green")
    print()

    # Step 5: Check git tracking hints
    print("Step 5: Checking git tracking hints...")
    u.warn_if_ignored(project_root, SUBMODULE_NAME)
    print()

    # Summary
    print("=" * 42)
    u.colored_print("Installation completed successfully!", "green")
    print("=" * 42)
    print()
    print("Installed items:")
    for item in installed:
        print(f"  ✅ {item}")
    print()
    print(f"Version: {version}")
    u.print_other_platform_note(project_root, version, ".cursor", SUBMODULE_NAME)
    u.print_command_summary(COMMAND_FILES, "You can now use the following commands in Cursor:")
    u.print_git_tracking_note([
        ".gitmodules",
        SUBMODULE_NAME,
        ".cursor/commands/",
        ".cursor/rules/",
    ])
    print()
    print("Persona System:")
    print(f"  To enable persona, edit: {SUBMODULE_NAME}/config/persona_config.yaml")
    print("  Set 'enabled: true' and provide the absolute path to your persona.yaml")
    print(f"  Check status: python {SUBMODULE_NAME}/_scripts/persona_output.py --check")
    print()


def main():
    ap = argparse.ArgumentParser(
        description="Install Cursor AI Agent Team Framework")
    ap.add_argument(
        "--ide",
        default="trae_cn",
        choices=["trae_cn", "cursor", "claude_code", "workbuddy"],
        help="Target host to install (default: trae_cn, the primary "
             "host since v0.29.0). cursor / claude_code / workbuddy dispatch "
             "to their dedicated installer entrypoints (side-targets).",
    )
    ap.add_argument(
        "--yes",
        action="store_true",
        help="Non-interactive acknowledgement (no-op for the installer; "
             "accepted for consistency with uninstall.py)",
    )
    args = ap.parse_args()

    if args.ide != "cursor":
        entry = IDE_DISPATCH[args.ide]
        entry_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), entry)
        if not os.path.isfile(entry_path):
            u.colored_print(f"Error: dispatcher target not found: {entry}", "red")
            sys.exit(1)
        fwd = [sys.executable, entry_path]
        if args.yes:
            fwd.append("--yes")
        print(f"Dispatching to {entry} (--ide {args.ide})...")
        print()
        result = subprocess.run(fwd)
        sys.exit(result.returncode)

    install_cursor()


if __name__ == "__main__":
    main()
