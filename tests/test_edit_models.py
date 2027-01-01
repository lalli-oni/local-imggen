"""FLUX.2 klein and Qwen-Image-2.1 presets (#40): workflow filling for text-to-image and edit,
no img2img for unet presets, overrides a workflow can't use, doctor's opt-in handling."""
import io
import json
from pathlib import Path

import pytest
from PIL import Image

import doctor
import imagegen


def _node(wf, class_type):
    return next(n["inputs"] for n in wf.values() if n["class_type"] == class_type)


def test_klein_edit_fills_workflow(comfy, make_image):
    run = imagegen.edit(str(make_image(size=(1920, 1080))), "make it wave", count=2, preset="klein", seed=5)
    wfs = comfy.workflows()
    assert [_node(wf, "RandomNoise")["noise_seed"] for wf in wfs] == [5, 6]
    wf = wfs[0]
    assert _node(wf, "UNETLoader")["unet_name"] == "flux-2-klein-4b-fp8.safetensors"
    assert _node(wf, "CLIPLoader") == {"clip_name": "qwen_3_4b.safetensors", "type": "flux2", "device": "default"}
    assert _node(wf, "CLIPTextEncode")["text"] == "make it wave"
    assert _node(wf, "Flux2Scheduler") == {"steps": 4, "width": 1392, "height": 752}
    assert _node(wf, "EmptyFlux2LatentImage")["width"] == 1392
    # the source goes in as a reference latent on both the prompt and the zeroed negative
    assert sum(n["class_type"] == "ReferenceLatent" for n in wf.values()) == 2
    uploaded = comfy.uploads[_node(wf, "LoadImage")["image"]]
    assert Image.open(io.BytesIO(uploaded)).size == (1392, 752)
    assert "-klein-edit-src-make-it-wave" in run["run_dir"]
    assert all(im["seconds"] >= 0 for im in run["images"])


def test_klein_text_to_image(comfy):
    imagegen.generate("a lighthouse", "klein", seed=1, width=1344, height=768)
    wf = comfy.workflows()[0]
    assert _node(wf, "Flux2Scheduler") == {"steps": 4, "width": 1344, "height": 768}
    assert _node(wf, "CLIPTextEncode")["text"] == "a lighthouse"
    assert not any(n["class_type"] == "CheckpointLoaderSimple" for n in wf.values())


def test_qwen_edit_fills_workflow(comfy, make_image):
    imagegen.edit(str(make_image()), "make it wave", preset="qwen", seed=3, steps=30)
    wf = comfy.workflows()[0]
    assert _node(wf, "UNETLoader") == {"unet_name": "qwen_image_2.1_bf16.safetensors", "weight_dtype": "fp8_e4m3fn"}
    assert _node(wf, "CLIPLoader")["type"] == "qwen_image"
    enc = _node(wf, "TextEncodeQwenImage21")
    assert enc["prompt"] == "make it wave" and enc["resolution"] == 1024 and enc["negative_prompt"] == ""
    assert enc["images.image_1"][0] in wf and wf[enc["images.image_1"][0]]["class_type"] == "LoadImage"
    ks = _node(wf, "KSampler")
    assert (ks["seed"], ks["steps"], ks["cfg"]) == (3, 30, 1.0)
    assert ks["latent_image"] == [next(k for k, n in wf.items() if n["class_type"] == "TextEncodeQwenImage21"), 2]


def test_qwen_text_to_image(comfy):
    imagegen.generate("a lighthouse", "qwen", seed=1, cfg=2.5, negative="fog")
    wf = comfy.workflows()[0]
    assert _node(wf, "KSampler")["cfg"] == 2.5
    assert _node(wf, "TextEncodeQwenImage21")["negative_prompt"].startswith("fog")
    assert _node(wf, "EmptyLatentImage")["width"] == 1024


def test_unet_presets_have_no_vary(comfy, make_image):
    src = str(make_image())
    for preset in ("klein", "qwen"):
        with pytest.raises(ValueError, match=f"no img2img.*-p {preset}"):
            imagegen.vary(src, prompt="x", preset=preset)
        with pytest.raises(ValueError, match="no inpaint"):
            imagegen.vary(src, prompt="x", preset=preset, mask=src)
    assert comfy.workflows() == []
    assert imagegen.mode_workflow({"workflow": "a.json"}, "img2img_workflow") == "sdxl_img2img.json"
    assert imagegen.mode_workflow({"workflow": "a.json", "unet": "u"}, "img2img_workflow") is None
    assert imagegen.mode_workflow({"workflow": "a.json", "unet": "u", "img2img_workflow": "b.json"},
                                  "img2img_workflow") == "b.json"


