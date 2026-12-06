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
    r = lora_dataset.export(proj, trigger="tulutoy")
    d = lora_dataset.dataset_dir(proj)
    assert r["count"] == 2 and r["dir"] == str(d)
    assert (d / "01.png").is_file() and (d / "02.png").is_file() and not (d / "03.png").exists()
    assert (d / "01.txt").read_text().strip() == "tulutoy, a purple chibi cthulhu"
    assert (d / "02.txt").read_text().strip() == "tulutoy, waving, side view, beach"  # board notes win
    meta = json.loads((d / "dataset.json").read_text())
    assert meta["project_version"] == 1 and [i["rating"] for i in meta["images"]] == ["pick", "pick"]
    assert meta["images"][0]["source"].endswith(pass_image(proj, 1, 1).name)


def test_ratings_and_trigger_captions(proj):
    boards.rate(proj, ["1:1"], "pick")
    boards.rate(proj, ["1:2"], "maybe")
    r = lora_dataset.export(proj, ratings=("pick", "maybe"), captions="trigger")
    d = lora_dataset.dataset_dir(proj)
    assert r["count"] == 2 and (d / "02.txt").read_text().strip() == "tulutoy"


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
