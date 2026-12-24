"""gen daily (#3): make one new wallpaper and set it as the Windows desktop background.

Settings live in config.toml under [daily]:
  preset   the wallpaper preset: wallpaper_cast by default (#52: the scene from text, then the cast put into
           it from their ref images); wallpaper_ref (the first ref drawn into a scene); wallpaper from text only
  count    images to make; the first becomes the wallpaper (the rest stay in the run folder)
  cast     characters (gen char) in every daily. Text-only presets: their descriptions lead the prompt, like a
           project pass. With a ref (wallpaper_ref) the ref shows them and the descriptions are left out
  style    the look added after the theme: a [styles.NAME] (or several, "a, b"), or a phrase of literal
           text; "" = the preset's own `styles`. With a ref the text goes into ref_prompt's {scene};
           text-only presets get the styles from generate() (with their negative_extra)
  ref, ref_prompt  for an edit-only preset (wallpaper_ref): the image that shows the cast (CHARACTER:REF or a
           path; default the first cast character's first ref), and the prompt template ({scene}, {name}).
           For a cast preset, ref may be a list: one image per character (default each cast character's first ref)
  scene_prompt, stand_in, cast_prompt  for a cast preset (wallpaper_cast): the scene pass draws {stand_ins}
           (one stand_in per character, "on the left", ...) doing the theme, then the cast pass replaces each with
           its character ({replace}: "Replace the ... in image 1 with tulu, the character from image 2."). With
           stand_in = "" the scene has nobody in it and the cast pass adds the characters instead.
           [daily.stand_ins] CHARACTER = "a rough look-alike": that character's stand-in instead of stand_in
           (ignored when stand_in = "")
  scenes_file  (#150) a TOML file of `[[scene]]` tables, text = a whole directed tableau (who does what to whom,
           props worked in) and an optional cast = ["name", ...]. Written ahead in batches by a Claude thread.
           Wins over months/weekdays/themes (not over `dates`), no repeat within no_repeat_days
  props, props_per_day  [daily.props] category = [items]: each day props_per_day items, from as many different
           categories, picked by the date, are added to the theme ("..., with a boombox and a DeLorean")
  [daily.repaint]  (#56) with a cast preset: repaint the stand-in with a LoRA preset instead of the Qwen swap,
           which stays the fallback. preset ("" = off), character, prompt ({doing}), margin, model, claude, timeout
  themes   the scene for the day, picked at random (by the date: a re-run that day gets the same theme,
           with a new seed) from the ones the past daily runs haven't used in the last no_repeat_days
  no_repeat_days  at least this many days between two uses of a theme (default 7)
  [daily.dates]    "MM-DD" (every year) or "YYYY-MM-DD" (one year: movable feasts) = a theme or a list
  [daily.months]   jan..dec = the same for a month
  [daily.weekdays] mon..sun = the same for a weekday
                   The most specific entry for a day replaces `themes`: YYYY-MM-DD, MM-DD, month, weekday.

Runs land in the normal output folder (<date>/<time>-<preset>-daily-<theme>/), so `gen recent` lists them;
run.json gets a "daily" entry (date, theme, character versions). Every attempt adds one line to
<output_dir>/daily.log. On any failure (ComfyUI down, a cast character missing, ...) the wallpaper is left
alone, the reason goes to the log and stderr, and the exit code is 1.

Scheduling (Windows Task Scheduler, starts WSL if needed): windows/daily-task.sh on [--at HH:MM].
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
import tomllib
from datetime import date, datetime, timedelta
from pathlib import Path

import imagegen
import standin

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
REPAINT_PRESET = "wallpaper_klein_lora"  # what gen daily --repaint turns on
DEFAULT_WAIT = 600  # seconds for ComfyUI to come up: a scheduled run may have just started WSL
REPAINT = {"preset": "", "character": "tulu", "margin": 0.06, "model": "sonnet", "claude": "", "timeout": 180,
           "prompt": "tulu_lora, a small lil tulu, {doing}, matching the scene's lighting and style"}


def settings(conf: dict | None = None, parts: dict | None = None) -> dict:
    conf = conf or imagegen.load_config()
    d = {"preset": "wallpaper_cast", "count": 1, "cast": [], "style": "", "no_repeat_days": 7, "themes": [],
         "dates": {}, "months": {}, "weekdays": {}, "ref": "", "ref_prompt": "", "scene_prompt": "",
         "stand_in": STAND_IN, "stand_ins": {}, "cast_prompt": "", "repaint": {}, "props": {}, "props_per_day": 0, "scenes_file": "", "hero": "small round cartoon hero",
         **conf.get("daily", {})}
    d["scenes"] = load_scenes(d["scenes_file"])
    if not isinstance(d["props"], dict) or not all(isinstance(v, list) for v in d["props"].values()):
        raise ValueError("[daily.props]: use category = [\"item\", ...]")
    for key, names in (("months", MONTHS), ("weekdays", DAYS)):
        bad = [k for k in d[key] if k not in names]
        if bad:
            raise ValueError(f"[daily.{key}]: unknown {', '.join(bad)} (use {', '.join(names)})")
    bad = [k for k in d["dates"] if not _date_key_ok(k)]
    if bad:
        raise ValueError(f"[daily.dates]: {', '.join(bad)} is not \"MM-DD\" or \"YYYY-MM-DD\"")
    if d["preset"] not in conf["presets"]:
        raise ValueError(f"[daily] preset '{d['preset']}' is not a preset ({', '.join(conf['presets'])})")
    p = conf["presets"][d["preset"]]
    if "workflow" not in p and "edit_workflow" not in p:
        raise ValueError(f"[daily] preset '{d['preset']}' has no workflow")
    d["repaint"] = {**REPAINT, **d["repaint"]}
    if unknown := set(d["repaint"]) - set(REPAINT):
        raise ValueError(f"[daily.repaint]: unknown {', '.join(sorted(unknown))}")
    name = d["repaint"]["preset"]
    if name and "inpaint_workflow" not in conf["presets"].get(name, {}):
        raise ValueError(f"[daily.repaint] preset '{name}' is not a preset with an inpaint_workflow")
    d["refs"] = _pool(d["ref"])
    d["casting"] = imagegen.is_cast_preset(p)
    if d["refs"] and "edit_workflow" not in p and not d["casting"]:
        raise ValueError(f"[daily] ref is set, but preset '{d['preset']}' can't use a ref (no edit_workflow)")
    if len(d["refs"]) > 1 and not d["casting"]:
        raise ValueError(f"[daily] ref: preset '{d['preset']}' takes one ref image, not {len(d['refs'])}")
    raw = str(d["style"] or "").strip()
    names = imagegen.split_styles(raw) if raw else imagegen.check_styles(p.get("styles", []), conf)
    known = imagegen.list_styles(conf)
    named = bool(names) and all(n in known for n in names)
    # every --part name against the whole run first: a ref run only hands generate() the preset's ones
    imagegen.prompt_texts(conf, d["preset"], names if named else [], parts)
    if named:
        d["styles"] = names
        d["style"] = imagegen.prompt_texts(conf, None, names, {k: v for k, v in (parts or {}).items()
                                                               if not _preset_part(conf, d["preset"], k)})[1]
    elif any(n in known for n in names) or (raw and " " not in raw):  # a typo, or names mixed with text
        raise ValueError(f"[daily] style '{raw}': use style names ({', '.join(known)}), or a phrase of plain text")
    else:  # literal text (the old way)
        d["styles"] = []
    # an edit-only preset always draws the cast from a ref image; one that does both does when ref is set
    d["uses_ref"] = not d["casting"] and ("workflow" not in p or bool(d["refs"]))
    return d


def _preset_part(conf: dict, preset: str, name: str) -> bool:
    """Whether a --part name is the preset's (the rest belong to the styles)."""
    owner, dot, short = name.rpartition(".")
    own = conf["presets"][preset].get("parts", {})
    return name == "preset" or (owner == preset if dot else short in own)


