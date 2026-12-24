"""#56: gen daily repaints the stand-in Claude finds, and falls back to the Qwen swap when anything goes wrong.
The claude here is a stub script: no test calls the real one (conftest sets IMAGEGEN_CLAUDE=none)."""
import json
import os
import sys
from pathlib import Path

import pytest
from PIL import Image

import appserve
import daily
import imagegen
import standin
from test_daily import _wallpaper_calls, daily_conf, on_c_drive, tulu  # noqa: F401 - fixtures

OUTLINE = [[20, 10], [40, 10], [40, 30], [20, 30]]
ON = {"preset": "wallpaper_klein_lora"}  # off in config.toml


@pytest.fixture
def claude(tmp_path, monkeypatch):
    """A stub claude: claude(reply=...) sets the reply text; .calls() = [{argv, stdin, files}]."""
    log = tmp_path / "claude-calls.jsonl"
    exe = tmp_path / "claude.exe"

    class Stub:
        def __call__(self, reply=None, stdout=None, code=0):
            if stdout is None:
                stdout = json.dumps({"is_error": False, "result": reply})
            exe.write_text(f"""#!{sys.executable}
import json, os, sys
with open({str(log)!r}, "a") as f:
    f.write(json.dumps({{"argv": sys.argv[1:], "stdin": sys.stdin.read(), "files": sorted(os.listdir("."))}}) + "\\n")
print({stdout!r})
sys.exit({code})
""")
            exe.chmod(0o755)

        def calls(self):
            return [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []

    stub = Stub()
    stub(reply=json.dumps({"outline": OUTLINE, "doing": "leaping over a rope."}))
    monkeypatch.setenv("IMAGEGEN_CLAUDE", str(exe))
    return stub


@pytest.fixture
def plain(daily_conf):
    daily_conf(themes=["on a beach"], months={}, weekdays={}, repaint=ON)


def _classes(wf):
    return [n["class_type"] for n in wf.values()]


def _meta():
    [run] = [r for r in imagegen.recent_runs(5) if "-daily-" in r["run_dir"]][:1]
    return Path(run["run_dir"]), json.loads((Path(run["run_dir"]) / "run.json").read_text())


def test_repaints_the_stand_in(tulu, plain, claude, comfy, on_c_drive, stub_calls, out_dir):
    assert imagegen.main(["daily", "--wait", "5"]) == 0
    scene, fix = comfy.workflows()
    assert _classes(scene).count("TextEncodeQwenImage21") == 1 and "LoadImage" not in _classes(scene)
    assert "ImageScale" not in _classes(scene)  # no cast pass, no upscale
    assert "SetLatentNoiseMask" in _classes(fix) and "LoraLoaderModelOnly" in _classes(fix)
    scale = next(n["inputs"] for n in fix.values() if n["class_type"] == "ImageScale")
    assert (scale["width"], scale["height"]) == (3840, 2160)
    text = next(n["inputs"]["text"] for n in fix.values() if n["class_type"] == "CLIPTextEncode")
    assert text.startswith("tulu_lora, a small lil tulu, leaping over a rope, matching")
    assert "four tentacles over the mouth" in text

    [call] = claude.calls()
    assert call["files"] == ["scene.png"]  # nothing but this run's scene
    argv = call["argv"]
    assert "--safe-mode" in argv and argv[argv.index("--tools") + 1] == "Read" and "--bare" not in argv
    assert "on a beach" in call["stdin"] and "a small cute cartoon creature" in call["stdin"]
    assert not list(out_dir.rglob(".standin-*"))

    run_dir, meta = _meta()
    assert meta["preset"] == "wallpaper_klein_lora" and len(meta["daily"]["repaint"]["outline"]) == 4
    [im] = meta["images"]
    assert im["path"].endswith("-crt.png")  # the day's post steps go on the finished image...
    assert not list(Path(meta["daily"]["repaint"]["scene_run"]).glob("*-crt.png"))  # ...not on the scene
    assert len(_wallpaper_calls(stub_calls)) == 1
    runs = [appserve.is_wallpaper(json.loads((Path(r["run_dir"]) / "run.json").read_text()))
            for r in imagegen.recent_runs(5)]
    assert sorted(runs) == [False, True]  # the scene with the stand-in is no wallpaper


def test_scene_is_the_one_the_swap_would_draw(tulu, plain, claude, comfy, on_c_drive):
    claude(reply='{"outline": null}')
    assert imagegen.main(["daily", "--wait", "5"]) == 0
    scene, swap = comfy.workflows()
    assert all(swap[nid]["inputs"] == node["inputs"] for nid, node in scene.items() if node["class_type"] != "SaveImage")


@pytest.mark.parametrize("stub, reason", [
    ({"reply": '{"outline": null}'}, "could not tell"),
    ({"reply": "sorry, no"}, "not the JSON"),
    ({"reply": '{"outline": [[0, 0], [64, 0], [64, 48], [0, 48]]}'}, "not believable"),
    ({"reply": '{"outline": [[5, 5], [900, 5], [900, 900]]}'}, "not inside"),
    ({"reply": '{"outline": [[5, 5], [30, 30]]}'}, "only 2 points"),
    ({"stdout": json.dumps({"is_error": True, "result": "Please run /login"})}, "/login"),
    ({"stdout": "", "code": 1}, "exited 1"),
])
def test_falls_back_to_the_swap(tulu, plain, claude, comfy, on_c_drive, stub_calls, out_dir, stub, reason):
    claude(**stub)
    assert imagegen.main(["daily", "--wait", "5"]) == 0
    scene, swap = comfy.workflows()
    assert _classes(swap).count("TextEncodeQwenImage21") == 2
    run_dir, meta = _meta()
    assert meta["preset"] == "wallpaper_cast" and reason in meta["daily"]["repaint"]["fell_back"]
    assert reason in (out_dir / "daily.log").read_text()
    assert len(_wallpaper_calls(stub_calls)) == 1


def test_no_claude_skips_the_scene_job(tulu, plain, comfy, on_c_drive, monkeypatch, out_dir):
    monkeypatch.setenv("IMAGEGEN_CLAUDE", "/nowhere/claude.exe")
    assert imagegen.main(["daily", "--wait", "5"]) == 0
    assert len(comfy.workflows()) == 1
    assert "claude not found" in (out_dir / "daily.log").read_text()


@pytest.mark.parametrize("change", [{"repaint": {"preset": ""}}, {"count": 2}, {"stand_in": ""},
                                    {"repaint": {"preset": "wallpaper_klein_lora", "character": "mitts"}},
                                    {"ref": "tulu.png"}])
def test_days_without_a_repaint(tulu, claude, daily_conf, change, make_image, out_dir):
    make_image(out_dir / "tulu.png")
    daily_conf(**{"themes": ["on a beach"], "months": {}, "weekdays": {}, "repaint": ON, **change})
    assert daily.plan()["repaint"] is None


def test_off_in_the_shipped_config(tulu, claude, daily_conf):
    daily_conf(themes=["on a beach"], months={}, weekdays={})
    assert daily.plan()["repaint"] is None


def test_the_repaint_flag_turns_it_on_for_one_run(tulu, claude, daily_conf, comfy, on_c_drive):
    daily_conf(themes=["on a beach"], months={}, weekdays={})
    assert imagegen.main(["daily", "--repaint", "--wait", "5"]) == 0
    assert len(comfy.workflows()) == 2 and len(claude.calls()) == 1
    assert _meta()[1]["preset"] == "wallpaper_klein_lora"


def test_unknown_repaint_key(tulu, daily_conf):
    daily_conf(repaint={"presett": "x"})
    with pytest.raises(ValueError, match="presett"):
        daily.settings()


def test_mask_is_the_outline_grown(tmp_path):
    triangle = [(30, 20), (70, 20), (50, 60)]
    bare = Image.open(standin.draw_mask((100, 100), triangle, 0, tmp_path / "a.png"))
    grown = Image.open(standin.draw_mask((100, 100), triangle, 0.1, tmp_path / "b.png"))  # 4 px all round
    assert bare.getpixel((50, 30)) == grown.getpixel((50, 30)) == 255
    assert bare.getpixel((32, 45)) == 0  # inside the bounding box, outside the shape
    for outside in ((50, 17), (27, 20), (50, 63)):
        assert bare.getpixel(outside) == 0 and grown.getpixel(outside) == 255
    assert grown.getpixel((5, 5)) == 0 and grown.getpixel((32, 55)) == 0


def test_command_writes_an_overlay(claude, make_image, out_dir, capsys):
    scene = make_image(out_dir / "scene.png")  # 64x48 or larger
    assert standin.main([str(scene), str(out_dir / "nope.png")]) == 1  # one bad path does not stop the other
    assert (out_dir / "scene-outline.png").is_file() and (out_dir / "scene-standin-mask.png").is_file()
    assert "scene-outline.png" in capsys.readouterr().out


def test_npm_shim_runs_through_cmd():
    cmd, *rest = standin._command("/mnt/c/x/claude.cmd", "")
    assert cmd.endswith("cmd.exe") and rest[:2] == ["/c", "C:\\x\\claude.cmd"]


def test_show_mentions_the_repaint(tulu, claude, plain, capsys):
    assert imagegen.main(["daily", "--show"]) == 0
    assert "repaint: first tries wallpaper_klein_lora" in capsys.readouterr().out
    assert claude.calls() == []
