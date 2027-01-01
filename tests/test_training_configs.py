"""training/configs: the Qwen runs keep klein3-v2's recipe (#134: same dataset, prompts and seed for every model)."""
import os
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


@pytest.mark.parametrize("name", ["qwen21-check", "qwen21-v1", "qwen21-v2", "qwen21-v3", "qwen21-v4"])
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


def test_run_2_dataset_rebuild_drops_what_the_trainer_cached(project):
    folders = [project / "lora-dataset-qwen-v2", project / "lora-dataset-qwen-v2-repeat"]
    caches = [f / c for f in folders for c in ("_t_e_cache", "_latent_cache")]
    for c in caches:
        c.mkdir(parents=True)
    subprocess.run([SCRIPT, project], check=True, capture_output=True)
    assert not any(c.exists() for c in caches)


def test_run_2_dataset_stops_when_a_caption_is_not_the_expected_one(project):
    (project / "lora-dataset" / "26.txt").write_text("tulu_lora, something else\n")
    out = subprocess.run([SCRIPT, project], capture_output=True, text=True)
    assert out.returncode == 1 and "26.txt" in out.stderr
    assert not (project / "lora-dataset-qwen-v2").exists()


@pytest.mark.parametrize("name, section, change", [
    ("qwen21-v3", "datasets", ["resolution: [ 512, 768 ]", "resolution: [ 768, 1024 ]"]),
    ("qwen21-v4", "train", ["lr: 1e-4", "lr: 5e-5"])])
def test_round_3_runs_change_one_thing_each(name, section, change):
    for s in ("network", "save", "datasets", "train", "model"):
        assert changed(settings(name, s), settings("qwen21-v2", s)) == (change if s == section else [])
    prompts = [l.split("- ", 1)[1] for l in settings("qwen21-v2", "sample") if '- "tulu' in l]
    mine = [l.split("prompt: ", 1)[1] for l in settings(name, "sample") if "- prompt: " in l]
    assert mine == prompts + [prompts[0], prompts[1], prompts[4]]  # the 1024 px repeats come last, so 0-5 keep their seeds


@pytest.fixture
def round3(tmp_path):
    """Runs qwen21-round3.sh with a fake trainer: v3 fails after one sample, v4 finishes."""
    pictures, runs, toolkit = tmp_path / "pictures", tmp_path / "runs", tmp_path / "ai-toolkit"
    for d in (pictures, runs, toolkit):
        d.mkdir()
    trainer = tmp_path / "python"
    trainer.write_text('''#!/bin/bash
v=$(basename "$2" .yaml); v=${v#qwen21-}
mkdir -p "$LORA_RUNS/tulu_qwen21_$v/samples"
echo jpg > "$LORA_RUNS/tulu_qwen21_$v/samples/1798632270398__000000500_7.jpg"
[ -z "$INTERRUPT" ] || { trap "echo Job stopped; exit 0" INT; kill -INT 0; sleep 1; }  # like ai-toolkit: exit 0
echo "training $v"; [ "$v" = v4 ]
''')
    trainer.chmod(0o755)

    def run(dataset=True, comfyui="inactive", interrupt=""):
        if dataset:
            (pictures / "projects/tulu/lora-dataset-qwen-v2").mkdir(parents=True)
            (pictures / "projects/tulu/lora-dataset-qwen-v2/27.txt").write_text("x")
        bin_ = tmp_path / "bin"
        bin_.mkdir()
        (bin_ / "systemctl").write_text(f"#!/bin/bash\necho {comfyui}\n")
        (bin_ / "systemctl").chmod(0o755)
        env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "AI_TOOLKIT": str(toolkit), "TRAIN_PYTHON": str(trainer),
               "LORA_RUNS": str(runs), "IMAGEGEN_PICTURES": str(pictures), "INTERRUPT": interrupt}
        return subprocess.run([CONFIGS.parent / "qwen21-round3.sh"], capture_output=True, text=True, env=env,
                              start_new_session=True), pictures, runs
    return run


def test_round_3_goes_on_after_a_failed_run_and_copies_samples(round3):
    out, pictures, runs = round3()
    assert out.returncode == 0, out.stderr
    assert "qwen21-v3: FAILED (exit 1)" in out.stdout and "qwen21-v4: finished" in out.stdout
    for v in ("v3", "v4"):
        assert (pictures / f"lora-runs/qwen21-{v}/s500_p7.jpg").exists()
        assert f"training {v}" in (runs / f"qwen21-{v}.log").read_text()


def test_round_3_ctrl_c_stops_both_runs(round3):
    out, pictures, runs = round3(interrupt="1")
    assert out.returncode == 130 and "finished" not in out.stdout
    assert "Job stopped" in (runs / "qwen21-v3.log").read_text() and not (runs / "qwen21-v4.log").exists()


@pytest.mark.parametrize("setup, message", [({"comfyui": "active"}, "comfyui is running"), ({"dataset": False}, "dataset is missing")])
def test_round_3_refuses_before_training(round3, setup, message):
    out, pictures, runs = round3(**setup)
    assert out.returncode == 1 and message in out.stderr
    assert not list(runs.iterdir())