def test_overrides_the_workflow_cannot_use_are_noted_and_ignored(comfy, make_image, capsys):
    """Not an error: a project keeps its cfg/negative when switched to klein, and must still run."""
    imagegen.edit(str(make_image()), "x", preset="klein", guidance=3.0)
    assert "flux2_klein_edit.json has no guidance, ignoring it" in capsys.readouterr().err
    imagegen.generate("x", "klein", cfg=3.0, negative="fog")
    assert "flux2_klein_t2i.json has no cfg, negative, ignoring them" in capsys.readouterr().err
    assert len(comfy.workflows()) == 2


def test_vary_of_a_klein_image_falls_back_to_draft(comfy, capsys):
    run = imagegen.generate("a fox", "klein", seed=1)
    run2 = imagegen.vary(run["images"][0]["path"], count=1)
    assert run2["preset"] == "draft" and run2["prompt"] == "a fox"
    assert "preset 'klein' has no img2img, using draft" in capsys.readouterr().err
    with pytest.raises(ValueError, match="no img2img"):  # but an explicit -p klein is an error
        imagegen.vary(run["images"][0]["path"], preset="klein")


def test_cli_edit_with_preset(comfy, make_image, capsys):
    assert imagegen.main(["edit", str(make_image()), "make it wave", "-p", "qwen", "--steps", "40"]) == 0
    assert _node(comfy.workflows()[0], "KSampler")["steps"] == 40


def test_doctor_opt_in_presets(comfy):
    conf = imagegen.load_config()
    comfy.models["diffusion_models"] = ["flux1-dev-kontext_fp8_scaled.safetensors"]
    comfy.models["text_encoders"] = ["clip_l.safetensors", "t5xxl_fp8_e4m3fn_scaled.safetensors"]
    checks = {c["name"]: c for c in doctor.check_models(conf, api_up=True)}
    klein = checks["model flux-2-klein-4b-fp8.safetensors"]
    assert klein["status"] == "warn" and klein["fix"] == "opt-in download: ~/imagegen/models/flux2-klein.sh"
    qwen = checks["model qwen3vl_8b_bf16.safetensors"]
    assert qwen["status"] == "warn" and "qwen-image-2.1.sh" in qwen["fix"]
    assert checks["model sd_xl_base_1.0.safetensors"]["status"] == "ok"
    # klein/qwen don't use the global SDXL checkpoint, so it isn't checked (or blamed on their scripts) for them
    only = {**conf, "presets": {k: conf["presets"][k] for k in ("klein", "qwen")}}
    assert not any("sd_xl" in c["name"] for c in doctor.check_models(only, api_up=True))
    # nodes only opt-in presets use: a warning, even in their text-to-image workflows
    comfy.nodes -= {"TextEncodeQwenImage21", "Flux2Scheduler"}
    c = doctor.check_nodes(conf, comfy.url)
    assert c["status"] == "warn" and "TextEncodeQwenImage21 (in qwen_image_21_cast_edit.json, qwen_image_21_edit.json," \
        in c["detail"]


def test_every_download_script_exists():
    for name, p in imagegen.list_presets().items():
        if "download" in p:
            assert (imagegen.ROOT / "models" / p["download"]).is_file(), name



def test_klein3_text_to_image(comfy):
    imagegen.generate("a lighthouse", "klein3", seed=4, width=1344, height=768)
    wf = comfy.workflows()[0]
    assert _node(wf, "UNETLoader")["unet_name"] == "flux3-image-klein-bf16.safetensors"
    assert _node(wf, "CLIPLoader")["clip_name"] == "qwen3vl_4b_bf16.safetensors"
    assert _node(wf, "CLIPLoader")["type"] == "flux3"
    ks = _node(wf, "KSampler")
    assert (ks["seed"], ks["steps"], ks["cfg"], ks["scheduler"]) == (4, 16, 1.0, "simple")
    shift = _node(wf, "ModelSamplingFlux")
    assert shift["max_shift"] == shift["base_shift"] == 2.77259  # ln(16): BFL's alpha 16
    assert (shift["width"], shift["height"]) == (1344, 768)
    assert _node(wf, "EmptyFlux2LatentImage")["width"] == 1344
    assert _node(wf, "CLIPTextEncode")["text"] == "a lighthouse"


