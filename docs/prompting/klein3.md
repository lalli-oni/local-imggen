---
model: FLUX 3 Image Klein 5.6B (bf16, distilled)
presets: klein3, wallpaper_klein3_lora
---
# Prompting FLUX 3 klein 5.6B

16 steps, no CFG, so the negative does nothing. Most of our prompt-wording evidence is from the tulu LoRA (below); the rest is mostly how the model behaves. The 9B prompt upsampler is **not** used, so prompts are not rewritten.

## What we saw
- **Photographic, cooler, quieter** than klein; believable cabins (tested, 3 scenes x 4 seeds). Market prompts give wide, top-down compositions with many gulls.
- **Very stable across steps** (tested): don't tune steps to fix wording problems.
- **Text-to-image steps**: the comparison grids used 24, the preset runs 16. If a fault shows at 16, try `--steps 24` before rewording (see `docs/model-comparison.md`).
- **Text**: signs mostly cleaner ("GAME ON") but cabinet text garbled (tested).
- **Stray extras**: cabin seed 1 grew a second door at 16 and 32 steps; one edit grew a stray tentacle from the head (seen). Say how many of a thing there should be.
- **Edits**: weak on "surprised" (reads worried); prop in a hand right in both seeds but once low and closed; cleanest pixel art; side view stays three-quarter (tested, 2 seeds, #108).

## With the tulu LoRA (`wallpaper_klein3_lora`)
LoRA `tulu_klein3_v2` (step 4000) on distilled klein3, one overnight test on 2026-12-27 (about 80 images, mostly 1 or 2 seeds, 16:9 synthwave scenes
and edits). Claude's reads; Þór has not reviewed them in detail. Rules shared with klein 4B are in [lora.md](lora.md). Sheets: `/mnt/project-files/lora-eval/klein3-*.jpg`.

**Text-to-image**
- **Say what the head, hands and feet look like**: "smooth bald round green head, green webbed hands and feet" (7 costume scenes, only 1 seed each, so short of the
  2-seed rule, but the same way every time: seen. Without it hair or a human body, with it neither in 7/7). Not part of tulu's character features: Þór has not decided, so type it into the prompt.
- Lowering the LoRA strength gave more hair (seen). Keep 1.0.
- "sitting on a chair behind a desk" put tulu behind the desk instead of on it (seen).
- "short stubby tentacles" did little (seen). An edit does it better.
- A back view grew tentacles on the back of the head (seen). The preset adds "four tentacles over the mouth" to every view, which may be why (unconfirmed).

**Edits** (edit of an existing image, `gen edit`)
- **Outfit on the main ref** (Santa, sweater, robe, astronaut suit) stayed on-model in 3 of 4; plain `klein3` did about as well as with the LoRA (seen, 4
  outfits, 1 seed). The sweater spread onto the head in both (worse without the LoRA, which knitted the face too). The astronaut suit's
  collar covered the tentacles in both.
- **Then into a scene**: a second edit moved the dressed tulu into a scene well (seen, 4 outfits). The result is only about 1 MP, in the ref's shape.
- **Remove hair**: worked 6 of 6 (tested, 6 scenes).
- **Shorter, stubbier tentacles**: with the LoRA they got shorter, but the visible arm was dropped; plain `klein3` turned them into finger-like stubs (seen, 1 image).
- **Fixing a human body** removed the tentacles (seen, 1 run). Reword and draw again instead.

## Second image (`--ref`, #169)
- Name the pictures "image 1" and "image 2".
- **Keeps the rest of the picture** (tested, 4 runs), but a thorn rune (ᚦ) came out small and wrong every time (tested, 2 wordings x 2 seeds).

## Where the wording lives
Same `[styles.*]` as the other presets. `[presets.wallpaper_klein3_lora]` adds `trigger` and the character's features; the head, hands and feet words are typed into the prompt for now.

## Maker advice
Black Forest Labs' [FLUX.2 prompting guide](https://docs.bfl.ml/guides/prompting_guide_flux2) says the model pays more attention to what comes first, so put the most important element at the start (**maker**). The guide is for FLUX.2 pro and max, not klein; read from a search summary (the page is not reachable from the cloud sandbox), and **not tested** by us.

## A/B log
| Date | Change | Seeds | Result |
|---|---|---|---|
| 2026-11-28 | edit steps 16/24/32 | 1 | no visible gain, chose 16 (#107) |
| 2026-12-24 | `--ref` thorn: add "the upright line sticks out above and below the triangle" | 1, 2 | worse: a broken stem and a near-unchanged old rune (runs 155053 baseline, 161133) |
| 2026-12-27 | tulu LoRA strength 0 vs 1, same seed | 1 seed | the LoRA loads on distilled klein3 |
| 2026-12-27 | costume scenes, add "smooth bald round green head, green webbed hands and feet" | 1 per scene, 7 scenes | added wins 7/7: no hair, no human body; other details can change too (the pirate's duck lost its head) (`klein3-costume-words.jpg`) |
| 2026-12-27 | edit "remove the hair" on scenes that had it | 6 images | 6/6 removed, rest kept (`klein3-polish-hair.jpg`) |
