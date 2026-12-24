# How a prompt is built

Words to use in this repo, and the steps from a request to a picture. Agreed 2026-12-23. The parts marked
**not in the code yet** are agreed, but not built.

Writing or changing prompt text for a model? Read its guide in [prompting/](prompting/README.md) as well.

## Terms
| Term | Meaning |
|---|---|
| **Prompt** | Any piece of instruction text. A typed sentence, a daily theme, a scene, a prop list, a suffix |
| **Main prompt** | The prompt that says what happens: typed, or picked by `gen daily` |
| **Final prompt** | What the model receives, after all pieces are joined. One per model pass |
| **Preset** | `[presets.NAME]`: model, size, steps, passes, post steps, its `suffix` and its default styles |
| **Style** | `[styles.NAME]`: a look, as a `suffix`, optionally with post steps |
| **Place** | Where a scene happens: a slot in the scene. A scene may name its own; else `gen daily` fills it from `[places.NAME]` (a few words and `tags`). Blocking (who stands where) stays in the scene's words |
| **Character** | A shared character (`gen char`): description, `features`, `keep`, ref images |
| **Part** | A named piece inside a preset's or style's `suffix`, replaceable for one run |
| **Fixed wording** | Sentences around the other pieces, such as the daily's opening and rules |
| **Request** | What is asked of `gen`, by you, by Claude (MCP) or by the schedule |

"Theme", "scene" and "props" say where a main prompt (or part of one) came from.

## One request, step by step
```mermaid
flowchart TD
  R["1. Request<br/>main prompt, preset name, style names, characters"]:::main
  P["2. Load the preset<br/>suffix, model, passes, default styles"]:::preset
  S["3. Load styles and characters<br/>style suffix, description or ref image"]:::style
  F["4. Final prompt<br/>the pieces in order, one per model pass"]
  D["5. Draw<br/>raw image"]
  E["6. Finish<br/>upscale, post steps, run.json, sidecars, contact sheet"]
  R --> P --> S --> F --> D --> E
  classDef main fill:#0b6a63,color:#fff,stroke:#0b6a63
  classDef preset fill:#8a4b00,color:#fff,stroke:#8a4b00
  classDef style fill:#5634b5,color:#fff,stroke:#5634b5
```

### Example: command line
```
gen "a lighthouse keeper's cat fishing from a neon pier" -p wallpaper
```
| Order | Piece | From |
|---|---|---|
| 1 | `a lighthouse keeper's cat fishing from a neon pier` | main prompt (typed) |
| 2 | `wallpaper, wide landscape composition, highly detailed` | `[presets.wallpaper] suffix` |
| 3 | `synthwave vaporwave magical realism, ...` | `[styles.synthwave] suffix`, the preset's default style |

### Example: daily wallpaper
The schedule runs `gen daily`. It picks the main prompt for the date (`scenes.toml`, else `[daily]` themes plus
props) and uses `wallpaper_cast`, which draws twice. A scene with `needs` also gets a **place** whose `tags` cover
them (now and then any place, for an absurd pairing: `[daily] absurd`). `--place NAME|none` overrides.

| Pass | Order of pieces |
|---|---|
| 1, the scene | fixed opening, stand-in creature, main prompt, place (if the scene has `needs`), fixed rules (`[daily] scene_prompt`), preset suffix, `synthwave` suffix, `retro_digital` suffix (`[daily] style` replaces the preset's default) |
| 2, the swap | the cast wording only (`[daily] cast_prompt`), with pass 1's picture and tulu's ref image. No suffixes |

`gen daily --show` prints both.

## A character's words
| Field | What it is | Where it goes |
|---|---|---|
| `description` | Draws the character from text | In front of the prompt in project passes and text-only daily presets |
| `features` | What a LoRA preset's prompt must still name | A preset with `character` (and its `trigger`) starts the prompt with `trigger, features` |
| `keep` | What a redraw from the ref tends to lose | `{keep}` in `[daily] ref_prompt` |

A character without a LoRA leaves `features` empty. Set them with `gen char set NAME --features "..." --keep "..."`;
changing them stales nothing. A LoRA preset whose character has no features refuses to run. The trigger or the
features you already typed are not added twice.

## Swapping a part for one run
A `suffix` can name a piece of itself, `{sky}`, with its wording in `[styles.NAME.parts]` or `[presets.NAME.parts]`.
```
gen "a beach party" -p wallpaper --part sky="a pale morning sky"
```
`--part preset="..."` and `--part style="..."` replace the whole preset or style text, and `synthwave.sky` picks one
style when two share a name. `gen daily` takes `--part` too, and `gen sweep` compares wordings.

Only **preset and style suffixes** have parts today. The main prompt is what you type, and a character's words and
the fixed wording can't be swapped this way (**not in the code yet**).

## Rules
1. Every piece of text has one owner: the **character** (who), the **main prompt** (what), the **preset** (format and
   model wording) or the **style** (look). Fixed wording only holds them together.
2. Usual order: character, main prompt, preset, style. A LoRA preset's trigger goes before the character.
3. Position probably matters, so the order is deliberate and the key stays `suffix`. Black Forest Labs advise
   putting what matters most first ([maker guide](https://docs.bfl.ml/guides/prompting_guide_flux2), FLUX.2 pro
   and max). On klein with the tulu LoRA, the character's
   features first beat features last ([klein guide](prompting/klein.md)); other models are untested.
4. An edit instruction gets nothing added unless asked for: `gen edit` adds no preset suffix and no default
   style, only a `--style` you pass.
5. Negative text belongs to the preset and the request only. Only the SDXL presets use it: klein ignores it,
   and Qwen runs at cfg 1, where it has no effect.

## Where the fixed wording lives
All in `config.toml`, with named `{blanks}`: `[daily]` `scene_prompt`, `cast_prompt`, `ref_prompt` and
`stand_in`; `[daily.wording]` (stand-in and replace sentences, props, place); `[stages.*] instruction`;
`[bakeoff] ref_prompt`; a preset's `cast_prompt`.

## What a run records
`run.json` and each image's sidecar keep `pieces`: every piece of the final prompt, in order, as
`{"owner", "from", "text"}` (owner: character, main prompt, preset, style, fixed wording). A scene-then-cast run
also has `cast_pieces` for the second pass. Negative text is recorded as before (`negative`).

## Today: where the code differs
| Area | Today |
|---|---|
| Name of the main prompt | `prompt`, `theme`/scene, `snippets` + `extra` (projects), `instruction` (edit, stages) |
| A character's words | on the character, except "wings" in `[daily] cast_prompt` |

The joining itself is `dress()` in `imagegen.py`; `prompt_texts()` fills the parts, and `pieces.py` keeps track
of who owns what (`collect_pieces()`).

## Comparing prompts (A/B)
| Term | Meaning |
|---|---|
| **Baseline (A)** | What we use now |
| **Candidate (B)** | The baseline with one change. More candidates are C, D |
| **Change** | The single piece of text or setting that differs |
| **Seed set** | The same seeds for every column |
| **Verdict** | Candidate wins, baseline stays, or can't tell |

Say "version" or "column", not "arm" or "variant".