def test_klein3_per_cell_steps_override(comfy):
    imagegen.generate("a lighthouse", "klein3", seed=1, steps=8)
    assert _node(comfy.workflows()[0], "KSampler")["steps"] == 8


def test_klein3_edit_passes_the_image_as_a_reference(comfy, make_image):
    imagegen.edit(str(make_image(size=(1920, 1080))), "make it wave", preset="klein3", seed=2)
    wf = comfy.workflows()[0]
    ref = next(n["inputs"] for n in wf.values() if n["class_type"] == "ReferenceMultiLatent")
    assert wf[ref["images.image0"][0]]["class_type"] == "LoadImage"
    assert ref["resolution"] == "resize" and ref["resolution.megapixels"] == 1.0  # tulu's /object_info, 2026-11-25
    ks = _node(wf, "KSampler")
    assert ks["positive"][1] == 0 and ks["negative"][1] == 1  # ReferenceMultiLatent returns both conditionings
    lat = _node(wf, "EmptyFlux2LatentImage")  # the edit keeps the source's shape (scaled to a pixel budget)
    assert abs(lat["width"] / lat["height"] - 1920 / 1080) < 0.1


def test_klein3_doctor_says_how_to_get_the_gated_files(comfy):
    comfy.models["diffusion_models"] = []
    checks = {c["name"]: c for c in doctor.check_models(imagegen.load_config(), api_up=True)}
    c = checks["model flux3-image-klein-bf16.safetensors"]
    assert c["status"] == "warn" and "models/flux3-klein.sh" in c["fix"] and "huggingface/token" in c["fix"]
    assert "huggingface/token" not in checks["model flux-2-klein-4b-fp8.safetensors"]["fix"]


def test_gated_hint_only_when_every_script_is_gated(comfy):
    comfy.models["vae"] = []
    c = {c["name"]: c for c in doctor.check_models(imagegen.load_config(), api_up=True)}["model flux2-vae.safetensors"]
    assert "flux2-klein.sh" in c["fix"] and "huggingface/token" not in c["fix"]  # klein4B's script is public


# ---- Boogu-Image-0.1 (compared against klein3 and qwen)

def test_boogu_text_to_image(comfy):
    imagegen.generate("a lighthouse", "boogu", seed=3, width=1344, height=768)
    wf = comfy.workflows()[0]
    assert _node(wf, "UNETLoader")["unet_name"] == "boogu_image_turbo_fp8_scaled.safetensors"
    clip = _node(wf, "CLIPLoader")
    assert (clip["clip_name"], clip["type"]) == ("qwen3vl_8b_fp8_scaled.safetensors", "boogu")
    ks = _node(wf, "KSampler")  # the ComfyUI template: 4 steps, cfg 1, lcm + sgm_uniform, zeroed negative
    assert (ks["seed"], ks["steps"], ks["cfg"], ks["sampler_name"], ks["scheduler"]) == (3, 4, 1.0, "lcm", "sgm_uniform")
    assert wf[ks["negative"][0]]["class_type"] == "ConditioningZeroOut"
    # fp8 weights compute in fp16 by default on this GPU, and Boogu gave NaN (black) images there: force bf16
    assert wf[ks["model"][0]]["class_type"] == "ModelComputeDtype" and wf[ks["model"][0]]["inputs"]["dtype"] == "bf16"
    assert (_node(wf, "EmptyLatentImage")["width"], _node(wf, "EmptyLatentImage")["height"]) == (1344, 768)
    assert _node(wf, "CLIPTextEncode")["text"] == "a lighthouse"


