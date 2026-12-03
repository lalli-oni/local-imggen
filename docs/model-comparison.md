# Model comparison: one model family for most workflows (#95, part of #64)

Goal: pick **one model family** for wallpapers, edits, explore and drafts, so one character LoRA (and maybe a
vaporwave style LoRA) covers them. This file keeps the evidence so anyone can reuse or redo it. Candidates and
newer models: #75. Numbers are from one machine, so compare them with each other, not with yours.

## Test machine
Windows 11 + WSL2 (Ubuntu 24.04), AMD RX 9070 XT 16 GB (gfx1201), ROCm 7.2, ComfyUI v0.41.0-19, WSL RAM ~24 GB +
16 GB swap, resource limits on (`comfy/limits.sh on`). Quality first: up to about 5 minutes an image is fine.

## Candidates
| Preset | Model | Files (disk) | Steps | Licence | Install |
|---|---|---|---|---|---|
| `klein` | FLUX.2 klein 4B fp8 | 3.8 GB + 7.5 GB encoder | 4 (16 for fewer quirks) | Apache-2.0 | `models/flux2-klein.sh` |
| `klein3` | FLUX 3 Image Klein 5.6B bf16 (no fp8 exists) | 11.1 GB + 8.9 GB encoder | 16, no CFG | FLUX Kommunity (free under $5M), gated on Hugging Face | `models/flux3-klein.sh` |
| `qwen` | Qwen-Image 2.1 bf16 | 14 GB + 17 GB encoder | 25 | Qwen Research (non-commercial) | `models/qwen-image-2.1.sh` |
| `boogu` / `boogu_edit` | Boogu-Image-0.1 Turbo / Edit fp8 (10B) | 9.6 GB each + 10.6 GB encoder | 4 / 25 | Apache-2.0, not gated | `models/boogu-image.sh` (fp8: unstable on tulu, see below) |
| `boogu_q4` / `boogu_edit_q4` | Boogu-Image-0.1 Turbo / Edit-Turbo, Q4_0 GGUF (community quants) | 6.8 GB each + 10.6 GB encoder | 4 / 4 | Apache-2.0 | `models/boogu-gguf.sh` (needs the ComfyUI-GGUF node) |

## Test set (fixed: every model gets exactly this, and a new model later gets run on it too)
Same prompts, seeds (1, 2) and size (1344x768) for every model, all in one session so timings compare.
Each model runs at its own steps (klein 4 and 16, klein3 16, qwen 25).

| # | Prompt | Style | What it tests |
|---|---|---|---|
| 1 | `a cozy cabin by a misty fjord at dusk` | none | The baseline from the first klein vs qwen sweep (2026-11-24); plain scene, mood, light |
| 2 | `a crowded 80s arcade at night, kids at the cabinets, a cat asleep on a counter, a claw machine, a neon sign that says "GAME ON"` | `synthwave` (the house style) | Busy scene in the house look; sign text; funny details |
| 3 | `a busy harbour market at dawn, photorealistic documentary photograph, fishermen, crates of fish, gulls, a tilted rowing boat, many people` | none | Busy scene, realistic; people, hands, crowds |
| 4 | character from a reference image (tulu) | | Character fidelity: `gen bakeoff --t2i ... --ref IMG --ref-prompt "scene"` |

## How to rerun
```
gen sweep "a cozy cabin by a misty fjord at dusk" -p klein,klein3,qwen --steps klein=4,16 --steps klein3=16 --steps qwen=25 --seeds 2 --size 1344x768
gen sweep "a crowded 80s arcade at night, kids at the cabinets, a cat asleep on a counter, a claw machine, a neon sign that says \"GAME ON\"" -p klein,klein3,qwen --steps klein=4,16 --steps klein3=16 --steps qwen=25 --seeds 2 --size 1344x768 --style synthwave
gen sweep "a busy harbour market at dawn, photorealistic documentary photograph, fishermen, crates of fish, gulls, a tilted rowing boat, many people" -p klein,klein3,qwen --steps klein=4,16 --steps klein3=16 --steps qwen=25 --seeds 2 --size 1344x768
```
The sheet (`index.html` in each run folder) and the table `gen sweep` prints give time and peak VRAM/RAM per cell.

