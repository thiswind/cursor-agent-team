#!/usr/bin/env python3
"""Build WorkBuddy skills from CAT's host-agnostic _skills/ tree.

WorkBuddy is a fourth CAT host alongside Cursor, Claude Code and Trae CN.
Its skill format is near-isomorphic to CAT's host-agnostic frontier-agent
skills (YAML frontmatter + Markdown body + scripts/references/assets), so the
adapter does NOT re-author the discipline content — it reuses `_skills/` as
the single source of truth and applies four WorkBuddy-specific transforms:

  1. frontmatter gains `agent_created: true` (required by WorkBuddy's
     skill_manage to modify/delete the skill),
  2. the description gains WorkBuddy routing cues (WorkBuddy has no
     alwaysApply rules dir; routing is via description kept in context),
  3. a short "WorkBuddy host notes" section is appended to the body, stating
     the memory policy (cognitive artifacts land in CAT ai_workspace/ topic
     tree, never WorkBuddy .workbuddy/memory/) and the dispatch mapping
     (WorkBuddy has real Agent/team tools; CAT's 3-concurrency cap and
     background-task detection were prompt-only conventions, not a runtime),
  4. `/<name>` invokes the skill directly (WorkBuddy has no standalone
     command files), so command aliases live in the skill description.

Usage:
    python3 _scripts/build_workbuddy.py            # regenerate _workbuddy/skills/
    python3 _scripts/build_workbuddy.py --check    # drift gate (CI)
    python3 _scripts/build_workbuddy.py --list     # list target files

Generated files carry a "do not edit" header. Edit `_skills/` or this script
instead. Since v2.6.0 (WorkBuddy adaptation).
"""

import argparse
import os
import re
import sys
from pathlib import Path

PRODUCT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE_SKILLS = os.path.join(PRODUCT_ROOT, "_skills")
TARGET_SKILLS = os.path.join(PRODUCT_ROOT, "_workbuddy", "skills")

GENERATED_HEADER = (
    "<!-- Generated from _skills/ by _scripts/build_workbuddy.py — "
    "do not edit by hand. Edit _skills/ or build_workbuddy.py and regenerate. -->"
)

# Sections injected into every WorkBuddy SKILL.md body.
HOST_NOTES = """
---

## WorkBuddy host notes (CAT adapter)

This skill is CAT's host-agnostic discipline content adapted for WorkBuddy, a
fourth host alongside Cursor, Claude Code and Trae CN. WorkBuddy-specific
contracts that override nothing above but bind how it is used here:

- **Routing**: WorkBuddy has no `alwaysApply` rules directory. Discovery is
  via this skill's `description` (kept in context) and explicit invocation;
  `/<skill-name>` invokes the skill directly — there is no separate command
  file. Adopt the mask/habit when the request matches, `SKIP(reason)` otherwise.
- **Memory policy (hard)**: cognitive artifacts — drafts, findings, decisions,
  test records, handoff snapshots — land in `cursor-agent-team/ai_workspace/`
  and its topic tree `discussion_topics.md`, **never** in WorkBuddy's
  `.workbuddy/memory/`. Other host agents (Claude Code, Trae CN, ChatGPT
  reading the conversation) read the same `ai_workspace/`; writing to
  WorkBuddy-private memory would make them lose information. Use `cat_write.py`
  for state writes; run scratchpad drafts under `ai_workspace/scratchpad/`.
- **Sub-agent dispatch**: WorkBuddy has real Agent/team tools and a task list.
  Use them for the parallel-dispatch intent of `SUBAGENT-DISPATCH.md`. CAT's
  "max 3 concurrent" cap and "detect host background-task capability" were
  prompt-only conventions, **not** a runtime — do not reproduce them as hard
  constraints. Keep the parts that audit well: explicit mask binding, minimal
  complete input, the four-field receipt (`summary/files_changed/verification/
  leftovers`), file-boundary write splits, and two-strikes rejection.
- **Phase markers**: `phase_marker.py` / `verify_response.py` remain available
  machine-checked contracts. If a WorkBuddy session does not run them, the
  gate is a discipline choice, not a host failure — report the gate line.
"""

# Extra routing cue appended to description for WorkBuddy auto-discovery.
DESC_CUE = (
    " WorkBuddy host: routed by description (no alwaysApply rules); "
    "invoke with /{name}. Cognitive artifacts go to CAT ai_workspace/ topic "
    "tree, never WorkBuddy .workbuddy/memory/."
)