def test_boogu_edit_passes_one_image_and_samples_with_cfg(comfy, make_image):
    imagegen.edit(str(make_image(size=(1920, 1080))), "make it wave", preset="boogu_edit", seed=5, steps=12)
    wf = comfy.workflows()[0]
    assert _node(wf, "UNETLoader")["unet_name"] == "boogu_image_edit_fp8_scaled.safetensors"
    enc = _node(wf, "TextEncodeBooguEdit")
    assert wf[enc["images.image_1"][0]]["class_type"] == "LoadImage" and enc["prompt"] == "make it wave"
    assert enc["negative_prompt"] == ""  # required by the node (tulu's ComfyUI refused the graph without it)
    sc = _node(wf, "SamplerCustom")
    assert (sc["noise_seed"], sc["cfg"]) == (5, 3.5) and sc["negative"][1] == 1
    assert _node(wf, "BasicScheduler")["steps"] == 12
    assert _node(wf, "ModelSamplingAuraFlow")["shift"] == 3.16
    assert wf[sc["model"][0]]["class_type"] == "ModelComputeDtype" and _node(wf, "ModelComputeDtype")["dtype"] == "bf16"
    lat = _node(wf, "EmptyLatentImage")  # the edit keeps the source's shape
    assert abs(lat["width"] / lat["height"] - 1920 / 1080) < 0.1


def test_boogu_edit_preset_is_edit_only_and_turbo_points_its_ref_test_at_it():
    presets = imagegen.list_presets()
    assert "workflow" not in presets["boogu_edit"] and presets["boogu"]["ref_preset"] == "boogu_edit"


def test_boogu_q4_text_to_image_uses_the_gguf_loader(comfy):
    imagegen.generate("a lighthouse", "boogu_q4", seed=3, width=1344, height=768)
    wf = comfy.workflows()[0]
    assert _node(wf, "UnetLoaderGGUF")["unet_name"] == "boogu-turbo-dit-Q4_0.gguf"
    assert not any(n["class_type"] == "UNETLoader" for n in wf.values())
    ks = _node(wf, "KSampler")
    assert (ks["steps"], ks["cfg"], ks["sampler_name"], ks["scheduler"]) == (4, 1.0, "lcm", "sgm_uniform")
    assert wf[ks["model"][0]]["class_type"] == "ModelComputeDtype"


def test_boogu_edit_q4_is_a_four_step_edit_with_one_reference(comfy, make_image):
    imagegen.edit(str(make_image(size=(1920, 1080))), "make it wave", preset="boogu_edit_q4", seed=5)
    wf = comfy.workflows()[0]
    assert _node(wf, "UnetLoaderGGUF")["unet_name"] == "boogu-edit-turbo-dit-Q4_0.gguf"
    enc = _node(wf, "TextEncodeBooguEdit")
    assert wf[enc["images.image_1"][0]]["class_type"] == "LoadImage" and enc["negative_prompt"] == ""
    ks = _node(wf, "KSampler")
    assert (ks["seed"], ks["steps"], ks["cfg"]) == (5, 4, 1.0) and ks["negative"][1] == 1


def test_boogu_gguf_doctor_points_at_the_script(comfy):
    comfy.models["diffusion_models"] = []
    checks = {c["name"]: c for c in doctor.check_models(imagegen.load_config(), api_up=True)}
    c = checks["model boogu-turbo-dit-Q4_0.gguf"]
    assert c["status"] == "warn" and "models/boogu-gguf.sh" in c["fix"]


def test_doctor_finds_gguf_files_that_comfyuis_model_list_leaves_out(comfy, tmp_path, monkeypatch):
    comfy.models["diffusion_models"] = []  # ComfyUI's /models/diffusion_models never lists .gguf files
    d = tmp_path / "models" / "diffusion_models"
    d.mkdir(parents=True)
    (d / "boogu-turbo-dit-Q4_0.gguf").write_bytes(b"x")
    monkeypatch.setattr(doctor, "COMFY_DIR", tmp_path)
    checks = {c["name"]: c for c in doctor.check_models(imagegen.load_config(), api_up=True)}
    assert checks["model boogu-turbo-dit-Q4_0.gguf"]["status"] == "ok"
    assert checks["model boogu-edit-turbo-dit-Q4_0.gguf"]["status"] == "warn"  # not on disk


