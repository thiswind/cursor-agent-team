#!/usr/bin/env python3
"""
commit_workspace.py — CAT closing-protocol helper for ai_workspace state files.

Honor effective Git exclusions, including host rules. Refuse ignored new
files explicitly. An existing tracked file remains tracked under Git rules.

The caller names whole files. Refuse staged targets, build an isolated Git
index from HEAD, and publish only that tree. A dry run leaves the real index
alone. Paths are relative to the repository owning CAT, including a nested
submodule. CAT_HOST_ROOT explicitly selects a different host for the CLI.
"""
import argparse
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent


def _locate_cat_root(script_dir: Path) -> Path:
    """cursor-agent-team/ from any install location (canonical, _skills copy,
    or <host>/.trae/skills/<op>/scripts/ — where parent/ is the SKILL dir, not
    the product; host #38 FR 2026-12-01). CAT_PRODUCT_ROOT overrides."""
    env_root = os.environ.get("CAT_PRODUCT_ROOT")
    if env_root:
        return Path(env_root).expanduser().resolve()
    for anc in script_dir.parents:
        if anc.name == "cursor-agent-team" and (anc / "_scripts").is_dir():
            return anc                                      # inside the product
        if (anc / ".trae").is_dir() or (anc / ".claude").is_dir() or (anc / ".git").exists():
            cat = anc / "cursor-agent-team"                 # installed form: host root
            if (cat / "_scripts").is_dir():
                return cat
    # An explicitly targeted host may also be called from a standalone copy.
    if os.environ.get("CAT_HOST_ROOT"):
        host = Path(os.environ["CAT_HOST_ROOT"]).expanduser().resolve()
        return host / "cursor-agent-team"
    raise SystemExit(
        "commit_workspace: cannot locate cursor-agent-team/ from "
        f"{script_dir}; set CAT_PRODUCT_ROOT=<path to cursor-agent-team>")


CAT_ROOT = _locate_cat_root(SCRIPT_DIR)   # cursor-agent-team/


class CommitError(Exception):
    pass


def git(root, *args, index=None, stdin=None):
    """Never interpret a file name as a glob or magic pathspec."""
    env = os.environ.copy()
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    if args[0] == "hook":
        env["GIT_EDITOR"] = ":"
    flags = [] if args[0] == "hook" else ["--literal-pathspecs"]
    result = subprocess.run(["git", *flags, *args], cwd=root,
                            capture_output=True, env=env, input=stdin)
    if result.returncode:
        raise CommitError(result.stderr.decode(errors="replace").strip()
                          or f"git {args[0]} failed (exit {result.returncode})")
    return result.stdout


def repository(start):
    return Path(os.fsdecode(git(start, "rev-parse", "--show-toplevel").removesuffix(b"\n"))).resolve()


def state_owner(product):
    """A host index must agree with the physical owner before a state commit."""
    root = repository(product)
    host = product.parent
    if root not in (product, host):
        raise CommitError("unexpected Git owner. Use --no-commit for disk only.")
    if (host / ".git").exists():
        sys.path.insert(0, str(CAT_ROOT / "_scripts"))
        from cat_doctor import detect_form, check_layout
        form, detail = detect_form(host, product.name)
        issues = check_layout(host, product.name)["issues"]
        expected = "submodule" if root == product else "plain-dir"
        if form != expected or issues:
            raise CommitError(f"ambiguous state repository: {detail}, {issues}")
    return root


def _guard_checkout(start, target):
    """An override may select an external host, never a sibling worktree."""
    for here in (start, *start.parents):
        if here.parent.name == "worktrees" and here.parent.parent.name == ".cat":
            if here != target:
                raise CommitError("wrong checkout: clear CAT overrides and use this worktree")
            break
    for here in (start, *start.parents):
        if here == target:
            return
        if (here / ".git").exists():
            # Within a submodule the host is one level further up.
            if here.name == "cursor-agent-team" and (here.parent / ".git").exists():
                continue
            if (target / ".git").exists():
                def common(root):
                    name = git(root, "rev-parse", "--git-common-dir").removesuffix(b"\n")
                    return (root / os.fsdecode(name)).resolve()
                if common(here) == common(target):
                    raise CommitError("wrong checkout: CAT target is a different Git worktree")
            return


def cli_target():
    override = os.environ.get("CAT_HOST_ROOT")
    product = CAT_ROOT
    if override:
        host = Path(override).expanduser().resolve()
        if host == CAT_ROOT.parent and (host / ".git").exists():
            product = CAT_ROOT
        elif host == CAT_ROOT or (host.name == "cursor-agent-team" and (host / "ai_workspace").is_dir()):
            product = host
        else:
            product = host / "cursor-agent-team"
        if os.environ.get("CAT_PRODUCT_ROOT") and product != CAT_ROOT:
            raise CommitError("CAT_PRODUCT_ROOT and CAT_HOST_ROOT disagree")
    if product.is_symlink() or not product.is_dir():
        raise CommitError(f"invalid CAT product directory: {product}")
    host = product.parent if (product.parent / ".git").exists() else product
    _guard_checkout(Path.cwd().resolve(), host)
    _guard_checkout(SCRIPT_DIR, host)
    return product, state_owner(product)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "missing"


