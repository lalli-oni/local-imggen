# Model family: options and recommendation (#132)

Which model family the pipeline uses for most workflows, so one character LoRA (tulu, Tapio) covers them. Evidence:
[model-comparison.md](model-comparison.md). Candidates: #75. Written 2026-12-03 from web sources and our tulu results;
nothing in section 1 is tested on tulu yet.

## Short answer
- **Don't wait for new models.** Nothing in either family is announced for the coming weeks (section 3).
- **Qwen's speed gap can probably be closed without leaving Qwen.** Qwen-Image 2.1 has an official 8-step Turbo (a LoRA on
  the base checkpoint, and a separate Turbo checkpoint) and an unofficial 4-step Lightning LoRA that also edits. We run 25
  steps today, with a 16 GB bf16 text encoder that makes tulu swap.
- **First: LoRA training per family (#134)**, since LoRA support weighs heavily and training on tulu is unproven.
- **Quality over speed (Þór, 2026-12-03):** speed is a tie-breaker, not a filter; slow training or generation doesn't rule a model out.
- **Later, optional:** one more small, agreed comparison: "fast Qwen" against today's Qwen on the fixed test set. If fast Qwen
  holds up, Qwen-Image 2.1 becomes the family. If not, klein3 is the fallback: its LoRA route is the best documented.
- **Less lock-in than it looks.** The costly part of a character LoRA is the training set (15 to 30 on-model images); it
  carries over to any family. Retraining is a few GPU-hours, so switching later costs hours, not weeks.

## 1. Making Qwen faster
Today: `qwen` = Qwen-Image 2.1 bf16 (fp8 at load), 25 steps, bf16 Qwen3-VL-8B encoder. Measured: t2i 150 to 220 s, edit about
205 s, RAM 22+ GiB, 5 to 9 GiB swap. Much of that time is likely swap, not sampling.

| Lever | What | Expected effect | Risk |
|---|---|---|---|
| Turbo LoRA, 8 steps | Official `qwen_image_2.1_turbo_lora_avg_rank_178_bf16.safetensors` (Comfy-Org/Qwen-Image-2.1), `LoraLoaderModelOnly` on the base model, cfg 1, euler/simple | About 3x fewer steps; keeps the base checkpoint, so a base-trained character LoRA can stack | Quality at 8 steps unmeasured; stacking two LoRAs unknown |
| Turbo checkpoint, 8 steps | `qwen_image_2.1_turbo_bf16.safetensors` (2026-10-09, same licence), ManualSigmas schedule | Same as above | A second 13 GB file; base-trained LoRAs may fit it less well |
| Lightning LoRA, 4 steps | lightx2v/Qwen-Image-2.1-Lightning (67 MB, unofficial, DMD), cfg 1, t2i **and edit** | About 6x fewer steps | Unofficial, no licence on the card, likely some quality loss |
| fp8 text encoder | Already exists: `models/qwen3vl-8b-fp8.sh`, preset `qwen_lite` | About 6 GB less RAM, should end most swapping | Small prompt-following loss possible |
| Q8 GGUF diffusion model | Community Q8_0 (about 7.2 to 7.6 GB vs 13.25 GB), needs ComfyUI-GGUF (PR #128 brings it) | Less RAM, near lossless | Community files; GGUF can be slower per step |
| Smaller edit canvas | Qwen's edit cost grows with the canvas (`resolution`) | Faster edits | Less detail |

Avoid the `int8_convrot` files the ComfyUI templates load by default (black on gfx1201). Also worth a look: an unofficial
texture-fix VAE for Qwen 2.1's checkerboard texture. Rough guess, not measured: Turbo 8 steps + fp8 encoder could bring t2i to
about 1 minute and edits to 1 to 1.5 minutes.

## 2. The candidates
| | klein 4B | klein3 5.6B | Qwen-Image 2.1 | Boogu 0.1 (Q4) |
|---|---|---|---|---|
| t2i | Good, warm, stylised | Good, most photographic of FLUX | Best overall (won #51) | Strong, best arcade text |
| Edit | Fast, drifts on side view | Cleanest pixel art, weak expressions | Most faithful, true side view | 5 of 6, side view failed |
| Time t2i / edit | 7.5 s / 10 s | 35 s / 94 s | 150-220 s / 205 s | 12 s / 20 s |
| RAM | Light | 21 GiB | 22+ GiB, swaps | Not measured on Q4 |
| LoRA training | ai-toolkit, documented | Best documented: BFL reference recipe, train on Base, use on distilled without conversion | musubi-tuner (dev branch); reports of quality loss and LoRAs with no effect in ComfyUI | DiffSynth-Studio, ai-toolkit, SimpleTuner |
| Licence | Apache-2.0 | FLUX Kommunity (free under $5M) | Qwen Research (non-commercial) | Apache-2.0 |
| Supply risk | Low | Low | Low | Community quants, custom node, very new |

HiDream-O1 is out (#125).

## 3. New releases to expect
- **Qwen:** newest open weights are 2.1 (2026-09-20) and 2.1-Turbo (2026-10-09). Qwen-Image 3.0 (July) is still hosted-only, and
  2.1 moved from Apache to non-commercial. No 2.2 announced: the open line is slowing down.
- **BFL:** FLUX 3 Image Klein came out 2026-10-15. The next announced open model is FLUX 3 Dev, "later in 2026", a large
  multimodal backbone unlikely to fit 16 GB without heavy quantisation. No klein successor announced.
- Waiting gains little; the weekly scan (#75) flags anything new.

## 4. What the decision means
- **Only the character passes need the LoRA family.** The character LoRA has to load where tulu is drawn or fixed (cast pass,
  #56 detailer, edits); the scene could come from another model (section 4b; Þór is fine with a split).
- **LoRA training on tulu is shaky for every family.** Reports: ai-toolkit hangs in WSL2 on RDNA 4 but runs on native Linux.
  No rented GPU (Þór, 2026-12-03): training happens on tulu, so whether a model can train on 16 GB at all is part of the comparison (#134); the Linux dual boot (#6) is the fallback.
- **Switching later costs hours.** Keep the training set and captions as project assets; presets and workflows are already per model.
- **Licence matters only if something goes commercial** (e.g. Radical Sabbatical).
- **Qwen's real risk is LoRA quality, not speed.** Reports say 2.1 LoRAs can degrade output (training undoes the distillation).
  The LoRA evaluation (#134) settles it.

## 4b. Mixed models: one for scenes, one for the character (Þór, 2026-12-03: not strict on one family)
Where each job needs a LoRA: the **character pass** (the `wallpaper_cast` swap, the #56 detailer) and `gen edit` need the
character LoRA; the **scene** needs none (only a style LoRA, if we make one). Explore and drafts need it only if they should
draw tulu from a trigger word. So a split is natural: the scene model is picked on scene quality, the character model on LoRA
and edit quality.

**Best mixed candidate (hypothesis, to be checked in #134):**
- Scene: **Qwen-Image 2.1** (best scenes so far), or **Boogu** if its speed and text hold up.
- Character pass: **klein3** (or klein 4B). The smallest models are the likeliest to train on 16 GB on tulu, BFL publishes the
  LoRA recipe, and klein3 edits with up to 10 refs and has bounding-box layout control for placing tulu.
- That is today's `wallpaper_cast` with the second (edit) pass moved from Qwen to klein3 + LoRA.

| | One family | Mixed (Qwen scene + klein3 character) |
|---|---|---|
| Scene quality | Limited to what the LoRA model draws | Best scene model, no LoRA needed |
| Character | LoRA in the same model | LoRA in the model that trains most easily |
| Time per wallpaper | One model loaded | Second model load: Qwen (~22 GiB RAM) and klein3 (~21 GiB) don't both fit in 24 GiB, so each run reloads (cold klein3 load 30 to 140 s) |
| Look | Consistent lighting and rendering | Risk of a "pasted-on" character (already an issue, #56); masked inpaint helps |
| Upkeep | One prompt guide, one set of presets | Two |

**When it is worth it:** only if (a) the best scene model can't train a good LoRA on tulu, and (b) its scenes are noticeably better
than the trainable model's. If one model both draws the best scenes and trains well on tulu, one family is simpler. #134 step 4
compares the two setups on the same scenes (quality, total time with the model swap, peak RAM).

## 5. Options
| Option | What | For | Against |
|---|---|---|---|
| **A. Fast Qwen (recommended to test first)** | Qwen 2.1 everywhere, Turbo 8 or Lightning 4 + fp8 encoder | Best quality and edit fidelity, one model for t2i and edit | Least proven LoRA training; non-commercial |
| B. klein3 | FLUX 3 klein for everything | Clearest LoRA path, mid speed | Below Qwen on fidelity and side view; RAM close to Qwen |
| C. Boogu | Boogu Q4 for everything | Fast, strong t2i, Apache | Community quants, very new, side view failed |
| D. Mixed (see 4b) | Qwen (or Boogu) for scenes, klein3 for character passes + LoRA | Best scene model, easiest LoRA | Second model load per wallpaper, two families to maintain |

## 6. Proposed next test (needs Þór's OK; its own issue and PR)
Fixed test set as in model-comparison.md (three t2i prompts, same seeds, 1344x768; six edit prompts on the lil tulu ref, seeds 1
and 2). All columns use the fp8 encoder so one thing changes at a time: `qwen_lite` @25 (baseline), Qwen + Turbo LoRA @8,
Qwen + Lightning LoRA @4. Measure time, peak VRAM/RAM and swap with `gen sweep` / `gen bakeoff`. Needs two presets and a
download script for the LoRA files (Þór reviews).

## Decision
Not made yet. It waits on the LoRA training evaluation (#134): LoRA support weighs heavily and training on tulu is unproven (Þór, 2026-12-03). Record the pick, the reason and the date here and in model-comparison.md.

## Sources
- [ComfyUI: Qwen-Image-2.1 guide](https://docs.comfy.org/tutorials/image/qwen/qwen-image-2-1) (files, Turbo LoRA, Lightning, int8 defaults, texture-fix VAE)
- [lightx2v/Qwen-Image-2.1-Lightning](https://huggingface.co/lightx2v/Qwen-Image-2.1-Lightning)
- [AlperKTS/Qwen-Image-2.1-GGUF](https://huggingface.co/AlperKTS/Qwen-Image-2.1-GGUF)
- [Qwen Image releases overview](https://www.orcarouter.ai/blog/qwen-image), [Qwen-Image-3.0 ships closed](https://www.creativeainews.com/articles/qwen-image-3-0-closed-no-weights-2026/)
- [VentureBeat: FLUX 3 Image Klein](https://venturebeat.com/ai/black-forest-labs-opens-flux-3-image-klein-weights-with-free-commercial-use-limited-to-smaller-businesses), [VentureBeat: FLUX 3 launch, Dev plan](https://venturebeat.com/technology/black-forest-labs-launches-flux-3-capable-of-generating-images-and-20-second-video-with-audio-but-in-limited-release-to-start)
- [BFL: FLUX 3 Image Klein](https://docs.bfl.ai/flux_3/flux3_image_klein), [klein3 LoRA recipe](https://silicavision.com/blog/train-style-lora-flux-2-klein/)
- [musubi-tuner #1163: Qwen 2.1 LoRA issues](https://github.com/kohya-ss/musubi-tuner/issues/1163)
- [DiffSynth-Studio: Boogu-Image](https://diffsynth-studio-doc.readthedocs.io/en/latest/Model_Details/Boogu-Image.html)
