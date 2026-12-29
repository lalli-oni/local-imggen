"""Named prompt parts (#175): {name} in a style's or preset's suffix, swapped for one run by gen --part,
gen daily --part, gen sweep --part and generate/sweep(parts=)."""
import json
from pathlib import Path

import pytest

import daily
import imagegen
import mcp_server
import sweep
from test_styles import daily_conf  # noqa: F401  (fixture)

# The synthwave suffix as it was before it got parts: without --part not one character may change.
SYNTHWAVE = ("synthwave vaporwave magical realism, a detailed realistic digital painting of an outrageous, "
             "over-the-top and funny scene, like a still from an 80s action movie, set in the 1980s, a setting that "
             "fits the scene, indoors or outdoors, with 80s details such as shag carpet, wood panelling or rattan only "
             "where the setting calls for them, glowing pink, magenta and cyan neon accents from signs and lamps, "
             "retro 80s sunset colours, chrome and wet reflective surfaces, several funny sight gags spread through "
             "the scene with room to breathe between them, cinematic lighting, rich saturated colours")
SKY = "a glowing neon grid across the sunset sky"


def _prompt(wf):
    return next(n["inputs"]["text"] for n in wf.values() if n["class_type"] == "CLIPTextEncode")


@pytest.fixture
def add_config(monkeypatch):
    """add_config(styles={...}, presets={name: {extra keys}}) on top of config.toml."""
    real = imagegen.load_config

    def add(styles=(), presets=()):
        def load():
            conf = real()
            conf["styles"].update(dict(styles))
            for name, keys in dict(presets).items():
                conf["presets"][name] = {**conf["presets"][name], **keys}
            return conf
        monkeypatch.setattr(imagegen, "load_config", load)
    return add


def test_config_parts_are_sane_and_the_wording_is_unchanged():
    conf = imagegen.load_config()
    for kind in ("styles", "presets"):
        for name, piece in conf[kind].items():
            imagegen.piece_parts(piece, f"{kind} {name}")
    assert imagegen.style_text(["synthwave"]) == SYNTHWAVE
    assert set(conf["styles"]["synthwave"]["parts"]) == {"interior", "sky"}


def test_the_grid_can_be_moved():
    conf = imagegen.load_config()
    assert "chrome, glossy reflective surfaces and glowing grids, cinematic" in imagegen.style_text(["synthwave_open"])
    look = imagegen.prompt_texts(conf, "draft", ["synthwave_open"], {"grid": "a neon grid across the sky"})[1]
    assert "surfaces and a neon grid across the sky, cinematic" in look


def test_swap_a_part_reaches_the_workflow_and_the_records(comfy):
    run = imagegen.generate("fox", "wallpaper_sdxl", parts={"sky": SKY})
    suffix = imagegen.list_presets()["wallpaper_sdxl"]["suffix"]
    want = "fox" + suffix + ", " + SYNTHWAVE.replace("retro 80s sunset colours", SKY)
    assert _prompt(comfy.workflows()[-1]) == want
    meta = json.loads(Path(run["images"][0]["path"]).with_suffix(".json").read_text())
    assert meta["parts"] == run["parts"] == {"sky": SKY} and meta["full_prompt"] == want
    assert json.loads((Path(run["run_dir"]) / "run.json").read_text())["parts"] == {"sky": SKY}


def test_no_parts_leaves_no_record(comfy):
    run = imagegen.generate("fox", "wallpaper_sdxl")
    assert "parts" not in run
    assert "parts" not in json.loads(Path(run["images"][0]["path"]).with_suffix(".json").read_text())


def test_whole_style_and_preset(comfy):
    imagegen.generate("fox", "wallpaper_sdxl", parts={"style": "soft light", "preset": "a poster"})
    assert _prompt(comfy.workflows()[-1]) == "fox, a poster, soft light"
    imagegen.generate("fox", "wallpaper_sdxl", parts={"style": "", "preset": ""})
    assert _prompt(comfy.workflows()[-1]) == "fox"


def test_an_emptied_part_leaves_no_double_comma():
    conf = imagegen.load_config()
    look = imagegen.prompt_texts(conf, "draft", ["synthwave"], {"sky": "", "interior": ""})[1]
    assert ", ," not in look and "1980s, glowing pink" in look


