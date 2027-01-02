#!/usr/bin/env python3
"""Cat Write - The single write gateway to shared ai_workspace state (RFC-CONCURRENCY-001).

Design (owner ruling 2026-09-07 + dual-model consult 2026-09-08):
  - ALL writes to the shared state layer go through this script.
  - Serialization: ONE global flock (gateway lock) — writes are
    millisecond-scale; a single lock removes deadlock-ordering risk and
    covers the shared journal. Lock-wait time is journaled so per-target
    locks can be justified by data later (fable-5.1 position, adopted).
  - Atomic landing: write to temp file, then os.replace onto the target —
    concurrent READERS never see a half-written file.
  - Journal: every attempted write is appended (JSONL) under
    ai_workspace/temp/cat_write_journal/ — the audit trail that makes
    discipline violations detectable (git history vs journal cross-check).

Operations (whitelist — unregistered targets are REJECTED):
  notes --append   MSG FILE    append the line MSG to ai_workspace/notes/FILE
                   (the message comes first, then the file)
                   [--branch Pn]  ... to ai_workspace/branches/Pn/notes/FILE instead:
                                  inside a parallel branch worktree the closing
                                  record is the branch's own (v2.7.0 / 3.0.0)
  topic-read       NEW_DRAFT   copy a baseline (optionally --branch Pn) and report base
  topic-round      FILE --base BASE  replace only if that baseline is still current
                              (validates via validate_topic_tree first)
  plan-status      PLAN-ID ST  set/clear plan checkboxes by marker id
  index-rebuild                rebuild plans/INDEX.md from plan files
  branch-topic     FILE        replace a branch topic file (parallel sessions,
                                v2.7.0) — same validator plus R7
  board-post       --to --subject --body-file F   post a board message
  board-reply      ID --body-file F             reply to a board message
                   (the body is required: a file, or `-` for stdin)
  memory                       (stdin: one JSON transaction) the agent
                               memory files together with their generated
                               index, on behalf of cat_memory.py; a write
                               that fails is taken back — see op_memory

Usage:
  python cat_write.py notes --append "message" project-x.md
  python cat_write.py topic-read /tmp/tree_new.md  # edit the draft and keep the returned base
  python cat_write.py topic-round /tmp/tree_new.md --base "$BASE"
  python cat_write.py plan-status PLAN-V024-001 x2 done
  python cat_write.py index-rebuild
  python cat_write.py journal --tail 5
  python cat_write.py lock-wait-report
  python cat_write.py topic-read /tmp/branch_round.md --branch P2
  python cat_write.py branch-topic /tmp/branch_round.md --branch P2 --base "$BASE"
  python cat_write.py board-post --to all --subject "接口定稿" --body-file body.md
  python cat_write.py board-reply 20261231-143005-P2-001 --body-file reply.md

Exit codes: 0 ok, 1 rejected/failed, 2 usage error, 3 lock timeout.
"""

import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path, PurePosixPath

SCRIPT_DIR = Path(__file__).resolve().parent


def _locate_workspace(script_dir: Path) -> Path:
    """Find the product's ai_workspace/ regardless of where this file is
    installed. The same file ships in three places:
      <product>/_scripts/cat_write.py                      (canonical)
      <product>/_skills/cursor-agent-team-writes/scripts/   (shipped copy)
      <host>/.trae/skills/cursor-agent-team-writes/scripts/ (installed copy)
    In the installed form the file lives in the HOST tree, not inside the
    product: walk up to the host root (the dir holding .trae/) and take its
    cursor-agent-team/ child; inside the product, walk up to the
    cursor-agent-team/ ancestor. CAT_PRODUCT_ROOT overrides for renamed
    checkouts. Raises rather than writing state into the wrong tree (FR from
    host #38, 2026-12-01: lock and journal had landed inside the skill dir)."""
    env_root = os.environ.get("CAT_PRODUCT_ROOT")
    if env_root:
        ws = Path(env_root).expanduser().resolve() / "ai_workspace"
        if ws.is_dir():
            return ws
        raise SystemExit(f"cat_write: CAT_PRODUCT_ROOT={env_root} has no ai_workspace/")
    for anc in script_dir.parents:
        if anc.name == "cursor-agent-team" and (anc / "ai_workspace").is_dir():
            return anc / "ai_workspace"                    # inside the product
        if (anc / ".trae").is_dir() or (anc / ".claude").is_dir() or (anc / ".git").exists():
            # candidate host root: accept only if it actually holds the product
            cat = anc / "cursor-agent-team"
            if (cat / "ai_workspace").is_dir():
                return cat / "ai_workspace"
    raise SystemExit(
        "cat_write: cannot locate cursor-agent-team/ai_workspace from "
        f"{script_dir}; set CAT_PRODUCT_ROOT=<path to cursor-agent-team>")


WORKSPACE = _locate_workspace(SCRIPT_DIR)
JOURNAL_DIR = WORKSPACE / "temp" / "cat_write_journal"
# The validator is not copied into the installed layer, and a sibling import
# only resolves when this file runs from _scripts/. Resolve it against the
# product tree's _scripts/ instead (issue #14: every run from the installed
# copy failed since v0.24.0). The validator derives its workspace from its own
# location, so the product copy is imported — never one placed beside this file.
_PRODUCT_SCRIPTS = str(WORKSPACE.parent / "_scripts")
if _PRODUCT_SCRIPTS not in sys.path:
    sys.path.insert(0, _PRODUCT_SCRIPTS)
