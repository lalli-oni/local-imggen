"""#56: ask Claude to trace the stand-in in a finished scene, so gen daily can repaint only that shape.

Uses the Claude Code already installed on Windows, called from WSL through interop (`claude.exe -p`), on the
Claude subscription login: no API key, nothing to install in WSL. Claude gets a folder that holds only a copy of
the scene, and only the Read tool. Every failure raises; gen daily then falls back to the Qwen swap.

To see what Claude traces without repainting anything (writes NAME-outline.png and NAME-standin-mask.png beside
each scene):  python standin.py SCENE.png [SCENE2.png ...]
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import sys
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
{{"outline": [[x, y], [x, y], ...], "doing": "..."}}
outline: 20 to 60 points in pixel coordinates, in order, tracing the edge of the whole stand-in: head, body, arms, \
legs, ears, wings, tail and what it wears. Follow its shape closely. Leave out other characters and objects, also \
ones it holds or that are in front of it.
doing: under 20 words on its pose, action, expression and what it holds. Do not say what kind of creature it is \
or what it looks like.
If you cannot tell which one is the stand-in, answer {{"outline": null}}."""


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


def check_outline(points, size: tuple[int, int]) -> list[tuple[float, float]]:
    """Claude's outline as (x, y) pixels inside the image; raises unless it is a believable shape."""
    W, H = size
    try:
        pts = [(float(x), float(y)) for x, y in points]
    except (TypeError, ValueError):
        raise ValueError(f"claude's outline is not a list of [x, y] points: {str(points)[:100]}") from None
    if len(pts) < 3:
        raise ValueError(f"claude's outline has only {len(pts)} points")
    if not all(0 <= x <= W * 1.02 and 0 <= y <= H * 1.02 for x, y in pts):  # also catches nan
        raise ValueError(f"claude's outline is not inside the {W}x{H} image")
    area = abs(sum(x * v - u * y for (x, y), (u, v) in zip(pts, pts[1:] + pts[:1]))) / 2 / (W * H)
    if not MIN_AREA <= area <= MAX_AREA:
        raise ValueError(f"claude's outline covers {area:.1%} of the image: not believable")
    return pts


def draw_mask(size: tuple[int, int], points: list, margin: float, out: Path) -> Path:
    """White inside the outline, grown all round by `margin` of the stand-in's longer side (room for wings and a
    tail, and for a trace that is a bit tight), black elsewhere."""
    from PIL import Image, ImageDraw
    xs, ys = [x for x, _ in points], [y for _, y in points]
    grow = round(max(max(xs) - min(xs), max(ys) - min(ys)) * max(0.0, margin))
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    draw.polygon(points, fill=255)
    if grow:
        draw.line(points + points[:2], fill=255, width=2 * grow, joint="curve")
        for x, y in points:
            draw.ellipse([x - grow, y - grow, x + grow, y + grow], fill=255)
    mask.save(out)
    return out


def draw_overlay(scene: Path, mask: Path, out: Path) -> Path:
    """The scene with the masked area tinted, to check by eye that the outline lines up."""
    from PIL import Image
    with Image.open(scene) as s, Image.open(mask) as m:
        rgb = s.convert("RGB")
        tint = Image.blend(rgb, Image.new("RGB", rgb.size, (0, 255, 0)), 0.45)
        rgb.paste(tint, mask=m.convert("L"))
        rgb.save(out)
    return out


def locate(claude: str, scene: Path, who: str, description: str, model: str = "",
           timeout: float = 180) -> tuple[list, str]:
    """(outline points, what the stand-in is doing) for the stand-in in the scene image."""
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
    if not found.get("outline"):
        raise ValueError("claude could not tell which one is the stand-in")
    doing = " ".join(str(found.get("doing") or "").split())[:200].strip(" .,")
    return check_outline(found["outline"], size), doing


def main(argv: list[str]) -> int:
    """Trace the stand-in in each scene and write the mask and an overlay beside it (no repaint)."""
    if not argv:
        print("usage: python standin.py SCENE.png [SCENE2.png ...]")
        return 2
    cfg = imagegen.load_config().get("daily", {}).get("repaint", {})
    claude = find_claude(cfg.get("claude", ""))
    if not claude:
        print("claude not found", file=sys.stderr)
        return 1
    failed = 0
    for arg in argv:
        try:
            scene = imagegen.to_linux_path(arg)
            said = (imagegen.find_sidecar(scene) or {}).get("prompt") or "a cartoon scene"
            points, doing = locate(claude, scene, "the small cartoon character that does the main action", said,
                                   cfg.get("model", "sonnet"), float(cfg.get("timeout", 180)))
            from PIL import Image
            with Image.open(scene) as im:
                size = im.size
            mask = draw_mask(size, points, float(cfg.get("margin", 0.06)),
                             scene.with_name(f"{scene.stem}-standin-mask.png"))
            over = draw_overlay(scene, mask, scene.with_name(f"{scene.stem}-outline.png"))
            print(f"{over}\n  {doing}")
        except Exception as e:  # noqa: BLE001 - one bad scene must not stop the next
            failed += 1
            print(f"{arg}: {type(e).__name__}: {e}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
