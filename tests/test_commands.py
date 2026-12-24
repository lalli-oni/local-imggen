"""The newer command names: each is another way into an existing command, so check the routing."""
import subprocess

import pytest

import bakeoff
import daily
import imagegen
import projects
import sweep


@pytest.fixture
def routed(monkeypatch):
    calls = []
    for name, mod in (("sweep", sweep), ("bakeoff", bakeoff), ("daily", daily)):
        monkeypatch.setattr(mod, "main", lambda argv, prog=None, _n=name: calls.append((_n, argv)) or 0)
    return calls


@pytest.mark.parametrize("argv, to, passed", [
    (["a fox", "--preset", "klein,qwen"], "sweep", None),
    (["a fox", "--steps", "4,8"], "sweep", None),
    (["--seed", "3", "a fox", "-p", "klein"], "sweep", None),
    (["a fox"], "bakeoff", ["--t2i", "a fox"]),
    (["a fox", "a hen", "-p", "klein", "-n", "1"], "bakeoff", ["--t2i", "a fox", "a hen", "-p", "klein", "-n", "1"]),
    (["--t2i", "--ref", "r.png", "--ref-prompt", "s"], "bakeoff", ["--t2i", "--ref", "r.png", "--ref-prompt", "s"]),
    (["--edit", "a.png", "wave", "--preset", "klein"], "bakeoff", ["a.png", "wave", "--preset", "klein"]),
    (["--rebuild", "folder"], "bakeoff", None),
    (["wave", "--edit", "a.png"], "bakeoff", ["a.png", "wave"]),
    (["--edit=a.png", "wave"], "bakeoff", ["a.png", "wave"]),
])
def test_compare_routes(routed, argv, to, passed):
    assert imagegen.main(["compare", *argv]) == 0
    assert routed == [(to, argv if passed is None else passed)]


def test_compare_runs_a_grid_and_an_edit(comfy, make_image, capsys):
    assert imagegen.main(["compare", "a fox", "--preset", "draft", "--count", "2", "--seed", "1"]) == 0
    assert len(comfy.workflows()) == 2
    assert imagegen.main(["compare", "--edit", str(make_image()), "wave", "--preset", "klein", "-n", "1"]) == 0
    assert len(comfy.workflows()) == 3


def test_compare_without_arguments_shows_usage(capsys):
    assert imagegen.main(["compare"]) == 2
    assert "gen compare" in capsys.readouterr().out


def test_wallpaper(routed, monkeypatch, capsys):
    ran = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: ran.append(cmd) or subprocess.CompletedProcess(cmd, 0))
    monkeypatch.setattr(imagegen, "set_wallpaper", lambda p: f"set {p}")
    assert imagegen.main(["wallpaper", "today", "--no-set"]) == 0
    assert imagegen.main(["wallpaper", "preview", "--date", "2026-12-24"]) == 0
    assert routed == [("daily", ["--no-set"]), ("daily", ["--show", "--date", "2026-12-24"])]
    assert imagegen.main(["wallpaper", "schedule", "on", "--at", "08:00"]) == 0
    assert ran[0][1].endswith("windows/daily-task.sh") and ran[0][2:] == ["on", "--at", "08:00"]
    assert imagegen.main(["wallpaper", "set", "x.png"]) == 0
    assert "set x.png" in capsys.readouterr().out
    assert imagegen.main(["wallpaper"]) == 2


def test_edit_box_repaints_like_vary(monkeypatch):
    seen = []
    monkeypatch.setattr(imagegen, "vary", lambda *a, **kw: seen.append((a, kw)) or {})
    monkeypatch.setattr(imagegen, "_print_run", lambda run, o: None)
    assert imagegen.main(["edit", "s.png", "a small crab", "--box", "0,0,0.5,0.5", "-s", "0.9"]) == 0
    args, kw = seen[0]
    assert args[:4] == ("s.png", 1, 0.9, "a small crab") and args[5] is None  # preset: the image's own
    assert kw["box"] == "0,0,0.5,0.5"


@pytest.mark.parametrize("extra", [["--strength", "0.5"], ["--box", "0,0,1,1", "--ref", "r.png"]])
def test_edit_rejects_flags_that_do_not_go_together(extra):
    with pytest.raises(SystemExit):
        imagegen.main(["edit", "s.png", "x", *extra])


def test_project_draw_and_asset_group(comfy, make_image, capsys, tmp_path):
    assert projects.main(["new", "fox", "--prompt", "a fox"]) == 0
    assert projects.main(["draw", "fox", "-n", "1"]) == 0
    assert projects.main(["asset", "add", "fox", str(make_image()), "--as", "icon/fox"]) == 0
    assert projects.main(["asset", "keep", "fox", "icon/fox"]) == 0
    folder = tmp_path / "in"
    folder.mkdir()
    (folder / "notes.md").write_text("hi")
    capsys.readouterr()
    assert projects.main(["asset", "import", "fox", str(folder)]) == 0
    assert "gen project asset import fox" in capsys.readouterr().out
    assert projects.main(["asset"]) == 2
    assert projects.main(["asset", "drop", "fox"]) == 2
