"""Check the exact Git tree proposed by a CAT session, before fast-forward.

The host owns business paths. CAT state is closed by default. Paths are
repository-relative and a rename always contributes both endpoints.
"""
from collections import Counter
from datetime import datetime
from pathlib import Path
import os
import re
import subprocess

import cat_memory as cm
import cat_write as cw
import validate_topic_tree as vtt


def _blobs(root, commit, *paths):
    """Read regular files at one revision, independent of disk and the index."""
    listing = subprocess.run(
        ["git", "--literal-pathspecs", "ls-tree", "-rz", commit, "--", *paths],
        cwd=root, capture_output=True, check=True).stdout
    files = {}
    for item in listing.split(b"\0")[:-1]:
        meta, name = item.split(b"\t", 1)
        mode, _, oid = meta.split()
        if mode in (b"100644", b"100755"):
            files[os.fsdecode(name)] = oid
    if not files:
        return {}
    data = subprocess.run(["git", "cat-file", "--batch"], cwd=root, capture_output=True,
                          input=b"".join(oid + b"\n" for oid in files.values()), check=True).stdout
    pos, contents = 0, {}
    for path, oid in files.items():
        end = data.index(b"\n", pos)
        actual, kind, size = data[pos:end].split()
        pos = end + 1
        if actual != oid or kind != b"blob" or data[pos + int(size):pos + int(size) + 1] != b"\n":
            raise ValueError(f"cannot read candidate blob: {path}")
        contents[path] = data[pos:pos + int(size)]
        pos += int(size) + 1
    return contents


def _text(data, path):
    try:
        return data[path].decode("utf-8")
    except (KeyError, UnicodeDecodeError) as exc:
        raise ValueError(f"{path}: expected a regular UTF-8 file") from exc


def _board(root, tip, prefix, additions, bid):
    messages = {}
    errors = []
    files = _blobs(root, tip, prefix.rstrip("/"))
    errors.extend(f"{p}: missing board message" for p in additions - files.keys())
    for path, blob in files.items():
        name = path[len(prefix):]
        if path not in additions and not cw.BOARD_FILE_RE.fullmatch(name):
            continue
        try:
            text = blob.decode("utf-8")
        except UnicodeDecodeError:
            if path in additions:
                errors.append(f"{path}: unreadable board message")
            continue
        problems = cw.validate_board_message(text, name)
        header = cw.parse_board_message(text)["header"]
        if path in additions:
            if header.get("from") != bid:
                problems.append(f"board message must be from {bid}")
            errors.extend(f"{path}: {e}" for e in problems)
        if not problems:
            messages[path] = header
    counts = Counter(h["id"] for h in messages.values())
    for path in additions:
        if path not in messages:
            continue
        h = messages[path]
        if counts[h["id"]] != 1:
            errors.append(f"{path}: duplicate board message id")
        for ref in h["refs"].split(",") if h["refs"] else []:
            if ref.strip() == h["id"] or counts[ref.strip()] != 1:
                errors.append(f"{path}: invalid board reference {ref!r}")
    return errors