def find_ref(d: dict) -> Path:
    """The reference image for an edit preset: [daily] ref (CHARACTER:REF or a path), else the first cast
    character's first ref."""
    if d["refs"]:
        return _resolve_ref(d["refs"][0])[1]
    cast = _pool(d["cast"])
    if not cast:
        raise ValueError(f"[daily] preset '{d['preset']}' needs a reference image: set cast or ref")
    return _char_ref(cast[0])


def find_refs(d: dict) -> list[tuple[str | None, Path]]:
    """A cast preset's ref images as (character or None, path): [daily] ref's entries, else each cast
    character's first ref."""
    cast = _pool(d["cast"])
    if d["refs"]:  # a plain path is the next cast character no CHARACTER:REF entry names, for the edit's wording
        found = [_resolve_ref(r) for r in d["refs"]]
        free = iter([c for c in cast if c not in {name for name, _ in found if name}])
        return [(name or next(free, None), path) for name, path in found]
    if not cast:
        raise ValueError(f"[daily] preset '{d['preset']}' needs the cast's ref images: set cast or ref")
    return [(name, _char_ref(name)) for name in cast]


def _resolve_ref(ref: str) -> tuple[str | None, Path]:
    """CHARACTER:REF -> (character, its ref file); a path (relative = under output_dir) -> (None, path)."""
    if re.fullmatch(r"[a-z0-9][a-z0-9_-]*:[A-Za-z0-9][A-Za-z0-9_-]*", ref):
        name, _, r = ref.partition(":")
        return name, _char_ref(name, r)
    path = imagegen.to_linux_path(ref)
    if not path.is_absolute():  # the scheduled task runs from anywhere: relative = under output_dir
        path = Path(imagegen.load_config()["output_dir"]).expanduser() / path
    if not path.is_file():
        raise FileNotFoundError(f"[daily] ref: no file {path}")
    return None, path