def test_hidream_text_to_image(comfy):
    imagegen.generate("a lighthouse", "hidream", seed=4, width=1344, height=768)
    wf = comfy.workflows()[0]
    assert _node(wf, "CheckpointLoaderSimple")["ckpt_name"] == "hidream_o1_image_fp8_scaled.safetensors"
    assert _node(wf, "ModelNoiseScale")["noise_scale"] == 8.0
    sc = _node(wf, "SamplerCustom")
    assert (sc["noise_seed"], sc["cfg"]) == (4, 5.0)
    assert _node(wf, "BasicScheduler")["steps"] == 60
    lat = _node(wf, "EmptyHiDreamO1LatentImage")
    assert (lat["width"], lat["height"]) == (1344, 768)
    assert _node(wf, "CLIPTextEncode")["text"] == "a lighthouse"
    assert not any(n["class_type"] in ("VAELoader", "CLIPLoader", "UNETLoader") for n in wf.values())  # one checkpoint


def test_hidream_defaults_to_its_native_size_and_takes_steps(comfy):
    imagegen.generate("a lighthouse", "hidream", seed=1, steps=28)
    wf = comfy.workflows()[0]
    lat = _node(wf, "EmptyHiDreamO1LatentImage")
    assert (lat["width"], lat["height"]) == (2048, 2048)
    assert _node(wf, "BasicScheduler")["steps"] == 28


def test_hidream_edit_passes_the_image_as_a_reference(comfy, make_image):
    imagegen.edit(str(make_image(size=(1920, 1080))), "make it wave", preset="hidream", seed=2)
    wf = comfy.workflows()[0]
    ref = _node(wf, "HiDreamO1ReferenceImages")
    assert wf[ref["images.image_1"][0]]["class_type"] == "LoadImage"  # already at the edit size: no scale node
    sc = _node(wf, "SamplerCustom")
    assert sc["positive"][1] == 0 and sc["negative"][1] == 1  # the reference node returns both conditionings
    # no seam smoothing in the edit graph: its shifted passes may not line up with the reference patches
    assert not any(n["class_type"] == "HiDreamO1PatchSeamSmoothing" for n in wf.values())
    assert wf[sc["model"][0]]["class_type"] == "ModelNoiseScale"
    lat = _node(wf, "EmptyHiDreamO1LatentImage")  # the source's shape at about 4 MP (its trained size), 32 px steps
    assert lat["width"] % 32 == 0 and lat["height"] % 32 == 0
    assert abs(lat["width"] / lat["height"] - 1920 / 1080) < 0.1
    assert 3.5e6 < lat["width"] * lat["height"] < 4.5e6


def test_hidream_edit_uses_the_euler_sampler(comfy, make_image):
    imagegen.edit(str(make_image(size=(1920, 1080))), "make it wave", preset="hidream", seed=2)
    wf = comfy.workflows()[0]
    assert _node(wf, "KSamplerSelect")["sampler_name"] == "euler"  # the SDE sampler left a blocky mosaic (#125)
    assert _node(wf, "BasicScheduler")["scheduler"] == "simple"


def test_runs_have_no_debug_info_by_default(comfy):
    result = imagegen.generate("a lighthouse", "hidream", seed=3, width=1344, height=768)
    run_dir = Path(result["run_dir"])
    assert not (run_dir / "workflow.json").exists()
    assert "debug" not in json.loads((run_dir / "run.json").read_text())


def test_debug_flag_is_global_and_stripped(comfy, monkeypatch):
    monkeypatch.setattr(imagegen, "DEBUG_RUNS", False)
    imagegen.main(["--debug", "presets"])
    assert imagegen.DEBUG_RUNS is True
    monkeypatch.setattr(imagegen, "DEBUG_RUNS", False)


def test_runs_keep_the_workflow_and_comfy_version_for_debugging(comfy, monkeypatch):
    monkeypatch.setattr(imagegen, "DEBUG_RUNS", True)
    result = imagegen.generate("a lighthouse", "hidream", seed=3, width=1344, height=768)
    run_dir = Path(result["run_dir"])
    saved = json.loads((run_dir / "workflow.json").read_text())
    assert saved == comfy.workflows()[0]  # exactly what ComfyUI was given
    debug = json.loads((run_dir / "run.json").read_text())["debug"]
    assert debug["workflow_saved"] == "workflow.json" and debug["workflow_file"] == "hidream_o1_t2i.json"
    assert debug["params"]["steps"] == 60 and debug["params"]["width"] == 1344
    assert "prompt" not in debug["params"]  # the prompt is in run.json already


