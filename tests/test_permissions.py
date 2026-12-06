"""Every command a SKILL.md tells Claude to run is pre-approved by its ``allowed-tools``.

Claude Code matches a ``Bash(<prefix> *)`` rule against a command that starts with ``<prefix> `` and a rule without
``*`` against the exact command. A step whose command no rule covers needs a permission prompt, and in auto mode
Claude Code refuses to run the skill's scripts at all.
"""

import re
from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "skills"
ALL = sorted(p.name for p in SKILLS.iterdir())


def allowed_rules(skill: str) -> list[str]:
    head = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    line = next(line for line in head.splitlines() if line.startswith("allowed-tools: "))
    rules = re.findall(r"Bash\(([^)]*)\)", line.removeprefix("allowed-tools: "))
    assert ", ".join(f"Bash({r})" for r in rules) == line.removeprefix("allowed-tools: "), "only Bash rules expected"
    return rules


def commands(skill: str) -> list[str]:
    text = (SKILLS / skill / "SKILL.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```bash\n(.*?)```", text, re.DOTALL)
    return [line.strip() for block in blocks for line in block.splitlines() if line.strip()]


def approved(command: str, rules: list[str]) -> bool:
    return any(command.startswith(r[:-1]) if r.endswith(" *") else command == r for r in rules)


@pytest.mark.parametrize("skill", ALL)
def test_every_step_is_pre_approved(skill):
    rules = allowed_rules(skill)
    assert commands(skill), f"{skill}: no commands found"
    for command in commands(skill):
        assert approved(command, rules), f"{skill}: no allowed-tools rule covers {command!r}"


@pytest.mark.parametrize("skill", ALL)
def test_commands_name_existing_scripts(skill):
    scripts = SKILLS / skill / "scripts"
    for command in commands(skill):
        assert command.startswith("${CLAUDE_SKILL_DIR}/scripts/run "), command
        assert (scripts / command.split()[1]).is_file(), f"{skill}: {command}"


@pytest.mark.parametrize("skill", ALL)
def test_rules_are_narrow(skill):
    assert allowed_rules(skill) == ["${CLAUDE_SKILL_DIR}/scripts/run *"]
