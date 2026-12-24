"""gen edit (FLUX.1 Kontext): edit-only preset, workflow filling, doctor's opt-in handling, crash handling."""
import io
import json
import os
import threading
from pathlib import Path

import pytest
from PIL import Image

import doctor
import imagegen


def _node(wf, class_type):
    return next(n["inputs"] for n in wf.values() if n["class_type"] == class_type)


def test_edit_fills_kontext_workflow(comfy, make_image):
    src = make_image(size=(1920, 1080))
    run = imagegen.edit(str(src), "make it night", count=2, seed=7, guidance=3.0, preset="kontext")
    wfs = comfy.workflows()
    assert [_node(wf, "KSampler")["seed"] for wf in wfs] == [7, 8]
    wf = wfs[0]
    assert _node(wf, "CLIPTextEncode")["text"] == "make it night"
    assert _node(wf, "FluxGuidance")["guidance"] == 3.0
    assert _node(wf, "UNETLoader")["unet_name"] == "flux1-dev-kontext_fp8_scaled.safetensors"
    assert not any(n["class_type"] == "CheckpointLoaderSimple" for n in wf.values())
    # the source is pre-sized to the Kontext size closest to 16:9, so FluxKontextImageScale is a no-op
    uploaded = comfy.uploads[_node(wf, "LoadImage")["image"]]
    assert Image.open(io.BytesIO(uploaded)).size == (1392, 752)
    meta = json.loads(Path(run["images"][0]["path"]).with_suffix(".json").read_text())
    assert meta["edit"] is True and meta["denoise"] is None and meta["negative"] == ""
    assert meta["params"]["width"] == 1392 and "checkpoint" not in meta["params"]
    assert "-kontext-edit-src-make-it-night" in run["run_dir"]
    html = (Path(run["run_dir"]) / "index.html").read_text()
    assert '"edit": true' in html


def test_kontext_size_picks_closest_aspect():
    assert imagegen.kontext_size(1000, 1000) == (1024, 1024)
    assert imagegen.kontext_size(900, 1200) == (880, 1184)
    assert imagegen.kontext_size(4000, 1000) == (1568, 672)


def test_edit_only_preset_and_bad_args(comfy, make_image):
    src = str(make_image())
    with pytest.raises(ValueError, match="edit-only"):
        imagegen.generate("x", "kontext")
    with pytest.raises(ValueError, match="edit-only"):
        imagegen.vary(src, prompt="x", preset="kontext")
    with pytest.raises(ValueError, match="can.t edit; edit presets: .*kontext"):
        imagegen.edit(src, "x", preset="draft")
    with pytest.raises(ValueError, match="does not take cfg"):
        imagegen.generate("x", "kontext", source_image=src, edit=True, cfg=3)
    with pytest.raises(ValueError, match="no mask"):
        imagegen.generate("x", "kontext", source_image=src, mask=src, edit=True)
    with pytest.raises(ValueError, match="instruction"):
        imagegen.edit(src, "  ")
    with pytest.raises(FileNotFoundError):
        imagegen.edit(src + ".missing", "x")
    assert comfy.workflows() == []


def test_vary_of_an_edit_needs_a_prompt(comfy, make_image):
    run = imagegen.edit(str(make_image()), "make it night", seed=1)
    out = run["images"][0]["path"]
    with pytest.raises(ValueError, match="came from gen edit"):
        imagegen.vary(out)
    run2 = imagegen.vary(out, count=1, prompt="a cat")
    assert run2["preset"] == "draft"


def test_cli_edit(comfy, make_image, capsys):
    assert imagegen.main(["edit", str(make_image()), "make it wave", "-n", "1", "-p", "kontext", "-g", "2.0"]) == 0
    assert "contact sheet:" in capsys.readouterr().out
    assert _node(comfy.workflows()[0], "FluxGuidance")["guidance"] == 2.0
    imagegen.main(["presets"])
    assert "kontext                (gen edit only)" in capsys.readouterr().out


def test_doctor_kontext_models_are_opt_in(comfy):
    conf = imagegen.load_config()
    comfy.models["diffusion_models"] = []
    checks = {c["name"]: c for c in doctor.check_models(conf, api_up=True)}
    c = checks["model flux1-dev-kontext_fp8_scaled.safetensors"]
    assert c["status"] == "warn" and "flux-kontext.sh" in c["fix"]
    # the same model used by a normal (non-edit) workflow would be required
    assert checks["model sd_xl_base_1.0.safetensors"]["status"] == "ok"