def _memory(root, base, tip, prefix, changed):
    """Validate the integrated records, never the checkout's generated index."""
    errors, records = [], {}
    modified = [p for p, status in changed.items() if status == "M"]
    previous = _blobs(root, base, *modified) if modified else {}
    files = _blobs(root, tip, prefix.rstrip("/"))
    errors.extend(f"{p}: missing memory" for p in changed.keys() - files.keys())
    errors.extend(f"{p}: missing original memory" for p in set(modified) - previous.keys())
    for path, blob in files.items():
        rel = path[len(prefix):]
        folder, _, name = rel.partition("/")
        if folder not in cm.TYPE_DIRS.values() or not cm.FILE_RE.fullmatch(name):
            if path in changed:
                errors.append(f"{path}: expected memory/<class>/<stamp>-<slug>.md")
            continue
        try:
            text = blob.decode("utf-8")
        except UnicodeDecodeError:
            errors.append(f"{path}: unreadable memory")
            continue
        fields, body, problems = cm.parse_frontmatter(text)
        rec = cm.Memory(Path(path), rel, fields, body, problems)
        errors.extend(f"{path}: {issue}" for issue in rec.problems_all())
        sources = fields.get("sources")
        if (cm.TYPE_DIRS.get(rec.type) != folder or not rec.title.strip() or not body.strip()
                or rec.status not in ("active", "superseded") or not cm.ID_RE.fullmatch(rec.id)
                or not cm.parse_date(fields.get("date"))
                or not isinstance(sources, list) or not all(isinstance(s, str) and s.strip() for s in sources)):
            errors.append(f"{path}: invalid memory type, title, body, status, ID, date or sources")
        try:
            datetime.strptime(rec.stamp, "%Y%m%d-%H%M%S")
        except ValueError:
            errors.append(f"{path}: invalid memory timestamp")
        if "topic" in fields and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", rec.topic):
            errors.append(f"{path}: invalid memory topic")
        if "stale_after" in fields and not cm.parse_date(fields["stale_after"]):
            errors.append(f"{path}: invalid stale_after")
        if rec.id in records:
            errors.append(f"{path}: duplicate memory id {rec.id} ({records[rec.id].path})")
        records[rec.id] = rec
        if path in previous:
            old = _text(previous, path)
            before, old_body, bad = cm.parse_frontmatter(old)
            # A tree diff can span both promote-fill and supersede. Replay
            # those exact gateway writes using only the original metadata.
            original = cm.Memory(Path(path), rel, before, old_body, bad)
            candidates = []
            if original.active:
                if old_body.lstrip().startswith(cm.TODO_MARK):
                    filled = cm.compose(before, body)
                    if cm.parse_frontmatter(filled)[0] == before:
                        candidates.append(filled)
                if rec.status == "superseded":
                    candidates = [cm._retire(source, fields.get("superseded_by"))
                                  for source in [old, *candidates]]
            if text not in candidates:
                errors.append(f"{path}: use cat_memory.py supersede or fill a promoted memory")

    for mid, rec in records.items():
        by, prev = rec.fields.get("superseded_by"), rec.fields.get("supersedes")
        if str(rec.path) in previous and rec.status == "superseded":
            successor = records.get(by) if isinstance(by, str) else None
            if not successor or successor.fields.get("supersedes") != mid:
                errors.append(f"{rec.path}: unpaired retirement")
        if prev is not None:
            old = records.get(prev) if isinstance(prev, str) else None
            if not old or old.status != "superseded" or old.fields.get("superseded_by") != mid:
                errors.append(f"{rec.path}: unpaired supersedes {prev!r}")
        if rec.status == "active" and by is not None:
            errors.append(f"{rec.path}: active memory has superseded_by")
        # A manually reconciled losing proposal may name the winner without
        # the winner pointing back. Every retirement must still reach a live ID.
        seen = set()
        cur = rec
        while cur and cur.status == "superseded":
            if cur.id in seen:
                errors.append(f"{rec.path}: cyclic memory succession")
                break
            seen.add(cur.id)
            target = cur.fields.get("superseded_by")
            cur = records.get(target) if isinstance(target, str) else None
            if not cur:
                errors.append(f"{rec.path}: missing memory successor {target!r}")
    return errors


def validate(ctx, base, tip, changes, protected, shared_zone, runtime):
    cat = ctx.cat.name
    ws = f"{cat}/ai_workspace/"
    own = f"{ws}branches/{ctx.bid}/"
    board, memory = ws + "board/", ws + "memory/"
    errors, additions, memories = [], set(), {}
    for status, path, mode in changes:
        top = path.partition("/")[0].casefold()
        if top in protected:
            errors.append(f"{path}: protected host rule or installation layer")
        elif top != cat.casefold():
            continue  # host business code, including deletions
        elif path == ws + "discussion_topics.md":
            errors.append(f"{path}: main session only — ask on the board")
        elif path == ws + "branches/INDEX.md":
            errors.append(f"{path}: protected registry")
        elif shared_zone(path, cat):
            errors.append(f"{path}: shared memory zone — 主线原件只读，请在 {own} 下另存为新文件")
        elif status != "D" and mode not in ("100644", "100755"):
            errors.append(f"{path}: expected a regular file")
        elif path.startswith(own):
            if status != "D" and (runtime(path, cat) or path.endswith((".bak", ".log", ".pyc"))):
                errors.append(f"{path}: runtime file")
        elif path.startswith(ws + "branches/"):
            errors.append(f"{path}: another branch's directory")
        elif path.startswith(board) and status == "A":
            additions.add(path)
        elif path.startswith(memory) and status in ("A", "M"):
            memories[path] = status
        else:
            errors.append(f"{path}: protected CAT path (board is append-only, memories cannot be deleted)")
    if additions:
        errors.extend(_board(ctx.host, tip, board, additions, ctx.bid))
    if memories:
        errors.extend(_memory(ctx.host, base, tip, memory, memories))
    topic, summary = own + "topic.md", own + "summary.md"
    files = _blobs(ctx.host, tip, topic, summary)
    if topic not in files:
        errors.append(f"{topic}: branch topic file missing")
    else:
        old = _text(_blobs(ctx.host, base, topic), topic)
        new = _text(files, topic)
        errors.extend(f"{topic}: {e}" for e in vtt.validate_content(old, new, branch=ctx.bid)["errors"])
        if vtt._rounds(old) - vtt._rounds(new) or vtt._archive_links(old) - vtt._archive_links(new):
            errors.append(f"{topic}: missing historical rounds or archive links")
    if summary in files and not has_summary(_text(files, summary)):
        errors.append(f"{summary}: write a summary with a body")
    return errors


def has_summary(text):
    return any(line.strip() and not line.lstrip().startswith("#") for line in text.splitlines())
