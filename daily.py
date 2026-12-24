"""gen daily (#3): make one new wallpaper and set it as the Windows desktop background.

Settings live in config.toml under [daily]:
  preset   the wallpaper preset: wallpaper_cast by default (#52: the scene from text, then the cast put into
           it from their ref images); wallpaper_ref (the first ref drawn into a scene); wallpaper from text only
  count    images to make; the first becomes the wallpaper (the rest stay in the run folder)
  cast     characters (gen char) in every daily. Text-only presets: their descriptions lead the prompt, like a
           project pass. With a ref (wallpaper_ref) the ref shows them and the descriptions are left out
  style    the look added after the theme: a [styles.NAME] (or several, "a, b"), or a phrase of literal
           text; "" = the preset's own `styles`. With a ref the text goes into ref_prompt's {scene};
           text-only presets get the styles from generate()
  ref, ref_prompt  for an edit-only preset (wallpaper_ref): the image that shows the cast (CHARACTER:REF or a
           path; default the first cast character's first ref), and the prompt template ({scene}, {name}, {keep}).
           For a cast preset, ref may be a list: one image per character (default each cast character's first ref)
  scene_prompt, stand_in, cast_prompt  for a cast preset (wallpaper_cast): the scene pass draws {stand_ins}
           (one stand_in per character, "on the left", ...) doing the theme, then the cast pass replaces each with
           its character ({replace}: "Replace the ... in image 1 with tulu, the character from image 2."). With
           stand_in = "" the scene has nobody in it and the cast pass adds the characters instead.
           [daily.stand_ins] CHARACTER = "a rough look-alike": that character's stand-in instead of stand_in
           (ignored when stand_in = "")
  scenes_file  (#150) a TOML file of `[[scene]]` tables, text = a whole directed tableau (who does what to whom,
           props worked in) and an optional cast = ["name", ...]. Written ahead in batches by a Claude thread.
           A scene with needs = [...] names no place of its own and gets a setting (below); without needs it keeps its place.
           Wins over months/weekdays/themes (not over `dates`), no repeat within no_repeat_days
  props, props_per_day  [daily.props] category = [items]: each day props_per_day items, from as many different
           categories, picked by the date, are added to the theme ("..., with a boombox and a DeLorean")
  themes   the scene for the day, picked at random (by the date: a re-run that day gets the same theme,
           with a new seed) from the ones the past daily runs haven't used in the last no_repeat_days
  no_repeat_days  at least this many days between two uses of a theme (default 7)
  [settings.NAME]  (#175) where a scene happens: text ("in a shopping mall") and tags. An open scene (one with
           needs) gets a setting whose tags cover its needs, not one used in the last no_repeat_days
  absurd   chance (0-1) that the pick ignores the needs, for an absurd pairing
  [daily.dates]    "MM-DD" (every year) or "YYYY-MM-DD" (one year: movable feasts) = a theme or a list
  [daily.months]   jan..dec = the same for a month
  [daily.weekdays] mon..sun = the same for a weekday
                   The most specific entry for a day replaces `themes`: YYYY-MM-DD, MM-DD, month, weekday.

Runs land in the normal output folder (<date>/<time>-<preset>-daily-<theme>/), so `gen recent` lists them;
run.json gets a "daily" entry (date, theme, setting, character versions). Every attempt adds one line to
<output_dir>/daily.log. On any failure (ComfyUI down, a cast character missing, ...) the wallpaper is left
alone, the reason goes to the log and stderr, and the exit code is 1.

Test runs (test_run, the MCP `daily_test` tool, also on gen tunnel): the same run for a chosen day, but the
wallpaper is never set, run.json's daily entry has "test": true so the run doesn't count in the no-repeat
history, and its daily.log line starts with "test: ".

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
import pieces

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")
DEFAULT_WAIT = 600  # seconds for ComfyUI to come up: a scheduled run may have just started WSL


def settings(conf: dict | None = None, parts: dict | None = None) -> dict:
    conf = conf or imagegen.load_config()
    d = {"preset": "wallpaper_cast", "count": 1, "cast": [], "style": "", "no_repeat_days": 7, "themes": [],
         "dates": {}, "months": {}, "weekdays": {}, "ref": "", "ref_prompt": "", "scene_prompt": "",
         "stand_in": "", "stand_ins": {}, "cast_prompt": "", "props": {}, "props_per_day": 0, "scenes_file": "", "hero": "small round cartoon hero",
         "wording": {}, "absurd": 0.1, **conf.get("daily", {})}
    d["scenes"] = load_scenes(d["scenes_file"])
    d["settings"] = load_settings(conf)
    offered = {t for s in d["settings"].values() for t in s["tags"]}
    for sc in d["scenes"]:
        unknown = set(sc["needs"] or []) - offered
        if d["settings"] and unknown:
            raise ValueError(f"{d['scenes_file']}: no [settings] has the tag {', '.join(sorted(unknown))}")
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


def load_settings(conf: dict) -> dict[str, dict]:
    """[settings.NAME] (#175): {name: {text, tags}}."""
    out = {}
    for name, s in conf.get("settings", {}).items():
        text = s.get("text") if isinstance(s, dict) else None
        tags = s.get("tags", []) if isinstance(s, dict) else None
        if not isinstance(text, str) or not text.strip() or not isinstance(tags, list):
            raise ValueError(f"[settings.{name}] needs text = \"...\" (and tags = [\"...\"] if given)")
        out[name] = {"text": text.strip(), "tags": [str(t) for t in tags]}
    return out


def pick_setting(d: dict, day: date, needs: list[str], recent: dict[str, date] | None = None) -> str | None:
    """A setting's name for a scene: one whose tags cover `needs`, or (the `absurd` chance) any of them. Skips
    those used within no_repeat_days (all used: the one(s) longest ago). The date decides, like pick_theme."""
    rng = random.Random(f"settings:{day.isoformat()}")
    absurd = rng.random() < float(d["absurd"])
    pool = sorted(n for n, s in d["settings"].items() if absurd or set(needs) <= set(s["tags"]))
    if not pool:
        return None
    recent = recent or {}
    floor = max(1, int(d["no_repeat_days"]))
    free = [n for n in pool if n not in recent or (day - recent[n]).days >= floor]
    if not free:
        oldest = min(recent[n] for n in pool)
        free = [n for n in pool if recent[n] == oldest]
    return rng.choice(free)


def recent_themes(conf: dict, day: date, days: int, key: str = "theme") -> dict[str, date]:
    """{theme (or another `daily` key, such as "setting"): the last day it was used} over the `days` days before `day`, from past daily runs' run.json.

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
                theme, used = None if meta.get("test") else meta.get(key), fdate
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


def _fill(d: dict, key: str, **blanks) -> pieces.Prompt:
    """A [daily] template (scene_prompt, cast_prompt) or [daily.wording] one, its {blanks} filled."""
    top = key in ("scene_prompt", "cast_prompt")
    name = f"[daily] {key}" if top else f"[daily.wording] {key}"
    tmpl = str((d if top else d["wording"]).get(key) or "").strip()
    if not tmpl:
        raise ValueError(f"{name} is missing from config.toml")
    try:
        text = tmpl.format(**blanks)
    except (KeyError, IndexError, ValueError) as e:
        raise ValueError(f"{name}: only {', '.join('{' + k + '}' for k in blanks)} can be filled in ({e})") from None
    return pieces.fill(tmpl, name, _text=text, **{k: v if isinstance(v, pieces.Prompt) else str(v)
                                                  for k, v in blanks.items()})


def with_props(d: dict, theme: str, props: list[str], source: str = "theme") -> pieces.Prompt:
    if not props:
        return pieces.of(theme, source=source)
    items = props[0] if len(props) == 1 else ", ".join(props[:-1]) + " and " + props[-1]
    return _fill(d, "props", scene=pieces.of(theme.rstrip().rstrip(","), source=source),
                 items=pieces.of(items, source="props"))


def _literal_style(d: dict) -> pieces.Prompt:
    """[daily] style as literal text ("" when it names [styles], which generate() adds)."""
    return pieces.of("" if d["styles"] else d["style"], "style", "[daily] style")


def load_scenes(path: str) -> list[dict]:
    """The directed scenes (#150) of [daily] scenes_file (relative = under the repo): `[[scene]]` tables with
    `text` (a whole tableau, props and other creatures included), an optional `cast` list of characters and
    optional `needs` (#175): a list, possibly empty, means the text names no place and a setting is added."""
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
        needs = sc.get("needs") if isinstance(sc, dict) else None
        if not isinstance(text, str) or not text.strip() or not isinstance(cast, list) \
                or not (needs is None or isinstance(needs, list)):
            raise ValueError(f"{path}: scene {i} needs text = \"...\" (and cast/needs = [\"...\"] if given)")
        out.append({"text": text.strip(), "cast": [str(c) for c in cast], "hero": str(sc.get("hero") or "").strip(),
                    "needs": None if needs is None else [str(t) for t in needs]})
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
    Named styles are left to generate() (plan's gen_styles)."""
    import characters
    import projects
    used, cast_text = {}, []
    for name in _pool(d["cast"]):
        ch = characters.load(name)  # FileNotFoundError names the known characters
        desc = characters.state_at(ch)["description"]
        if not desc.strip():
            raise ValueError(f"character '{name}' has no description yet: gen char set {name} --desc '...'")
        used[name] = ch["version"]
        cast_text.append(pieces.of(desc, "character", name))
    return pieces.join([*cast_text, pieces.of(theme, source="theme"), _literal_style(d)]), used


def ref_prompt(d: dict, theme: str, used: dict) -> str:
    """The prompt when the ref image shows the character: the scene plus [daily] ref_prompt, without the
    cast's text descriptions (written for text-only models, they say things like "plain white background,
    standing", and with a ref the model then copies the ref's pose and white background).
    ref_prompt may use {scene}, {name} and {keep} (the character's keep words); without {scene}, the scene goes first."""
    scene = pieces.join([pieces.of(theme, source="theme"), pieces.of(d["style"], "style", ", ".join(d["styles"]) or "[daily] style")])
    import characters
    first = next(iter(used), None)
    name = pieces.of(characters.load(first).get("title") or first, "character", first) if first else "the character"
    # what a redraw from the ref tends to lose (tulu's tail), as the character says it
    words = characters.state_at(characters.load(first)).get("keep", "") if first else ""
    wording = str(d["wording"].get("keep") or "")
    keep = pieces.fill(wording, "[daily.wording] keep", keep=pieces.of(words, "character", first)) if words else ""
    tmpl = (d["ref_prompt"] or "").strip()
    if first and not words and "{keep}" in tmpl:
        imagegen.log(f"note: {first} has no `keep` words, so ref_prompt asks to keep nothing extra: "
                     f"gen char set {first} --keep \"...\"")
    if not tmpl:
        return scene
    if "{scene}" not in tmpl:
        tmpl = "{scene}. " + tmpl
    try:
        return pieces.fill(tmpl, "[daily] ref_prompt", _text=tmpl.format(scene=scene, name=name, keep=keep),
                           scene=scene, name=name, keep=keep)
    except (KeyError, IndexError, ValueError) as e:
        raise ValueError(f"[daily] ref_prompt: only {{scene}}, {{name}} and {{keep}} can be filled in ({e})") from None


PLACES = ("on the left", "on the right", "in the middle", "in the foreground", "in the background")


def _name(name: str | None) -> str:
    import characters
    return (characters.load(name).get("title") or name) if name else "the character"


def cast_prompts(d: dict, theme: str, names: list[str | None]) -> tuple[str, str]:
    """(scene prompt, cast prompt) for a cast preset: the scene pass draws a stand-in per character (unless
    stand_in is ""), the cast pass replaces each with its character from image 2, 3, ...; {scene} = theme plus
    a literal style (named styles come from generate())."""
    scene = pieces.join([pieces.of(theme, source="theme"), _literal_style(d)])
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
        stand_ins = _fill(d, "hero_stand_in", hero=hero)
        replace = _fill(d, "hero_replace", hero=hero)
    elif stand_in:  # "" = nobody in the scene, the edit adds them (stand_ins too are then unused)
        def placed(look: str, place: str) -> pieces.Prompt:
            return pieces.of(f"{look}{place}", "fixed wording", "[daily] stand_in")
        if all(lk == looks[0] for lk in looks):
            stand_ins = pieces.join([placed(looks[0], places[0]),
                                     *(_fill(d, "another", place=pl) for pl in places[1:])])
        else:
            stand_ins = pieces.join([placed(lk, pl) for lk, pl in zip(looks, places)])
        if n == 1:
            replace = _fill(d, "replace")
        else:
            replace = pieces.join([_fill(d, "replace_each", place=places[k], image=k + 2) for k in range(n)], " ")
    else:
        stand_ins = _fill(d, "empty")
        replace = pieces.join([_fill(d, "add", name=pieces.of(_name(nm), "character", nm), image=k + 2)
                               for k, nm in enumerate(names)], " ")
    return (_fill(d, "scene_prompt", scene=scene, stand_ins=stand_ins),
            _fill(d, "cast_prompt", replace=replace, scene=scene, images=imagegen.image_list(n)))


def plan(day: date | None = None, conf: dict | None = None, parts: dict | None = None,
         setting: str | None = None) -> dict:
    """parts (#175): named prompt parts swapped for this run, as generate(parts=) takes them.
    setting: a [settings] name to use whatever the scene, or "none"; None = the day's pick for an open scene."""
    day = day or date.today()
    conf = conf or imagegen.load_config()
    parts = dict(parts or {})
    d = settings(conf, parts)
    if setting not in (None, "none") and setting not in d["settings"]:
        raise ValueError(f"unknown setting '{setting}' (use none, {', '.join(d['settings'])})")
    recent = recent_themes(conf, day, max(1, int(d["no_repeat_days"])) - 1)
    directed = pick_scene(d, day, recent)
    if directed:  # a whole tableau: its props and creatures are already in the text, and it may name its cast
        theme, where, props = directed["text"], "scenes", []
        d = {**d, "cast": directed["cast"] or d["cast"], "hero": directed["hero"] or d["hero"]}
        scene = pieces.of(theme, source="scene")
        if setting is None and directed["needs"] is not None:
            used_settings = recent_themes(conf, day, max(1, int(d["no_repeat_days"])) - 1, "setting")
            setting = pick_setting(d, day, directed["needs"], used_settings)
    else:
        theme, where = pick_theme(d, day, recent)
        d = {**d, "hero": ""}  # the generic stand-in works for the plain themes
        props = pick_props(d, day)
        scene = with_props(d, theme, props)
    setting = None if setting == "none" else setting  # plain themes name their own place: only an explicit one
    if setting:
        scene = _fill(d, "setting", scene=pieces.of(scene.rstrip(" ,."), source="scene") if directed else scene,
                      setting=pieces.of(d["settings"][setting]["text"], source="setting"))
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
    preset = conf["presets"][d["preset"]]
    lead = imagegen.character_lead(preset, d["preset"])  # fails here
    return {"parts": parts, "gen_parts": gen_parts, "suffix": suffix, "look": look,
            "lead": str(lead("")),
            "date": day.isoformat(), "theme": theme, "from": where, "setting": setting, "props": props, "prompt": prompt, "cast": used,
            "styles": d["styles"], "gen_styles": [] if ref else d["styles"],  # with a ref: in the prompt
            "post": imagegen.style_post(d["styles"], conf) if ref else [],  # ...so their post steps come from here
            "preset": d["preset"], "count": max(1, int(d["count"])), "ref": ref,
            "refs": refs, "cast_prompt": cast_prompt}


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
        parts: dict | None = None, seed: int | None = None, test: bool = False, setting: str | None = None) -> dict:
    """Make today's wallpaper and set it. Raises (wallpaper untouched) on any failure; logs either way.
    test: see test_run; it overrides set_wallpaper."""
    conf = None
    set_wallpaper = set_wallpaper and not test
    tag = "test: " if test else ""
    try:
        conf = imagegen.load_config()
        p = plan(day, conf, parts, setting)
        imagegen.Comfy(conf["comfy_url"]).wait_ready(timeout=wait)  # generate() then finds it up
        run = imagegen.generate(p["prompt"], p["preset"], p["count"], seed, label=f"{DAILY_LABEL}{imagegen.slug(p['theme'], 30)}",
                                source_image=p["ref"], edit=p["ref"] is not None, draws_scene=p["ref"] is not None,
                                styles=p["gen_styles"], post=p["post"], refs=p["refs"] or None,
                                cast_prompt=p["cast_prompt"], parts=p["gen_parts"])
        if not run["images"]:
            raise RuntimeError(f"the run made no images ({run['run_dir']})")
        rf = Path(run["run_dir"]) / "run.json"
        meta = json.loads(rf.read_text())
        meta["daily"] = run["daily"] = {k: p[k] for k in ("date", "theme", "from", "setting", "props", "cast", "ref",
                                                          "refs", "styles")}
        if p["parts"]:  # with a ref, generate() never sees the style's parts (they are in the prompt)
            meta["daily"]["parts"] = p["parts"]
        if test:  # recent_themes and the app's theme counts skip it
            meta["daily"]["test"] = run["daily"]["test"] = True
        rf.write_text(json.dumps(meta, indent=2))
        good = [im for im in run["images"] if not im.get("blank")]
        if not good:  # a black wallpaper is worse than yesterday's
            raise RuntimeError(f"every image came out blank (black) ({run['run_dir']})")
        image = good[0]["path"]
        run["wallpaper"] = imagegen.set_wallpaper(image) if set_wallpaper else None
    except Exception as e:
        _log(f"{tag}FAILED, wallpaper unchanged: {type(e).__name__}: {e}", conf)
        raise
    _log(f"{tag}ok: {p['theme']!r} -> {run['wallpaper'] or image}" + ("" if set_wallpaper else " (not set)"), conf)
    return run


TEST_WAIT = 30  # seconds: a caller is waiting, and ComfyUI is normally already up


def test_run(day: str | None = None, parts: dict | None = None, seed: int | None = None,
             setting: str | None = None) -> dict:
    """A daily run to try a change (MCP `daily_test`, #182): never sets the wallpaper, doesn't use up its theme."""
    return run(date.fromisoformat(day) if day else None, TEST_WAIT, False, parts, seed, test=True, setting=setting)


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
    ap.add_argument("--setting", metavar="NAME", help="use this [settings] place (or none) instead of the day's pick")
    imagegen._add_part_arg(ap)
    a = ap.parse_args(argv)
    parts = imagegen.parse_parts(a.parts)
    if a.show:
        p = plan(a.date, parts=parts, setting=a.setting)
        print(f"{p['date']}: {p['theme']}  (from {p['from']})")
        print(f"preset:  {p['preset']} x{p['count']}" + (f", style {', '.join(p['styles'])}" if p["styles"] else ""))
        if p["setting"]:
            print(f"setting: {p['setting']}")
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
        else:
            print(f"prompt:  {p['prompt']}")
        if p["lead"]:  # what generate() puts in front (a LoRA preset)
            print(f"lead:    {p['lead']}")
        if p["parts"]:  # what generate() appends, so the swapped wording can be read
            if p["suffix"]:
                print(f"suffix:  {p['suffix'].lstrip(', ')}")
            if p["look"]:
                print(f"look:    {p['look']}")
        return 0
    try:
        r = run(a.date, a.wait, not a.no_set, parts, setting=a.setting)
    except Exception:
        return 1  # already logged with the reason
    imagegen._print_run(r, a.open)
    if r["wallpaper"]:
        print("wallpaper set:", r["wallpaper"])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