def index_entries(root, names):
    return git(root, "ls-files", "--stage", "-z", "--", *names)


def require_unstaged(root, names):
    dirty = git(root, "diff", "--cached", "--ita-visible-in-index", "--name-only",
                "--no-renames", "-z", "--", *names)
    if dirty:
        raise CommitError(f"target already staged: {os.fsdecode(dirty.split(bytes(1))[0])!r}. "
                          "Resolve its ownership before committing.")


def require_addable(root, names):
    result = subprocess.run(["git", "check-ignore", "-z", "--stdin"], cwd=root,
                            input=b"".join(os.fsencode(n) + b"\0" for n in names), capture_output=True)
    if result.returncode == 0:
        name = os.fsdecode(result.stdout.partition(b"\0")[0])
        raise CommitError(f"Git ignores {name!r}. Review ignore policy or use --no-commit for disk only.")
    if result.returncode != 1:
        raise CommitError("cannot determine Git ignore policy: " + result.stderr.decode(errors="replace"))


def head(root):
    # A new repository has no HEAD yet. A broken index must still fail loudly.
    refs = git(root, "rev-parse", "--revs-only", "HEAD").strip()
    return refs.decode() or None


def require_ready(root):
    if os.environ.get("GIT_INDEX_FILE"):
        raise CommitError("alternate Git index in use. Run outside the enclosing Git operation.")
    if head(root) and git(root, "rev-parse", "--abbrev-ref", "HEAD").strip() == b"HEAD":
        raise CommitError("detached HEAD: switch to a private local branch before committing "
                          "(closing with --no-commit saves to disk only)")
    git_dir = Path(os.fsdecode(git(root, "rev-parse", "--absolute-git-dir").removesuffix(b"\n")))
    if (any((git_dir / name).exists() for name in (
            "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "sequencer"))
            or git(root, "ls-files", "--unmerged", "-z")):
        raise CommitError("finish the pending Git operation before saving workspace state")


def _candidate(root, idx, before, tree, message):
    """Run the veto hooks against the private index, without advancing HEAD."""
    msg = idx.with_name("COMMIT_EDITMSG")
    git(root, "hook", "run", "--ignore-missing", "pre-commit", index=idx)
    msg.write_bytes(git(root, "stripspace", stdin=message.encode()))
    git(root, "hook", "run", "--ignore-missing", "prepare-commit-msg", "--",
        str(msg), "message", index=idx)
    git(root, "hook", "run", "--ignore-missing", "commit-msg", "--", str(msg), index=idx)
    body = git(root, "stripspace", stdin=msg.read_bytes())
    if not body or b"\0" in body:
        raise CommitError("empty or invalid commit message")
    if git(root, "write-tree", index=idx).strip() != tree:
        raise CommitError("a commit hook changed the private tree. Review the files separately.")
    sign = git(root, "config", "--bool", "--default=false", "--get", "commit.gpgsign").strip()
    options = ["-p", before] if before else []
    if sign == b"true":
        options.append("-S")
    oid = git(root, "commit-tree", tree.decode(), *options, stdin=body, index=idx).decode().strip()
    headers = git(root, "cat-file", "commit", oid).split(b"\n\n", 1)[0].splitlines()
    parents = [line[7:] for line in headers if line.startswith(b"parent ")]
    if headers[0] != b"tree " + tree or parents != ([before.encode()] if before else []):
        raise CommitError("unexpected candidate tree or parent")
    return oid


def _publish(root, idx, names, before_index, branch, before, oid, expected):
    """Prepare the complete index under Git's real lock, then CAS the ref."""
    index = root / os.fsdecode(git(root, "rev-parse", "--git-path", "index").removesuffix(b"\n"))
    if index.is_symlink():
        raise CommitError("cannot safely replace a linked Git index")
    lock = index.with_name(index.name + ".lock")
    shadow = idx.with_name("next-index")
    try:
        stream = lock.open("xb")
    except FileExistsError as exc:
        raise CommitError(f"Git index busy: {lock}. Finish the other operation first.") from exc
    published = False
    try:
        with stream:
            require_ready(root)
            if head(root) != before or index_entries(root, names) != before_index:
                raise CommitError("HEAD or target staging changed during preparation")
            require_unstaged(root, names)
            if index.exists():
                shadow.write_bytes(index.read_bytes())
                os.fchmod(stream.fileno(), index.stat().st_mode & 0o777)
            # Restore into a copy of the latest real index. Reject even implicit
            # changes to other entries (for example a file/directory conflict).
            git(root, "restore", "--staged", "--source", oid, "--", *names, index=shadow)
            targets = set(map(os.fsencode, names))

            def others(source):
                return [row for row in git(root, "ls-files", "--stage", "-z", index=source).split(b"\0")
                        if row.partition(b"\t")[2] not in targets]

            if (others(None) != others(shadow)
                    or git(root, "diff", "--cached", "--name-only", "-z", oid, "--", *names, index=shadow)):
                raise CommitError("cannot safely synchronize target staging")
            stream.write(shadow.read_bytes())
            stream.flush()
            os.fsync(stream.fileno())
        if any(digest(path) != wanted for path, wanted in expected.items()):
            raise CommitError("target changed before publication")
        if git(root, "symbolic-ref", "HEAD").strip() != branch:
            raise CommitError("branch changed during preparation")
        git(root, "update-ref", "-m", "commit: CAT workspace", "HEAD", oid, before or "")
        try:
            os.replace(lock, index)
            published = True
        except OSError as exc:
            raise CommitError(f"committed {oid}, index replacement failed. Inspect staging: {exc}") from exc
    finally:
        if not published:
            lock.unlink(missing_ok=True)


def commit_files(root, expected, message, *, dry_run=False, expected_head=...):
    """expected maps absolute paths to caller-observed SHA-256 digests."""
    if not expected:
        return "no new files to commit"
    require_ready(root)
    before = head(root)
    if expected_head is not ... and before != expected_head:
        raise CommitError("HEAD changed during closing. Review the files before committing.")
    names = []
    for path, wanted in expected.items():
        if path.resolve() != path or not path.is_file() or repository(path.parent) != root:
            raise CommitError(f"not a regular file: {path}")
        if digest(path) != wanted:
            raise CommitError(f"changed since the write: {path}")
        names.append(str(path.relative_to(root)))
    branch = git(root, "symbolic-ref", "HEAD").strip()
    if not branch.startswith(b"refs/heads/"):
        raise CommitError("a local branch is required")
    require_unstaged(root, names)
    require_addable(root, names)
    before_index = index_entries(root, names)
    with tempfile.TemporaryDirectory(prefix="cat-index-") as tmp:
        idx = Path(tmp) / "index"
        git(root, "read-tree", before or "--empty", index=idx)
        git(root, "add", "--", *names, index=idx)
        tree = git(root, "write-tree", index=idx).strip()
        base = before or git(root, "hash-object", "-w", "-t", "tree", "--stdin", stdin=b"").decode().strip()
        staged = set(git(root, "diff-tree", "-r", "--no-commit-id", "--name-only", "--no-renames",
                         "-z", base, tree.decode()).split(b"\0")) - {b""}
        if not staged.issubset(set(map(os.fsencode, names))):
            raise CommitError("unexpected file in the private index")
        for path, name in zip(expected, names):
            # Hash the actual staged blob. Reject unexpected clean filters,
            # concurrent edits or a missed add instead of committing a guess.
            data = git(root, "cat-file", "blob", tree.decode() + ":" + name)
            if hashlib.sha256(data).hexdigest() != expected[path] or digest(path) != expected[path]:
                raise CommitError(f"staged content differs from the requested bytes: {name!r}")
        if dry_run or not staged:
            return f"{len(staged)} changed file(s), no commit"
        if head(root) != before or index_entries(root, names) != before_index:
            raise CommitError("HEAD or target staging changed during preparation")
        after = _candidate(root, idx, before, tree, message)
        _publish(root, idx, names, before_index, branch, before, after, expected)
        try:
            git(root, "hook", "run", "--ignore-missing", "post-commit", index=idx)
        except CommitError as exc:
            print(f"WARNING: committed {after}, post-commit failed: {exc}", file=sys.stderr)
        return f"committed {len(staged)} path(s) in {root} at {after}"


def main():
    parser = argparse.ArgumentParser(description="Commit explicitly owned whole files only")
    parser.add_argument("paths", nargs="+")
    parser.add_argument("-m", "--message", default="chore: CAT workspace state update")
    parser.add_argument("--dry-run", action="store_true", help="verify a private index, no commit")
    parser.add_argument("--check-only", action="store_true", help="only check tracking")
    args = parser.parse_args()
    try:
        product, root = cli_target()
    except (ImportError, ValueError, OSError, CommitError) as exc:
        print(f"ERROR: cannot select state repository (disk only): {exc}")
        return 2
    try:
        expected = {}
        for name in args.paths:
            path = root / name
            if root == product and not Path(name).is_absolute() and Path(name).parts[:1] == (root.name,):
                path = root.parent / name
            if path.is_dir():
                raise CommitError(f"{name} is a directory: specify individual files")
            if not path.is_file():
                raise CommitError(f"path does not exist: {name}")
            if path.resolve() != path or repository(path.parent) != root:
                raise CommitError(f"file does not belong to this repository: {name}")
            if args.check_only and not index_entries(root, [str(path.relative_to(root))]):
                raise CommitError(f"{name}: NOT tracked")
            expected[path] = digest(path)
        info = "all files tracked" if args.check_only else commit_files(
            root, expected, args.message, dry_run=args.dry_run)
        print("OK:", info)
        return 0
    except (OSError, ValueError, CommitError) as exc:
        print(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
