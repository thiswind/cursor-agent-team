"""The smoke set itself is under test: it must be green on a healthy tree,
and it must refuse to run outside the product tree (#12).

cat_smoke.py builds its own throwaway host and never touches the real
ai_workspace/ — the last line of its output says so. These two checks keep
that promise from quietly breaking:
  - a healthy product tree passes all checks, exit 0
  - called from a copy with no ai_workspace/ beside it, it exits 2 instead
    of silently smoke-testing nothing
"""
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1]
SMOKE = SCRIPTS / "cat_smoke.py"


def _run(script: Path, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-B", str(script)],
                          cwd=str(cwd or SCRIPTS.parent), capture_output=True,
                          text=True, timeout=300)


def test_smoke_set_is_green_on_this_tree():
    r = _run(SMOKE)
    assert r.returncode == 0, (r.stdout[-1500:] + "\n" + r.stderr[-1500:])
    # the isolation check is part of the set, not an afterthought
    assert "real ai_workspace/ untouched by the whole set" in r.stdout
    last = [l for l in r.stdout.splitlines() if l.strip()][-1]
    assert "FAILED" not in last, r.stdout
    assert "FAIL]" not in r.stdout, r.stdout


def test_smoke_set_refuses_a_tree_without_a_workspace(tmp_path):
    """A skill copy lives under .trae/skills/<slug>/scripts/ with no
    ai_workspace/ next to it. There it must say so and exit 2 — never
    report a green run against nothing."""
    copy = tmp_path / "_scripts"
    copy.mkdir()
    (copy / "cat_smoke.py").write_text(SMOKE.read_text(encoding="utf-8"), encoding="utf-8")
    r = _run(copy / "cat_smoke.py", cwd=tmp_path)
    assert r.returncode == 2
    assert "no ai_workspace/" in r.stdout + r.stderr
    assert "passed" not in r.stdout