LOCK_PATH = WORKSPACE / "temp" / "cat_write.lock"
DEFAULT_WAIT = 30.0


# ---------------------------------------------------------------------------
# Gateway core: flock + journal + atomic replace
# ---------------------------------------------------------------------------

class GatewayLockTimeout(Exception):
    pass


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def journal_append(record: dict) -> None:
    JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
    month = datetime.now().strftime("%Y-%m")
    entry = dict(record)
    entry["ts"] = _now_iso()
    path = JOURNAL_DIR / f"journal-{month}.jsonl"
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def gateway(wait: float, *, workspace=None):
    """Context manager: acquire the global gateway lock or time out."""
    import contextlib

    @contextlib.contextmanager
    def _ctx():
        lock = LOCK_PATH if workspace is None else workspace / "temp/cat_write.lock"
        lock.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(str(lock), os.O_RDWR | os.O_CREAT, 0o644)
        t0 = time.time()
        acquired = False
        try:
            while True:
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    acquired = True
                    break
                except OSError:
                    if time.time() - t0 >= wait:
                        break
                    time.sleep(0.05)
            if not acquired:
                raise GatewayLockTimeout(
                    f"gateway lock not acquired within {wait}s")
            yield time.time() - t0
        finally:
            if acquired:
                fcntl.flock(fd, fcntl.LOCK_UN)
            os.close(fd)

    return _ctx()


