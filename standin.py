"""#56: ask Claude where the stand-in is in a finished scene, so gen daily can repaint only that box.

Uses the Claude Code already installed on Windows, called from WSL through interop (`claude.exe -p`), on the
Claude subscription login: no API key, nothing to install in WSL. Claude gets a folder that holds only a copy of
the scene, and only the Read tool. Every failure raises; gen daily then falls back to the Qwen swap.
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import imagegen

# Where Windows installs of Claude Code sit, for when the WSL PATH has no Windows entries
WINDOWS_PLACES = ("/mnt/c/Users/*/.local/bin/claude.exe",
                  "/mnt/c/Users/*/AppData/Local/Microsoft/WinGet/Links/claude.exe",
                  "/mnt/c/Users/*/AppData/Roaming/npm/claude.cmd")
MAX_AREA = 0.7    # a "stand-in" over more of the picture than this is a wrong answer
MIN_AREA = 0.005  # ...and so is a speck

QUESTION = """Read the image file scene.png in the current folder ({w}x{h} pixels). It is a finished cartoon \
wallpaper. One creature in it is a stand-in that another character will be painted over: {who}. The scene was \
drawn from this description, where that stand-in is the one doing the main action: "{scene}"

Answer with one JSON object and nothing else:
{{"box": [left, top, right, bottom], "doing": "..."}}
box: pixel coordinates around the whole stand-in, including its head, body, arms, legs, wings, tail and anything \
it holds.
doing: under 20 words on its pose, action, expression and what it holds. Do not say what kind of creature it is \
or what it looks like.
If you cannot tell which one is the stand-in, answer {{"box": null}}."""


def find_claude(configured: str = "") -> str | None:
    """The claude executable: IMAGEGEN_CLAUDE ("none" = off), else [daily.repaint] claude, else claude.exe on
    PATH, else the usual Windows install places, else claude on PATH."""
    for chosen in (os.environ.get("IMAGEGEN_CLAUDE", ""), configured):
        if chosen.strip():
            if chosen.strip() == "none":
                return None
            return shutil.which(str(imagegen.to_linux_path(chosen.strip())))
    found = shutil.which("claude.exe")
    if found:
        return found
    for pattern in WINDOWS_PLACES:
        for path in sorted(glob.glob(pattern)):
            return path
    return shutil.which("claude")


def _command(claude: str, model: str) -> list[str]:
    head = [claude]
    if claude.lower().endswith((".cmd", ".bat")):  # npm's shim: only cmd.exe can run it
        cmd = shutil.which("cmd.exe") or "/mnt/c/Windows/System32/cmd.exe"  # the PATH may lack Windows
        head = [cmd, "/c", imagegen.to_windows_path(claude) or claude]
    # --safe-mode: none of the user's hooks, CLAUDE.md or plugins, with the normal login (--bare needs an API key).
    # dontAsk + Read only: it can read this folder, and anything that would prompt is refused.
    args = ["-p", "--output-format", "json", "--safe-mode", "--strict-mcp-config", "--disallowedTools", "mcp__*",
            "--tools", "Read", "--permission-mode", "dontAsk", "--no-session-persistence"]
    return head + args + (["--model", model] if model else [])


def _answer(stdout: str) -> dict:
    """The JSON object in claude's reply (`--output-format json` wraps the reply text in "result")."""
    try:
        outer = json.loads(stdout)
        if outer.get("is_error"):
            raise ValueError(f"claude failed: {str(outer.get('result'))[:200]}")
        text = str(outer["result"])
    except (json.JSONDecodeError, AttributeError, KeyError):
        raise ValueError(f"claude gave no JSON result: {stdout[:200]!r}") from None
    m = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        found = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        found = None
    if not isinstance(found, dict):
        raise ValueError(f"claude's answer is not the JSON asked for: {text[:200]!r}")
    return found


def with_margin(box: list, size: tuple[int, int], margin: float) -> str:
    """[left, top, right, bottom] pixels, grown by `margin` of its own size on every side (a tight box leaves a
    hard edge, #56) and kept inside the image, as box_mask's "x,y,w,h"."""
    W, H = size
    try:
        left, top, right, bottom = (float(v) for v in box)
    except (TypeError, ValueError):
        raise ValueError(f"claude's box is not four numbers: {box!r}") from None
    if not (0 <= left < right <= W * 1.02 and 0 <= top < bottom <= H * 1.02):  # also catches nan
        raise ValueError(f"claude's box {box} is not inside the {W}x{H} image")
    area = (right - left) * (bottom - top) / (W * H)
    if not MIN_AREA <= area <= MAX_AREA:
        raise ValueError(f"claude's box {box} covers {area:.1%} of the image: not believable")
    dx, dy = (right - left) * margin, (bottom - top) * margin
    x, y = max(0, round(left - dx)), max(0, round(top - dy))
    return f"{x},{y},{min(W, round(right + dx)) - x},{min(H, round(bottom + dy)) - y}"


def locate(claude: str, scene: Path, who: str, description: str, model: str = "", margin: float = 0.2,
           timeout: float = 180) -> tuple[str, str]:
    """(box "x,y,w,h" with margin, what the stand-in is doing) for the stand-in in the scene image."""
    from PIL import Image
    with Image.open(scene) as im:
        size = im.size
    # beside the scene's run folder, on the Windows side, holding nothing but this one image
    # ignore_cleanup_errors: after a timeout the Windows process may still sit in the folder
    with tempfile.TemporaryDirectory(prefix=".standin-", dir=scene.parent.parent, ignore_cleanup_errors=True) as tmp:
        shutil.copyfile(scene, Path(tmp) / "scene.png")
        question = QUESTION.format(w=size[0], h=size[1], who=who, scene=description)
        done = subprocess.run(_command(claude, model), input=question, cwd=tmp, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=timeout)
    if done.returncode != 0 and not done.stdout.strip():
        raise RuntimeError(f"claude exited {done.returncode}: {done.stderr.strip()[:200]}")
    found = _answer(done.stdout)
    if not found.get("box"):
        raise ValueError("claude could not tell which one is the stand-in")
    doing = " ".join(str(found.get("doing") or "").split())[:200].strip(" .,")
    return with_margin(found["box"], size, margin), doing
