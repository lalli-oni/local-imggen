"""lora_dataset.py (#134): picked board images -> a trainer folder with captions."""
import json

import pytest

import boards
import lora_dataset
import projects
from tests.test_boards import pass_image


@pytest.fixture
def proj(out_dir, comfy):
    projects.new("tulu", "Tulu", "lil tulu", prompt="a purple chibi cthulhu")
    projects.run_pass("tulu", count=3, seed=1)
    return "tulu"


def test_export_picks_with_captions(proj):
    boards.rate(proj, ["1:1", "1:3"], "pick")
    boards.rate(proj, ["1:2"], "maybe")
    boards.note(proj, "waving, side view, beach", "1:3")
    r = lora_dataset.export(proj, trigger="tulu_lora")
    d = lora_dataset.dataset_dir(proj)
    assert r["count"] == 2 and r["dir"] == str(d)
    assert (d / "01.png").is_file() and (d / "02.png").is_file() and not (d / "03.png").exists()
    assert (d / "01.txt").read_text().strip() == "tulu_lora, a purple chibi cthulhu"
    assert (d / "02.txt").read_text().strip() == "tulu_lora, waving, side view, beach"  # board notes win
    meta = json.loads((d / "dataset.json").read_text())
    assert meta["project_version"] == 1 and [i["rating"] for i in meta["images"]] == ["pick", "pick"]
    assert meta["images"][0]["source"].endswith(pass_image(proj, 1, 1).name)


def test_ratings_and_trigger_captions(proj):
    boards.rate(proj, ["1:1"], "pick")
    boards.rate(proj, ["1:2"], "maybe")
    r = lora_dataset.export(proj, ratings=("pick", "maybe"), captions="trigger")
    d = lora_dataset.dataset_dir(proj)
    assert r["count"] == 2 and (d / "02.txt").read_text().strip() == "tulu_lora"


def test_refuses_overwrite_unless_forced_and_clears_old_files(proj):
    boards.rate(proj, ["1:1", "1:2"], "pick")
    lora_dataset.export(proj)
    with pytest.raises(FileExistsError, match="force"):
        lora_dataset.export(proj)
    boards.rate(proj, ["1:2"], "clear")
    lora_dataset.export(proj, force=True)
    d = lora_dataset.dataset_dir(proj)
    assert (d / "01.png").is_file() and not (d / "02.png").exists() and not (d / "02.txt").exists()


def test_errors(proj):
    with pytest.raises(ValueError, match="no images rated pick"):
        lora_dataset.export(proj)
    boards.rate(proj, ["1:1"], "pick")
    for kw, msg in [({"captions": "x"}, "captions must"), ({"ratings": ("love",)}, "unknown rating"),
                    ({"trigger": "a,b"}, "one word")]:
        with pytest.raises(ValueError, match=msg):
            lora_dataset.export(proj, **kw)


def test_cli(proj, capsys):
    boards.rate(proj, ["1:1"], "pick")
    assert projects.main(["dataset", proj, "--trigger", "tapio"]) == 0
    assert "1 images" in capsys.readouterr().out
    assert projects.main(["dataset", proj]) == 1  # exists
    assert "force" in capsys.readouterr().err
    assert (lora_dataset.dataset_dir(proj) / "01.txt").read_text().startswith("tapio")


def test_stage_captions_drop_the_instruction_wrapper(out_dir, comfy, make_image):
    """converge captions are the idea, polish images need a board note (#134)."""
    import characters
    import stages
    characters.new("tulu", "lil tulu", description="chibi cthulhu", refs={"main": str(make_image("ref.png"))})
    projects.new("tulu", "lil tulu", cast={"tulu": None})
    import time
    stages.run_stage("tulu", "converge", count=2, seed=1)                      # pass 1: ideas from the list
    time.sleep(1.1)  # run folders are named by the second
    stages.run_stage("tulu", "converge", count=1, seed=3, text="waving hello")  # pass 2: one typed idea
    time.sleep(1.1)
    stages.run_stage("tulu", "polish", count=1, seed=5, source="1:1", text="fix the left hand")  # pass 3
    boards.rate("tulu", ["1:1", "1:2", "2:1", "3:1"], "pick")
    boards.note("tulu", "seen from behind, standing", "3:1")
    r = lora_dataset.export("tulu")
    caps = [i["caption"] for i in r["images"]]
    ideas = stages.DEFAULTS["converge"]["ideas"]
    assert caps[:3] == [f"tulu_lora, {ideas[0]}", f"tulu_lora, {ideas[1]}", "tulu_lora, waving hello"]
    assert caps[3] == "tulu_lora, seen from behind, standing" and r["needs_note"] == []
    boards.rate("tulu", ["3:1"], "clear")
    boards.rate("tulu", ["3:1"], "pick")
    d = boards.load("tulu")
    for e in d["images"].values():
        e["notes"] = []
    boards._save("tulu", d)
    r = lora_dataset.export("tulu", force=True)
    assert r["needs_note"] == ["3:1"] and r["images"][3]["caption"] == "tulu_lora"


def test_leaves_other_folders_and_old_sets_alone(proj, tmp_path):
    boards.rate(proj, ["1:1", "1:2"], "pick")
    other = tmp_path / "pictures"
    other.mkdir()
    (other / "2026-holiday.png").write_bytes(b"mine")
    with pytest.raises(FileExistsError, match="no dataset.json"):
        lora_dataset.export(proj, out=other, force=True)
    assert (other / "2026-holiday.png").read_bytes() == b"mine"
    lora_dataset.export(proj)
    d = lora_dataset.dataset_dir(proj)
    (d / "01.txt").write_text("hand edited\n")
    pass_image(proj, 1, 2).unlink()
    with pytest.raises(FileNotFoundError):
        lora_dataset.export(proj, force=True)
    assert (d / "01.txt").read_text() == "hand edited\n" and (d / "02.png").is_file()