def test_hidream_has_no_sdxl_img2img_graphs():
    p = imagegen.list_presets()["hidream"]
    assert imagegen.mode_workflow(p, "img2img_workflow") is None
    assert imagegen.mode_workflow(p, "inpaint_workflow") is None
    assert imagegen.mode_workflow(imagegen.list_presets()["draft"], "img2img_workflow")  # SDXL presets keep them


def test_hidream_doctor_offers_the_public_download(comfy):
    comfy.models["checkpoints"] = []
    checks = {c["name"]: c for c in doctor.check_models(imagegen.load_config(), api_up=True)}
    c = checks["model hidream_o1_image_fp8_scaled.safetensors"]
    assert c["status"] == "warn" and "models/hidream-o1.sh" in c["fix"] and "huggingface/token" not in c["fix"]


def test_klein_lora_wallpaper_routes_the_model_through_the_lora(lora_tulu, comfy, make_image):
    """the guider takes the LoRA's output, in text-to-image and in the targeted edit pass."""
    imagegen.generate("tulu_lora, a taco truck", "wallpaper_klein_lora", seed=1)
    imagegen.edit(str(make_image(size=(1536, 864))), "tulu_lora waves", preset="wallpaper_klein_lora", seed=1)
    for wf in comfy.workflows():
        lora = next(k for k, n in wf.items() if n["class_type"] == "LoraLoaderModelOnly")
        assert wf[lora]["inputs"] == {"model": ["1", 0], "lora_name": "tulu_klein4b_v7.safetensors", "strength_model": 1.0}
        assert _node(wf, "CFGGuider")["model"] == [lora, 0]
    t2i = comfy.workflows()[0]
    assert _node(t2i, "Flux2Scheduler") == {"steps": 8, "width": 1536, "height": 864}
    assert _node(t2i, "ImageScale")["width"] == 3840


def test_klein3_lora_preset_loads_its_lora_in_every_graph(lora_tulu, comfy, make_image, tmp_path):
    """The sampling shift takes the LoRA's output in text-to-image, edit and inpaint, at the klein3 settings."""
    p = "wallpaper_klein3_lora"
    scene = make_image(size=(1536, 864))
    imagegen.generate("a taco truck", p, seed=1, lora_strength=0.6)
    imagegen.edit(str(scene), "tulu_lora waves", preset=p, seed=1)
    mask = imagegen.box_mask((1536, 864), "0.4,0.3,0.2,0.4", tmp_path / "m.png")
    imagegen.vary(str(scene), count=1, prompt="lil tulu", preset=p, mask=str(mask), seed=3, styles=[])
    assert len(comfy.workflows()) == 3
    for wf, strength in zip(comfy.workflows(), (0.6, 1.0, 1.0)):
        lora = next(k for k, n in wf.items() if n["class_type"] == "LoraLoaderModelOnly")
        assert wf[lora]["inputs"] == {"model": ["1", 0], "lora_name": "tulu_klein3_v2.safetensors",
                                      "strength_model": strength}
        assert _node(wf, "ModelSamplingFlux")["model"] == [lora, 0]
        assert _node(wf, "KSampler")["steps"] == 16
    t2i = comfy.workflows()[0]
    assert _node(t2i, "ImageScale")["width"] == 3840
    assert _node(t2i, "CLIPTextEncode")["text"].startswith("tulu_lora, ")


@pytest.mark.parametrize("run", ["v3", "v4"])
def test_qwen_lora_presets_differ_from_qwen_only_by_the_lora(lora_tulu, comfy, run):
    """The LoRA sits between the model loader and the cache node, so the sampler runs on the patched model."""
    imagegen.generate("tulu_lora, waving", f"qwen_lora_{run}", seed=1, lora_strength=0.0)
    imagegen.generate("tulu_lora, four tentacles over the mouth, waving", "qwen", seed=1)
    wf, plain = comfy.workflows()
    lora = next(k for k, n in wf.items() if n["class_type"] == "LoraLoaderModelOnly")
    assert wf[lora]["inputs"] == {"model": ["1", 0], "lora_name": f"tulu_qwen21_{run}.safetensors", "strength_model": 0.0}
    cache = next(k for k, n in wf.items() if n["class_type"] == "QwenImage21Cache")
    assert wf[cache]["inputs"]["model"] == [lora, 0] and _node(wf, "KSampler")["model"] == [cache, 0]
    del wf[lora]
    wf[cache]["inputs"]["model"] = ["1", 0]
    assert wf == plain


