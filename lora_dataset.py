"""LoRA training dataset (#134): the board's picked images as a folder every LoRA trainer reads.

`gen project dataset SLUG` copies the images rated `pick` (or the ratings you name) into
<project>/lora-dataset/ as NN.png + NN.txt (the caption) and writes dataset.json (where each image came from).
The same folder trains every model family, so a model switch never costs a new dataset.

Captions: "<trigger>, <the pass prompt>" by default. For a character LoRA a caption should describe what changes
between images (pose, angle, background), not the character itself, so the image's board notes win when it has
any, and --captions trigger writes the trigger word alone. Edit the .txt files by hand before training.
Refuses a folder that already holds a dataset unless force=True (captions may have been hand-edited).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import boards
import imagegen
import projects

DEFAULT_TRIGGER = "tulutoy"
CAPTIONS = ("prompt", "trigger")


def dataset_dir(slug: str) -> Path:
    return projects.project_dir(slug) / "lora-dataset"


def _prompts(proj: dict) -> dict[str, str]:
    """{board key: prompt} for every pass image whose run folder still exists."""
    root = Path(imagegen.load_config()["output_dir"]).expanduser().resolve()
    out = {}
    for p in proj["passes"]:
        try:
            run = json.loads((Path(p["run_dir"]) / "run.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for im in run.get("images") or []:
            out[boards._key(Path(im["path"]), root)] = im.get("prompt") or run.get("prompt") or ""
    return out


def caption_for(trigger: str, entry: dict, prompt: str, mode: str = "prompt") -> str:
    notes = [n["text"].strip() for n in entry.get("notes", []) if n.get("text", "").strip()]
    if notes:
        return f"{trigger}, " + "; ".join(notes)
    if mode == "trigger" or not prompt.strip():
        return trigger
    return f"{trigger}, {prompt.strip()}"


def export(slug: str, out: Path | None = None, trigger: str = DEFAULT_TRIGGER, ratings: tuple[str, ...] = ("pick",),
           captions: str = "prompt", force: bool = False) -> dict:
    """Write the dataset folder; returns {"dir", "count", "images": [...]}."""
    if captions not in CAPTIONS:
        raise ValueError(f"captions must be one of {', '.join(CAPTIONS)}, got '{captions}'")
    bad = [r for r in ratings if r not in boards.RATINGS]
    if bad:
        raise ValueError(f"unknown rating {', '.join(bad)} (use {', '.join(boards.RATINGS)})")
    if not trigger.strip() or "," in trigger:
        raise ValueError("the trigger word must be one word without commas")
    proj = projects.load(slug)
    b = boards.load(slug)
    prompts = _prompts(proj)
    picked = [(k, e) for k, e in b["images"].items() if e.get("rating") in ratings]
    if not picked:
        raise ValueError(f"no images rated {'/'.join(ratings)} on the {slug} board (gen project rate {slug} pick P:N ...)")
    dest = Path(out).expanduser() if out else dataset_dir(slug)
    if (dest / "dataset.json").exists() and not force:
        raise FileExistsError(f"{dest} already holds a dataset (captions may be hand-edited): pass force to overwrite")
    dest.mkdir(parents=True, exist_ok=True)
    for old in [*dest.glob("[0-9]*.png"), *dest.glob("[0-9]*.txt")]:
        old.unlink()
    items = []
    for n, (key, e) in enumerate(picked, 1):
        src = boards._abs(key)
        if not src.is_file():
            raise FileNotFoundError(f"{key} is rated {e['rating']} but the file is gone")
        name = f"{n:02d}"
        _to_png(src, dest / f"{name}.png")
        text = caption_for(trigger, e, prompts.get(key, ""), captions)
        (dest / f"{name}.txt").write_text(text + "\n", encoding="utf-8")
        items.append({"file": f"{name}.png", "source": key, "rating": e["rating"], "caption": text})
    meta = {"project": slug, "project_version": proj["version"], "trigger": trigger, "ratings": list(ratings),
            "captions": captions, "images": items}
    projects._write_json(dest / "dataset.json", meta)
    return {"dir": str(dest), "count": len(items), "images": items, "trigger": trigger}


def _to_png(src: Path, dst: Path) -> None:
    if src.suffix.lower() == ".png":
        shutil.copyfile(src, dst)
        return
    from PIL import Image
    with Image.open(src) as im:
        im.convert("RGB").save(dst)