def test_doctor_nodes(comfy):
    conf = imagegen.load_config()
    assert doctor.check_nodes(conf, comfy.url)["status"] == "ok"
    comfy.nodes -= {"ReferenceLatent"}
    c = doctor.check_nodes(conf, comfy.url)
    assert c["status"] == "warn" and "ReferenceLatent (in flux2_klein_edit.json, flux2_klein_edit_ref.json, flux2_klein_lora_edit.json, flux2_klein_ref_upscale.json, flux_kontext.json)" in c["detail"]
    comfy.nodes -= {"KSampler"}
    assert doctor.check_nodes(conf, comfy.url)["status"] == "fail"


def test_wait_reports_a_crash_that_lost_the_job(monkeypatch):
    """ComfyUI OOM-killed mid-job: the connection drops, systemd restarts it, the job is gone."""
    c = imagegen.Comfy("http://x")
    answers = [ConnectionResetError(104, "reset"), b"{}", b'{"queue_running": [], "queue_pending": []}']

    def get(path, timeout=30):
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    monkeypatch.setattr(c, "_get", get)
    monkeypatch.setattr(imagegen.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match="restarted and lost the job.*out of RAM"):
        c.wait("p1")


def test_wait_keeps_waiting_on_a_slow_comfyui(monkeypatch, capsys):
    """#51: Qwen swapping made /history answers time out for minutes; that is "busy", not "crashed"."""
    import urllib.error
    c = imagegen.Comfy("http://x")
    done = b'{"p1": {"status": {"status_str": "success"}, "outputs": {}}}'
    answers = [TimeoutError("timed out"), urllib.error.URLError(TimeoutError("timed out"))] * 5 + [done]

    def get(path, timeout=30):
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    monkeypatch.setattr(c, "_get", get)
    monkeypatch.setattr(imagegen, "DOWN_LIMIT", -1)  # a refused connection would fail at once
    monkeypatch.setattr(imagegen.time, "sleep", lambda s: None)
    assert c.wait_entry("p1")["status"]["status_str"] == "success"
    assert capsys.readouterr().err.count("slow to answer") == 1


def test_wait_gives_up_when_comfyui_is_gone(monkeypatch):
    import urllib.error
    c = imagegen.Comfy("http://x")

    def get(path, timeout=30):
        raise urllib.error.URLError(ConnectionRefusedError(111, "refused"))
    monkeypatch.setattr(c, "_get", get)
    monkeypatch.setattr(imagegen, "DOWN_LIMIT", -1)
    monkeypatch.setattr(imagegen.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match="lost the connection"):
        c.wait_entry("p1")


def test_a_busy_spell_resets_the_down_clock(monkeypatch):
    """Refused for a while (restart), then busy loading: one more reset must not count the old outage."""
    import urllib.error
    c = imagegen.Comfy("http://x")
    clock = iter(range(0, 10_000, 10))  # every call to time.time() is 10s later
    monkeypatch.setattr(imagegen, "DOWN_LIMIT", 45)  # the outage alone (30s) and the last reset stay under it
    refused = urllib.error.URLError(ConnectionRefusedError(111, "refused"))
    done = b'{"p1": {"status": {"status_str": "success"}, "outputs": {}}}'
    answers = [refused, refused, TimeoutError("t"), TimeoutError("t"), refused, done]

    def get(path, timeout=30):
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a
    monkeypatch.setattr(c, "_get", get)
    monkeypatch.setattr(imagegen.time, "time", lambda: next(clock))
    monkeypatch.setattr(imagegen.time, "sleep", lambda s: None)
    assert c.wait_entry("p1")["status"]["status_str"] == "success"


def test_default_edit_preset_is_klein(comfy, make_image, capsys):
    """#40 bake-off: klein is the default for gen edit (and MCP edit, which passes EDIT_PRESET)."""
    assert imagegen.EDIT_PRESET == "klein"
    run = imagegen.edit(str(make_image()), "make it wave", seed=1)
    assert run["preset"] == "klein"
    assert _node(comfy.workflows()[0], "UNETLoader")["unet_name"] == "flux-2-klein-4b-fp8.safetensors"
    assert imagegen.main(["edit", str(make_image()), "make it wave"]) == 0
    assert "-klein-edit-" in capsys.readouterr().out


