#!/usr/bin/env python3
"""
Update plan status and plan index bookkeeping.

This helper is intended for /crew wrap-up. It performs deterministic updates
that are easy to forget in a long shared-context workflow.

Usage:
    python update_plan_status.py PLAN-B-001 --status completed
    python update_plan_status.py B-001 --status completed --dry-run
    python update_plan_status.py PLAN-B-001 --status completed --session path/to/session --note "Verified"
"""

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

# Writable destinations only. new_scaffold's initial "draft" is read by
# metadata() and render_index(), but a status update cannot roll back to it.
VALID_STATES = {
    "pending", "in_progress", "completed", "paused", "closed", "active"
}

SCRIPT_DIR = Path(__file__).parent
WORKSPACE_ROOT = SCRIPT_DIR.parent / "ai_workspace"

TOPIC_UPDATE_HINT = "Review discussion_topics.md and update topic status if this plan completes the topic."

# Shipped plans use blockquoted bold keys. Older plans use plain keys,
# some with a list marker. Only the front section describes the whole plan.
FIELD = re.compile(
    r"^(?P<prefix>[ \t]*(?:>[ \t]*)?(?:-[ \t]*)?(?:\*\*)?"
    r"(?P<key>Status|Created|Last Updated)(?:\*\*)?:[ \t]*)"
    r"(?P<value>[^\s]+)(?P<suffix>[^\n]*)$", re.M | re.I)


def metadata_end(text):
    boundary = re.search(r"^(?:##+[ \t]|---[ \t]*$)", text, re.M)
    return boundary.start() if boundary else len(text)


def metadata(text):
    result = {}
    for field in FIELD.finditer(text[:metadata_end(text)]):
        # Earlier helpers inserted the real status before the quoted seed.
        result.setdefault(field["key"].lower(), field["value"])
    return result


def render_index(plans):
    rows = []
    for plan in sorted(plans.glob("PLAN-*.md")):
        if not plan.is_file():
            continue
        text = plan.read_text(encoding="utf-8")
        heading = re.search(r"^#[ \t]+(.+)$", text, re.M)
        title = (heading[1].strip() if heading else plan.stem).replace("|", "&#124;")
        fields = metadata(text)
        status = fields.get("status", "unknown")
        created = fields.get("created", "")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", created):
            created = ""
        rows.append(f"| [{plan.stem}]({plan.name}) | {title} | {status} | {created} |")
    return ("# Plans Index (auto-generated — rebuild via cat_write.py index-rebuild)\n\n"
            "| File | Title | Status | Created |\n"
            "|---|---|---|---|\n" + "\n".join(rows) + "\n"), len(rows)


def normalize_plan_id(plan_id: str) -> str:
    """Normalize PLAN-B-001 and short B-001 forms."""
    plan_id = plan_id.strip().upper()
    if plan_id.startswith("PLAN-"):
        return plan_id
    return f"PLAN-{plan_id}"


def update_metadata(content: str, status: str, timestamp: str) -> str:
    end = metadata_end(content)
    prefix = content[:end]
    fields = metadata(content)
    seen = set()

    def change(m):
        key = m["key"].lower()
        if key == "created":
            return m[0]
        if key in seen:
            return ""  # legacy duplicate in the same metadata block
        seen.add(key)
        if key == "status":
            return m["prefix"] + status + m["suffix"]
        if fields.get("status") == status:
            return m[0]
        return m["prefix"] + timestamp

    prefix = FIELD.sub(change, prefix)
    extra = []
    if "status" not in seen:
        extra.append(f"- Status: {status}")
    if "last updated" not in seen:
        extra.append(f"- Last Updated: {timestamp}")
    if extra:
        pos = prefix.find("\n") + 1 if prefix.startswith("# ") else 0
        if not pos and prefix.startswith("# "):
            prefix += "\n"
            pos = len(prefix)
        prefix = prefix[:pos] + "\n".join(extra) + "\n" + prefix[pos:]
    return prefix + content[end:]


def append_execution_record(content: str, status: str, timestamp: str, session: str | None, note: str | None) -> str:
    """Append an execution record unless the same session is already recorded."""
    if not session:
        return content

    if session in content:
        return content

    record = f"- {timestamp} — {status} — `{session}`"
    if note:
        record += f" — {note}"

    if "## Execution Records" not in content:
        separator = "" if content.endswith("\n") else "\n"
        return f"{content}{separator}\n## Execution Records\n\n{record}\n"

    pattern = re.compile(r"(^## Execution Records\s*$)", re.MULTILINE)
    match = pattern.search(content)
    if not match:
        return content

    insert_at = match.end()
    after = content[insert_at:]
    if after.startswith("\n\n"):
        insert_at += 2
    elif after.startswith("\n"):
        insert_at += 1
    else:
        record = "\n" + record

    return content[:insert_at] + record + "\n" + content[insert_at:]


def update_plan_content(content: str, status: str, timestamp: str, session: str | None, note: str | None) -> str:
    """Update plan metadata and optional execution record."""
    content = update_metadata(content, status, timestamp)
    return append_execution_record(content, status, timestamp, session, note)