## Results

Run on 2026-11-24 to 2026-11-27 on the machine above. Seeds: cabin 2139207221-24, arcade 2299944486-89, market 3336029649-52,
size 1344x768. The grids below show the final settings, four seeds per row (full-size originals stay in the output folder).

### Final settings per model
| Model | Steps | Why |
|---|---|---|
| klein 4B fp8 | 8 | 4 is fine for drafts; 16 and 32 change composition more than quality, and 32 garbles signs more |
| klein3 5.6B bf16 | 24 | Very stable from 8 to 32. 24 was the best on the cabin seed that grows a second door at 16 and 32 (Þór); arcade 24 to 32 about equal, slightly cleaner at 32 (Þór) |
| qwen 2.1 bf16 | 25 | 15 is darker and muddier; 25 and 40 look the same |

### Time and memory (warm = after the first image of a run, which includes loading the model)
| Model @ steps | Warm per image | First image (cold load) | Peak VRAM GiB | System RAM GiB (comfy RSS) | Swap while running |
|---|---|---|---|---|---|
| klein @8 | about 7.5 s | 15 to 106 s | about 6 (9.5 at load) | 14.6 (13.2) | about 1.5 GiB |
| klein @16 | 12 to 15 s | | about 6 | 14.6 (13.4) | about 1.5 GiB |
| klein3 @24 | 31 to 38 s | 31 to 144 s | 10.5 to 12 | 21.1 (about 20) | 1.2 to 2 GiB |
| klein3 @16 | about 20 to 25 s | up to 208 s | 11.7 | 21.0 (about 20) | 1.1 to 1.3 GiB |
| qwen @25 | 150 to 220 s (up to 305 s with a shared GPU) | 235 to 319 s | about 11.7 | 22.2 to 22.8 (about 20.7) | 5.4 to 5.8 GiB (comfy), about 6 (system) |

Sources: the tables `gen sweep` prints, and the timing line of the final render. klein3 times in the steps sweep jumped between 17 and 217 s
per image with no pattern (something else was using the PC), so the warm klein3 numbers come from the cleaner runs. klein3 runs bf16 and
uses about 7 GiB more RAM than klein, close to qwen's 22 GiB, which is near the soft `MemoryHigh=21G` in `comfy/limits.conf`.

### Final grids (rows: klein @8, klein3 @24, qwen @25; columns: seeds 1-4)

Cabin: `a cozy cabin by a misty fjord at dusk`
![cabin](model-comparison/cabin-final.jpg)

Arcade (house style `synthwave`): `a crowded 80s arcade at night, kids at the cabinets, a cat asleep on a counter, a claw machine, a neon sign that says "GAME ON"`
![arcade](model-comparison/arcade-final.jpg)

Market: `a busy harbour market at dawn, photorealistic documentary photograph, fishermen, crates of fish, gulls, a tilted rowing boat, many people`
![market](model-comparison/market-final.jpg)

### Baseline impressions (2026-11-24, fjord prompt, before klein3)
- **klein 4B**: warmer, illustration-like, fewer notable artifacts. About 7 s warm, 4 steps.
- **Qwen-Image 2.1**: darker and more realistic, but "still feels off". About 3 minutes an image, RAM maxed.
- Both showed artifacts.

### Written assessment
Þór's own observations are marked (Þór); the rest are Claude's reads from downscaled previews and not an artifact count.