def inject_frontmatter(text: str, name: str) -> str:
    """Add agent_created: true and a WorkBuddy routing cue to a SKILL.md.

    Handles the canonical `---\\nname\\ndescription\\n---` shape. If frontmatter
    is absent, prepend a minimal one derived from the directory name.
    """
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, flags=re.S)
    if not m:
        fm = (
            f"---\nname: {name}\n"
            f'description: "CAT {name} skill (WorkBuddy host)."{DESC_CUE.format(name=name)}\n'
            "agent_created: true\n---\n"
        )
        return fm + "\n" + text

    block = m.group(1)
    if "agent_created:" not in block:
        block = block.rstrip("\n") + "\nagent_created: true"

    desc_cue = DESC_CUE.format(name=name)
    # Append the cue to the existing description value. Descriptions in this
    # repo are either a single double-quoted line or a folded scalar; only
    # the quoted form appears in _skills/, so target that precisely.
    def add_cue(mm):
        # Groups: (1) `description: "` prefix, (2) content, (3) closing quote.
        # Keep all three; insert the cue before the closing quote. (Earlier
        # bug: returned only the content group, which dropped the key name
        # and produced invalid YAML.)
        return mm.group(1) + mm.group(2) + desc_cue + mm.group(3)

    block = re.sub(r'^(description:\s*")(.*)(")$', add_cue, block, flags=re.M)

    return "---\n" + block + "\n---\n" + text[m.end():]


def transform_skill(text: str, name: str) -> str:
    """Apply all WorkBuddy transforms to one SKILL.md."""
    out = inject_frontmatter(text, name).rstrip("\n")
    return out + "\n\n" + GENERATED_HEADER + "\n" + HOST_NOTES


def iter_skill_dirs():
    """Yield (skill_dir_name) for every CAT skill with a SKILL.md."""
    if not os.path.isdir(SOURCE_SKILLS):
        return []
    return sorted(
        d for d in os.listdir(SOURCE_SKILLS)
        if os.path.isfile(os.path.join(SOURCE_SKILLS, d, "SKILL.md"))
    )


def all_targets():
    """Return [(relative_path, content), ...] for every WorkBuddy artifact."""
    targets = []
    for skill_name in iter_skill_dirs():
        src_dir = Path(SOURCE_SKILLS) / skill_name
        dst_dir = Path("_workbuddy") / "skills" / skill_name
        src_skill = src_dir / "SKILL.md"
        text = src_skill.read_text(encoding="utf-8")
        targets.append((str(dst_dir / "SKILL.md"), transform_skill(text, skill_name)))
        # Copy bundled resources verbatim (scripts/, references/, assets/).
        for path in sorted(src_dir.rglob("*")):
            if not path.is_file() or path.name == "SKILL.md":
                continue
            rel = path.relative_to(src_dir)
            targets.append((str(dst_dir / rel), path.read_text(encoding="utf-8")))
    return targets


def main() -> int:
    ap = argparse.ArgumentParser(description="Generate WorkBuddy skills from CAT _skills/")
    ap.add_argument("--check", action="store_true", help="verify no drift; exit 1 on mismatch")
    ap.add_argument("--list", action="store_true", help="list target files")
    args = ap.parse_args()

    targets = all_targets()

    if args.list:
        for rel, _ in targets:
            print(rel)
        return 0

    if args.check:
        problems = []
        for rel, content in targets:
            path = os.path.join(PRODUCT_ROOT, rel)
            if not os.path.isfile(path):
                problems.append(f"MISSING: {rel}")
            elif Path(path).read_text(encoding="utf-8") != content:
                problems.append(f"DRIFT: {rel}")
        # Detect extra generated-looking files under _workbuddy/skills/.
        known = {rel for rel, _ in targets}
        wb_root = os.path.join(PRODUCT_ROOT, "_workbuddy", "skills")
        if os.path.isdir(wb_root):
            for base, _dirs, files in os.walk(wb_root):
                for f in files:
                    abs_path = os.path.join(base, f)
                    rel = os.path.relpath(abs_path, PRODUCT_ROOT)
                    if rel not in known:
                        problems.append(f"EXTRA: {rel}")
        if problems:
            print("WorkBuddy artifacts out of sync with _skills/:")
            for p in problems:
                print(f"  {p}")
            print("Fix: python3 _scripts/build_workbuddy.py")
            return 1
        print(f"OK: all {len(targets)} WorkBuddy artifacts match _skills/")
        return 0

    written = 0
    for rel, content in targets:
        path = os.path.join(PRODUCT_ROOT, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        Path(path).write_text(content, encoding="utf-8")
        written += 1
        print(f"wrote {rel}")
    print(f"Done: {written} WorkBuddy artifacts generated from _skills/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