@pytest.mark.parametrize("parts, message", [
    ({"skyy": "x"}, r"unknown part skyy \(parts in this run: style, preset, interior, sky\)"),
    ({"style": "x", "sky": "y"}, "whole style"),
])
def test_bad_parts_queue_nothing(comfy, parts, message):
    with pytest.raises(ValueError, match=message):
        imagegen.generate("fox", "wallpaper_sdxl", parts=parts)
    assert not comfy.workflows()


def test_no_style_text_to_swap(comfy):
    with pytest.raises(ValueError, match="no style text"):
        imagegen.generate("fox", "draft", parts={"style": "x"})


def test_a_part_in_two_styles_needs_the_style_name(add_config):
    add_config(styles={"a": {"suffix": "{sky} one", "parts": {"sky": "red"}},
                       "b": {"suffix": "{sky} two", "parts": {"sky": "blue"}}})
    conf = imagegen.load_config()
    with pytest.raises(ValueError, match=r"say a\.sky or b\.sky"):
        imagegen.prompt_texts(conf, "draft", ["a", "b"], {"sky": "green"})
    assert imagegen.prompt_texts(conf, "draft", ["a", "b"], {"b.sky": "green"})[1] == "red one, green two"
    assert imagegen.prompt_texts(conf, "draft", ["a"], {"sky": "green"})[1] == "green one"


def test_preset_parts(comfy, add_config):
    add_config(presets={"draft": {"suffix": ", {shot}", "parts": {"shot": "close up"}}})
    imagegen.generate("fox", "draft")
    assert _prompt(comfy.workflows()[-1]) == "fox, close up"
    imagegen.generate("fox", "draft", parts={"shot": "wide shot"})
    assert _prompt(comfy.workflows()[-1]) == "fox, wide shot"


@pytest.mark.parametrize("piece, message", [
    ({"suffix": "{sky}"}, "parts has no sky"),
    ({"suffix": "x", "parts": {"sky": "y"}}, "not in the suffix"),
    ({"suffix": "{style}", "parts": {"style": "y"}}, "can't be called style"),
])
def test_config_mistakes_are_reported(piece, message):
    with pytest.raises(ValueError, match=message):
        imagegen.piece_parts(piece, "style x")


def test_parse_parts():
    assert imagegen.parse_parts(["sky=a = b, c", "interior="]) == {"sky": "a = b, c", "interior": ""}
    assert imagegen.parse_parts(["sky=a", "sky=b"], many=True) == {"sky": ["a", "b"]}
    for bad in (["sky"], ["=x"], ["sky=a", "sky=b"]):
        with pytest.raises(ValueError):
            imagegen.parse_parts(bad)


def test_cli_and_gen_styles(comfy, capsys):
    assert imagegen.main(["fox", "-p", "wallpaper_sdxl", "--part", f"sky={SKY}"]) == 0
    assert SKY in _prompt(comfy.workflows()[-1])
    capsys.readouterr()
    imagegen.main(["styles"])
    out = capsys.readouterr().out
    assert "part sky = retro 80s sunset colours" in out and "{sky}" not in out


def test_vary_keeps_the_images_parts_unless_the_style_changes(comfy):
    run = imagegen.generate("fox", "wallpaper_sdxl", parts={"sky": SKY})
    imagegen.vary(run["images"][0]["path"], count=1)
    assert SKY in _prompt(comfy.workflows()[-1])
    imagegen.vary(run["images"][0]["path"], count=1, styles=["storybook"])
    assert SKY not in _prompt(comfy.workflows()[-1])


def test_mcp(comfy):
    mcp_server.generate("fox", "wallpaper_sdxl", parts={"sky": SKY}, preview=False)
    assert SKY in _prompt(comfy.workflows()[-1])
    st = mcp_server.list_styles()["synthwave"]
    assert st["text"] == SYNTHWAVE and st["parts"]["sky"] == "retro 80s sunset colours"


def test_daily_show_and_run(comfy, daily_conf, capsys):  # noqa: F811
    daily_conf(preset="wallpaper_sdxl", cast=[], style="synthwave")
    assert daily.main(["--show", "--part", f"sky={SKY}"]) == 0
    out = capsys.readouterr().out
    assert "look:" in out and SKY in out
    run = daily.run(set_wallpaper=False, parts={"sky": SKY})
    assert SKY in _prompt(comfy.workflows()[-1]) and run["parts"] == {"sky": SKY}
    with pytest.raises(ValueError, match="unknown part"):
        daily.plan(parts={"skyy": "x"})


