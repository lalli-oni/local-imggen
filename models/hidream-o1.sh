#!/usr/bin/env bash
# Opt-in download of HiDream-O1-Image (Full, fp8_scaled) into ~/comfyui/models: ~8.1 GB.
# Used by the `hidream` preset (#125): gen "prompt" -p hidream, gen edit IMAGE "..." -p hidream, gen sweep/bakeoff.
#   ~/imagegen/models/hidream-o1.sh        # shows what is missing, asks y/N, downloads
#   ~/imagegen/models/hidream-o1.sh -y     # no prompt
# Public repo (Comfy-Org's ComfyUI repack, MIT licence), no token needed. Safe to re-run: skips files that are there,
# resumes partial downloads (*.part). Only writes model files. No sudo, no pip, never touches ~/venvs/comfy
# or the comfyui service.
# One checkpoint file holds everything: the model works on raw pixels (no VAE file) and has no separate text
# encoder. NOT downloaded on purpose: the Gemma 4 encoder (9 GB, only for ComfyUI's optional prompt-rewrite
# subgraph, which would change the prompt and spoil a same-prompt comparison), the Dev builds (28 steps, weak at
# editing), the bf16 file (16.4 GB, does not fit 16 GB VRAM) and mxfp8 (needs hardware fp8 support).
# Needs a ComfyUI with the native HiDream-O1 nodes (ComfyUI PR #13817): gen doctor checks the nodes.
# Licence: MIT (HiDream-ai/HiDream-O1-Image).
set -euo pipefail

TITLE="HiDream-O1-Image models"
REPO="Comfy-Org/HiDream-O1-Image"
# folder | file | path on huggingface.co | approx size in GB
FILES=(
  "checkpoints|hidream_o1_image_fp8_scaled.safetensors|$REPO/resolve/main/checkpoints/hidream_o1_image_fp8_scaled.safetensors|8.07"
)
LICENCE="HiDream-O1-Image is MIT licensed: https://huggingface.co/HiDream-ai/HiDream-O1-Image"
TRY="gen \"a lighthouse on a fjord at dusk, synthwave\" -p hidream --open"
# shellcheck source=models/_fetch.sh
source "$(dirname "$0")/_fetch.sh"