def _char_ref(name: str, r: str | None = None) -> Path:
    """A character's ref image file: r, or its first ref."""
    import characters
    refs = characters.state_at(characters.load(name))["refs"]
    if not refs:
        raise ValueError(f"character '{name}' has no ref image: gen char set {name} --ref NAME=PATH")
    r = r or next(iter(refs))
    if r not in refs:
        raise ValueError(f"character '{name}' has no ref '{r}' (refs: {', '.join(refs)})")
    return characters.char_dir(name) / refs[r]["file"]


def _date_key_ok(k: str) -> bool:
    try:
        date.fromisoformat(k if len(k) == 10 else f"2000-{k}")  # 2000: a leap year, so 02-29 is fine
        return len(k) in (5, 10)
    except ValueError:
        return False


def _pool(value) -> list[str]:
    items = [value] if isinstance(value, str) else list(value or [])
    return [t.strip() for t in items if isinstance(t, str) and t.strip()]


DAILY_LABEL = "daily-"  # run() labels a daily run's folder with this prefix and the theme's slug


def recent_themes(conf: dict, day: date, days: int) -> dict[str, date]:
    """{theme: the last day it was used} over the `days` days before `day`, from past daily runs' run.json.

    A run's day is its `daily.date` (`gen daily --date D` saves into today's folder but is for D); runs made
    before that was recorded fall back to the folder's date."""
    root = Path(conf["output_dir"]).expanduser()
    lo, hi = day - timedelta(days=days), day - timedelta(days=1)
    seen: list[tuple[date, str]] = []
    # a run for `day` can sit in any date folder (made in advance or backfilled with --date), so look at all of them
    for folder in sorted(root.glob("????-??-??")):
        try:
            fdate = date.fromisoformat(folder.name)
        except ValueError:
            continue
        # daily runs' folders carry DAILY_LABEL (run() labels them): other runs are not opened, which keeps the
        # scan cheap as output_dir fills (#86). A non-daily run whose slug contains it is still opened, then skipped.
        for f in sorted(folder.glob(f"*-{DAILY_LABEL}*/run.json")):
            try:
                meta = (json.loads(f.read_text()).get("daily") or {})
                theme, used = meta.get("theme"), fdate
                if isinstance(meta.get("date"), str):
                    used = date.fromisoformat(meta["date"])
            except (OSError, ValueError, AttributeError):
                continue
            if isinstance(theme, str) and lo <= used <= hi:
                seen.append((used, theme))
    return {theme: used for used, theme in sorted(seen)}  # oldest first, so a later use wins


def pick_theme(d: dict, day: date, recent: dict[str, date] | None = None) -> tuple[str, str]:
    """(theme, where it came from) for a day: its date's list, else its month's, weekday's, else `themes`.

    recent: {theme: last day used}. A theme used within the last no_repeat_days - 1 days is skipped
    (so no_repeat_days = 7 means at least 7 days between uses). If that rules out the whole pool,
    the theme(s) used longest ago are picked from. The date decides among the rest, so re-running
    on the same day gets the same theme (with a new seed)."""
    recent = recent or {}
    floor = max(1, int(d["no_repeat_days"]))
    for where, pool in ((f"dates.{day.isoformat()}", d["dates"].get(day.isoformat())),
                        (f"dates.{day:%m-%d}", d["dates"].get(f"{day:%m-%d}")),
                        (f"months.{MONTHS[day.month - 1]}", d["months"].get(MONTHS[day.month - 1])),
                        (f"weekdays.{DAYS[day.weekday()]}", d["weekdays"].get(DAYS[day.weekday()])),
                        ("themes", d["themes"])):
        pool = sorted(set(_pool(pool)))  # only the date decides, not how config.toml lists them
        if not pool:
            continue
        free = [t for t in pool if t not in recent or (day - recent[t]).days >= floor]
        if not free:
            oldest = min(recent[t] for t in pool)
            free = [t for t in pool if recent[t] == oldest]
        return random.Random(f"{where}:{day.isoformat()}").choice(free), where
    raise ValueError("[daily] has no themes: add themes = [\"...\"] to config.toml")


