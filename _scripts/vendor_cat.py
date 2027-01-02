"""Export a pinned product commit into a Git host. Never stage host files."""
import argparse
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile

from _install_utils import _validate_destination

SOURCE = Path(__file__).resolve().parents[1]
NAME = "cursor-agent-team"


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def snapshot(rev):
    if not re.fullmatch(r"[0-9a-f]{40}", rev):
        raise ValueError("expected a full product commit ID")
    if git(SOURCE, "rev-parse", "--verify", rev + "^{commit}").decode().strip() != rev:
        raise ValueError("use the peeled product commit, not the tag object")
    data = io.BytesIO(git(SOURCE, "archive", "--format=tar", rev))
    files = {}
    with tarfile.open(fileobj=data) as archive:
        for item in archive:
            if item.isdir():
                continue
            parts = Path(item.name).parts
            if (not item.isfile() or ".." in parts or ".git" in parts
                    or Path(item.name).is_absolute() or "\\" in item.name):
                raise ValueError(f"unsafe product entry: {item.name}")
            if parts[0] in (".trae", "experiments", "paper_v2", "paper"):
                continue
            files[item.name] = (archive.extractfile(item).read(), item.mode & 0o755)
    if not {"VERSION", "install.py", "ai_workspace_config.json"} <= files.keys():
        raise ValueError("expected a product repository root")
    # Never import another project's history, even from a locally amended tag.
    seeds = json.loads(files["ai_workspace_config.json"][0]).get("files", {})
    for name in list(files):
        if name.startswith("ai_workspace/"):
            rel = name.removeprefix("ai_workspace/")
            if rel in ("inspiration_capital/scripts/__init__.py", "inspiration_capital/scripts/create_card.py",
                       "inspiration_capital/scripts/draw_cards.py"):
                continue
            if rel not in seeds:
                del files[name]
            else:
                files[name] = (seeds[rel].encode("utf-8"), 0o644)
    return files


def export(host, rev, previous=None):
    host = host.resolve()
    dest = host / NAME
    pin = dest / ".cat-revision"
    _validate_destination(pin, host)
    if Path(os.fsdecode(git(host, "rev-parse", "--show-toplevel").rstrip())).resolve() != host:
        raise ValueError("run from the host Git root")
    if (SOURCE.is_relative_to(host) or host.is_relative_to(SOURCE)
            or os.path.lexists(dest / ".git")
            or git(host, "ls-files", "-s", "--", NAME).startswith(b"160000 ")):
        raise ValueError("use a separate product clone and a plain directory host")
    if (host / ".gitmodules").is_file():
        from cat_doctor import check_layout
        if check_layout(host)["issues"]:
            raise ValueError("resolve the CAT submodule registration before importing a plain directory")
    existing = dest.exists()
    if pin.exists():
        recorded = pin.read_text().strip()
        if previous is not None and previous != recorded:
            raise ValueError("previous revision disagrees with .cat-revision")
        previous = recorded
    if existing and previous is None:
        raise ValueError("existing directory: supply --previous OLD_COMMIT after reviewing its origin")
    old = snapshot(previous) if previous is not None else {}
    new = snapshot(rev)
    if git(host, "diff", "--cached", "--name-only", "--", NAME):
        raise ValueError("resolve staged CAT changes before exporting")
    if existing:
        _validate_destination(pin, host)
        if not dest.is_dir():
            raise ValueError("product directory changed during import")
        write_product(dest, rev, old, new)
    else:
        # Same filesystem as the final name. An interruption cannot expose
        # a half-installed product or leave an unpinned directory at NAME.
        with tempfile.TemporaryDirectory(prefix=".cat-import-", dir=host) as tmp:
            staged = Path(tmp) / NAME
            write_product(staged, rev, old, new)
            if os.path.lexists(dest):
                raise ValueError(f"destination appeared during import: {dest}")
            staged.rename(dest)
    print(f"Plain directory: {dest}, product {rev}. Run install.py for each host layer. Nothing staged.")


def write_product(dest, rev, old, new):
    pin = dest / ".cat-revision"
    changes = {}
    for name, (data, mode) in new.items():
        path = dest / name
        _validate_destination(path, dest.parent)
        if path.exists():
            if not path.is_file():
                raise ValueError(f"file collision: {path}")
            if name.startswith(("ai_workspace/", "config/")) or name == ".gitignore":
                continue
            current = path.read_bytes()
            if current == data:
                continue
            if name not in old or current != old[name][0]:
                raise ValueError(f"local edit or unowned file: {path}. Reconcile before upgrading.")
        changes[path] = (data, mode)
    for name in sorted(old.keys() - new.keys()):
        if (dest / name).exists():
            print(f"Review obsolete file (kept): {name}")
    changes[pin] = ((rev + "\n").encode(), 0o644)
    for path, (data, mode) in changes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp.write(data)
        os.chmod(tmp.name, mode)
        os.replace(tmp.name, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit", help="full SHA of the selected release")
    parser.add_argument("--previous", help="old SHA for a legacy unpinned directory")
    args = parser.parse_args()
    try:
        export(Path.cwd(), args.commit, args.previous)
    except (OSError, ValueError, subprocess.CalledProcessError, tarfile.TarError) as error:
        parser.exit(1, f"Cannot export CAT: {error}\n")
