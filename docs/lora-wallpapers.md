# Trying the klein 4B tulu LoRA in wallpapers

Question: can the LoRA from #134 (klein 4B v7, step 2000, trigger `tulu_lora`) put lil tulu into wallpapers?
Two routes, both behind the preset `wallpaper_klein_lora` (FLUX.2 klein 4B fp8 + `LoraLoaderModelOnly`, 16:9, 4x upscale):

- **A. klein draws the whole scene with the LoRA**: `gen "tulu_lora, ..." -p wallpaper_klein_lora`.
- **B. targeted pass on a finished scene** (the daily's Qwen scene, say): `gen edit SCENE.png "tulu_lora ... replaces the small round hero" -p wallpaper_klein_lora`.
  The scene goes in as a reference latent, the LoRA gives the character. Today's daily does this pass with Qwen and a ref image.

Settings live in config.toml (`lora`, `lora_strength` = 1.0, `steps` = 8). The LoRA was trained on klein **Base** and is applied
to the **distilled** fp8 klein here (the BFL recipe says that works); whether it loads at all (ComfyUI maps diffusers-style
`transformer.*` keys for Flux2) and how it looks is the open part, so it needs a run on tulu.

Not wired into `gen daily` yet: that waits for the answer.

## C. Masked inpaint on a finished scene (#56)
Only the stand-in is repainted; the rest of the scene is kept (the result is pasted back over it with the mask).
```
gen mask SCENE.png --box 0.55,0.30,0.20,0.45
gen vary SCENE.png --mask SCENE-mask.png -p wallpaper_klein_lora --style none -n 4 --prompt "tulu_lora, four tentacles over the mouth, ..."
```
The box is x,y,w,h in pixels or as fractions of the image; any white PNG mask works too. `-p klein3` uses the same graph without a LoRA
(its LoRA is not trained yet). The graph encodes the scene, sets a latent noise mask, and samples at `inpaint_denoise` (1.0: the
masked part is redrawn from noise, the kept part stays). It runs at ~1 MP, like all `gen vary`. Untested on the GPU: whether the FLUX.2 graph
honours the noise mask; if the edge shows a seam, lower `-s` or widen the box.