def pick_props(d: dict, day: date) -> list[str]:
    """props_per_day items for a day, each from a different [daily.props] category (the date decides)."""
    cats = sorted(c for c, items in d["props"].items() if items)
    n = min(max(0, int(d["props_per_day"])), len(cats))
    rng = random.Random(f"props:{day.isoformat()}")
    return [rng.choice(sorted(d["props"][c])) for c in rng.sample(cats, n)]


def with_props(theme: str, props: list[str]) -> str:
    if not props:
        return theme
    items = props[0] if len(props) == 1 else ", ".join(props[:-1]) + " and " + props[-1]
    # "worked into", not "in the scene" (#150): the model drew a list of objects parked in the middle of the floor
    return f"{theme.rstrip().rstrip(',')}, with {items} worked naturally into the scene"


def load_scenes(path: str) -> list[dict]:
    """The directed scenes (#150) of [daily] scenes_file (relative = under the repo): `[[scene]]` tables with
    `text` (a whole tableau, props and other creatures included) and an optional `cast` list of characters."""
    if not str(path or "").strip():
        return []
    f = Path(path)
    f = f if f.is_absolute() else imagegen.ROOT / f
    if not f.exists():
        raise ValueError(f"[daily] scenes_file {path}: no such file")
    out = []
    for i, sc in enumerate(tomllib.loads(f.read_text()).get("scene", []), 1):
        text = sc.get("text") if isinstance(sc, dict) else None
        cast = sc.get("cast", []) if isinstance(sc, dict) else None
        if not isinstance(text, str) or not text.strip() or not isinstance(cast, list):
            raise ValueError(f"{path}: scene {i} needs text = \"...\" (and cast = [\"name\", ...] if given)")
        out.append({"text": text.strip(), "cast": [str(c) for c in cast], "hero": str(sc.get("hero") or "").strip()})
    return out


def pick_scene(d: dict, day: date, recent: dict[str, date] | None = None) -> dict | None:
    """A directed scene for the day, or None. A holiday (`dates`) entry wins over scenes; scenes win over the
    month, weekday and `themes` pools. One used within no_repeat_days is skipped; with none left, None (the
    usual pools take over). The date decides, like pick_theme."""
    if d["dates"].get(day.isoformat()) or d["dates"].get(f"{day:%m-%d}"):
        return None
    recent = recent or {}
    floor = max(1, int(d["no_repeat_days"]))
    free = sorted((s for s in d["scenes"] if s["text"] not in recent or (day - recent[s["text"]]).days >= floor),
                  key=lambda s: s["text"])
    return random.Random(f"scenes:{day.isoformat()}").choice(free) if free else None


def compose(d: dict, theme: str) -> tuple[str, dict]:
    """The prompt (cast descriptions, theme, a literal style; joined like a project pass) and {character: version}.
    Named styles are left to generate() (plan's gen_styles), so their negative_extra applies too."""
    import characters
    import projects
    used, cast_text = {}, []
    for name in _pool(d["cast"]):
        ch = characters.load(name)  # FileNotFoundError names the known characters
        desc = characters.state_at(ch)["description"]
        if not desc.strip():
            raise ValueError(f"character '{name}' has no description yet: gen char set {name} --desc '...'")
        used[name] = ch["version"]
        cast_text.append(desc)
    literal = "" if d["styles"] else d["style"]
    return projects.full_prompt({"prompt": theme, "snippets": {}}, literal, cast_text), used


