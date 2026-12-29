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

## Whole wallpapers with the tulu LoRA (`wallpaper_klein_lora`)
Recommended after three rounds on 2026-12-24 (3 scenes x 3 seeds each). It is a starting point, not finished: see "Still open".

- **Character features first** (tested, 3 scenes x 3 seeds): put them right after the trigger, before the scene. The preset does this itself (the trigger and the character's `features`, #180). With the features after the scene, tulu merged with a pink flamingo 3/3 and the walrus grew tentacles 3/3; with them first, neither happened. No gain on the taco truck, where an octopus chef looks like tulu anyway.
- **8 steps** (tested): 16 redraws small details but fixes nothing.
- **`synthwave_open`** (tested): `synthwave` put wood panelling and shag carpet in nearly every image, on the moon too.
- **Describe unusual food by its looks** (seen): "a steaming corn-dough parcel tied in banana leaves" and "a sliced golden bread roll showing swirls of ham, raisins and green olives" were drawn; the parcel's filling is sometimes corn on the cob.

```
gen "lil tulu SCENE" -p wallpaper_klein_lora --count 3 --seed 100
```

**Still open**
- On-model is weak: of the first nine images (features after the scene), Þór judged that only taco seed 101 follows the LoRA properly (2026-12-25; the "before" rows in `round1-word-order.jpg`). Use it as the bar.
- Traits leak to other characters: the walrus keeps tulu's wings and blush, other faces in the taco truck turn into tulu. Untested idea: describe the other character's own look, and avoid tentacled co-stars.
- Long sign texts are mostly garbled at 8 and 16 steps.
- Tulu comes out large and centred when alone in the action (feast).
- LoRA strength is untested (1.0 everywhere). Try others with `gen sweep --lora-strength 0.6,0.8,1`.

**For klein3**: likely to carry over are the feature-first order, the scene texts, the food wording and `synthwave_open`. Test again: steps, LoRA strength (first look in [klein3.md](klein3.md#with-the-tulu-lora-wallpaper_klein3_lora): lower gave more hair), and whether traits leak as much.

**Exact test prompts** (seeds 100, 101, 102; each starts with "lil tulu", the preset adds the trigger and features):
1. feast: `unwrapping a steaming corn-dough parcel tied in banana leaves at a crowded Christmas Eve table, beside a sliced golden bread roll showing swirls of ham, raisins and green olives, a pink flamingo lawn ornament wearing a paper party hat`
2. tug: `losing a tug of war over a glowing arcade cabinet with an enormous grumpy walrus in a tiny bellhop uniform, both gripping the joystick cable, sparks and quarters flying, a line of queueing penguins behind, a neon sign reads 'ONE MORE GAME'`
3. taco: `squeezed into the back of a tiny taco truck on the moon with a stressed octopus chef, handing a taco through the hatch to a line of astronauts in puffy suits, Earth rising behind, a neon sign reads 'OUT OF THIS WORLD TACOS'`

## What breaks
- Garbled secondary text; drifting tentacles in a side view (tested, 2 seeds).
- Swapping a character into a Qwen scene with an edit: see [lora.md](lora.md).

## Second image (`--ref`, #169)
- Name the pictures "image 1" (the source) and "image 2" (the ref).
- **A small symbol is only roughly copied** (tested, 2 wordings x 2 seeds): a thorn rune (ᚦ) came out as a wynn (ᚹ), with no stem above the triangle.
- **Other glowing things get overwritten** (tested, same 4 runs): the wrist screen was replaced too, even with "including the wrist screen" in the keep list.

## Where the wording lives
`[styles.*]` and preset `suffix` in config.toml; a character's `features` (`gen char`); edit instructions come from the caller.

## Maker advice
Black Forest Labs' [FLUX.2 prompting guide](https://docs.bfl.ml/guides/prompting_guide_flux2) says the model pays more attention to what comes first, so put the most important element at the start (**maker**). The guide is for FLUX.2 pro and max, not klein; read from a search summary (the page is not reachable from the cloud sandbox), and **not tested** by us, except that character features first helped with the tulu LoRA (above).

## A/B log
| Date | Change | Seeds | Result |
|---|---|---|---|
| 2026-11-28 | edit steps 4/8/16 | 1 | 4 is as good, 16 tints the background (#107) |
| 2026-12-24 | tulu's features first vs after the scene (`wallpaper_klein_lora`, 8 steps, `synthwave_open`) | 100-102, 3 scenes | first wins: feast much better, tug better, taco no gain (`round1-word-order.jpg`) |
| 2026-12-24 | 8 vs 16 steps, features first | 100-102, 3 scenes | baseline (8) stays: no clear gain (`round2-steps.jpg`) |
| 2026-12-24 | `synthwave_open` vs `synthwave`, features first, 8 steps | 100-102, 3 scenes | baseline (`synthwave_open`) stays: `synthwave` adds panelling and carpet in nearly every image (`round3-style.jpg`) |
| 2026-12-24 | `--ref` thorn (two changes at once, so not a clean A/B): add "the upright line sticks out above and below the triangle. Keep ... the wrist screen" | 1, 2 | no better: rune still wrong 2/2, screen still overwritten 2/2 (runs 155003 baseline, 161021) |

Sheets with every image: `/mnt/project-files/lora-eval/klein-wallpaper-tuning/`.
