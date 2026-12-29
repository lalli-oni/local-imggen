"""training/configs: the Qwen runs keep klein3-v2's recipe (#134: same dataset, prompts and seed for every model)."""
import re
from pathlib import Path

import pytest

CONFIGS = Path(__file__).resolve().parent.parent / "training" / "configs"


def settings(name, section=None):
    """The config's lines without comments; `section` = one block of the process (train:, sample:, ...)."""
    lines = [re.sub(r"\s+#.*", "", l).rstrip() for l in (CONFIGS / f"{name}.yaml").read_text().splitlines()]
    lines = [l for l in lines if l and not l.lstrip().startswith("#")]
    if section is None:
        return lines
    start = lines.index(f"      {section}:") + 1
    end = next(i for i in range(start, len(lines)) if len(lines[i]) - len(lines[i].lstrip()) <= 6)
    return lines[start:end]


def changed(a, b):
    return sorted(l.strip() for l in set(a) ^ set(b))


def test_run_names_are_unique():  # two configs with one name would resume each other's run
    names = [l for p in CONFIGS.glob("*.yaml") for l in settings(p.stem) if l.startswith('  name: "tulu')]
    assert len(names) == len(list(CONFIGS.glob("*.yaml"))) == len(set(names))


@pytest.mark.parametrize("name", ["qwen21-check", "qwen21-v1"])
def test_the_run_command_names_its_own_file(name):
    assert f"configs/{name}.yaml" in (CONFIGS / f"{name}.yaml").read_text().split("job:")[0]


def test_qwen_run_matches_the_klein3_recipe():
    for section in ("network", "datasets"):
        assert settings("qwen21-v1", section) == settings("klein3-v2", section)
    assert changed(settings("qwen21-v1", "train"), settings("klein3-v2", "train")) == ['timestep_type: "shift"']
    assert changed(settings("qwen21-v1", "sample"), settings("klein3-v2", "sample")) == ["guidance_scale: 1", "guidance_scale: 4"]


def test_qwen_fit_check_is_the_same_setup_but_short():
    for section in ("network", "datasets", "model"):
        assert settings("qwen21-check", section) == settings("qwen21-v1", section)
    assert changed(settings("qwen21-check", "train"), settings("qwen21-v1", "train")) == ["steps: 20", "steps: 4000"]