def ref_prompt(d: dict, theme: str, used: dict) -> str:
    """The prompt when the ref image shows the character: the scene plus [daily] ref_prompt, without the
    cast's text descriptions (written for text-only models, they say things like "plain white background,
    standing", and with a ref the model then copies the ref's pose and white background).
    ref_prompt may use {scene} and {name}; without {scene}, the scene goes first."""
    scene = ", ".join(t.strip().strip(",") for t in (theme, d["style"]) if t and t.strip())
    import characters
    name = characters.load(next(iter(used))).get("title") or next(iter(used)) if used else "the character"
    tmpl = (d["ref_prompt"] or "").strip()
    if not tmpl:
        return scene
    if "{scene}" not in tmpl:
        tmpl = "{scene}. " + tmpl
    try:
        return tmpl.format(scene=scene, name=name)
    except (KeyError, IndexError, ValueError) as e:
        raise ValueError(f"[daily] ref_prompt: only {{scene}} and {{name}} can be filled in ({e})") from None


STAND_IN = "a small cute cartoon creature"
# A directed scene (#150) draws a busy tableau, and the scene model ignores a plain stand-in there (the swap then
# replaced the wrong creature, or two). A distinct "hero" the swap names worked: one swap, the rest untouched.
HERO_STAND_IN = "a {hero} with big eyes, drawn as a cute chibi figure among the realistic characters"
PLACES = ("on the left", "on the right", "in the middle", "in the foreground", "in the background")
SCENE_PROMPT = ("A wide, finished wallpaper image that fills the whole frame: {stand_ins}, {scene}. The only text "
                "in the image is the sign text named in the scene, spelled exactly as given; no other signs, labels "
                "or writing. Detailed background, scenery and lighting everywhere, no white or empty background, "
                "no border")  # no full stop: generate() adds the preset's suffix and the style after it
# The wording of the cast-only retry that put tulu in on-model (#52), but the whole body: "keep the clothes" kept
# the stand-in's jeans and sneakers. The lighting line came back once the seed bug (cast_seed) was fixed: tulu
# came out flat-lit with a dark outline, like a sticker.
CAST_PROMPT = ("{replace} Each one keeps the same place, pose and action and anything it holds, but its whole body "
               "from head to feet, face, colours and wings look exactly like its reference image, with no clothes, "
               "legs or shoes left over from image 1. It is lit and shaded by the scene's own lights, with no outline, "
               "so it looks like part of image 1. Keep everything else in image 1 the same.")


def _name(name: str | None) -> str:
    import characters
    return (characters.load(name).get("title") or name) if name else "the character"


def cast_prompts(d: dict, theme: str, names: list[str | None]) -> tuple[str, str]:
    """(scene prompt, cast prompt) for a cast preset: the scene pass draws a stand-in per character (unless
    stand_in is ""), the cast pass replaces each with its character from image 2, 3, ...; {scene} = theme plus
    a literal style (named styles come from generate())."""
    scene = ", ".join(t.strip().strip(",") for t in (theme, "" if d["styles"] else d["style"]) if t and t.strip())
    stand_in = str(d["stand_in"] or "").strip()
    own = d.get("stand_ins") or {}
    if not isinstance(own, dict):
        raise ValueError("[daily.stand_ins]: use CHARACTER = \"a look-alike to draw in the scene\"")
    n = len(names)
    places = [""] if n == 1 else [f" {PLACES[k]}" if k < len(PLACES) else f" number {k + 1}" for k in range(n)]
    # per character: its own look-alike ([daily.stand_ins], #52: the edit then only fixes the details), else stand_in
    looks = [str(own.get(nm) or stand_in).strip() if nm else stand_in for nm in names]
    hero = str(d.get("hero") or "").strip() if n == 1 and stand_in else ""  # one character only
    if hero:
        stand_ins = HERO_STAND_IN.format(hero=hero)
        replace = f"Replace the {hero} in image 1 with the character from image 2."
    elif stand_in:  # "" = nobody in the scene, the edit adds them (stand_ins too are then unused)
        if all(lk == looks[0] for lk in looks):
            stand_ins = f"{looks[0]}{places[0]}" + "".join(f", another one{pl}" for pl in places[1:])
        else:
            stand_ins = ", ".join(f"{lk}{pl}" for lk, pl in zip(looks, places))
        # by role, not looks: the scene never draws exactly the stand-in asked for (a man in a mascot head), and an
        # edit told to replace "the small cute cartoon creature" then changed nothing; naming what is really there
        # worked (#52). No character names either: a name the model doesn't know (lil tulu) gives it nothing.
        who = ["the main character"] if n == 1 else [f"the character{places[k]}" for k in range(n)]
        replace = " ".join(f"Replace {who[k]} in image 1 with the character from image {k + 2}." for k in range(n))
    if not hero and not stand_in:
        stand_ins = "nobody in it yet"
        replace = " ".join(f"Add {_name(nm)}, the character from image {k + 2}, into the scene from image 1, "
                           f"busy with what happens there." for k, nm in enumerate(names))
    out = []
    for key, default, fills in (("scene_prompt", SCENE_PROMPT, {"scene": scene, "stand_ins": stand_ins}),
                                ("cast_prompt", CAST_PROMPT, {"replace": replace, "scene": scene,
                                                                "images": imagegen.image_list(n)})):
        tmpl = str(d[key] or "").strip() or default
        try:
            out.append(tmpl.format(**fills))
        except (KeyError, IndexError, ValueError) as e:
            raise ValueError(f"[daily] {key}: only {', '.join('{' + k + '}' for k in fills)} can be filled in "
                             f"({e})") from None
    return out[0], out[1]


