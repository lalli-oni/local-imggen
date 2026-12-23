---
model: character LoRAs (klein 4B `tulu_lora` so far)
presets: those running a LoRA (PR #172, `wallpaper_klein_lora`, not on main yet)
---
# Prompting with a character LoRA

A LoRA works for one model family only; klein3, Qwen and Boogu LoRAs are not trained yet. Everything below is **seen** (one test, 2026-12-23, thread "Test tulu LoRA in wallpapers", few seeds) unless it says otherwise. Images: `/mnt/project-files/lora-eval/wallpaper-klein/`.

## Rules to start from
- **Start with the trigger** `tulu_lora`, then **name the features the captions name**: "four tentacles over the mouth", "small bat wings at its sides". Training captions that name a feature bind it; unnamed features are treated as optional (tested, runs 5-7 in #134). Without "four tentacles over the mouth" the result was a baby dragon.
- **Don't write "chubby round body like a stuffed toy"**: it came out borderline obese (Þór). The v7 captions contain that phrase, so the LoRA already leans chubby; leave body shape to it (Þór's wish: cute chubby like a stuffed animal, not obese, skinny or muscular).
- **A look style must not name interiors.** The synthwave suffix (shag carpet, wood panelling) forced a rec room over a desert road and "beach"; `--style none` gave the real scene. The suffix was already softened in #153, so recheck before assuming it still does.
- **Tulu is centred and front-on** by default (the training set is centred portraits).
- **Steps**: 4, 8 and 16 look nearly identical (distilled model).
- **"Wide shot, small in the frame" is the suspected cause of tulu going off-model. unconfirmed**: a framing A/B is running in the thread above; update this line when it reports.

## What fails
- An **edit pass with the LoRA on a Qwen scene** keeps the hero's human body or moves the tentacles onto another creature (seen). Masked inpaint is the next try (thread "Inpaint lil tulu into wallpapers").
- Tentacles read as one clump rather than four, and arms get thick at the beach (v7 @2000, #134).

## A/B log
| Date | Change | Seeds | Result |
|---|---|---|---|
| 2026-12-23 | with/without "four tentacles over the mouth" | few | without: baby dragon |
| 2026-12-23 | with/without "chubby round body like a stuffed toy" | few | with: borderline obese |
| 2026-12-23 | synthwave suffix vs `--style none` | few | suffix forced a rec room, none gave the real scene |
| pending | framing "wide shot, small in the frame" vs closer | | thread "Test tulu LoRA in wallpapers" |
