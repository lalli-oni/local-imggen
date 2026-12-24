"""#180: run.json records each piece of a prompt and its owner; fixed wording is config.toml templates."""
import json
from datetime import date
from pathlib import Path

import pytest

import characters
import daily
import imagegen
import pieces


def _owners(found):
    return [(p["owner"], p["from"]) for p in found]


def _read(path):
    return json.loads(Path(path).read_text())


@pytest.fixture
def tulu(out_dir, make_image):
    characters.new("tulu", "lil tulu", description="a chibi cthulhu", refs={"v1": str(make_image("tulu.png"))})


def test_fill_keeps_text_and_owners():
    out = pieces.fill("Draw {who} {where}, {other}.", "tmpl", who=pieces.of("tulu", "character", "tulu"),
                      where="on the left")
    assert out == "Draw tulu on the left, {other}."
    assert [(p["owner"], p["text"]) for p in out.pieces] == [
        ("fixed wording", "Draw "), ("character", "tulu"), ("fixed wording", " on the left, {other}.")]


def test_typed_prompt_preset_and_style(comfy):
    run = imagegen.generate("a cat", "wallpaper", seed=1)
    saved = _read(Path(run["run_dir"]) / "run.json")
    assert _owners(saved["pieces"]) == [("main prompt", None), ("preset", "wallpaper"), ("style", "synthwave")]
    side = _read(Path(run["images"][0]["path"]).with_suffix(".json"))
    assert side["pieces"] == saved["pieces"]
    assert all(p["text"] in side["full_prompt"] for p in side["pieces"])
    imagegen.vary(run["images"][0]["path"], count=1, preset="wallpaper_sdxl")  # preset and style are added afresh
    again = _read(sorted(Path(run["run_dir"]).parent.glob("*vary*/run.json"))[0])
    assert _owners(again["pieces"]) == [("main prompt", None), ("preset", "wallpaper_sdxl"), ("style", "synthwave")]


def test_daily_cast_run_records_both_passes(tulu, comfy):
    p = daily.plan(date(2026, 11, 10))
    run = daily.run(date(2026, 11, 10), wait=1, set_wallpaper=False)
    saved = _read(Path(run["run_dir"]) / "run.json")
    owners = {p["owner"] for p in saved["pieces"]}
    assert {"fixed wording", "main prompt", "preset", "style"} <= owners
    assert ("fixed wording", "[daily] scene_prompt") in _owners(saved["pieces"])
    assert ("fixed wording", "[daily] cast_prompt") in _owners(saved["cast_pieces"])
    assert "".join(x["text"] for x in saved["cast_pieces"]) == p["cast_prompt"]


def test_daily_without_refs_names_the_character(tulu, comfy):
    conf = imagegen.load_config()
    conf["daily"].update(preset="wallpaper", scenes_file="")
    p = daily.plan(date(2026, 11, 10), conf)
    assert _owners(p["prompt"].pieces)[0] == ("character", "tulu")


def test_missing_template_names_the_key(tulu):
    conf = imagegen.load_config()
    del conf["daily"]["wording"]["replace"]
    conf["daily"]["scenes_file"] = ""
    with pytest.raises(ValueError, match=r"\[daily.wording\] replace is missing"):
        daily.plan(date(2026, 11, 10), conf)


def test_daily_ref_run_keeps_the_preset_suffix(tulu, comfy):
    """A ref run draws a scene through the edit workflow: not a typed edit instruction, so the suffix stays."""
    conf = imagegen.load_config()
    conf["daily"].update(preset="wallpaper_klein_lora", ref="tulu:v1", scenes_file="", style="synthwave")
    p = daily.plan(date(2026, 11, 10), conf, {"preset": "a poster"})
    run = imagegen.generate(p["prompt"], p["preset"], source_image=p["ref"], edit=True, styles=[],
                            parts=p["gen_parts"], draws_scene=True)
    assert _read(Path(run["run_dir"]) / "run.json")["pieces"][-1]["text"] == "a poster"
