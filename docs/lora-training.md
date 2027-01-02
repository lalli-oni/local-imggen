# LoRA training per model family (#134)

Why: a character LoRA only works in the family it was trained for, so trainability weighs on the model-family decision
(#132, [model-family.md](model-family.md)). Training on tulu (RX 9070 XT 16 GB, ROCm 7.2, WSL2, 24 GB RAM) works for klein 4B, klein3 and Qwen-Image 2.1; Boogu is untried.
Decisions (Þór, 2026-12-03): no rented GPU, everything trains on tulu; every model in the comparison is tested
(klein 4B, klein3, Qwen-Image 2.1, Boogu; HiDream-O1 is skipped, it is Obsolete in #75); quality counts far more than speed,
so slow training or generation never counts against a model; lil tulu only (one character keeps the comparison clean). Windows may become unusable during training: runs are rare and can go overnight, so the resource limits (`comfy/limits.sh`) stay off and need no tuning for it. A model that cannot train
on tulu is marked "can't train on tulu today" (retry on native Linux after the dual boot, #6) and that counts against it.

## Method: same for every model
| Step | What | Who |
|---|---|---|
| 0 Dataset | About 20 on-model tulu images (poses, angles, backgrounds) from the #68 stages, picked on the board. `gen project dataset tulu` writes them with captions to a folder every trainer reads | Þór picks, thread exports |
| 1 Check | `training/check.sh` (read-only): what is already installed | Þór runs |
| 2 Smoke run | Trainer in its own venv (never `~/venvs/comfy`), klein 4B, about 200 steps: starts or hangs, s/step, peak VRAM/RAM, Windows usable (informational) | Þór runs, thread reads |
| 3 One LoRA per model | Same dataset, comparable settings (rank 32, about 4000 steps where the recipe says so) | Þór runs |
| 4 Judge | 3 scenes with the trigger word, 2 edits, strength 0.75 and 1.0, against today's ref-only cast pass. On-model, scene damage; Qwen: does it stack with the Turbo LoRA | Þór + image-judge agent |
| 5 Single vs mixed | Same scenes as (i) one model end to end with its LoRA, (ii) the best scene model plus a character pass (edit or masked inpaint) by the best LoRA model. Compare quality; report time per wallpaper incl. the second model load, and peak RAM/swap (reported, not a bar) | thread |

## Dataset
```
gen project rate tulu pick 1:2 1:5 ...        # on the board, or click in `gen board serve tulu`
gen project dataset tulu --trigger tulu_lora    # <project>/lora-dataset/NN.png + NN.txt + dataset.json
```
Captions are "trigger, what the pass asked for" (the stage's instruction wrapper is cut off), or the image's board note when it has one. Polish-pass images get only the trigger, because a polish prompt is an edit instruction, not a description; the command lists them so you can add a note (`gen project note tulu "seen from behind, standing" --image P:N`). For a character LoRA a caption should
describe what changes between images (pose, angle, background), not the character, so edit the `.txt` files before
training. `--ratings pick,maybe` adds more, `--captions trigger` writes the trigger alone, `--force` overwrites.
More variety from another model: `gen project gen tulu --stage converge -p qwen -n 4 --text "..."` runs one pass with Qwen (slow, more faithful; the pass records the preset). A mixed-model dataset teaches the LoRA both looks, so note which images came from which model.
The folder is not model-specific: a model switch later costs training time, not a new dataset.

## Per-model notes (notes from web sources; the last two columns are what tulu showed)
| Model | Trainer | Notes | Trains on tulu? | LoRA works in ComfyUI? |
|---|---|---|---|---|
| klein 4B | ai-toolkit (Base) | Official support; smoke-run target | yes | yes, on distilled fp8 |
| klein3 5.6B | ai-toolkit / BFL recipe | Train on Base, use on distilled without conversion, rank 32, about 4000 steps; gated licence | yes | yes, on distilled bf16 |
| Qwen-Image 2.1 | ai-toolkit (`qwen_image_2`) | Trains and samples on the same model as the `qwen` preset. Others report quality loss with more steps and no effect in ComfyUI ([musubi-tuner #1163](https://github.com/kohya-ss/musubi-tuner/issues/1163), a different trainer); the training samples here show no such loss up to 4000 steps | yes, with `training/run-low-ram.py` | yes, on bf16 loaded as fp8 (`qwen_lora`) |
| Boogu 0.1 | DiffSynth-Studio / ai-toolkit | Community quants; check trainer supports the checkpoint | | |
| HiDream-O1 | | Skipped (Obsolete in #75) | n/a | n/a |

Known risk: an RX 9060 XT report says WSL2 training starts, fills VRAM, then stalls; one RDNA 4 report says ai-toolkit
hung in WSL2 but ran on native Linux (#75). The Civitai WSL2 guide (25695) covers SDXL/Z-Image on gfx1201 and needs
bitsandbytes built for gfx1201. Stop the `comfyui` service while training: it holds the GPU.

## Trainer setup (needs Þór's review: a new dependency)
One trainer for every model: ostris/ai-toolkit lists FLUX.2 klein base 4B, FLUX.3 Image Klein, Qwen-Image 2.1 and
Boogu Image 0.1 (README, 2026-12-11). Its README assumes an Nvidia GPU and newer torch pins than our torch 2.9.1 ROCm
and never mentions ROCm, so expect friction.

```
~/imagegen/training/check.sh                 # read-only: what is already installed
~/imagegen/training/setup-ai-toolkit.sh      # shows the plan, asks y/N
```
`setup-ai-toolkit.sh` copies `~/venvs/comfy` to `~/venvs/lora-train` (so the working ROCm torch, incl. the WSL libhsa
fix, is reused, nothing torch-related is downloaded), freezes the torch family with a constraints file, clones
ai-toolkit to `~/ai-toolkit` and installs its requirements into the copy. `~/venvs/comfy` is never changed. pip fails
loudly if a requirement wants another torch; then stop and report. Not installed: bitsandbytes for gfx1201 (use
`optimizer: adamw`, not `adamw8bit`, in the first configs). Record the printed ai-toolkit commit with the results.

Before training: `sudo systemctl stop comfyui` (it holds the GPU), and start it again afterwards. The smoke config for
klein 4B is written after the install, from the example configs in the clone (the README lists the models but I could
not read the exact config keys from here).

## Qwen-Image 2.1: does it fit 16 GB?
Read from ai-toolkit's code (commit 512459554f, the one used for klein) and its real layer sizes, 2026-12-29. The sizes are calculated. It does fit: the full 4000-step run finished on tulu on 2026-12-30.

| Part | bf16 | qfloat8 | On the GPU |
|---|---|---|---|
| Qwen3-VL-8B text encoder | 16.3 GiB (more than the card) | 8.7 GiB | alone, while captions are cached; then dropped |
| 7B image model | 13.3 GiB | 6.8 GiB | training, with about 1.2 GiB for the LoRA and its optimizer, plus activations |

In WSL's RAM the two sit side by side for a while as qfloat8 (about 15.5 GiB), so ComfyUI must be stopped. ai-toolkit's default for this model is the int8
convrot build; the configs use qfloat8 from the bf16 files the `qwen` preset already downloaded, because int8 convrot renders black on gfx1201 in ComfyUI.

First try (2026-12-29): the process died while converting the text encoder (block 33 of 36, 5 s per block, no traceback), most likely out of RAM. Suspected
cause: uploading weights straight from the mapped model file keeps the whole bf16 file in RAM. `training/run-low-ram.py` runs the same config without that,
encodes captions 2 at a time and prints memory per stage. In a CPU test that imitates the suspected behaviour, converting a 2.5 GiB model grew RAM by 1.25 GiB
instead of 3.75. On tulu it then loaded without filling the RAM.

Second try (2026-12-29): out of GPU memory (12.6 GiB peak, then 2.85 more wanted) while decoding the first sample, before any training step. The decoder ran next
to the image model. The launcher now parks the image model in RAM for each decode, and a sample that still does not fit no longer ends the run. Use it instead of ai-toolkit's `run.py` for Qwen.

Third try (2026-12-30): all 4000 steps and all samples finished. Result: [below](#qwen-image-21-tulu-2026-12-30-to-2027-01-02-trained-use-v3--4000).

1. `training/configs/qwen21-check.yaml`: 20 steps and one sample, goes through every memory peak. Optional.
2. `training/configs/qwen21-v1.yaml`: klein3-v2's recipe (4000 steps). Differences: `timestep_type: shift` (ai-toolkit's setting for this model), samples at
   cfg 1 like the `qwen` preset, and all eight saves are kept, because of the reports above.

## Results
Filled in as runs finish; the pick goes in [model-comparison.md](model-comparison.md) and #132.

What each model was trained with. Training captions and the prompt used afterwards in ComfyUI are two separate things:

| Model | Captions | Steps | Prompt words needed afterwards |
|---|---|---|---|
| klein 4B v7 | v7 (tuned over runs 5 to 7) | 2000 | trigger + features |
| klein3 v2 | v7, unchanged | 4000 | trigger + features, plus "smooth bald round green head, green webbed hands and feet" ([klein3.md](prompting/klein3.md)) |
| Qwen-Image 2.1 v1 | v7, unchanged | 4000 | not tried in ComfyUI |
| Qwen-Image 2.1 v2, v3 (768 + 1024 px), v4 (lr 5e-5) | v7 with 02, 08, 14 and 26 corrected | 4000 | v3 and v4: trigger + features + "chubby round body like a stuffed toy" (the only wording tried); v2 not tried in ComfyUI |

### klein 4B (FLUX.2 klein base 4B), tulu, 2026-12-22: done, use v7 @ 2000

Rank 32, 27 images (+ back views repeated), trigger `tulu_lora`, ~1.5 s/step on the RX 9070 XT, ~1.5 h for 2000 steps.
Configs: `training/configs/klein4b*.yaml` (v1 to v7). Recipe: **lr 1e-4, cosine, 2000 steps** (1500 to 2000 are stable).

| run | change | result |
|---|---|---|
| 1 | 18 images, 200 steps | too short, generic |
| 2 | 27 images, lr 1e-4 constant | unstable (double tails, extra tentacles); 4000 steps worse, so not "needs more steps" |
| 3 | lr 5e-5 cosine | stable, but lost the tentacles off the front view |
| 4 | lr 1e-4 cosine | first usable; back view lost tail/wings, side wings high, body shape varies |
| 5 | caption "tentacles over the mouth", back captions name the tail | side view and tail better; back view skinny, wings missing |
| 6 | second dataset folder `lora-dataset-back` (4 back views, `num_repeats: 2`), back captions name wings, round body, tail | back view good; wings missing in front/side |
| 7 | caption ", small bat wings at its sides, chubby round body like a stuffed toy" on the 23 non-back images; "four tentacles over the mouth" | **best**: wings, tail and chubby body on every view at 1500 to 2000 |

Lessons: a caption that names a feature binds it; a feature left out of the captions is optional and wanders.
Under-represented views (4 of 27 were back views) need repeats. Lower LR or more steps did not help; constant LR was the instability.
Remaining flaws at v7 @ 2000: the tentacles read as one clump (four are not countable), the beach image has thick arms.
Expect run-to-run variation with 27 images: the finished images still want a detailer or edit pass (#56).
Not yet judged: scenes at strength 0.75 vs 1.0, edits, stacking, and the comparison with the ref-only cast pass.
Next: Boogu (`boogu_image`), with the same dataset and captions.

### klein3 (FLUX 3 Image Klein base 5.6B), tulu, 2026-12-24 to 26: done, use v2 @ 4000

The klein 4B v7 recipe with only the model and `arch: flux3` changed: same images, captions, sample prompts and seeds, rank 32, lr 1e-4 cosine.
Configs: `training/configs/klein3-v*.yaml`. Transformer in qfloat8, text encoder in plain bf16.

| run | change | result |
|---|---|---|
| 1 | v7 recipe, 2000 steps | looked undertrained. Þór: sits on the desk instead of at it, legs without feet, a mouth above the tentacles when waving. Claude: short stub of a tail from behind, paler colours |
| 2 | 4000 steps | **in use**: feet, mouth, tail and wing size fixed. Left: still on the desk, side-view tentacles a bit long (Þór agrees), a red mouth sliver in one shot (Þór: fine), shading flatter than the references |

- The base weights are gated on their own (`black-forest-labs/flux-3-image-klein-base`), apart from the repo the `klein3` preset downloads from.
  Run with `MODELS_PATH=$HOME/comfyui/models` to reuse the VAE and text encoder.
- A bare `Killed` at the start was WSL running out of RAM with `comfyui` still running. Stop the service first.
- Samples come from the **base** model. On distilled klein3 the LoRA loads, but new scenes can add hair or a human body: see
  [prompting/klein3.md](prompting/klein3.md#with-the-tulu-lora-wallpaper_klein3_lora).

## Trigger word

The default trigger is `tulu_lora` (`DEFAULT_TRIGGER` in `lora_dataset.py`, the one place to change it; #166).
It was `tulutoy` before. A LoRA trained with the old word (`~/lora-runs/tulu_klein4b`) only answers to `tulutoy`:
keep that word in its test prompts. To move an existing dataset to the new word, re-export it with
`gen project dataset tulu --trigger tulu_lora --force` (overwrites hand-edited captions), or keep the edits with:

```
sed -i 's/tulutoy/tulu_lora/g' <project>/lora-dataset/*.txt
```

### Qwen-Image 2.1, tulu, 2026-12-30 to 2027-01-02: trained, use v3 @ 4000
Same 27 images, trigger and v7 captions as the klein runs, rank 32, lr 1e-4 cosine, 4000 steps. Config: `training/configs/qwen21-v1.yaml`, run with
`training/run-low-ram.py`. Five fixed prompts, one image each per save, so small differences between saves can be chance.
Time on tulu: 2 h 50 min from the first to the last sample (4000 steps plus 45 samples, without loading). Klein 4B took about 1.5 h for 2000 steps, so the time per step is about the same.

- Þór: "pretty good. not a big difference between 2500 and 4000 though and a few small artifacts left".
- The rest is Claude's read against the dataset images. On-model from step 1500; from 2500 on the images barely change. Wings, tail, round body and colours
  hold in all five prompts, and the four tentacles can be counted from the front.
- Left at every save from 2500: the hands run into the feet in the seated desk shot, tulu sits on the desk instead of at it, the "calm" side view still
  scowls, and the fingers of the waving hand are uneven.
- 2500: a black mouth corner beside the tentacles, an unfinished wrist outline on the waving hand. 3000: a dark smudge on the cheek. 3500: a misshapen waving hand.
  4000: only a smudged cheek and a small wing-on-head overlap in the side view, so it has the fewest flaws, by a small margin.
- Not tried yet: edits, wallpaper scenes.

**Run 2 (`qwen21-v2.yaml`, 2026-12-31).** Three of run 1's flaws trace back to the dataset, not to the model:
- Images 14 and 26 are captioned "calm face" but show a scowl, so "calm" from the side taught a scowl. Now captioned "scowling".
- Image 08 sits with its hands resting on its feet and the caption did not say so; the desk shot copies that pose. Now named.
- Only image 02 shows an open waving hand. Its caption now says "open hand with the fingers spread" and it is repeated like the back views.

`training/qwen21-v2-dataset.sh` builds this as separate folders. Images and training settings are unchanged. No image shows a desk, so a sixth sample prompt tests the
wording "sitting behind a wooden desk with both hands on the desk top" instead. The klein runs used the same three captions, so they have the same mistakes.

Result: no clear improvement. Þór: "results dont seem that much better". Claude's read, step 4000 against run 1's step 4000, one image per prompt:
- Better: the calm side view no longer scowls (from step 2500), and the waving hand is cleaner, shaped like the one in image 02.
- Worse: in the desk shot a finger runs into a tentacle and the toes are misshapen; on the beach a stray pale shape shows behind one arm (3000 and later).
- The old desk prompt still puts tulu on the desk. "Sitting behind a wooden desk with both hands on the desk top" puts tulu at it in every save, with clean hands from 2500 on,
  so that flaw is a matter of prompt wording. At 4000 only three tentacles show in that image. Run 1 was not tested with this wording.
- Small flaws move around between runs instead of going away. New dataset images (hands, an open-eyed calm face) look more promising than more caption edits, untested.

**Round 3 (`qwen21-v3.yaml` and `qwen21-v4.yaml`, run 2026-12-31).** The flaw to fix is bleeding: fingers running into tentacles and toes. Two runs, each
changing one thing from run 2, so the result says which one matters. `training/qwen21-round3.sh` runs both.
- v3 trains on 768 and 1024 px instead of 512 and 768. In most training images a fist touches a tentacle tip, and at 512 px a fist is only about 3 latent cells wide.
  It fits the 16 GB and took 352 min. v4 took 202 min.
- v4 halves the learning rate (5e-5). People training Qwen 2.1 with another trainer report images corrupting with more steps, and one says 5e-5 helped
  ([musubi-tuner #1163](https://github.com/kohya-ss/musubi-tuner/issues/1163)). For klein 4B, 5e-5 lost the tentacles, but with 2000 steps instead of 4000.
- Three sample prompts are repeated at 1024 px, to see whether the bleeding comes from the 768 px samples themselves.

Result (Claude's read, step 4000; one image per prompt, so small differences can be luck):
- **768 px samples:** v3 is the cleanest so far: toes and hands are separate and the arms on the beach are whole. v4 still has a thumb running into a tentacle in
  the desk shot and hazy hands on the beach, as run 2 had.
- **1024 px samples (3 prompts):** v4 is clean in all three, with four tentacles and fists that touch a tentacle without merging. v3 has five tentacles in the desk
  shot and one tip melts into a hand; the wave is clean at 4000 but broken at 3000.
- v4 trained on 512 and 768 px and is still cleaner at 1024 than at 768, so the small test images cause part of the bleeding. Runs 1 and 2 have no 1024 px samples.
- Each prompt has its own seed, the same in every run. Steps of one run share those seeds, so they are not independent images. Choosing between v3 and v4, or judging
  Qwen against klein, needs several seeds per prompt at the size we really use.

**v3 against v4 on 8 seeds in ComfyUI (2027-01-02).** Five of the training prompts (no back view), seeds 100 to 107, 1024 x 1024, 25 steps, strength 1: 40 images per LoRA.
Claude scored all 80 from shuffled sheets without labels (it had seen five of the ten labelled sheets before, so only partly blind): clean, minor flaw, clear flaw or ruined.

| Prompt | v3: clean / minor / clear / ruined | v4: clean / minor / clear / ruined |
|---|---|---|
| Surprised, waving | 1 / 3 / 3 / 1 | 0 / 4 / 2 / 2 |
| Scowling on a beach | 5 / 3 / 0 / 0 | 3 / 5 / 0 / 0 |
| Sitting at a desk | 0 / 3 / 4 / 1 | 0 / 3 / 3 / 2 |
| Sitting behind a wooden desk, both hands on the desk top | 3 / 3 / 1 / 1 | 2 / 4 / 0 / 2 |
| Side view | 3 / 4 / 1 / 0 | 4 / 3 / 1 / 0 |
| **All** | **12 / 16 / 9 / 3** | **9 / 19 / 6 / 6** |

- **Level.** 28 of 40 images have no clear flaw in both. Seed by seed, v3 is better 11 times, v4 7 times and 22 are equal, which is well within chance.
- Images with each flaw, v3 and v4: hands or arms 10 and 12, tentacles 13 and 13, toes 6 and 1. v3's toe flaws are nearly all in the "at a desk" prompt.
- Surprised eyes: v3 usually draws small pupils in large white eyes, as in training image 25 (the only surprised face). v4 keeps the big amber eyes of the other images.
- **Use v3**, by a small margin: half as many ruined images and closer to the training image for the surprised face. Training longer (352 against 202 min) bought nothing measurable.
- Bleeding depends on the pose: none of the 16 beach images has a clear flaw, 10 of the 16 "at a desk" images do. Wording fixes part of it (the behind-a-desk prompt: 4 of 16).
- Same seed, nearly the same picture from both LoRAs, so a bad seed is bad for both (seed 100 is ruined in both for waving and behind the desk). One seed per prompt could not have shown this.