@pytest.mark.parametrize("exc", [TimeoutError("did not finish"), KeyboardInterrupt()])
def test_a_stopped_run_cancels_its_jobs_in_comfyui(comfy, monkeypatch, exc):
    """#51: Ctrl-C or a timeout stopped only the client; the queued Qwen jobs held ComfyUI for an hour."""
    def wait_entry(pid, timeout=None):
        comfy.running_ids = [pid]  # the first job is on the GPU, the second one waits
        raise exc
    monkeypatch.setattr(imagegen.Comfy, "wait_entry", lambda self, pid, timeout=None, idle=None: wait_entry(pid))
    with pytest.raises(type(exc)):
        imagegen.generate("a fox", "draft", count=2, seed=1)
    assert comfy.deleted == comfy.order and len(comfy.order) == 2
    assert comfy.interrupts == [{"prompt_id": comfy.order[0]}]


def test_cancel_never_raises(capsys):
    imagegen.Comfy(os.environ["IMAGEGEN_COMFY_URL"]).cancel(["p1"])  # nothing listens there
    assert "could not cancel" in capsys.readouterr().err


def test_a_hung_comfyui_is_reported_not_waited_on_for_an_hour(comfy, monkeypatch):
    """#51: an HSA alloc failure killed ComfyUI's worker; the server kept answering, nothing ran for hours."""
    monkeypatch.setattr(imagegen, "HANG_AFTER", 0.5)
    comfy.delay = 30  # the job "runs" but nothing comes from it: no websocket frames at all
    threading.Timer(0.3, lambda: setattr(comfy, "running_ids", list(comfy.order))).start()
    with pytest.raises(RuntimeError, match=r"looks hung(.|\n)*systemctl restart comfyui"):
        imagegen.generate("a fox", "draft", count=1, seed=1)
    assert comfy.deleted == comfy.order  # and its job is cancelled


def test_no_websocket_means_no_hang_check(comfy, monkeypatch):
    """Without the socket there is no sign of life to go by: wait as before."""
    monkeypatch.setattr(imagegen, "HANG_AFTER", 0.2)
    comfy.ws, comfy.delay = False, 1.0
    assert len(imagegen.generate("a fox", "draft", count=1, seed=1)["images"]) == 1


def test_a_long_job_of_someone_elses_is_not_a_hang(comfy, monkeypatch):
    """ComfyUI only sends progress to the client whose job runs: waiting behind another one is quiet."""
    monkeypatch.setattr(imagegen, "HANG_AFTER", 0.2)
    comfy.queue_running, comfy.delay = 1, 1.0  # another client's job runs while ours waits
    assert len(imagegen.generate("a fox", "draft", count=1, seed=1)["images"]) == 1


def test_ref_canvas_fits_a_portrait_ref_onto_16_9(tmp_path):
    """#51: Qwen only draws at the ref's aspect; wallpaper_ref puts the ref on a 16:9 canvas of its background."""
    from PIL import Image
    ref = tmp_path / "ref.png"
    im = Image.new("RGB", (300, 400), (255, 255, 255))
    im.paste((0, 128, 0), (100, 100, 200, 300))  # a green "character" on white
    im.save(ref)
    data, _, size = imagegen.prepare_source(ref, canvas=(1536, 864))
    out = Image.open(io.BytesIO(data))
    assert size == out.size == (1536, 864)
    assert out.getpixel((10, 10)) == (255, 255, 255) and out.getpixel((1525, 850)) == (255, 255, 255)
    assert out.getpixel((768, 432))[1] > 100  # the character, centred and whole


# ---- #169: a second reference image for edits

def _uploaded(comfy, wf, node_id):
    return comfy.uploads[wf[node_id]["inputs"]["image"]]


def test_edit_without_ref_keeps_the_plain_graph(comfy, make_image):
    """No --ref: the same graph as before, one LoadImage, no ref workflow involved."""
    for preset in ("klein", "klein3", "qwen"):
        imagegen.edit(str(make_image()), "make it wave", preset=preset, seed=1)
    for wf in comfy.workflows():
        assert [n["class_type"] for n in wf.values()].count("LoadImage") == 1


