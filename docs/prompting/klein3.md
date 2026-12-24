---
model: FLUX 3 Image Klein 5.6B (bf16, distilled)
presets: klein3, wallpaper_klein3_lora
---
# Prompting FLUX 3 klein 5.6B

16 steps, no CFG, so the negative does nothing. We have little prompt-specific evidence yet: most of what we know is how the model behaves, not how its prompt wording matters. The 9B prompt upsampler is **not** used, so prompts are not rewritten.

## What we saw
- **Photographic, cooler, quieter** than klein; believable cabins (tested, 3 scenes x 4 seeds). Market prompts give wide, top-down compositions with many gulls.
- **Very stable across steps** (tested): don't tune steps to fix wording problems.
- **Text-to-image steps**: the comparison grids used 24, the preset runs 16. If a fault shows at 16, try `--steps 24` before rewording (see `docs/model-comparison.md`).
- **Text**: signs mostly cleaner ("GAME ON") but cabinet text garbled (tested).
- **Stray extras**: cabin seed 1 grew a second door at 16 and 32 steps; one edit grew a stray tentacle from the head (seen). Say how many of a thing there should be.
- **Edits**: weak on "surprised" (reads worried); prop in a hand right in both seeds but once low and closed; cleanest pixel art; side view stays three-quarter (tested, 2 seeds, #108).

## With the tulu LoRA (`wallpaper_klein3_lora`)
Not tried yet. The prompt rules are in [lora.md](lora.md).

## Second image (`--ref`, #169)
- Name the pictures "image 1" and "image 2".
- **Keeps the rest of the picture** (tested, 4 runs), but a thorn rune (ᚦ) came out small and wrong every time (tested, 2 wordings x 2 seeds).

## Where the wording lives
Same `[styles.*]` as the other presets. `[presets.wallpaper_klein3_lora]` adds `trigger` and the character's features.

## Maker advice
Black Forest Labs' [FLUX.2 prompting guide](https://docs.bfl.ml/guides/prompting_guide_flux2) says the model pays more attention to what comes first, so put the most important element at the start (**maker**). The guide is for FLUX.2 pro and max, not klein; read from a search summary (the page is not reachable from the cloud sandbox), and **not tested** by us.

## A/B log
| Date | Change | Seeds | Result |
|---|---|---|---|
| 2026-11-28 | edit steps 16/24/32 | 1 | no visible gain, chose 16 (#107) |
| 2026-12-24 | `--ref` thorn: add "the upright line sticks out above and below the triangle" | 1, 2 | worse: a broken stem and a near-unchanged old rune (runs 155053 baseline, 161133) |
