---
model: character LoRAs (klein 4B `tulu_lora` so far)
presets: those running a LoRA (`wallpaper_klein_lora`)
---
# Prompting with a character LoRA

A LoRA works for one model family only; klein3, Qwen and Boogu LoRAs are not trained yet. Everything below is **seen** (one test, 2026-12-23, thread "Test tulu LoRA in wallpapers", few seeds) unless it says otherwise. Images: `/mnt/project-files/lora-eval/wallpaper-klein/`.

## Where the wording lives
`synthwave_open` and `[presets.wallpaper_klein_lora]` in config.toml; workflows `flux2_klein_lora_*.json`. Setup: [../lora-wallpapers.md](../lora-wallpapers.md).

## Rules to start from
- **Start with the trigger** `tulu_lora`, then **name the features the captions name**: "four tentacles over the mouth", "small bat wings at its sides". Training captions that name a feature bind it; unnamed features are treated as optional (tested, runs 5-7 in #134). Without "four tentacles over the mouth" the result was a baby dragon.
- **Don't write "chubby round body like a stuffed toy"**: it came out borderline obese (Þór). The v7 captions contain that phrase, so the LoRA already leans chubby; leave body shape to it (Þór's wish: cute chubby like a stuffed animal, not obese, skinny or muscular).
- **A look style must not name interiors.** The synthwave suffix (shag carpet, wood panelling) forced a rec room over a desert road and "beach"; `--style none` gave the real scene. The suffix was already softened in #153, so recheck before assuming it still does.
- **Tulu is centred and front-on** by default (the training set is centred portraits).
- **Steps**: 4, 8 and 16 look nearly identical (distilled model).
- **Framing words** (wallpaper_klein_lora, 8 steps, 16:9, seeds 100-101, 2 scenes): no framing words = tulu large and centred; "wide shot, the character small in the frame" kept tulu on-model here; "medium shot, the character large in the frame" gave the largest tulu. The DeLorean no-framing column is missing from the sheets.
- **Does "wide shot, small in the frame" push tulu off-model? unconfirmed.** The test above is inconclusive: it used different seeds from the earlier sweep where tulu failed, and placed the words differently, so it neither blames nor clears the wording.
- **"glowing grids" in `synthwave_open`** draws neon grid lines, on beach sand too (seen). Keep it: the grids are integral to synthwave (Þór).

## What fails
- An **edit pass with the LoRA on a Qwen scene** kept the hero's human body or moved the tentacles onto another creature (seen, 2 seeds, with the default style and suffix appended to the instruction, so not a clean test). A masked inpaint works instead (seen, 2026-12-24, 4 seeds): all on-model, scene kept, slightly flatter and brighter than the room's light. Give the box a generous margin or tulu is cut off at a straight edge.
- Tentacles read as one clump rather than four, and arms get thick at the beach (v7 @2000, #134).

- **In `gen daily`** the inpaint prompt is `[daily.repaint] prompt`, with `{doing}` filled with Claude's note on the stand-in's pose and action (seen, 2026-12-24, one scene: see the log).

## A/B log
| Date | Change | Seeds | Result |
|---|---|---|---|
| 2026-12-23 | with/without "four tentacles over the mouth" | few | without: baby dragon |
| 2026-12-23 | with/without "chubby round body like a stuffed toy" | few | with: borderline obese |
| 2026-12-23 | synthwave suffix vs `--style none` | few | suffix forced a rec room, none gave the real scene |
| 2026-12-23 | framing: none / "wide shot, character small in the frame" / "medium shot, character large in the frame" | 100, 101 | wide: tulu on-model; medium: largest tulu; none: large, centred. Inconclusive for going off-model (different seeds and word placement from the failing sweep) |
| 2026-12-23 | old synthwave style vs `synthwave_open` (DeLorean in desert) | 100, 101 | old: neon shop with shag rugs and panelling; open: real desert road |
| 2026-12-23 | `synthwave_open` "glowing grids" | 100, 101 | grid lines on beach sand in every image; intended, keep |
| 2026-12-24 | masked inpaint of a Qwen scene's hero (box 0.31,0.25,0.27,0.50), `--style none`, "a small lil tulu ... matching the scene's lighting and style" | 100-103 | 4/4 on-model; box too tight on the right in 2 (hard edge), one wing hidden |
| 2026-12-24 | daily repaint, sparse room, one seed: denoise 1.0 / big box (39% x 93%), 1.0 / tight box, 0.85 and 0.7 / big box | 2700811593 | big box at 1.0 and 0.85: pale rectangle; tight: mostly blends, edge at the head; 0.7: blends but takes the stand-in's yellow |
| 2026-12-24 | same room, mask shaped like the stand-in (holes filled, a bit fatter; made with a klein edit), 1.0 | 2700811593-5 | 3/3 blend, no rectangle; wings mostly hidden, a pale patch in one. With the mask's eye and nose holes left in, the bear's face stayed |
| 2026-12-24 | busy scene (pizza delivery), klein-edit mask that did not line up with the stand-in | 100-102 | 0/3: no usable tulu. Not a fair test of shaped masks |
| 2026-12-24 | same, wider box 0.25,0.22,0.37,0.56 | 100-103 | hard edge gone, full tail, both wings show; still brighter and smoother than the scene |