def plan(day: date | None = None, conf: dict | None = None, parts: dict | None = None,
         repaint_on: bool = False) -> dict:
    """parts (#175): named prompt parts swapped for this run, as generate(parts=) takes them."""
    day = day or date.today()
    conf = conf or imagegen.load_config()
    parts = dict(parts or {})
    d = settings(conf, parts)
    if repaint_on and not d["repaint"]["preset"]:  # gen daily --repaint: for this run, without editing config.toml
        d["repaint"]["preset"] = REPAINT_PRESET
    recent = recent_themes(conf, day, max(1, int(d["no_repeat_days"])) - 1)
    directed = pick_scene(d, day, recent)
    if directed:  # a whole tableau: its props and creatures are already in the text, and it may name its cast
        theme, where, props = directed["text"], "scenes", []
        d = {**d, "cast": directed["cast"] or d["cast"], "hero": directed["hero"] or d["hero"]}
        scene = theme
    else:
        theme, where = pick_theme(d, day, recent)
        d = {**d, "hero": ""}  # the generic stand-in works for the plain themes
        props = pick_props(d, day)
        scene = with_props(theme, props)
    ref, refs, cast_prompt = None, [], None
    import characters
    if d["casting"]:  # the refs are the cast: no descriptions needed, and only the characters with a ref show
        found = find_refs(d)
        used = {name: characters.load(name)["version"] for name, _ in found if name}
        refs = [str(path) for _, path in found]
        prompt, cast_prompt = cast_prompts(d, scene, [name for name, _ in found])
    else:
        if d["uses_ref"]:  # the ref shows the character: no description needed (compose would insist on one)
            ref = str(find_ref(d))
            used = {n: characters.load(n)["version"] for n in _pool(d["cast"])}
            prompt = ref_prompt(d, scene, used)
        else:
            prompt, used = compose(d, scene)
    # with a ref the styles are already in the prompt (settings), so generate() only gets the preset's parts
    gen_parts = {k: v for k, v in parts.items() if _preset_part(conf, d["preset"], k)} if ref else parts
    suffix, look = imagegen.prompt_texts(conf, d["preset"], [] if ref else d["styles"], gen_parts)  # fails here
    return {"repaint": repaint_plan(d, scene, len(refs)), "parts": parts, "gen_parts": gen_parts, "suffix": suffix, "look": look,
            "date": day.isoformat(), "theme": theme, "from": where, "props": props, "prompt": prompt, "cast": used,
            "styles": d["styles"], "gen_styles": [] if ref else d["styles"],  # with a ref: in the prompt
            "post": imagegen.style_post(d["styles"], conf) if ref else [],  # ...so their post steps come from here
            "preset": d["preset"], "count": max(1, int(d["count"])), "ref": ref,
            "refs": refs, "cast_prompt": cast_prompt}


def repaint_plan(d: dict, scene: str, cast_size: int) -> dict | None:
    """What the repaint (#56) needs for this day, or None when the day is drawn the old way: it needs a cast
    preset, one image, a stand-in in the scene, and exactly the character the LoRA knows."""
    r = d["repaint"]
    stand_in = str(d["stand_in"] or "").strip()
    if not (r["preset"] and d["casting"] and cast_size == 1 and stand_in and max(1, int(d["count"])) == 1
            and _pool(d["cast"]) == [r["character"]] and os.environ.get("IMAGEGEN_CLAUDE") != "none"):
        return None
    if any(not ref.startswith(f"{r['character']}:") for ref in d["refs"]):
        return None  # [daily] ref shows something else than the LoRA would paint
    own = d["stand_ins"].get(r["character"])
    who = f"a {d['hero']}" if d.get("hero") else str(own or stand_in)
    return {**r, "who": who, "scene": scene}