def atomic_replace(path: Path, content: str) -> None:
    tmp = path.with_name(path.name + ".cat_write.tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(str(tmp), str(path))


def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------------------
# Operation: notes --append
# ---------------------------------------------------------------------------

def op_notes_append(args) -> dict:
    rel = args.file
    if rel.startswith("notes/"):
        rel = rel[len("notes/"):]
    if not rel or "/" in rel or "\\" in rel or rel.startswith("."):
        return {"ok": False, "errors": [
            "notes FILE must be a bare filename under ai_workspace/notes/ "
            f"(got: {args.file!r})"]}
    if not args.msg or not args.msg.strip():
        return {"ok": False, "errors": ["--append MSG must be non-empty"]}

    branch = getattr(args, "branch", None)
    owner = _current_branch_id()
    if owner != "main":
        if branch and branch != owner:
            return {"ok": False, "errors": [f"write notes only for {owner}"]}
        branch = owner
    if branch:
        if owner == "main":
            return {"ok": False, "errors": ["write branch notes in the branch worktree"]}
        if not re.fullmatch(r"P[1-9][0-9]*", branch):
            return {"ok": False, "errors": [f"--branch must be a branch number such as P2 (got {branch!r})"]}
        # a parallel session's closing record is the branch's own and travels by merge
        folder, shown = WORKSPACE / "branches" / branch / "notes", f"branches/{branch}/notes/{rel}"
    else:
        folder, shown = WORKSPACE / "notes", f"notes/{rel}"
    target = folder / rel
    if target.resolve() != target:
        return {"ok": False, "errors": ["refusing a linked note path"]}
    target.parent.mkdir(parents=True, exist_ok=True)

    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    line = f"- [{stamp}] {args.msg.strip()}\n"

    with gateway(args.wait) as waited:
        data = target.read_bytes() if target.exists() else None
        actual = hashlib.sha256(data).hexdigest() if data is not None else "missing"
        if getattr(args, "base", None) not in (None, actual):
            return {"ok": False, "errors": ["closing note changed, review the existing file first"]}
        old = (data or b"").decode("utf-8")
        if old and not old.endswith("\n"):
            old += "\n"
        new = old + line
        atomic_replace(target, new)
        journal_append({
            "op": "notes-append", "target": shown,
            "wait_s": round(waited, 3), "md5_after": _md5(new),
        })
    return {"ok": True, "message": f"appended to {shown}", "line": line.strip(),
            "after": hashlib.sha256(new.encode()).hexdigest()}


# ---------------------------------------------------------------------------
# Operation: topic-round (validator reuse, function-level import)
# ---------------------------------------------------------------------------

BRANCH_RE = re.compile(r"^P[1-9][0-9]*$")


def _branch_topic_path(branch: str) -> Path:
    """branches/<branch>/topic.md; the branch directory must already exist
    (cat_parallel.py start creates and commits it)."""
    if not BRANCH_RE.match(branch or ""):
        raise ValueError(f"branch must be a branch number such as P2 (got {branch!r})")
    bdir = WORKSPACE / "branches" / branch
    if not bdir.is_dir() or bdir.resolve() != bdir or (bdir / "topic.md").is_symlink():
        raise ValueError(f"branch {branch} is not registered: no {bdir} — "
                         "open the branch first: cat_parallel.py start --name ...")
    return bdir / "topic.md"


def _topic_path(branch):
    owner = _current_branch_id()
    if owner != "main" and branch != owner:
        raise ValueError(f"use topic-read FILE --branch {owner} and branch-topic FILE --branch {owner} --base BASE")
    return _branch_topic_path(branch) if branch is not None else WORKSPACE / "discussion_topics.md"


def op_topic_read(args):
    """Create a new draft and return the digest of exactly the bytes copied."""
    try:
        target = _topic_path(args.branch)
        with gateway(args.wait):
            data = target.read_bytes() if target.exists() else None
            draft = Path(args.file)
            if draft.resolve() == target.resolve():
                raise ValueError("use a separate draft file")
            draft.parent.mkdir(parents=True, exist_ok=True)
            with draft.open("xb") as out:
                out.write(data or b"")
        return {"ok": True, "file": args.file,
                "base": hashlib.sha256(data).hexdigest() if data is not None else "missing"}
    except (OSError, ValueError) as e:
        return {"ok": False, "errors": [f"topic-read requires a new draft path: {e}"]}


def land_topic(content, *, base, branch=None, strict=False, force=False, wait=DEFAULT_WAIT):
    """One compare-and-write path for both CLIs, including installed copies."""
    import validate_topic_tree as vtt
    try:
        target = _topic_path(branch)
    except ValueError as e:
        return {"success": False, "errors": [str(e)]}
    with gateway(wait) as waited:
        if branch and _current_branch_id() == "main" and target.exists():
            return {"success": False, "errors": ["update a branch topic in its own worktree"]}

        def record(result, landed=None):
            journal_append({
                "op": "branch-topic" if branch else "topic-round", "branch": branch,
                "outcome": "ok" if result["success"] else "rejected",
                "wait_s": round(waited, 3), "base": base,
                "md5_after": hashlib.md5(landed).hexdigest()[:12] if landed is not None else None,
                "archives": result.get("archives", {}),
                "errors": result.get("errors", [])[:3],
            })

        try:
            result = vtt._update_locked(content, target, base=base, branch=branch,
                                        strict=strict, force=force, workspace=WORKSPACE,
                                        on_publish=record)
        except (OSError, ValueError) as e:
            result = {"success": False, "errors": [f"topic write failed: {e}"]}
        if not result["success"]:
            try:
                record(result)
            except OSError as e:
                result["errors"].append(f"journal unavailable: {e}")
        return result


def op_topic_round(args):
    try:
        content = Path(args.file).read_text(encoding="utf-8")
    except (OSError, ValueError) as e:
        return {"success": False, "errors": [str(e)]}
    return land_topic(content, base=args.base, branch=getattr(args, "branch", None),
                      strict=args.strict, force=args.force, wait=args.wait)


# ---------------------------------------------------------------------------
# Operation: board (shared message board, one file per message)
# ---------------------------------------------------------------------------
# A board message is ai_workspace/board/<id>-<slug>.md, where
# <id> = <YYYYMMDD-HHMMSS>-<from>-<seq>. The file starts with a header
# block of `key: value` lines and a blank line; the body is free text.
# The name carries time, writer and sequence, so two sessions never
# write the same file — which is what lets the board travel by merge.

BOARD_KEYS = ("id", "from", "to", "time", "subject", "refs")
BOARD_FILE_RE = re.compile(
    r"^(\d{8}-\d{6})-(main|P[1-9][0-9]*)-(\d{3})(?:-[A-Za-z0-9_-]+)?\.md$")
BOARD_TIME_RE = re.compile(r"^\d{8}-\d{6}$")


def parse_board_message(text: str) -> dict:
    """Split a board message into its header dict and body. Missing keys
    are absent; nothing is validated here."""
    header, body = {}, []
    in_header = True
    for line in text.splitlines():
        if in_header:
            if not line.strip():
                in_header = False
                continue
            m = re.match(r"^([a-z]+):\s?(.*)$", line)
            if m and m.group(1) not in header:
                header[m.group(1)] = m.group(2).strip()
                continue
            in_header = False
        body.append(line)
    return {"header": header, "body": "\n".join(body).strip("\n")}


def board_slug(subject: str) -> str:
    """File-name slug from the subject: ASCII letters and digits only, at
    most 24 characters; `msg` when the subject has none (Chinese subjects)."""
    words = re.findall(r"[A-Za-z0-9]+", subject or "")
    slug = "-".join(words).lower()
    if len(slug) > 24:                      # cut at a word boundary, never mid-word
        slug = "-".join(slug[:24].split("-")[:-1])
    return slug or "msg"


def validate_board_message(text: str, filename: str) -> list:
    """Format rules for one board file. Returns the error list (empty = ok)."""
    errors = []
    msg = parse_board_message(text)
    h = msg["header"]
    m = BOARD_FILE_RE.fullmatch(filename)
    if not m:
        return [f"board file name must be <YYYYMMDD-HHMMSS>-<from>-<nnn>[-<slug>].md (got {filename})"]
    expected_id = f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    for key in BOARD_KEYS:
        if key not in h:
            errors.append(f"board message {filename}: header key '{key}' missing")
    if errors:
        return errors
    if h["id"] != expected_id:
        errors.append(f"board message {filename}: id {h['id']!r} does not match its file name ({expected_id})")
    if h["from"] != m.group(2):
        errors.append(f"board message {filename}: from {h['from']!r} does not match its file name ({m.group(2)})")
    if h["to"] not in ("all", "main") and not BRANCH_RE.match(h["to"]):
        errors.append(f"board message {filename}: to must be a branch number (P2) or all/main (got {h['to']!r})")
    try:
        when = datetime.strptime(h["time"], "%Y-%m-%dT%H:%M:%S")
        if when.strftime("%Y%m%d-%H%M%S") != m.group(1):
            errors.append(f"board message {filename}: time does not match filename")
    except ValueError:
        errors.append(f"board message {filename}: time must be YYYY-MM-DDTHH:MM:SS (got {h['time']!r})")
    if not h["subject"]:
        errors.append(f"board message {filename}: subject is empty")
    if not msg["body"].strip():
        errors.append(f"board message {filename}: body is empty")
    return errors


def list_board(ws: Path = None) -> list:
    """Every board message in this checkout, oldest first. Malformed files
    are listed with `errors` so callers can report them."""
    ws = ws or WORKSPACE
    board = ws / "board"
    out = []
    if not board.is_dir():
        return out
    for p in sorted(board.glob("*.md")):
        if not BOARD_FILE_RE.match(p.name):            # README.md and other non-messages
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        msg = parse_board_message(text)
        h = msg["header"]
        out.append({"file": p.name, "id": h.get("id", p.stem), "from": h.get("from", "?"),
                    "to": h.get("to", "?"), "time": h.get("time", ""), "subject": h.get("subject", ""),
                    "refs": [r.strip() for r in h.get("refs", "").split(",") if r.strip()],
                    "body": msg["body"], "errors": validate_board_message(text, p.name)})
    out.sort(key=lambda m: (m["id"] or "", ))
    return out


def find_board_message(message_id: str, ws: Path = None):
    """The board message with this id, by header id (the slug is not part
    of the id). None when no message carries it."""
    for m in list_board(ws):
        if m["id"] == message_id:
            return m
    return None


def _current_branch_id(workspace=None) -> str:
    """A CAT worktree must never silently fall back to main on a Git error."""
    host = (workspace or WORKSPACE).parent.parent
    managed = host.parent.name == "worktrees" and host.parent.parent.name == ".cat"
    here = Path.cwd()
    for ancestor in (here, *here.parents):
        if ancestor.parent.name == "worktrees" and ancestor.parent.parent.name == ".cat":
            if ancestor != host:
                raise ValueError("wrong checkout: use this worktree's own scripts and unset CAT overrides")
            break
    if not managed and not (host / ".git").is_file():
        return "main"
    result = subprocess.run(["git", "symbolic-ref", "--quiet", "--short", "HEAD"],
                            cwd=host, capture_output=True, text=True)
    name = result.stdout.strip()
    if managed and (result.returncode or name != "cat/" + host.name):
        raise ValueError("wrong branch or detached HEAD in a CAT worktree")
    match = re.fullmatch(r"cat/(P[1-9][0-9]*)-.+", name)
    if managed and not match:
        raise ValueError("unrecognised CAT worktree")
    return match.group(1) if match else "main"


def create_summary(branch, body):
    """Publish a final handoff once. Existing summaries need explicit review."""
    if branch == "main" or branch != _current_branch_id():
        raise ValueError("a summary belongs to the current CAT branch")
    path = _branch_topic_path(branch).with_name("summary.md")
    data = f"# {branch}\n\n{body.strip()}\n".encode()
    with gateway(DEFAULT_WAIT):
        with path.open("xb") as stream:
            stream.write(data)
        journal_append({"op": "branch-summary", "branch": branch,
                        "target": str(path.relative_to(WORKSPACE))})
    return hashlib.sha256(data).hexdigest()


def _read_body(args) -> str:
    """Message body from --body-file (or `-` for stdin); empty when absent."""
    f = getattr(args, "body_file", None)
    if not f:
        return ""
    if f == "-":
        return sys.stdin.read().strip("\n")
    path = Path(f)
    if not path.is_file():
        raise FileNotFoundError(f"body file not found: {f}")
    return path.read_text(encoding="utf-8").strip("\n")


def _render_board_message(mid, sender, to, when, subject, refs, body) -> str:
    lines = [f"id: {mid}", f"from: {sender}", f"to: {to}", f"time: {when}",
             f"subject: {subject}", "refs: " + (", ".join(refs) if refs else ""), ""]
    return "\n".join(lines) + "\n" + body + "\n"


def _write_board_message(args, sender, to, subject, refs, body=None) -> dict:
    """Land one board file inside the gateway lock. The sequence number is
    allocated under the lock, so two writers in one checkout never take
    the same name. `body` is read here, once: stdin can be read only once."""
    try:
        body = body if body is not None else _read_body(args)
    except FileNotFoundError as e:
        return {"ok": False, "errors": [str(e)]}
    if not subject or not subject.strip():
        return {"ok": False, "errors": ["--subject must be non-empty"]}
    subject = " ".join(subject.split())
    if "\n" in subject:
        return {"ok": False, "errors": ["--subject must be a single line"]}
    if not body:
        return {"ok": False, "errors": ["the message body is empty: pass --body-file (or `-` for stdin)"]}
    if to not in ("all", "main") and not BRANCH_RE.match(to or ""):
        return {"ok": False, "errors": [f"--to must be a branch number (P2), main or all (got {to!r})"]}
    subject = subject.replace("\\", "")

    board = WORKSPACE / "board"
    if board.resolve() != board:
        return {"ok": False, "errors": ["refusing a linked board path"]}
    with gateway(args.wait) as waited:
        board.mkdir(parents=True, exist_ok=True)
        now = datetime.now()
        stamp = now.strftime("%Y%m%d-%H%M%S")
        seq = 1
        while any(board.glob(f"{stamp}-{sender}-{seq:03d}-*.md")) or \
                (board / f"{stamp}-{sender}-{seq:03d}.md").exists():
            seq += 1
        mid = f"{stamp}-{sender}-{seq:03d}"
        content = _render_board_message(mid, sender, to, now.isoformat(timespec="seconds"),
                                        subject, refs, body)
        name = f"{mid}-{board_slug(subject)}.md"
        errors = validate_board_message(content, name)
        if errors:
            return {"ok": False, "errors": errors}
        atomic_replace(board / name, content)
        journal_append({"op": "board-post", "target": f"board/{name}",
                        "wait_s": round(waited, 3), "md5_after": _md5(content)})
    return {"ok": True, "message": f"posted board/{name}", "id": mid,
            "file": f"board/{name}", "body": body}


def op_board_post(args) -> dict:
    to = (args.to or "").strip()
    return _write_board_message(args, _current_branch_id(), to, args.subject, [])


def op_board_reply(args) -> dict:
    orig = find_board_message(args.id)
    if orig is None:
        return {"ok": False, "errors": [
            f"board message not found: {args.id}",
            "hint: cat_parallel.py board unread --all lists every message id"]}
    to = args.to or orig["from"]
    subject = args.subject or f"Re: {orig['subject']}".replace("\\", "")
    return _write_board_message(args, _current_branch_id(), to, subject, [orig["id"]])


# ---------------------------------------------------------------------------
# Operation: plan-status
# ---------------------------------------------------------------------------

PLAN_STATES = {"todo", "in-progress", "done", "blocked"}
MARKER_RE = re.compile(r"^\s*-\s*\[([ xX~/!])\]\s*(.*)$")


def op_plan_status(args) -> dict:
    plan_id = args.plan_id
    marker = args.marker
    state = args.state
    if state not in PLAN_STATES and state != "clear":
        return {"ok": False, "errors": [
            f"state must be one of {sorted(PLAN_STATES)} or 'clear'"]}

    plan_path = None
    for cand in (WORKSPACE / "plans" / f"{plan_id}.md",
                 WORKSPACE / "plans" / plan_id,
                 WORKSPACE / "plans" / f"{plan_id.upper()}.md"):
        if cand.is_file():
            plan_path = cand
            break
    if plan_path is None:
        plans = sorted(p.stem for p in (WORKSPACE / "plans").glob("*.md")) \
            if (WORKSPACE / "plans").is_dir() else []
        return {"ok": False, "errors": [
            f"plan not found: {plan_id}", f"available: {', '.join(plans) or '(none)'}"]}

    target_char = {"todo": " ", "in-progress": "~", "done": "x",
                   "blocked": "!"}.get(state, None)

    lines = plan_path.read_text(encoding="utf-8").splitlines(keepends=True)
    hits, out = 0, []
    for ln in lines:
        m = MARKER_RE.match(ln.rstrip("\n"))
        if m and marker in m.group(2):
            hits += 1
            rest = m.group(2)
            if state == "clear":
                out.append(ln)
                continue
            new = re.sub(r"^\s*-\s*\[[ xX~/!]\]", f"- [{target_char}]", ln.rstrip("\n"))
            out.append(new + ("\n" if ln.endswith("\n") else ""))
        else:
            out.append(ln)

    if hits == 0:
        return {"ok": False, "errors": [
            f"no checklist line contains marker {marker!r} in {plan_path.name}"]}

    new_text = "".join(out)
    with gateway(args.wait) as waited:
        if plan_path.read_text(encoding="utf-8") != "".join(lines):
            return {"ok": False, "errors": ["plan changed since it was read, retry this step"]}
        atomic_replace(plan_path, new_text)
        journal_append({
            "op": "plan-status", "target": f"plans/{plan_path.name}",
            "marker": marker, "state": state, "hits": hits,
            "wait_s": round(waited, 3), "md5_after": _md5(new_text),
        })
    return {"ok": True, "message": f"{plan_path.name}: {hits} line(s) -> [{state}]"}


# ---------------------------------------------------------------------------
# Operation: index-rebuild
# ---------------------------------------------------------------------------

def op_index_rebuild(args) -> dict:
    plans_dir = WORKSPACE / "plans"
    if not plans_dir.is_dir():
        return {"ok": False, "errors": ["no plans/ directory"]}

    from update_plan_status import render_index
    target = plans_dir / "INDEX.md"
    with gateway(args.wait) as waited:
        content, count = render_index(plans_dir)
        if not target.exists() or target.read_text(encoding="utf-8") != content:
            atomic_replace(target, content)
        journal_append({"op": "index-rebuild", "target": "plans/INDEX.md",
                        "rows": count, "wait_s": round(waited, 3),
                        "md5_after": _md5(content)})
    return {"ok": True, "message": f"INDEX.md rebuilt ({count} plans)"}


# ---------------------------------------------------------------------------
# Read-only helpers: journal --tail, lock-wait-report
# ---------------------------------------------------------------------------

def op_journal(args) -> dict:
    JOURNAL_DIR.mkdir(parents=True, exist_ok=True)
    files = sorted(JOURNAL_DIR.glob("journal-*.jsonl"))
    if not files:
        return {"ok": True, "entries": [], "message": "journal empty"}
    entries = []
    for f in files[-2:]:
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return {"ok": True, "entries": entries[-args.tail:]}


def op_lock_report(args) -> dict:
    files = sorted(JOURNAL_DIR.glob("journal-*.jsonl")) if JOURNAL_DIR.is_dir() else []
    waits, ops, slow = [], 0, []
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "wait_s" in e:
                waits.append(e["wait_s"])
                ops += 1
                if e["wait_s"] >= 1.0:
                    slow.append({"ts": e.get("ts"), "op": e.get("op"),
                                 "wait_s": e["wait_s"]})
    return {
        "ok": True, "ops_with_wait": ops,
        "avg_wait_ms": round(1000 * sum(waits) / len(waits), 1) if waits else 0,
        "max_wait_s": max(waits) if waits else 0,
        "slow_writes_ge_1s": slow[-10:],
        "hint": "if avg wait stays <50ms, the global lock is fine; "
                "split per-target locks only if data says otherwise",
    }


# ---------------------------------------------------------------------------
# Operation: memory (3.0.0) — one checked transaction, for cat_memory.py
# ---------------------------------------------------------------------------

MEMORY_ZONES = ("memory", "temp/memory-index")


def _memory_target(rel) -> Path:
    """Resolve a memory-zone path or name why it is refused. Nothing outside
    memory/ and its index directory can be reached through this operation."""
    if not isinstance(rel, str) or not rel or "\\" in rel:
        raise ValueError(f"bad rel: {rel!r}")
    parts = rel.split("/")
    if PurePosixPath(rel).is_absolute() or any(p in ("", ".", "..") for p in parts):
        raise ValueError(f"rel must stay inside ai_workspace/: {rel!r}")
    ws = WORKSPACE.resolve()
    target = (ws / rel).resolve()
    inside = any(ws / z in target.parents for z in MEMORY_ZONES)
    if not inside or ws not in target.parents:
        raise ValueError(f"rel is outside memory/ and temp/memory-index/: {rel!r}")
    if target.exists() and not target.is_file():
        raise ValueError(f"not a file: {rel!r}")
    return target


def _full_md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def _memory_bases(label, creates, replaces, originals):
    """Certify only known transitions, from locked bytes, never caller digests."""
    import cat_memory as cm

    def record(item, text):
        return cm.Memory(item[1], item[0], *cm.parse_frontmatter(text))

    bases = {}
    new = None
    if len(creates) == 1 and label in ("new", "promote", "supersede"):
        new = record(creates[0], creates[0][2])
        if not new.active:
            return {}
        bases[new.rel] = "missing"
        if label != "supersede":
            return bases if not replaces and not new.fields.get("supersedes") else {}
    elif label != "promote-fill" or creates:
        return {}
    if len(replaces) != 1:
        return {}
    rel, target, content, _ = replaces[0]
    raw = originals[target]
    text = raw.decode("utf-8")
    old = record(replaces[0], text)
    if not old.active:
        return {}
    if new is not None:  # successor creation and retirement in one transaction
        if new.fields.get("supersedes") != old.id or content != cm._retire(text, new.id):
            return {}
    else:
        filled = record(replaces[0], content)
        if (not old.body.lstrip().startswith(cm.TODO_MARK) or not filled.body.strip()
                or filled.fields != old.fields or content != cm.compose(old.fields, filled.body)):
            return {}
    bases[rel] = hashlib.sha256(raw).hexdigest()
    return bases


def op_memory(payload: dict, wait: float) -> dict:
    """Land a memory transaction: `creates` (must not exist) and `replaces`
    (the file must still hold the text whose md5 the caller read) in ONE
    take under the gateway lock. With `rebuild_index` the memory index is
    derived here, from the post-write state, and landed in the same take. Every item is checked before anything is
    written, so a rejected transaction changes nothing — two sessions on one
    checkout cannot both supersede the same memory."""
    errors = []
    if not isinstance(payload, dict):
        return {"ok": False, "errors": ["memory payload must be a JSON object"]}
    label = payload.get("label") if isinstance(payload.get("label"), str) else "memory"
    creates, replaces = [], []
    for item in payload.get("creates") or []:
        try:
            if not isinstance(item, dict):
                raise ValueError("item must be an object")
            target = _memory_target(item["rel"])
            content = item["content"]
            if not isinstance(content, str):
                raise ValueError("content must be a string")
            if target.exists():
                raise ValueError(f"already exists: {item['rel']}")
            creates.append((item["rel"], target, content))
        except (KeyError, TypeError, ValueError) as e:
            errors.append(f"create: {e}")
    for item in payload.get("replaces") or []:
        try:
            if not isinstance(item, dict):
                raise ValueError("item must be an object")
            target = _memory_target(item["rel"])
            content = item["content"]
            if not isinstance(content, str):
                raise ValueError("content must be a string")
            if not target.is_file():
                raise ValueError(f"no such file: {item['rel']}")
            digest = _full_md5(target.read_text(encoding="utf-8"))
            if digest != item["expect_md5"]:
                raise ValueError(f"{item['rel']} changed since it was read — read it again")
            replaces.append((item["rel"], target, content, item["expect_md5"]))
        except (KeyError, TypeError, ValueError) as e:
            errors.append(f"replace: {e}")
    seen = [rel for rel, *_ in creates + replaces]
    if len(set(seen)) != len(seen):
        errors.append("a file is listed twice")
    if errors:
        journal_append({"op": "memory", "label": label, "outcome": "rejected",
                        "errors": errors[:5]})
        return {"ok": False, "errors": errors}

    def clash() -> list:
        out = [f"create: already exists: {rel}" for rel, target, _c in creates if target.exists()]
        out += [f"replace: {rel} changed since it was read — read it again"
                for rel, target, _c, digest in replaces
                if not target.is_file() or _full_md5(target.read_text(encoding="utf-8")) != digest]
        return out

    index = {}
    with gateway(wait) as waited:
        late = clash()                      # re-check under the lock
        if late:
            journal_append({"op": "memory", "label": label, "outcome": "rejected",
                            "errors": late[:5], "wait_s": round(waited, 3)})
            return {"ok": False, "errors": late}
        # Capture the actual preimages before adding derived index files.
        originals = {target: target.read_bytes() for _, target, *_ in replaces}
        bases = _memory_bases(label, creates, replaces, originals)
        # The index is derived HERE, under the lock and before anything lands,
        # from what is on disk plus the memory files of this transaction, and
        # lands in the same take. A memory write and its index therefore stand
        # or fall together, and an index computed from an older state cannot
        # overwrite a newer one. Index files the current state no longer
        # needs (a class file left over from above the cap) are removed.
        stale_index = []
        if payload.get("rebuild_index"):
            try:
                import cat_memory as cm                      # this checkout's _scripts/
                pending = {rel: content for rel, _target, content in creates}
                pending.update({rel: content for rel, _target, content, _digest in replaces})
                index = cm.build_index_files(WORKSPACE, pending)
                for rel, content in index.items():
                    target = _memory_target(rel)
                    if target.is_file() and target.read_text(encoding="utf-8") == content:
                        continue                               # already current
                    if target.is_file():
                        replaces.append((rel, target, content, _full_md5(target.read_text(encoding="utf-8"))))
                    else:
                        creates.append((rel, target, content))
                for old in (WORKSPACE / "temp" / "memory-index").glob("INDEX-*.md"):
                    if old.is_file() and old.relative_to(WORKSPACE).as_posix() not in index:
                        stale_index.append(old)
            except Exception as e:
                journal_append({"op": "memory", "label": label, "outcome": "rejected",
                                "errors": [f"index: {e}"], "wait_s": round(waited, 3)})
                return {"ok": False, "errors": [f"index could not be derived, nothing written: {e}"]}
        landed_creates, landed_replaces = [], []
        try:
            for _rel, target, content in creates:
                target.parent.mkdir(parents=True, exist_ok=True)
                landed_creates.append(target)
                atomic_replace(target, content)
            for _rel, target, content, _digest in replaces:
                if target in originals and target.read_bytes() != originals[target]:
                    raise OSError(f"{_rel} changed before replacement")
                landed_replaces.append((target, target.read_text(encoding="utf-8")))
                atomic_replace(target, content)
        except OSError as e:
            # a supersede is two writes: if the second fails, the first is taken back,
            # so no "new memory exists, old one still current" is left behind
            taken_back = []
            for target, old in reversed(landed_replaces):
                try:
                    atomic_replace(target, old)
                    taken_back.append(target.name)
                except OSError:
                    pass
            for target in reversed(landed_creates):
                try:
                    target.unlink()
                    taken_back.append(target.name)
                except OSError:
                    pass
            journal_append({"op": "memory", "label": label, "outcome": "rolled-back",
                            "error": str(e), "restored": taken_back, "wait_s": round(waited, 3)})
            return {"ok": False, "errors": [f"write failed, this transaction was taken back "
                                            f"({len(taken_back)} file(s) restored): {e}"]}
        for old in stale_index:
            try:
                old.unlink()
            except OSError:
                pass
        # Only named, byte-identical writes can later be claimed at closing.
        receipts = {rel: hashlib.sha256(content.encode()).hexdigest()
                    for rel, _, content, *_rest in creates + replaces if rel.startswith("memory/")}
        verified = all(target.read_bytes() == content.encode()
                       for rel, target, content, *_ in creates + replaces if rel in receipts)
        journal_append({"op": "memory", "label": label, "outcome": "ok" if verified else "unverified",
                        "receipts": receipts, "bases": bases if verified else {},
                        "creates": [c[0] for c in creates],
                        "replaces": [r[0] for r in replaces],
                        "wait_s": round(waited, 3)})
        if not verified:
            return {"ok": False, "errors": ["memory changed after writing. Inspect files before retrying."]}
    return {"ok": True, "label": label,
            "index": {rel: content.count("\n") for rel, content in index.items()},
            "message": f"{len(creates)} created, {len(replaces)} replaced (index included)"}


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> int:
    p = argparse.ArgumentParser(
        description="Single write gateway to shared ai_workspace state",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--wait", type=float, default=DEFAULT_WAIT,
                   help=f"max seconds to wait for the gateway lock (default {DEFAULT_WAIT})")
    sub = p.add_subparsers(dest="op", required=True)

    sp = sub.add_parser("notes", help="append a line to ai_workspace/notes/FILE")
    sp.add_argument("--base", help="require this note digest before appending")
    sp.add_argument("--append", dest="msg", required=True, metavar="MSG")
    sp.add_argument("file", metavar="FILE")
    sp.add_argument("--branch", help="a parallel branch number (P2): write branches/<Pn>/notes/FILE")

    sp = sub.add_parser("topic-read", help="copy current topic tree to a NEW draft and print its base")
    sp.add_argument("file", metavar="DRAFT")
    sp.add_argument("--branch", metavar="Pn")

    sp = sub.add_parser("topic-round", help="replace topic tree (validated)")
    sp.add_argument("file", metavar="FILE")
    sp.add_argument("--base", help="base from topic-read, required even with --force")
    sp.add_argument("--force", action="store_true")
    sp.add_argument("--strict", action="store_true")

    sp = sub.add_parser("plan-status", help="set plan checklist states")
    sp.add_argument("plan_id", metavar="PLAN-ID")
    sp.add_argument("marker", metavar="MARKER")
    sp.add_argument("state", metavar="STATE",
                    help="todo|in-progress|done|blocked|clear")

    sub.add_parser("index-rebuild", help="rebuild plans/INDEX.md")

    sp = sub.add_parser("branch-topic", help="replace a branch topic file (validated, R1-R7)")
    sp.add_argument("file", metavar="FILE")
    sp.add_argument("--branch", required=True, metavar="Pn",
                    help="the branch number (P2)")
    sp.add_argument("--base", help="base from topic-read, required even with --force")
    sp.add_argument("--force", action="store_true")
    sp.add_argument("--strict", action="store_true")

    sp = sub.add_parser("board-post", help="post a message to the shared board")
    sp.add_argument("--to", required=True, metavar="Pn|main|all")
    sp.add_argument("--subject", required=True)
    sp.add_argument("--body-file", metavar="FILE", help="message body (`-` for stdin)")

    sp = sub.add_parser("board-reply", help="reply to a board message")
    sp.add_argument("id", metavar="ID", help="id of the message replied to")
    sp.add_argument("--to", help="default: the writer of the message replied to")
    sp.add_argument("--subject", help="default: Re: <original subject>")
    sp.add_argument("--body-file", metavar="FILE", help="message body (`-` for stdin)")

    sp = sub.add_parser("journal", help="read the write journal")
    sp.add_argument("--tail", type=int, default=10)

    sub.add_parser("lock-wait-report", help="lock wait statistics")

    sub.add_parser("memory", help="memory transaction (JSON on stdin; used by cat_memory.py)")

    args = p.parse_args()

    try:
        if args.op in ("index-rebuild", "plan-status") and _current_branch_id() != "main":
            raise ValueError("shared plans are main session only: ask on the board")
        if args.op == "notes":
            result = op_notes_append(args)
        elif args.op == "topic-read":
            result = op_topic_read(args)
        elif args.op in ("topic-round", "branch-topic"):
            result = op_topic_round(args)
        elif args.op == "plan-status":
            result = op_plan_status(args)
        elif args.op == "index-rebuild":
            result = op_index_rebuild(args)
        elif args.op == "board-post":
            result = op_board_post(args)
        elif args.op == "board-reply":
            result = op_board_reply(args)
        elif args.op == "journal":
            result = op_journal(args)
        elif args.op == "lock-wait-report":
            result = op_lock_report(args)
        elif args.op == "memory":
            try:
                result = op_memory(json.load(sys.stdin), args.wait)
            except json.JSONDecodeError as e:
                result = {"ok": False, "errors": [f"memory: stdin is not JSON: {e}"]}
        else:  # pragma: no cover
            result = {"ok": False, "errors": [f"unknown op {args.op}"]}
    except ValueError as e:
        print(json.dumps({"ok": False, "errors": [str(e)]}, ensure_ascii=False))
        return 1
    except GatewayLockTimeout as e:
        print(json.dumps({"ok": False, "errors": [str(e)]}, ensure_ascii=False))
        return 3

    print(json.dumps(result, ensure_ascii=False, indent=2,
                     default=str))
    ok = result.get("ok", result.get("success", False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
