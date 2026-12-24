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
    characters.set_state("tulu", features="bat wings")
    conf = imagegen.load_config()
    conf["daily"].update(preset="wallpaper_klein_lora", ref="tulu:v1", scenes_file="", style="synthwave")
    p = daily.plan(date(2026, 11, 10), conf, {"preset": "a poster"})
    assert p["lead"] == "tulu_lora, bat wings"
    run = imagegen.generate(p["prompt"], p["preset"], source_image=p["ref"], edit=True, styles=[],
                            parts=p["gen_parts"], draws_scene=True)
    assert _read(Path(run["run_dir"]) / "run.json")["pieces"][-1]["text"] == "a poster"


FEATURES = "four tentacles over the mouth, small bat wings at its sides"


def _node(wf, class_type):
    return next(n["inputs"] for n in wf.values() if n["class_type"] == class_type)


@pytest.mark.parametrize("typed, sent", [
    ("lil tulu fishing", f"tulu_lora, {FEATURES}, lil tulu fishing"),
    ("tulu_lora, lil tulu fishing", f"tulu_lora, {FEATURES}, lil tulu fishing"),
    (f"tulu_lora, {FEATURES}, lil tulu fishing", f"tulu_lora, {FEATURES}, lil tulu fishing"),
    ("a photo of tulu_lora", f"{FEATURES}, a photo of tulu_lora"),
    ("tulu_lora waves", f"{FEATURES}, tulu_lora waves"),
])
def test_lora_preset_leads_with_the_trigger_and_the_characters_features(tulu, comfy, typed, sent):
    characters.set_state("tulu", features=FEATURES)
    run = imagegen.generate(typed, "wallpaper_klein_lora", seed=1, styles=[])
    meta = json.loads(Path(run["images"][0]["path"]).with_suffix(".json").read_text())
    assert meta["full_prompt"] == sent and meta["prompt"] == typed  # vary re-dresses the typed one
    assert _node(comfy.workflows()[-1], "CLIPTextEncode")["text"] == sent
    assert ", ".join(p["text"].strip(" ,") for p in meta["pieces"]) == sent
    assert "trigger" not in meta["params"] and "character" not in meta["params"]


def test_lora_preset_without_features_fails_before_queueing(tulu, comfy):
    with pytest.raises(ValueError, match="gen char set tulu --features"):
        imagegen.generate("lil tulu", "wallpaper_klein_lora")
    assert not comfy.workflows()


def test_an_edit_gets_no_lead(tulu, comfy, make_image):
    imagegen.edit(str(make_image(size=(1536, 864))), "wave", preset="wallpaper_klein_lora", seed=1)
    assert _node(comfy.workflows()[-1], "CLIPTextEncode")["text"] == "wave"


@pytest.mark.parametrize("keep, ending", [("short rounded tail", "and colours and its short rounded tail."),
                                           ("", "and colours.")])
def test_ref_prompt_takes_keep_from_the_character(tulu, keep, ending):
    characters.set_state("tulu", keep=keep) if keep else None
    conf = imagegen.load_config()
    conf["daily"].update(preset="wallpaper_ref", ref="tulu:v1", scenes_file="")
    prompt = daily.plan(conf=conf)["prompt"]
    assert ending in prompt
    assert any(p["owner"] == "character" and p["text"] == "short rounded tail" for p in prompt.pieces) == bool(keep)


def test_character_words_stale_nothing(tulu):
    characters.set_state("tulu", features=FEATURES + ", ", keep="short rounded tail")
    st = characters.load("tulu")["state"]
    assert (st["features"], st["keep"]) == (FEATURES, "short rounded tail")
    assert not characters.stale_reasons("tulu", 1)


def test_vary_keeps_the_recorded_pieces_whole(tulu, comfy, tmp_path):
    """The stored pieces don't include the separators, so moving a leading trigger must not eat the next piece."""
    characters.set_state("tulu", features=FEATURES)
    run = imagegen.generate("tulu_lora, lil tulu fishing", "wallpaper_klein_lora", seed=1, styles=[])
    mask = imagegen.box_mask((1536, 864), "0.4,0.3,0.2,0.4", tmp_path / "m.png")
    again = imagegen.vary(run["images"][0]["path"], count=1, preset="wallpaper_klein_lora", styles=[], mask=str(mask))
    texts = [p["text"].strip(" ,") for p in _read(Path(again["run_dir"]) / "run.json")["pieces"]]
    assert texts == ["tulu_lora", FEATURES, "lil tulu fishing"]