def update_index_content(content: str, plan_id: str, status: str) -> tuple[str, bool]:
    """Match exact IDs in both legacy and regenerated tables. Return found."""
    lines = content.splitlines(keepends=True)
    header = None
    found = False
    for i, line in enumerate(lines):
        if not line.startswith("|"):
            header = None
            continue
        cells = re.split(r"(?<!\\)\|", line)
        labels = [cell.strip().lower() for cell in cells]
        if len(labels) > 2 and labels[1] in ("id", "plan", "file"):
            header = labels
            continue
        if len(cells) < 2:
            continue
        label = cells[1].strip()
        match = re.fullmatch(r"\[([^]]+)\]\([^)]+\)", label)
        key = (match[1] if match else label).removesuffix(".md")
        if key != plan_id:
            continue
        if found or not header or header.count("status") != 1 or len(cells) != len(header):
            raise ValueError(f"ambiguous index row for {plan_id}")
        col = header.index("status")
        if cells[col].strip() != status:
            cells[col] = f" {status} "
            lines[i] = "|".join(cells)
        found = True
    return "".join(lines), found


def _update_plan_status(plan_id: str, status: str, workspace: Path, session: str | None = None,
                       note: str | None = None, dry_run: bool = False) -> dict:
    """Update plan status and index. Returns JSON-serializable result."""
    normalized_plan_id = normalize_plan_id(plan_id)
    result = {
        "success": False,
        "plan_id": normalized_plan_id,
        "status": status,
        "updated": [],
        "warnings": [],
        "errors": [],
        "dry_run": dry_run,
    }

    if status not in VALID_STATES:
        result["errors"].append(
            f"Invalid status '{status}'. Valid statuses: {', '.join(sorted(VALID_STATES))}"
        )
        return result

    plans_dir = workspace / "plans"
    plan_path = plans_dir / f"{normalized_plan_id}.md"
    index_path = plans_dir / "INDEX.md"

    if not plan_path.exists():
        result["errors"].append(f"Plan file not found: {plan_path}")
        return result

    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    try:
        plan_content = plan_path.read_text(encoding="utf-8")
    except Exception as exc:
        result["errors"].append(f"Cannot read plan file: {exc}")
        return result

    new_plan_content = update_plan_content(plan_content, status, timestamp, session, note)
    if new_plan_content != plan_content:
        result["updated"].append(str(plan_path))

    index_content = None
    new_index_content = None
    if index_path.exists():
        try:
            index_content = index_path.read_text(encoding="utf-8")
            new_index_content, found = update_index_content(index_content, normalized_plan_id, status)
            if new_index_content != index_content:
                result["updated"].append(str(index_path))
            elif not found:
                result["warnings"].append("Plan not found in plans/INDEX.md; index was not updated")
        except Exception as exc:
            result["errors"].append(f"Cannot update plans/INDEX.md: {exc}")
            return result
    else:
        result["warnings"].append("plans/INDEX.md not found; index was not updated")

    if not dry_run:
        from cat_write import atomic_replace
        try:
            if new_plan_content != plan_content:
                atomic_replace(plan_path, new_plan_content)
            if index_content is not None and new_index_content is not None and new_index_content != index_content:
                try:
                    atomic_replace(index_path, new_index_content)
                except OSError:
                    if new_plan_content != plan_content:
                        atomic_replace(plan_path, plan_content)
                    raise
        except Exception as exc:
            result["success"] = False
            result["errors"].append(f"Write failed: {exc}")
            return result

    result["success"] = True
    result["topic_update_hint"] = TOPIC_UPDATE_HINT
    return result


def update_plan_status(plan_id: str, status: str, workspace: Path, session=None,
                       note=None, dry_run=False) -> dict:
    if dry_run:
        return _update_plan_status(plan_id, status, workspace, session, note, True)
    from cat_write import gateway, _current_branch_id
    try:
        if _current_branch_id(workspace) != "main":
            raise ValueError("shared plans are main session only: ask on the board")
    except ValueError as exc:
        return {"success": False, "errors": [str(exc)]}
    with gateway(30, workspace=workspace):
        return _update_plan_status(plan_id, status, workspace, session, note)


def main():
    parser = argparse.ArgumentParser(description="Update cursor-agent-team plan status bookkeeping")
    parser.add_argument("plan_id", help="Plan ID, e.g. PLAN-B-001 or B-001")
    parser.add_argument("--status", required=True, choices=sorted(VALID_STATES),
                        help="New plan status (draft is a scaffold-only initial state)")
    parser.add_argument("--session", help="Optional crew session path to record")
    parser.add_argument("--note", help="Optional execution note")
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without writing files")
    parser.add_argument("--json", action="store_true", help="Output JSON (default)")
    parser.add_argument("--workspace", help="Path to ai_workspace (default: cursor-agent-team/ai_workspace)")
    args = parser.parse_args()

    workspace = Path(args.workspace).resolve() if args.workspace else WORKSPACE_ROOT
    result = update_plan_status(
        args.plan_id,
        args.status,
        workspace,
        session=args.session,
        note=args.note,
        dry_run=args.dry_run,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if result["success"] else 1)


if __name__ == "__main__":
    main()