- **klein 4B fp8:** the warmest and most "cozy" look: golden light, lit windows, pines, decks. Reads literally on the 80s interior (waterbed with a
  cat, wood panelling) and keeps "GAME ON" legible. Composition depends on steps and seed (cabin seed 1 jumps from distant to close-up at 16 steps).
  Sign text beyond the main one is often garbled. Fast and light: about 7.5 s an image and 6 GiB VRAM. More stylised than photographic.
- **klein3 5.6B bf16:** a cooler, quieter dusk and believable cabins (wood cladding, steep roofs); the most photographic of the family. Very
  stable across steps. Arcade: fewer kids and less crowded than klein, signs mostly cleaner ("GAME ON"), garbled text on cabinets. Market: wide, top-down
  compositions with many gulls. Cabin seed 1 grows a second door at 16 and 32 steps (Þór). Noticeably different from klein (Þór). About 4 to 5 times klein's time
  and 7 GiB more RAM.
- **qwen 2.1 bf16:** the moodiest and densest: best mist, darkest neon (arcade), the busiest and most realistic market. Seed-to-seed it varies the most on what
  a "cozy cabin" is (white farmhouse, red cabin, weathered veranda cabin). Slowest by far (150 to 300 s) and RAM maxed with swap. 25 to 40 steps is not much better (Þór).
- **Overall:** no huge difference at first look (Þór), but klein vs klein3 do differ in feel. Not yet decided: see below.

### Edit path (first look, Þór, 2026-11-28)
`gen bakeoff` on the lil tulu ref, "wave with one tentacle" and "side view", klein vs klein3 vs qwen, 2 seeds each: klein3's edits were decent
in 2 of 3 cases (one grew a stray tentacle out of the head); not yet compared at different step counts. The earlier #40 numbers for klein and qwen edits are
in that issue. The steps pass and the rest of the edit comparison are follow-ups (see below).

