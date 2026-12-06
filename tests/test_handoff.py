"""The skills share the project folder: one module and one description of it, copied into every skill."""

import filecmp
import importlib.util
import sys
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "skills"
MODULES = {
    "film-plan": "project_plan",
    "film-upscale": "project_upscale",
    "film-sound": "project_sound",
    "film-color": "project_color",
    "resolve-edit": "project_edit",
    "film-deliver": "project_deliver",
}


def test_every_skill_is_listed():
    assert sorted(MODULES) == sorted(p.name for p in SKILLS.iterdir())


@pytest.mark.parametrize("skill", sorted(MODULES))
def test_project_module_is_the_same(skill):
    reference = SKILLS / "film-plan" / "scripts" / "project_plan.py"
    copy = SKILLS / skill / "scripts" / f"{MODULES[skill]}.py"
    assert filecmp.cmp(reference, copy, shallow=False), f"{copy} differs: copy project_plan.py over it"


@pytest.mark.parametrize("skill", sorted(MODULES))
def test_project_folder_doc_is_the_same(skill):
    reference = SKILLS / "film-plan" / "references" / "project-folder.md"
    copy = SKILLS / skill / "references" / "project-folder.md"
    assert copy.read_text(encoding="utf-8") == reference.read_text(encoding="utf-8")


def test_script_names_are_unique():
    names = [p.name for p in SKILLS.glob("*/scripts/*.py")]
    assert len(names) == len(set(names))


def test_doc_example_parses(tmp_path):
    """The cutlist.md example in the doc is read the way the doc says."""
    spec = importlib.util.spec_from_file_location("doc_proj", SKILLS / "film-plan" / "scripts" / "project_plan.py")
    proj = importlib.util.module_from_spec(spec)
    sys.modules["doc_proj"] = proj  # dataclasses look their module up there
    spec.loader.exec_module(proj)
    doc = (SKILLS / "film-plan" / "references" / "project-folder.md").read_text(encoding="utf-8")
    example = doc.split("```markdown\n")[1].split("```")[0]
    (ch,) = proj.parse_cutlist(example)
    assert (ch.id, ch.opening, len(ch.cuts)) == ("01", "Family film | 2025", 3)
    assert ch.cuts[2].upscale and ch.cuts[1].zoom.end == 1.35
