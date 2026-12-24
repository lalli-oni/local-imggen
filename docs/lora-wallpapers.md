# Trying the klein 4B tulu LoRA in wallpapers

Question: can the LoRA from #134 (klein 4B v7, step 2000, trigger `tulu_lora`) put lil tulu into wallpapers?
Preset `wallpaper_klein_lora` (FLUX.2 klein 4B fp8 + `LoraLoaderModelOnly`, 16:9, 4x upscale): **experimental**.
`gen daily` uses it to repaint the stand-in (below). The LoRA can still go off-model on some seeds.

## Setup
Copy the trained file (the final step has no step number in its name) into ComfyUI, then restart it:
```
cp ~/lora-runs/tulu_klein4b_v7/tulu_klein4b_v7.safetensors ~/comfyui/models/loras/
```
```
sudo systemctl restart comfyui
```

## Use
klein draws the whole scene. Start the prompt with `tulu_lora`; the preset adds the tentacle and wing words:
```
gen "tulu_lora, scowling, standing on a beach at sunset, wide shot" -p wallpaper_klein_lora
```
Settings are in config.toml (`lora`, `lora_strength` = 1.0, `steps` = 8). The LoRA was trained on klein **Base** and runs on the
**distilled** fp8 klein here.

The preset also has an edit graph (`gen edit SCENE.png "..." -p wallpaper_klein_lora --style none`, about 1 MP, no upscale).
Swapping a Qwen scene's hero with it did not work in the one test; it is there to experiment with.

## Findings (2026-12-23, few seeds)
- The LoRA loads and tulu is on-model in most images. 4, 8 and 16 steps look almost the same.
- The prompt must name "four tentacles over the mouth" (the preset suffix does). "chubby round body like a stuffed toy" gave an obese tulu.
- The `synthwave` style's interior words (shag carpet, wood panelling, rattan) turned outdoor scenes into rooms. `synthwave_open` keeps the neon look without them; the preset uses it.
- The edit swap kept the hero's body or moved tentacles to other creatures (2 seeds). Not a clean test: the default style and the suffix were appended to the instruction. A masked inpaint is the next try (below).

## Masked inpaint on a finished scene (#56)
Only the stand-in is repainted; the rest of the scene is kept (the result is pasted back over it with the mask).
```
gen vary SCENE.png --box 0.55,0.30,0.20,0.45 -p wallpaper_klein_lora --style none -n 4 --prompt "tulu_lora, a small lil tulu standing in the scene, matching its lighting and style"
```
The preset suffix (tentacles, wings) is added to the prompt. The box is x,y,w,h in pixels or as fractions of the image; `gen vary --mask M.png` takes any white-on-black PNG instead (`gen mask` writes a box one). `-p klein3` uses the same graph without a LoRA
(its LoRA is not trained yet). The graph encodes the scene, sets a latent noise mask, and samples at `inpaint_denoise` (1.0: the
masked part is redrawn from noise, the kept part stays). The scene is sampled at 1536x864 and ends in the same 4x upscale to 3840x2160 as the text graph
(a source that is not 16:9 is centre-cropped). Tested on tulu (2026-12-24, one scene, 4 seeds, ~100 s): the FLUX.2 graph honours the mask
and tulu came out on-model in all four. A box tight around the stand-in gives a hard straight edge where tulu is wider than it
(wings, arms): leave a generous margin.

## In `gen daily`
`[daily.repaint]` in config.toml, **off by default** (`preset = "wallpaper_klein_lora"` turns it on, or
`gen daily --repaint` for one run). The scene pass of `wallpaper_cast` runs alone, `claude -p` (the Windows install,
see `standin.py`) traces the stand-in and says what it is doing, the shape grows by `margin`, and this
preset repaints it. The day's post steps (CRT) go on the finished image. Any failure falls back to the Qwen swap with
the same seed. `run.json` `daily.repaint` has the outline, or `fell_back` with the reason. It only runs for one image whose
cast is exactly `character`. The scene image is sent to Anthropic.

Check that WSL can run it:
```
claude.exe --version
```

First real daily (2026-12-24, one scene, same seed for all): noise 1.0 with the 20% margin drew tulu on a pale backdrop
in a hard rectangle. No margin blended far better but the box edge still showed at the head. 0.85 kept the rectangle;
0.7 blended but tulu took on the stand-in's yellow. Not good enough, so it is off.

To check the outline alone on finished scenes (writes `NAME-outline.png` beside each, repaints nothing):
```
~/venvs/imagegen/bin/python ~/imagegen/standin.py SCENE.png
```
