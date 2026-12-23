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

## Findings (2026-12-23, one seed each)
- The LoRA loads on the distilled klein and tulu is on-model. 4, 8 and 16 steps look almost the same.
- The prompt must name "four tentacles over the mouth" (the preset suffix does now). "chubby round body like a stuffed toy" in the prompt gave an obese tulu.
- The `synthwave` style asks for shag carpet, wood panelling and rattan, so every scene became the same rec room. `synthwave_open` keeps the neon, sunset and chrome without them; the preset uses it.
- An edit pass that swaps a Qwen scene's hero for the LoRA character does not work (keeps the hero's body, moves tentacles to other creatures). A masked inpaint is the next thing to try.
