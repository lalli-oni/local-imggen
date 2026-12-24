---
model: FLUX.2 klein 4B (fp8, distilled)
presets: klein, wallpaper_ref_klein, wallpaper_klein_lora
---
# Prompting FLUX.2 klein 4B

Runs 4 steps, cfg 1: the negative prompt does nothing (`workflows/flux2_klein_t2i.json` zeroes the negative conditioning). Say what you want, not what to avoid.

## What works
- **Literal reading** (tested, 3 scenes x 4 seeds, `docs/model-comparison.md`): it draws the 80s words you give it (waterbed, wood panelling, a legible "GAME ON"). If a style names an interior, expect that interior.
- **One main sign text, exactly quoted**: legible. Further signs often come out garbled (tested, same grids).
- **Edits name the body part** (seen, #40/#108): "wave with one tentacle" was ambiguous. Say which arm, which hand. A prop in a specific hand is unreliable (wrong hand once, a rattle once: tested, 2 seeds).
- **Edit steps**: 4 is enough. More changed almost nothing, and 16 tinted the background (tested, #107). For ref-image wallpapers, `wallpaper_ref_klein` uses 16: "far fewer quirks on tulu than 8" (seen, config.toml comment).
- **Composition shifts with step count and seed** (seen): cabin seed 1 jumped from distant to close-up at 16 steps.
- Edit "night sky" gives a photoreal galaxy filling the frame (seen): ask for "a dark night sky with stars" and name what stays.
- **Framing**: whether "wide shot, small in the frame" pushes a character off-model is **unconfirmed** (inconclusive test with the tulu LoRA, see [lora.md](lora.md)).

## What breaks
- Garbled secondary text; drifting tentacles in a side view (tested, 2 seeds).
- Swapping a character into a Qwen scene with an edit: see [lora.md](lora.md).

## Second image (`--ref`, #169)
- Name the pictures "image 1" (the source) and "image 2" (the ref).
- **A small symbol is only roughly copied** (tested, 2 wordings x 2 seeds): a thorn rune (ᚦ) came out as a wynn (ᚹ), with no stem above the triangle.
- **Other glowing things get overwritten** (tested, same 4 runs): the wrist screen was replaced too, even with "including the wrist screen" in the keep list.

## Where the wording lives
`[styles.*]` and preset `suffix` in config.toml; edit instructions come from the caller.

## Maker advice
Black Forest Labs' [FLUX.2 prompting guide](https://docs.bfl.ml/guides/prompting_guide_flux2) says the model pays more attention to what comes first, so put the most important element at the start (**maker**). The guide is for FLUX.2 pro and max, not klein; read from a search summary (the page is not reachable from the cloud sandbox), and **not tested** by us.

## A/B log
| Date | Change | Seeds | Result |
|---|---|---|---|
| 2026-11-28 | edit steps 4/8/16 | 1 | 4 is as good, 16 tints the background (#107) |
| 2026-12-24 | `--ref` thorn: add "the upright line sticks out above and below the triangle. Keep ... the wrist screen" | 1, 2 | no better: rune still wrong 2/2, screen still overwritten 2/2 (runs 155003 baseline, 161021) |