def repaint(p: dict, label: str) -> dict:
    """#56: the scene alone, Claude's outline of the stand-in, then the LoRA preset repaints only that shape.
    Raises on anything that goes wrong; run() then does the Qwen swap with the same seed (ComfyUI still has
    the scene cached if nothing else ran in between)."""
    r = p["repaint"]
    claude = standin.find_claude(r["claude"])
    if not claude:
        raise RuntimeError("claude not found (Claude Code on Windows, or [daily.repaint] claude)")
    first = imagegen.generate(p["prompt"], p["preset"], 1, p["seed"], label=f"scene-{label}",
                              styles=p["gen_styles"], parts=p["gen_parts"], scene_only=True)
    if not first["images"] or first["images"][0].get("blank"):
        raise RuntimeError(f"the scene came out blank ({first['run_dir']})")
    scene = Path(first["images"][0]["path"])
    outline, doing = standin.locate(claude, scene, r["who"], r["scene"], r["model"], float(r["timeout"]))
    from PIL import Image
    with Image.open(scene) as im:
        size = im.size
    mask = standin.draw_mask(size, outline, float(r["margin"]), scene.with_name(f"{scene.stem}-standin-mask.png"))
    try:
        prompt = str(r["prompt"]).format(doing=doing or "standing in the scene")
    except (KeyError, IndexError, ValueError) as e:
        raise ValueError(f"[daily.repaint] prompt: only {{doing}} can be filled in ({e})") from None
    imagegen.log(f"repaint: traced the stand-in ({len(outline)} points), {doing!r}")
    # no style text (it describes a whole scene), but the day's post steps (CRT) go on the finished image
    run = imagegen.generate(prompt, r["preset"], 1, p["seed"], label=label, source_image=str(scene),
                            mask=str(mask), styles=[], post=imagegen.style_post(p["styles"]))
    if not run["images"] or run["images"][0].get("blank"):
        raise RuntimeError(f"the repaint came out blank ({run['run_dir']})")
    run["repaint"] = {"mask": str(mask), "outline": outline, "doing": doing, "scene_run": first["run_dir"], "prompt": prompt}
    return run


def log_file(conf: dict | None = None) -> Path:
    conf = conf or imagegen.load_config()
    return Path(conf["output_dir"]).expanduser() / "daily.log"


def _log(line: str, conf: dict | None) -> None:
    """stderr, and a line in daily.log. Never raises: it also reports a broken config.toml."""
    imagegen.log(line)
    try:
        f = log_file(conf) if conf else Path(os.environ.get("IMAGEGEN_OUTPUT_DIR")
                                             or tomllib.loads((imagegen.ROOT / "config.toml").read_text())
                                             ["output_dir"]).expanduser() / "daily.log"
        f.parent.mkdir(parents=True, exist_ok=True)
        with f.open("a", encoding="utf-8") as fh:
            fh.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {line}\n")
    except Exception as e:  # a bad config.toml, or a missing output folder drive
        imagegen.log(f"warning: could not write the daily log: {e}")


