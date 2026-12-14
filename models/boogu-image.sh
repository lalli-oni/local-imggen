#!/usr/bin/env bash
# Opt-in download of Boogu-Image-0.1 (10B, Apache 2.0) into ~/comfyui/models: ~20 GB, less if you have the shared files.
# Used by the `boogu` (Turbo text-to-image, 4 steps) and `boogu_edit` (Edit, 25 steps) presets, compared in #127.
#   ~/imagegen/models/boogu-image.sh        # shows what is missing, asks y/N, downloads
#   ~/imagegen/models/boogu-image.sh -y     # no prompt
# Not gated: no licence click, no token. Safe to re-run: skips files that are there, resumes partial downloads (*.part).
# Only writes model files. No sudo, no pip, never touches ~/venvs/comfy or the comfyui service.
# Shared files, skipped when there: qwen3vl_8b_fp8_scaled.safetensors (qwen3vl-8b-fp8.sh, the qwen_lite encoder) and
# ae.safetensors (flux-kontext.sh, the FLUX.1 VAE).
# Needs a recent ComfyUI (the `boogu` CLIP type and TextEncodeBooguEdit): gen doctor checks the nodes.
# Not downloaded on purpose: the int8-convrot files (render black on the RX 9070 XT, gfx1201), nvfp4 (Blackwell),
# the bf16 files (20.6 GB each, no fp8 build of Edit-Turbo exists; only bf16 and int8), the Base model (25-50 steps).
set -euo pipefail

TITLE="Boogu-Image-0.1 models"
REPO="Comfy-Org/Boogu-Image"
# folder | file | path on huggingface.co | approx size in GB
FILES=(
  "diffusion_models|boogu_image_turbo_fp8_scaled.safetensors|$REPO/resolve/main/diffusion_models/boogu_image_turbo_fp8_scaled.safetensors|9.61"
  "diffusion_models|boogu_image_edit_fp8_scaled.safetensors|$REPO/resolve/main/diffusion_models/boogu_image_edit_fp8_scaled.safetensors|9.61"
  "text_encoders|qwen3vl_8b_fp8_scaled.safetensors|Comfy-Org/Qwen3-VL/resolve/main/text_encoders/qwen3vl_8b_fp8_scaled.safetensors|10.6"
  "vae|ae.safetensors|Comfy-Org/Lumina_Image_2.0_Repackaged/resolve/main/split_files/vae/ae.safetensors|0.33"
)
LICENCE="Boogu-Image-0.1 is Apache 2.0: https://huggingface.co/Boogu/Boogu-Image-0.1-Turbo"
TRY="gen \"a lighthouse on a fjord at dusk, synthwave\" -p boogu --open"
# shellcheck source=models/_fetch.sh
source "$(dirname "$0")/_fetch.sh"
