# Trying the klein 4B tulu LoRA in wallpapers

Question: can the LoRA from #134 (klein 4B v7, step 2000, trigger `tulu_lora`) put lil tulu into wallpapers?
Preset `wallpaper_klein_lora` (FLUX.2 klein 4B fp8 + `LoraLoaderModelOnly`, 16:9, 4x upscale): **experimental, opt-in**,
not wired into `gen daily`. The LoRA can still go off-model on some seeds.

## Setup
Copy the trained file (the final step has no step number in its name) into ComfyUI, then restart it:
```
cp ~/lora-runs/tulu_klein4b_v7/tulu_klein4b_v7.safetensors ~/comfyui/models/loras/
```
```
sudo systemctl restart comfyui
```

## Use
klein draws the whole scene. The preset starts the prompt with `tulu_lora` and tulu's tentacle and wing words, which live
on the character. Set them once:
```
gen char set tulu --features "four tentacles over the mouth, small bat wings at its sides" --keep "short rounded tail"
```
Then:
```
gen "lil tulu scowling, standing on a beach at sunset, wide shot" -p wallpaper_klein_lora
```
Settings are in config.toml (`lora`, `lora_strength` = 1.0, `steps` = 8). The LoRA was trained on klein **Base** and runs on the
**distilled** fp8 klein here.

Try another strength (0-2) without editing the config: `--lora-strength` for one run, or a grid of them on one sheet:
```
gen sweep "tulu_lora, standing on a beach at sunset" -p wallpaper_klein_lora --lora-strength 0.6,0.8,1 --seeds 3 --seed 100
```

The preset also has an edit graph (`gen edit SCENE.png "..." -p wallpaper_klein_lora --style none`, about 1 MP, no upscale).
Swapping a Qwen scene's hero with it did not work in the one test; it is there to experiment with.

## Findings (2026-12-23, few seeds)
- The LoRA loads and tulu is on-model in most images. 4, 8 and 16 steps look almost the same.
- The prompt must name "four tentacles over the mouth" (the preset does, from the character's features). "chubby round body like a stuffed toy" gave an obese tulu.
- The `synthwave` style's interior words (shag carpet, wood panelling, rattan) turned outdoor scenes into rooms. `synthwave_open` keeps the neon look without them; the preset uses it.
- The edit swap kept the hero's body or moved tentacles to other creatures (2 seeds). Not a clean test: the default style and the suffix were appended to the instruction. A masked inpaint is the next try (below).

## Masked inpaint on a finished scene (#56)
Only the stand-in is repainted; the rest of the scene is kept (the result is pasted back over it with the mask).
```
gen vary SCENE.png --box 0.55,0.30,0.20,0.45 -p wallpaper_klein_lora --style none -n 4 --prompt "tulu_lora, a small lil tulu standing in the scene, matching its lighting and style"
```
The trigger and tulu's features are put in front of the prompt. The box is x,y,w,h in pixels or as fractions of the image; `gen vary --mask M.png` takes any white-on-black PNG instead (`gen mask` writes a box one). `-p klein3` uses the same graph without a LoRA
(`-p wallpaper_klein3_lora` adds its LoRA). The graph encodes the scene, sets a latent noise mask, and samples at `inpaint_denoise` (1.0: the
masked part is redrawn from noise, the kept part stays). It runs at ~1 MP, like all `gen vary`. Tested on tulu (2026-12-24, one scene, 4 seeds, ~100 s): the FLUX.2 graph honours the mask
and tulu came out on-model in all four. A box tight around the stand-in gives a hard straight edge where tulu is wider than it
(wings, arms): leave a generous margin.

## klein3 (`wallpaper_klein3_lora`)
The same preset on FLUX 3 klein 5.6B (16 steps) with the klein3 tulu LoRA (`training/configs/klein3-v2.yaml`, PR #171). It needs
the `klein3` model files (`models/flux3-klein.sh`) and the same character words. The LoRA was trained on klein3 Base with
ai-toolkit and **does load** on the distilled klein3 (tested 2026-12-27: strength 0 and 1 differ). Add "smooth bald round green
head, green webbed hands and feet" to the prompt, or new scenes often give tulu hair or a human body; see
[prompting/klein3.md](prompting/klein3.md#with-the-tulu-lora-wallpaper_klein3_lora).

```
cp ~/lora-runs/tulu_klein3_v2/tulu_klein3_v2.safetensors ~/comfyui/models/loras/
```
```
sudo systemctl restart comfyui
```
ComfyUI does not fail on a LoRA whose keys it can't match; it logs `lora key not loaded` and draws without it. To check a new
file, compare without and with the LoRA on the same seed. Identical images mean it did not load:
```
gen sweep "standing on a beach at sunset" -p wallpaper_klein3_lora --lora-strength 0,1 --seed 100
```
```
journalctl -u comfyui --since "15 min ago" | grep -ci "lora key not loaded"
```
To use an earlier checkpoint, copy it over the same name (`tulu_klein3_v2_000003000.safetensors` is step 3000).

## Qwen-Image 2.1 (`qwen_lora`)
The `qwen` preset (1024 x 1024, 25 steps) plus the tulu LoRA from training run 3, text-to-image only. It needs the `qwen` model files and
the same character words. ComfyUI **does load** the ai-toolkit file (tested 2027-01-01: strength 0 draws a fluffy mole, 1 draws lil tulu).
```
cp ~/lora-runs/tulu_qwen21_v3/tulu_qwen21_v3.safetensors ~/comfyui/models/loras/
```
```
sudo systemctl restart comfyui
```
```
gen "scowling, standing on a beach at sunset, front view, chubby round body like a stuffed toy" -p qwen_lora -n 4
```
About 2 to 3 minutes an image on tulu when it is free, 5 to 6 while the PC is in use. Draw several and pick: in the 8-seed test 12 of 40 images had a clear flaw, mostly
merged hands or tentacles. "Sitting behind a wooden desk with both hands on the desk top" works much better than "sitting at a desk".
Run 4 was level in that test ([lora-training.md](lora-training.md)); to use it, copy `tulu_qwen21_v4.safetensors` and change `lora` in `[presets.qwen_lora]`.
