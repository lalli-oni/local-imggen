"""training/configs: the Qwen runs keep klein3-v2's recipe (#134: same dataset, prompts and seed for every model)."""
import re
import subprocess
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


@pytest.mark.parametrize("name", ["qwen21-check", "qwen21-v1", "qwen21-v2"])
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


def test_qwen_run_2_only_changes_the_dataset_and_adds_a_sample_prompt():
    for section in ("network", "save", "train", "model"):
        assert settings("qwen21-v2", section) == settings("qwen21-v1", section)
    folders = [l for l in changed(settings("qwen21-v2", "datasets"), settings("qwen21-v1", "datasets"))]
    assert len(folders) == 4 and all("folder_path" in l for l in folders)
    v1, v2 = settings("qwen21-v1", "sample"), settings("qwen21-v2", "sample")
    added = [l for l in v2 if l not in v1]
    assert len(added) == 1 and "behind a wooden desk" in added[0]
    assert [l for l in v2 if l not in added] == v1  # prompts 0-4 keep their place, so walk_seed gives them the same seeds


SCRIPT = CONFIGS.parent / "qwen21-v2-dataset.sh"
TAIL = ", four tentacles over the mouth, small bat wings at its sides, chubby round body like a stuffed toy"
CAPTIONS = {"02": "tulu_lora, scowling, waving one hand, standing, three-quarter view, light grey background" + TAIL,
            "08": "tulu_lora, scowling, sitting on the floor with legs out in front, front view, light grey background" + TAIL,
            "14": "tulu_lora, calm face, walking to the right, three-quarter side view, white background" + TAIL,
            "26": "tulu_lora, calm face looking to the side, three-quarter back view, white background, bat wings on its upper back"}


@pytest.fixture
def project(tmp_path):
    src = tmp_path / "tulu" / "lora-dataset"
    src.mkdir(parents=True)
    for i in range(1, 28):
        n = f"{i:02}"
        (src / f"{n}.png").write_bytes(n.encode())
        (src / f"{n}.txt").write_text(CAPTIONS.get(n, f"tulu_lora, picture {n}") + "\n")
    return src.parent


def read(folder):
    return {p.stem: p.read_text().strip() for p in folder.glob("*.txt")}


def test_run_2_dataset_corrects_four_captions_and_leaves_the_original(project):
    before = read(project / "lora-dataset")
    for _ in range(2):  # running it twice gives the same result
        out = subprocess.run([SCRIPT, project], capture_output=True, text=True)
        assert out.returncode == 0, out.stderr
    after = read(project / "lora-dataset-qwen-v2")
    assert read(project / "lora-dataset") == before
    assert {n for n in after if after[n] != before[n]} == {"02", "08", "14", "26"} and len(after) == 27
    assert after["14"].startswith("tulu_lora, scowling, walking") and after["14"].endswith(TAIL)
    assert "hands resting on its feet, front view" in after["08"] and "calm" not in after["26"]
    extra = read(project / "lora-dataset-qwen-v2-repeat")
    assert extra == {n: after[n] for n in ("02", "11", "23", "26", "27")}
    assert (project / "lora-dataset-qwen-v2-repeat" / "02.png").read_bytes() == b"02"
    assert "27 images, 5 of them" in out.stdout


def test_run_2_dataset_stops_when_a_caption_is_not_the_expected_one(project):
    (project / "lora-dataset" / "26.txt").write_text("tulu_lora, something else\n")
    out = subprocess.run([SCRIPT, project], capture_output=True, text=True)
    assert out.returncode == 1 and "26.txt" in out.stderr
    assert not (project / "lora-dataset-qwen-v2").exists()
