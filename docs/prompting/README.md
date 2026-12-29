# Prompt guides per model (#113, slice 2)

One short guide per model, so a thread writing or changing a prompt starts from what we already know. Read the guide for the
preset's model first; add what you learn before you finish (see "Adding a learning").

| Guide | Presets |
|---|---|
| [klein.md](klein.md) | `klein`, `wallpaper_ref_klein`, `wallpaper_klein_lora` (FLUX.2 klein 4B) |
| [klein3.md](klein3.md) | `klein3`, `wallpaper_klein3_lora` (FLUX 3 klein 5.6B) |
| [qwen.md](qwen.md) | `qwen`, `qwen_lite`, `wallpaper`, `wallpaper_ultrawide`, `wallpaper_ref`, `wallpaper_cast` (Qwen-Image 2.1) |
| [boogu.md](boogu.md) | `boogu_q4`, `boogu_edit_q4` (and the fp8 ones) |
| [lora.md](lora.md) | any preset running a character LoRA (`tulu_lora` on klein 4B and klein3) |

Not covered yet: SDXL/dreamshaper (SDXL presets are legacy), HiDream (comparison only), Kontext.

## Evidence labels
Every line carries one, so nobody mistakes a guess for a rule.
- **tested**: compared A/B (same seeds, one wording changed) or seen across several seeds. Say how many.
- **seen**: observed in one or two runs. A lead, not a rule.
- **unconfirmed**: a suspicion; an A/B is running or needed.
- **maker**: from the model makers' own docs, linked. Kept apart from what we saw on tulu.

## Adding a learning
Terms (prompt, baseline, candidate, seed set, verdict) are in [../prompts.md](../prompts.md).

1. Change **one** wording at a time, keep seeds, size, steps and style the same, and compare at least 2 seeds.
2. Add one row to the guide's **A/B log**: date, change, seeds, result, where the images are.
3. If it holds, add or fix a line in the guide above the log, with its label. If a later test contradicts a line, change the line and keep the log row.
4. Keep guides lean: a line earns its place only if dropping it made a prompt worse. Do not add tokens "just in case".
5. Private runs stay private: record what you saw in your own runs, not in runs of others.

Process for edits/prompts that change `config.toml` presets or suffixes: also update the guide's "Where the wording lives".