def test_daily_with_a_ref_swaps_the_part_in_its_prompt(comfy, daily_conf, make_image):  # noqa: F811
    ref = make_image("ref.png")
    daily_conf(cast=[], ref=str(ref), style="synthwave")
    p = daily.plan(parts={"sky": SKY, "preset": "a poster"})
    assert SKY in p["prompt"] and p["gen_parts"] == {"preset": "a poster"}


def test_sweep_compares_wordings(comfy):
    run = sweep.sweep("fox", ["draft"], styles=["synthwave"], parts={"sky": ["default", SKY]}, seed=5, interval=0.01)
    prompts = [_prompt(w) for w in comfy.workflows()]
    assert prompts == ["fox, " + SYNTHWAVE, "fox, " + SYNTHWAVE.replace("retro 80s sunset colours", SKY)]
    assert run["sweep"]["cols"] == ["sky: default", f"sky: {SKY}"]
    assert run["preset"] == "sweep: 2 sky"


def test_sweep_plan_labels_rows_and_skips():
    conf = imagegen.load_config()
    long = "a very long wording that goes on and on well past the end of a column label, "
    pl = sweep.plan("fox", ["draft"], conf, styles=[["synthwave"]], parts={"sky": [long + "A", long + "B"]})
    assert [c.split()[1] for c in pl["cols"]] == ["#1", "#2"]
    pl = sweep.plan("fox", ["draft"], conf, styles=[["synthwave"], []], parts={"sky": ["default", SKY]}, rows="sky")
    assert pl["row_axis"] == "part:sky"
    skipped = [c for c in pl["cells"] if c["skip"]]
    assert len(skipped) == 1 and "no part sky" in skipped[0]["skip"] and skipped[0]["styles"] == []
    with pytest.raises(ValueError, match="unknown part skyy"):
        sweep.plan("fox", ["draft"], conf, styles=[["synthwave"]], parts={"skyy": ["a", "b"]})
    with pytest.raises(ValueError, match="whole style"):
        sweep.plan("fox", ["draft"], conf, styles=[["synthwave"]], parts={"style": ["a", "b"], "sky": ["c"]})


@pytest.mark.parametrize("style", ["soft light", "synthwave"])
def test_daily_with_a_ref_rejects_unknown_names(daily_conf, make_image, style):  # noqa: F811
    daily_conf(cast=[], ref=str(make_image("ref.png")), style=style)
    with pytest.raises(ValueError, match="unknown part skyy"):
        daily.plan(parts={"skyy": "x"})


def test_daily_with_a_ref_reports_a_shared_name_and_records_parts(comfy, daily_conf, make_image,  # noqa: F811
                                                                 add_config, monkeypatch):
    ref = str(make_image("ref.png"))
    daily_conf(cast=[], ref=ref, style="synthwave")
    run = daily.run(set_wallpaper=False, parts={"sky": SKY})
    assert json.loads((Path(run["run_dir"]) / "run.json").read_text())["daily"]["parts"] == {"sky": SKY}
    real = imagegen.load_config

    def load():
        conf = real()
        conf["presets"]["wallpaper_ref"].update(suffix=", {sky}", parts={"sky": "dusk"})
        return conf
    monkeypatch.setattr(imagegen, "load_config", load)
    with pytest.raises(ValueError, match=r"say wallpaper_ref\.sky or synthwave\.sky"):
        daily.plan(parts={"sky": "x"})


def test_vary_on_another_preset_drops_the_preset_swap(comfy):
    run = imagegen.generate("fox", "wallpaper_sdxl", parts={"preset": "a poster", "sky": SKY})
    imagegen.vary(run["images"][0]["path"], count=1, preset="wallpaper_ultrawide_sdxl")
    prompt = _prompt(comfy.workflows()[-1])
    assert "a poster" not in prompt and SKY in prompt


def test_sweep_cell_without_the_part_says_na_and_rows_preset_is_the_model():
    conf = imagegen.load_config()
    pl = sweep.plan("fox", ["draft"], conf, styles=[["synthwave"], []], parts={"sky": ["a", "b"]})
    assert [c["label"] for c in pl["cells"] if not c["skip"] and not c["styles"]] == ["none · sky: n/a"]
    pl = sweep.plan("fox", ["draft", "dreamshaper"], conf, parts={"preset": ["default", "x"]}, rows="preset")
    assert pl["row_axis"] == "preset"


def test_sweep_cli(comfy):
    assert sweep.main(["fox", "-p", "draft", "--style", "synthwave", "--part", "sky=default",
                       "--part", f"sky={SKY}"]) == 0
    assert len(comfy.workflows()) == 2