def test_klein_inpaint_repaints_only_the_mask(lora_tulu, comfy, make_image, tmp_path):
    """#56: gen vary SCENE --mask on the klein presets: noise mask on the latent, result pasted over the scene."""
    from PIL import Image
    scene = make_image(size=(1536, 864))
    mask = imagegen.box_mask((1536, 864), "0.4,0.3,0.2,0.4", tmp_path / "m.png")
    imagegen.vary(str(scene), count=1, prompt="tulu_lora, lil tulu", preset="wallpaper_klein_lora",
                  mask=str(mask), seed=3, styles=[])
    imagegen.vary(str(scene), count=1, prompt="lil tulu", preset="klein3", mask=str(mask), seed=3, styles=[])
    lora, k3 = comfy.workflows()
    for wf in (lora, k3):
        assert _node(wf, "SetLatentNoiseMask")["mask"] == [next(k for k, n in wf.items()
                                                                if n["class_type"] == "LoadImageMask"), 0]
        assert _node(wf, "ImageCompositeMasked")["destination"][0] == next(
            k for k, n in wf.items() if n["class_type"] == "LoadImage")
        assert not any(n["class_type"] == "ReferenceLatent" for n in wf.values())  # the scene is context, not a ref
    assert _node(lora, "SplitSigmasDenoise")["denoise"] == 1.0  # the preset's inpaint_denoise, not SDXL's 0.85
    assert _node(lora, "LoraLoaderModelOnly")["lora_name"] == "tulu_klein4b_v7.safetensors"
    assert _node(k3, "KSampler")["denoise"] == 1.0
    assert _node(lora, "Flux2Scheduler")["width"] % 16 == 0


def test_box_mask(tmp_path):
    from PIL import Image
    m = imagegen.box_mask((100, 50), "0.5,0,0.5,1", tmp_path / "a.png")
    im = Image.open(m)
    assert im.size == (100, 50) and im.getpixel((75, 25)) == 255 and im.getpixel((25, 25)) == 0
    assert Image.open(imagegen.box_mask((100, 50), "10,10,20,20", tmp_path / "b.png")).getpixel((15, 15)) == 255
    for bad in ("1,2,3", "90,0,20,10", "0,0,0,5", "a,b,c,d", "0.5,0.3,30,20", "0.5,0.5,0.001,0.001", "nan,0,5,5"):
        with pytest.raises(ValueError):
            imagegen.box_mask((100, 50), bad, tmp_path / "c.png")


def test_gen_mask_cli(make_image, capsys):
    img = make_image(size=(320, 180))
    assert imagegen.main(["mask", str(img), "--box", "0.1,0.1,0.3,0.3"]) == 0
    assert (img.parent / (img.stem + "-mask.png")).is_file()
    assert imagegen.main(["mask", str(img), "--box", "0.2,0.2,0.3,0.3"]) == 1  # keeps the existing mask
    assert imagegen.main(["mask", str(img), "--box", "5,5,900,9", "-o", str(img.parent / "x.png")]) == 1


def test_doctor_says_where_a_missing_lora_comes_from(comfy):
    comfy.models["loras"] = []
    check = next(c for c in doctor.check_models(imagegen.load_config(), True) if "tulu_klein4b" in c["name"])
    assert check["status"] == "warn" and "models/loras" in check["fix"] and "download" not in check["fix"]


def test_vary_box_inpaints_without_a_mask_file(lora_tulu, comfy, make_image):
    scene = make_image(size=(1536, 864))
    assert imagegen.main(["vary", str(scene), "--box", "0.4,0.3,0.2,0.4", "-p", "wallpaper_klein_lora",
                          "--style", "none", "--prompt", "tulu_lora", "-n", "1"]) == 0
    assert _node(comfy.workflows()[0], "SetLatentNoiseMask")
    assert list(scene.parent.glob(scene.stem + "-boxmask-*.png"))
    with pytest.raises(ValueError, match="not both"):
        imagegen.vary(str(scene), prompt="x", mask=str(scene), box="0,0,1,1")
