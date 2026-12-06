"""scripts/run: runs only scripts next to it, with uv or a plain Python."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "skills"
BASH = shutil.which("bash")
pytestmark = pytest.mark.skipif(not BASH, reason="needs bash")


def run(skill, *args, **env):
    return subprocess.run(
        [BASH, str(SKILLS / skill / "scripts" / "run"), *args],
        capture_output=True,
        text=True,
        env={**os.environ, **env},
    )


def test_launchers_are_identical():
    first = (SKILLS / "film-plan" / "scripts" / "run").read_bytes()
    for launcher in SKILLS.glob("*/scripts/run"):
        assert launcher.read_bytes() == first, launcher


@pytest.mark.parametrize("arg", ["../film-sound/scripts/loudness.py", "sub/x.py", "missing.py", ""])
def test_refuses_paths_and_unknown_scripts(arg):
    r = run("film-plan", arg) if arg else run("film-plan")
    assert r.returncode == 2 and r.stderr


def test_runs_a_script_without_uv():
    r = run("film-deliver", "delivery.py", "--help", FILM_SKILLS_NO_UV="1")
    assert r.returncode == 0 and "settings" in r.stdout
