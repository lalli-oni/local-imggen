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
    assert c["status"] == "warn" and "ReferenceLatent (in flux2_klein_edit.json, flux2_klein_lora_edit.json, flux2_klein_ref_upscale.json, flux_kontext.json)" in c["detail"]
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
