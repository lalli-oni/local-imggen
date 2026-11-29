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
| `hidream` | HiDream-O1-Image 8B Full, fp8_scaled (#125) | 8.1 GB, one file (no VAE, no encoder) | 60, cfg 5 | MIT, public repo | `models/hidream-o1.sh` |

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

## HiDream-O1-Image (#125)

Added as a different family that does both jobs, to see whether it is **noticeably better at both generation and edit** than
klein3 and qwen (Þór's bar for switching family). Sources checked 2026-11-28: ComfyUI docs, the HiDream repo, the Comfy-Org
repack (nothing run on tulu yet).

- 8B pixel-space transformer: no VAE and no separate text encoder, so one 8.07 GB `checkpoints` file (`hidream_o1_image_fp8_scaled.safetensors`).
- MIT licence, public repo, native ComfyUI nodes (PR #13817), so no custom node and no pip install. The `drbaph` FP8 builds need a custom
  node and `transformers==4.57.1`, so they are not used.
- Full model only (50 steps in the repo, 40 in ComfyUI's template; the repo recommends Full for editing). Dev-2604 is skipped. Steps: see the sweep below.
- Trained near 4 MP (2048x2048, 2560x1440, ...), so the shared 1344x768 may undersell it: the native-size pass below is part of the test.
- Not downloaded: the Gemma 4 prompt rewriter (changes the prompt), the bf16 file (16.4 GB, does not fit 16 GB VRAM), mxfp8.
- Unknowns to measure: fp8 matmul on gfx1201 (a black image would mean falling back to bf16 with offload), RAM/VRAM at 2048x2048, time per image.

### How to run it (same seeds as the final grids, so rows line up)
```
gen sweep "a cozy cabin by a misty fjord at dusk" -p hidream --steps hidream=60 --seed 2139207221 --seeds 4 --size 1344x768 --label hidream-cabin
gen sweep "a crowded 80s arcade at night, kids at the cabinets, a cat asleep on a counter, a claw machine, a neon sign that says \"GAME ON\"" -p hidream --steps hidream=60 --seed 2299944486 --seeds 4 --size 1344x768 --style synthwave --label hidream-arcade
gen sweep "a busy harbour market at dawn, photorealistic documentary photograph, fishermen, crates of fish, gulls, a tilted rowing boat, many people" -p hidream --steps hidream=60 --seed 3336029649 --seeds 4 --size 1344x768 --label hidream-market
gen sweep "a cozy cabin by a misty fjord at dusk" -p hidream --steps hidream=30,40,50,60 --seed 2139207221 --seeds 2 --size 2560x1440 --label hidream-steps-native   # done, see Results
gen sweep "a crowded 80s arcade at night, kids at the cabinets, a cat asleep on a counter, a claw machine, a neon sign that says \"GAME ON\"" -p hidream --steps hidream=60 --seed 2299944486 --seeds 2 --size 2560x1440 --style synthwave --label hidream-arcade-native
gen bakeoff 'C:\Users\lalli\Pictures\lil-tulu.png' "<the six instructions above>" -p hidream --steps hidream=60 --seed 1 -n 2 --label hidream-edit
```

### Results

**Steps (2560x1440, cabin, seeds 2139207221-22, run `2026-11-29/003503-sweep-hidream-steps-native`).** First native-size test (lighthouse): 40 steps still looked
soft ("like an upscaled JPEG", Þór); 50 looked clearly better. Sweep 30/40/50/60:

| Steps | Sample time per image | Layout vs the next count (read from 768 px previews, not full-size) |
|---|---|---|
| 30 | 57 to 91 s | differs from 40 (seed 1 adds a boat at 40) |
| 40 | 74 s | same layout as 30 on seed 2, differs from 50 |
| 50 | 90 s | same layout as 60 |
| 60 | 108 s | same layout as 50, +18 s for no visible change in the preview |

About 1.8 s per step. The first image of a run was slower (cold load; 30 steps took 104 s total on seed 1). Previews are 768 px wide, so I could not judge sharpness from them: that rests on Þór's
two lighthouse renders (40 soft, 50 good). Layout stops changing from 50 on; 60 costs 18 s more. **Chosen: 60 steps** (Þór: "I like 60 a bit better"). The preset default is now 60.
The sweep's full-size files are still to be compared for sharpness (Þór); the like-for-like grids and the edit pass are next.

**Text-to-image at native size (2560x1440, 60 steps, 4 seeds each, same seeds as the final grids).** Runs `2026-11-29/005908-sweep-hidream-cabin-native`
(an earlier cabin run, `005656`, was stopped), `012255-sweep-hidream-arcade-native`, `022226-sweep-hidream-market-native`. Þór: "the 3 scenes look pretty good".

| Prompt | First image (cold) | Warm per image | Peak VRAM GiB (of 15.8) | System RAM GiB (comfy RSS) | Swap |
|---|---|---|---|---|---|
| Cabin | 164 s | 117 to 124 s | 13.3 | 17.7 (16.8) | 0 |
| Arcade | 165 s | 114 s | 11.8 | 13.5 (12.5) | 0 |
| Market | 175 s | 112 to 114 s | 11.9 | 15.9 (14.5) | 0 |

At about 3.7 MP, so about 4x the pixels of the 1344x768 grids. RAM stays 4 to 8 GiB under klein3 and qwen and nothing swapped. Claude's read of 768 px previews
(not an artifact count, full-size sharpness not checked): the arcade "GAME ON" neon sign is spelled right on both seeds I opened, but the secondary signs garble
("NOCADE", "8CCADE"); people and the cat are coherent; the market is dense and photographic (fishermen, boxes of fish, gulls) with no obvious melted hands.

**Edit (first try, 2026-11-29): failed.** All four images (waving and surprised, seeds 1-2, 60 steps, about 4 min each) were pure noise textures, and ComfyUI
then timed out on the third prompt. Text-to-image on the same checkpoint is fine, so the edit graph is the suspect. First change: the edit graph no longer uses
`HiDreamO1PatchSeamSmoothing` (an unproven guess: its shifted passes may not line up with the reference patches). Retest pending.

Pending Þór's run of the rest (cabin, arcade, market at 1344x768 and 2560x1440; edit).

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
