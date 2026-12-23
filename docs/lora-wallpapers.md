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
- The edit swap kept the hero's body or moved tentacles to other creatures (2 seeds). Not a clean test: the default style and the suffix were appended to the instruction. A masked inpaint is being tried next.