def run(day: date | None = None, wait: float = DEFAULT_WAIT, set_wallpaper: bool = True,
        parts: dict | None = None, repaint_on: bool = False) -> dict:
    """Make today's wallpaper and set it. Raises (wallpaper untouched) on any failure; logs either way."""
    conf = None
    try:
        conf = imagegen.load_config()
        p = plan(day, conf, parts, repaint_on)
        imagegen.Comfy(conf["comfy_url"]).wait_ready(timeout=wait)  # generate() then finds it up
        label = f"{DAILY_LABEL}{imagegen.slug(p['theme'], 30)}"
        p["seed"] = random.randrange(imagegen.MAX_SEED)  # the fallback swap draws the same scene
        run, fell_back = None, None
        if p["repaint"]:
            try:
                with imagegen.keep_awake():  # Claude's answer is a wait outside generate()
                    run = repaint(p, label)
            except Exception as e:  # noqa: BLE001 - whatever it was, the swap still makes today's wallpaper
                fell_back = f"{type(e).__name__}: {e}"
                _log(f"repaint failed, using the swap: {fell_back}", conf)
        if run is None:
            run = imagegen.generate(p["prompt"], p["preset"], p["count"], p["seed"], label=label,
                                    source_image=p["ref"], edit=p["ref"] is not None,
                                    styles=p["gen_styles"], post=p["post"], refs=p["refs"] or None,
                                    cast_prompt=p["cast_prompt"], parts=p["gen_parts"])
        if not run["images"]:
            raise RuntimeError(f"the run made no images ({run['run_dir']})")
        rf = Path(run["run_dir"]) / "run.json"
        meta = json.loads(rf.read_text())
        meta["daily"] = run["daily"] = {k: p[k] for k in ("date", "theme", "from", "props", "cast", "ref", "refs",
                                                          "styles")}
        if "repaint" in run or fell_back:
            meta["daily"]["repaint"] = run["daily"]["repaint"] = run.get("repaint") or {"fell_back": fell_back}
        if p["parts"]:  # with a ref, generate() never sees the style's parts (they are in the prompt)
            meta["daily"]["parts"] = p["parts"]
        rf.write_text(json.dumps(meta, indent=2))
        good = [im for im in run["images"] if not im.get("blank")]
        if not good:  # a black wallpaper is worse than yesterday's
            raise RuntimeError(f"every image came out blank (black) ({run['run_dir']})")
        image = good[0]["path"]
        run["wallpaper"] = imagegen.set_wallpaper(image) if set_wallpaper else None
    except Exception as e:
        _log(f"FAILED, wallpaper unchanged: {type(e).__name__}: {e}", conf)
        raise
    _log(f"ok: {p['theme']!r} -> {run['wallpaper'] or image}" + ("" if set_wallpaper else " (not set)"), conf)
    return run


USAGE_EPILOG = """Settings: [daily] in config.toml. Log: <output_dir>/daily.log.
Schedule it: windows/daily-task.sh on [--at 06:00] (off / status / run)."""


def main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="gen daily", epilog=USAGE_EPILOG,
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 description="Make today's wallpaper (theme and cast from [daily]) and set it.")
    ap.add_argument("--show", action="store_true", help="only print the day's theme and prompt")
    ap.add_argument("--date", type=date.fromisoformat, help="pretend it is this day (YYYY-MM-DD)")
    ap.add_argument("--no-set", action="store_true", help="generate, but leave the wallpaper as it is")
    ap.add_argument("--wait", type=float, default=DEFAULT_WAIT,
                    help=f"seconds to wait for ComfyUI to come up (default {DEFAULT_WAIT})")
    ap.add_argument("--open", action="store_true", help="open the contact sheet in the Windows browser")
    imagegen._add_part_arg(ap)
    ap.add_argument("--repaint", action="store_true",
                    help="try the repaint of the stand-in (#56) on this run: Claude traces it, the LoRA redraws it")
    a = ap.parse_args(argv)
    parts = imagegen.parse_parts(a.parts)
    if a.show:
        p = plan(a.date, parts=parts, repaint_on=a.repaint)
        print(f"{p['date']}: {p['theme']}  (from {p['from']})")
        print(f"preset:  {p['preset']} x{p['count']}" + (f", style {', '.join(p['styles'])}" if p["styles"] else ""))
        if p["props"]:
            print("props:   " + "; ".join(p["props"]))
        if p["ref"]:
            print(f"ref:     {p['ref']}")
        for r in p["refs"]:
            print(f"ref:     {r}")
        if p["cast"]:
            print("cast:    " + ", ".join(f"{c} v{v}" for c, v in p["cast"].items()))
        if p["cast_prompt"]:
            print(f"scene:   {p['prompt']}")
            print(f"then:    {p['cast_prompt']}")
            if p["repaint"]:
                print(f"repaint: first tries {p['repaint']['preset']} on the stand-in Claude finds; "
                      "\"then\" is the fallback")
        else:
            print(f"prompt:  {p['prompt']}")
        if p["parts"]:  # what generate() appends, so the swapped wording can be read
            if p["suffix"]:
                print(f"suffix:  {p['suffix'].lstrip(', ')}")
            if p["look"]:
                print(f"look:    {p['look']}")
        return 0
    try:
        r = run(a.date, a.wait, not a.no_set, parts, a.repaint)
    except Exception:
        return 1  # already logged with the reason
    imagegen._print_run(r, a.open)
    if r["wallpaper"]:
        print("wallpaper set:", r["wallpaper"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
