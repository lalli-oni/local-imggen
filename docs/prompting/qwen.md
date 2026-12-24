---
model: Qwen-Image 2.1 (fp8 at load; bf16 or fp8 text encoder)
presets: qwen, qwen_lite, wallpaper, wallpaper_ultrawide, wallpaper_ref, wallpaper_cast
---
# Prompting Qwen-Image 2.1

Runs at cfg 1, so the negative is ignored. Slowest model here (150-300 s per image); a wasted prompt is expensive, so think before sending.

## Tested on tulu
- **Signs need their exact text in quotes**, and the prompt should allow no other text. Without the text Qwen writes gibberish (seen across the dailies; `ref_prompt` in config.toml asks for "no other text").
- **A place appended after the scene** ("It all happens on a sunny beach...", #175) changes the background and keeps the scene's layout and the house look (seen, 1 seed, 1 scene). The floor did not change: the same pink carpet on the beach and the space station.
- **The hero stand-in can be dropped**: the arm-wrestling scene drew only the octopus and raccoon, with or without a place, and the swap replaced the raccoon (seen, 1 seed).
- **Don't describe tulu in a scene prompt** (seen, #52): a tulu look-alike stand-in came out a creepy realistic Cthulhu that the edit left alone. Use a generic stand-in for the character.
- **Edits only swap what the prompt names as it really is in the scene** (tested, A/B in #52): "the creature" changed nothing; "the man in the mascot head playing the guitar" swapped. Look at the scene, then name what is in it.
- **A busy scene makes "the main character" ambiguous** (seen): crowd themes swapped the wrong creature. Give the scene one distinct hero ("a small round cartoon hero with big eyes") and name that in the edit (seen, 2 seeds, #150).
- **The scene sometimes omits the stand-in** (seen, #52).
- **Mood**: moodiest, darkest neon, densest crowds; "cozy cabin" varies the most between seeds (tested, 4 seeds).
- **Edits**: most faithful on pose and view (the only true side profile), eyes can go googly on "surprised", hands small, pixel art coarsest (tested, 2 seeds, #108).
- **Steps**: 25 to 40 is not much better; edits 15 is as good as 25 (tested).
- The edit keeps what you say to keep: "keep clothes" kept the hero's legs and jeans (seen).

## Maker advice
Source: [Qwen-Image model card](https://huggingface.co/Qwen/Qwen-Image) (maker, not tested on tulu).
- Their example is a long, detailed scene description, with text to render written in quotes.
- Their sample uses a single space as the negative, and shows an English quality suffix (", Ultra HD, 4K, cinematic composition"). We have not A/B tested that suffix.

## Second image (`--ref`, #169)
- Name the pictures "image 1" and "image 2".
- **The only model that drew the ref symbol correctly, but not reliably** (seen, 1 of 2 seeds): the other seed drew a wynn and overwrote the wrist screen. About 5 min per image with two images.

## Where the wording lives
`gen daily`: `[daily] scene_prompt` / `cast_prompt` / `stand_in`, the sentences in `[daily.wording]` (hero stand-in, replace), `[daily] ref_prompt` (wallpaper_ref), `scenes.toml` for directed scenes (`hero`, `needs`), and `[places.*]` for where an open scene happens. `gen edit -p wallpaper_cast` uses the preset's own `cast_prompt`.

## A/B log
| Date | Change | Seeds | Result |
|---|---|---|---|
| 2026-11-18 | edit target "the creature" vs a described one | 1 scene | generic: no change; described: swapped (#52) |
| 2026-12-12 | generic stand-in vs "small round cartoon hero" named in edit | 2 | generic 1/3 right; hero named: one tulu each in casino and sloth scenes (#150) |
| 2026-12-24 | `--ref` thorn on a book cover | 1, 2 | seed 1 correct, seed 2 wrong rune (run 155433) |
| 2026-12-24 | no place vs beach vs space station, arm-wrestling scene | 100 | place takes in the background; floor unchanged; no hero drawn in any (#175) |
