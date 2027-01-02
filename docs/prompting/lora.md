---
model: character LoRAs (`tulu_lora` on klein 4B, klein3 and Qwen-Image 2.1)
presets: those running a LoRA (`wallpaper_klein_lora`, `wallpaper_klein3_lora`, `qwen_lora`)
---
# Prompting with a character LoRA

A LoRA works for one model family only; klein 4B, klein3 and Qwen-Image 2.1 have one, Boogu's is not trained. The rules below come from **klein 4B** (`wallpaper_klein_lora`) and are **seen** (one test, 2026-12-23, few seeds) unless they say otherwise. For what klein3 does differently (hair and human bodies, edits), read [klein3.md](klein3.md#with-the-tulu-lora-wallpaper_klein3_lora). Images: `/mnt/project-files/lora-eval/wallpaper-klein/`.

## Where the wording lives
`synthwave_open`, `[presets.wallpaper_klein_lora]` and `[presets.wallpaper_klein3_lora]` in config.toml; workflows `flux2_klein_lora_*.json` and `flux3_klein_lora_*.json`. Setup: [../lora-wallpapers.md](../lora-wallpapers.md).

## Rules to start from
- **Features go right after the trigger, before the scene** (tested, 3 scenes x 3 seeds): details and the exact prompts are in [klein.md](klein.md).
- **Start with the trigger** `tulu_lora`, then **name the features the captions name**: "four tentacles over the mouth", "small bat wings at its sides". Training captions that name a feature bind it; unnamed features are treated as optional (tested, runs 5-7 in #134). Without "four tentacles over the mouth" the result was a baby dragon.
  The LoRA preset adds both itself: `trigger` on the preset, `features` on the character (`gen char set tulu --features`).
- **Don't write "chubby round body like a stuffed toy"** on klein 4B: it came out borderline obese (Þór). The v7 captions contain that phrase, so the LoRA already leans chubby; leave body shape to it (Þór's wish: cute chubby like a stuffed animal, not obese, skinny or muscular).
- **A look style must not name interiors.** The synthwave suffix (shag carpet, wood panelling) forced a rec room over a desert road and "beach"; `--style none` gave the real scene. Still true after the softening in #153 (tested 2026-12-24, 3 scenes x 3 seeds: panelling and carpet on the moon).
- **Tulu is centred and front-on** by default (the training set is centred portraits).
- **Steps**: 4, 8 and 16 look nearly identical (distilled model).
- **Framing words** (wallpaper_klein_lora, 8 steps, 16:9, seeds 100-101, 2 scenes): no framing words = tulu large and centred; "wide shot, the character small in the frame" kept tulu on-model here; "medium shot, the character large in the frame" gave the largest tulu. The DeLorean no-framing column is missing from the sheets.
- **Does "wide shot, small in the frame" push tulu off-model? unconfirmed.** The test above is inconclusive: it used different seeds from the earlier sweep where tulu failed, and placed the words differently, so it neither blames nor clears the wording.
- **"glowing grids" in `synthwave_open`** draws neon grid lines, on beach sand too (seen). Keep it: the grids are integral to synthwave (Þór).

## On Qwen-Image 2.1 (`qwen_lora`, tested: 5 prompts x 8 seeds x 2 LoRAs, 2027-01-02)
- Order used: trigger, expression, pose, place, then the features and "chubby round body like a stuffed toy". It did not make tulu obese here. Features right after the trigger are untested on Qwen.
- **Say where the hands are.** "Sitting at a desk" usually sat tulu on the desk or the floor, and 10 of 16 images had a clear flaw. "Sitting behind a wooden desk with both hands on the desk top" always sat it behind the desk, with 4 of 16.
- Standing with the arms down is safe (beach: 0 of 16 with a clear flaw). An open waving hand is the hardest (8 of 16). Draw several seeds and pick.
- "Calm face" from the side still gives a scowl in some images.

## What fails
- An **edit pass with the LoRA on a Qwen scene** kept the hero's human body or moved the tentacles onto another creature (seen, 2 seeds, with the default style and suffix appended to the instruction, so not a clean test). A masked inpaint works instead (seen, 2026-12-24, 4 seeds): all on-model, scene kept, slightly flatter and brighter than the room's light. Give the box a generous margin or tulu is cut off at a straight edge.
- Tentacles read as one clump rather than four, and arms get thick at the beach (v7 @2000, #134).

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
| 2026-12-24 | same, wider box 0.25,0.22,0.37,0.56 | 100-103 | hard edge gone, full tail, both wings show; still brighter and smoother than the scene |
| 2027-01-02 | Qwen: "sitting at a desk" vs "sitting behind a wooden desk with both hands on the desk top" (LoRA v3 and v4) | 100-107 | clear flaws in 10/16 vs 4/16; the second always sits behind the desk |