### Not done yet
- The final tallies of visible artifacts per image (Þór counts from the grids: garbled text, duplicated doors, odd hands or faces, melted objects).
- Edit comparison: done, see "Edit comparison (#108)" below. Still open: the timing table and the character-reference test (#4 in the test set).

## Edit comparison (#108)

Edit = `gen bakeoff` in edit mode: one lil tulu reference (`lil-tulu.png`, the v1 ref with no spots or tail spikes), the
same six instructions for every model, seeds 1 and 2, same size. The prompts were agreed with Þór on 2026-11-28 (#108,
replacing the ambiguous "wave with one tentacle"). Each instruction names one kind of change and asks to keep the rest.

1. Pose: "Make the character raise its right arm and wave. Keep the same character design, colors and art style."
2. Expression: "Make the character look surprised, with wide eyes and an open mouth. Keep everything else the same."
3. Prop: "Give the character a small red umbrella in its left hand. Keep everything else the same."
4. Background: "Change the background to a night sky with stars. Keep the character exactly the same."
5. Style: "Redraw the image as a pixel-art sprite. Keep the same character design and colors."
6. View (hardest): "Show the character from the side. Keep the same design, colors and art style."

### Steps
Steps pass (#107) on the wave and umbrella prompts, seed 1, to see whether more steps help: klein 4/8/16, klein3 16/24/32,
qwen 15/25. More steps changed almost nothing for any model, and klein at 16 tinted the background. Chosen steps for the
bake-off: **klein 4, klein3 16, qwen 15**.

### Results (edit-final, 2 seeds each)
These are Claude's reads of the images, not an artifact count. Interpretations are marked as read from images.

| Prompt | klein 4 | klein3 16 | qwen 15 |
|---|---|---|---|
| Wave | Raises the arm in both seeds | Raises the arm; seed 2 makes a fist at its head, not a wave | Raises the arm, but the hands are small |
| Surprised | Clearly surprised | Weak, reads as worried | Clearly surprised, but the eyes go googly and drift off-model |
| Umbrella (left hand) | Wrong hand in one seed, and once a rattle | Right hand in both seeds; once held low and closed | Right hand once, wrong hand once |
| Night sky | Keeps the character, but the sky is a photoreal galaxy filling the frame | Keeps the character, reads as a night sky | Keeps the character, reads as a night sky |
| Pixel art | Good | Cleanest | Coarsest, loses the tentacle detail |
| Side view | Three-quarter view, tentacles drifting | Three-quarter view, tentacles drifting | Best: a true profile |

Overall: no clear winner. qwen is the most faithful on pose and view but the slowest. klein is the fastest. The umbrella
prompt (a prop in a specific hand) is unreliable for all three, so it should not decide the pick by itself.

Þór's own notes (Þór): the earlier klein3 edit smoke test was 2 of 3 decent, with one stray tentacle growing from the head.

### Time and memory
From run folder `2026-11-28/181951-bakeoff-edit-final` (6 prompts x 2 seeds per model, 944x1104 output, `run_info`):

| Model @ steps | First image | Median per image | Total (12 images) | Peak VRAM GiB | Peak RAM GiB (comfy) | Peak swap GiB |
|---|---|---|---|---|---|---|
| klein @4 | 57 s | 10 s | 223 s | 10.7 | 16.1 (15.5) | 0 |
| klein3 @16 | 118 s | 94 s | 1185 s | 11.7 | 22.2 (20.9) | 5.5 |
| qwen @15 | 249 s | 205 s | 2531 s | 12.1 | 22.6 (20.8) | 8.7 |

klein3 and qwen both swapped into system RAM during the run, so their times include swap pressure.

### Edit decision
Not made yet. klein stays the default for `gen edit` (PR #49). The pick between klein and klein3 for edits, and whether
qwen's fidelity is worth its time, waits for the table above and Þór's pick (see #108).

## Boogu-Image-0.1 (#127)

Candidate that does generation and edit in one 10B family (Apache-2.0, not gated). Same fixed test set as above; nothing else changed. Run on
2026-11-30 to 2026-12-03, mostly through `gen tunnel` (so per-image times, but no per-cell VRAM/RAM peaks except where stated).

### fp8 does not work on tulu
`boogu` (Turbo fp8, 4 steps) gave black frames: cabin 6 of 8 rendered, arcade 1 of 8 (all later cells black even after the automatic re-render).
The ComfyUI log showed `invalid value encountered in cast` (NaN image) with `model weight dtype float16, manual cast float16`; forcing bf16 compute
(`ModelComputeDtype`, now in the workflows) improved one run to 2 of 4 under load, but not reliably. The fp8 model plus its 10 GB encoder also filled
tulu's RAM (22.5 of 23.5 GiB, swap 16 GiB) and a 4-image arcade run stalled for 26 minutes. No fp8 build of Edit-Turbo exists (only bf16 20.6 GB and
int8, which renders black on gfx1201), and the 25-step Edit fp8 was never completed.

### Q4_0 GGUF works
`boogu_q4` / `boogu_edit_q4` use community Q4_0 GGUF files (6.8 GB each, needs the ComfyUI-GGUF custom node and the `gguf` package).
**Every image rendered**: arcade 4 of 4, cabin 4 of 4, market 4 of 4, edit 12 of 12, no black frames, same bf16 compute node. Settings: Turbo 4 steps, cfg 1,
lcm + sgm_uniform (Boogu's published values); Edit-Turbo 4 steps, cfg 1, same sampler (no official ComfyUI template exists: our guess, which worked).

Text-to-image, 1344x768, 4 steps, seeds as in the other grids (rows of the final grids above are other models):

![boogu cabin](model-comparison/boogu-q4-cabin.jpg)
![boogu arcade](model-comparison/boogu-q4-arcade.jpg)
![boogu market](model-comparison/boogu-q4-market.jpg)

Written assessment (Claude's reads from downscaled previews, not an artifact count; Þór liked the output, 2026-12-03):
- **Arcade (synthwave):** the cleanest of the four models on this prompt: "GAME ON" spelled right in 4 of 4, marquees read "GAME"/"GAMES", kids at
  cabinets, the cat asleep on the counter, a claw machine, waterbeds and wicker chairs, clean synthwave suns. Less moody and less photographic than qwen,
  more polished and poster-like than klein3 (some cabinet text is still invented).
- **Cabin:** rich, coherent log cabins with firelight, fog, waterfalls, plausible smoke, different compositions per seed, all reading as a cosy log cabin.
  No duplicated doors seen.
- **Market:** dense and photographic: fishermen in waders, crates of fish, gulls, the tilted rowing boat, a harbour behind. Crowd and hands look good at preview size.

Edit-Turbo on the lil tulu ref (`characters/tulu/refs/main-v1.png`), six agreed prompts, seeds 1 and 2:

![boogu edit](model-comparison/boogu-q4-edit.jpg)

| Prompt | boogu_edit_q4 @4 |
|---|---|
| Wave | Arm raised in a clear wave, both seeds; character on-model |
| Surprised | Wide eyes and open mouth; the eyebrows stay angry, so it reads shocked/angry |
| Umbrella (left hand) | Red umbrella in the character's left hand in both seeds (klein3 also got the hand right; klein and qwen missed once) |
| Night sky | Keeps the character exactly; a clear starry night sky with a moon |
| Pixel art | A real pixel-art sprite, character and colours kept (klein3 was called cleanest; not compared side by side) |
| Side view | **Failed**: both seeds returned the unchanged front view |

### Time and memory (Q4)
| | Warm per image | First image of a run (load + encode) | Notes |
|---|---|---|---|
| boogu_q4 t2i @4 | 11 to 13 s | 91 to 145 s | one outlier 221 s (shared PC), 82 s average on the market run |
| boogu_edit_q4 @4 | 18 to 25 s | 50 to 194 s | |

Peak VRAM and RAM were not captured by `gen tunnel` runs; the fp8 sweep peaked at VRAM 12.2 GiB and RAM 22.5 GiB (swap full). The Q4 numbers are still to
measure with `gen bakeoff` / `gen sweep`. With WoW running on the same PC generation still worked but was slow (arcade fp8 20 minutes) and the game stuttered (Þór).

### Verdict so far
Q4 Boogu is the first candidate with strong generation and a working 4-step edit in one family: faster than klein3 (about 12 s against 31 to 38 s) and far faster
than qwen, with cleaner text on the arcade prompt. Its edit followed five of the six prompts (wave, surprised, umbrella, night sky, pixel art) and failed the side
view (qwen's best); not yet compared side by side with the other three on the same seeds. Costs: a third-party custom node plus community quants (not from the Boogu team), the encoder is still 10 GB, and long-run stability is only
shown over 24 images. Open for the family decision: peak RAM/VRAM and swap on tulu, a second pass on the side-view and character-reference tests (#4), and a LoRA
route (Boogu is a new architecture; nothing found yet).

## LoRA support and tooling
A LoRA works for one model family only, so this can outweigh a small quality gap. Plan: a character LoRA used in
masked inpaint/edit passes (#56), maybe a style LoRA for the scene (not a replacement for the CRT post step).

| Family | Loads in ComfyUI | Training on a 16 GB RX 9070 XT (WSL2, ROCm 7.2) | Existing LoRAs |
|---|---|---|---|
| FLUX.2 klein 4B | `LoraLoaderModelOnly` (to verify) | ai-toolkit guide for RX 9070 in WSL2 exists, Flux "maybe"; musubi-tuner klein LoRAs shown on AMD Strix Halo | to check |
| FLUX 3 klein 5.6B | to verify | none found yet (see #75) | to check |
| Qwen-Image 2.1 | to verify | guides assume 24 GB+; option: train on a rented GPU, run locally | to check |

## Decision
Not made yet. Record the pick, the reason and the date here, then switch the presets (#64 A-C, explore stage,
the cast pass) and update #75.