def test_klein_edit_with_a_ref_chains_a_second_reference_latent(comfy, make_image):
    src, ref = make_image("book.png", (800, 600)), make_image("thorn.png", (300, 300))
    run = imagegen.edit(str(src), "Replace the rune on the book in {images} with the shape in image 2", refs=[str(ref)], seed=2)
    [wf] = comfy.workflows()
    loaders = [n for n in wf.values() if n["class_type"] == "LoadImage"]
    assert len(loaders) == 2 and len({comfy.uploads[n["inputs"]["image"]] for n in loaders}) == 2  # two uploads
    guider = _node(wf, "CFGGuider")
    for side in ("positive", "negative"):  # both conditionings carry both reference latents
        outer = wf[guider[side][0]]
        assert outer["class_type"] == "ReferenceLatent" and wf[outer["inputs"]["conditioning"][0]]["class_type"] == "ReferenceLatent"
        assert outer["inputs"]["latent"] != wf[outer["inputs"]["conditioning"][0]]["inputs"]["latent"]
    assert "image 2" in _node(wf, "CLIPTextEncode")["text"] and "{images}" not in _node(wf, "CLIPTextEncode")["text"]
    meta = json.loads((Path(run["run_dir"]) / "run.json").read_text())
    assert meta["edit"] is True and meta["refs"][0]["path"] == str(ref) and meta["source_image"] == str(src)
    assert (Path(run["run_dir"]) / "ref-1.png").is_file()
    assert '"caption": "ref 1 · thorn.png"' in (Path(run["run_dir"]) / "index.html").read_text()


def test_klein3_edit_with_a_ref_adds_image1(comfy, make_image):
    imagegen.edit(str(make_image()), "x", preset="klein3", refs=[str(make_image("r.png"))], seed=1)
    enc = _node(comfy.workflows()[0], "ReferenceMultiLatent")
    assert "images.image0" in enc and "images.image1" in enc and enc["images.image0"] != enc["images.image1"]


def test_qwen_edit_takes_several_refs(comfy, make_image):
    refs = [str(make_image(f"r{k}.png", (100 + k, 100))) for k in range(3)]
    imagegen.edit(str(make_image()), "Use {images}", preset="qwen", refs=refs, seed=1)
    enc = _node(comfy.workflows()[0], "TextEncodeQwenImage21")
    assert enc["prompt"] == "Use images 2, 3 and 4"
    assert {f"images.image_{k}" for k in (1, 2, 3, 4)} <= set(enc)


def test_edit_ref_errors(comfy, make_image):
    src, ref = str(make_image()), str(make_image("r.png"))
    with pytest.raises(ValueError, match="takes at most 1 ref"):
        imagegen.edit(src, "x", refs=[ref, ref])  # klein
    with pytest.raises(FileNotFoundError):
        imagegen.edit(src, "x", refs=["/no/such.png"])
    with pytest.raises(ValueError, match="takes no refs; presets that do:.*klein"):
        imagegen.edit(src, "x", preset="kontext", refs=[ref])
    assert comfy.workflows() == []  # nothing was queued


def test_cli_edit_ref(comfy, make_image, capsys):
    assert imagegen.main(["edit", str(make_image()), "x", "--ref", str(make_image("r.png"))]) == 0
    assert [n["class_type"] for n in comfy.workflows()[0].values()].count("LoadImage") == 2


def test_edit_ref_is_padded_not_stretched(comfy, make_image):
    sword = make_image("sword.png", (100, 800), color=(255, 255, 255))
    im = Image.open(sword)
    im.paste((0, 0, 0), (10, 10, 90, 790))
    im.save(sword)
    imagegen.edit(str(make_image()), "x", refs=[str(sword)], seed=1)
    ref = Image.open(io.BytesIO(comfy.uploads[comfy.workflows()[0]["20"]["inputs"]["image"]])).convert("L")
    dark = ref.point(lambda v: 255 if v < 128 else 0).getbbox()
    assert abs((dark[2] - dark[0]) / (dark[3] - dark[1]) - 80 / 780) < 0.01  # the 80x780 bar keeps its shape


def test_light_cutout_ref_goes_on_black(tmp_path):
    im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    im.paste((255, 255, 255, 255), (50, 50, 150, 150))
    im.save(tmp_path / "white.png")
    out = Image.open(io.BytesIO(imagegen.prepare_ref(tmp_path / "white.png"))).convert("L")
    assert out.getextrema() == (0, 255)


def test_empty_ref_is_no_ref_and_prop_edit_is_no_cast_pass(comfy, make_image):
    imagegen.edit(str(make_image()), "x", refs=[""], seed=1)
    assert [n["class_type"] for n in comfy.workflows()[0].values()].count("LoadImage") == 1
    run = imagegen.edit(str(make_image()), "x", refs=[str(make_image("r.png"))], seed=1)
    assert json.loads((Path(run["run_dir"]) / "run.json").read_text())["cast_prompt"] is None


def test_single_ref_graph_refuses_extra_refs():
    template = json.loads((imagegen.ROOT / "workflows" / "flux2_klein_edit_ref.json").read_text())
    with pytest.raises(ValueError, match="takes one ref"):
        imagegen.expand_refs(template, 2)
