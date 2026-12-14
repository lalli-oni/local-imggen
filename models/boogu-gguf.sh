#!/usr/bin/env bash
# Opt-in download of Boogu-Image-0.1 as 4-bit GGUF (Q4_0) into ~/comfyui/models: ~13.7 GB, plus the shared encoder/VAE.
# Used by the `boogu_q4` (Turbo text-to-image) and `boogu_edit_q4` (Edit-Turbo, 4 steps) presets (#127): the fp8 Boogu
# swapped tulu's RAM full (22.5 of 23.5 GiB, 16 GiB swap) and gave black frames; Q4 is 6.8 GB instead of 10.3 GB.
#   ~/imagegen/models/boogu-gguf.sh        # shows what is missing, asks y/N, downloads
#   ~/imagegen/models/boogu-gguf.sh -y     # no prompt
# Not gated: no licence click, no token. Safe to re-run: skips files that are there, resumes partial downloads (*.part).
# Only writes model files. No sudo, no pip, never touches ~/venvs/comfy or the comfyui service.
# Also needs the ComfyUI-GGUF custom node (UnetLoaderGGUF), which this script does NOT install. Check, then once by hand
# (no pip needed; restarting ComfyUI asks for sudo):
#   ls ~/comfyui/custom_nodes | grep -i gguf
#   git clone https://github.com/city96/ComfyUI-GGUF ~/comfyui/custom_nodes/ComfyUI-GGUF
#   sudo systemctl restart comfyui
# gen doctor then shows the node and models as ok.
# The GGUF files are community quantisations (chfm: Turbo, realrebelai: Edit-Turbo), not made by the Boogu team.
# Not downloaded on purpose: Q8_0 (11.6 GB, bigger than the fp8 file) and Q4_1/Q5 (in between: edit FILES to try them).
# The shared files are skipped when there (qwen3vl_8b_fp8_scaled.safetensors: qwen3vl-8b-fp8.sh; ae.safetensors: flux-kontext.sh).
# Licence: Apache 2.0 (Boogu-Image and both quantisations).
set -euo pipefail

TITLE="Boogu-Image-0.1 GGUF (Q4_0) models"
# folder | file | path on huggingface.co | approx size in GB
FILES=(
  "diffusion_models|boogu-turbo-dit-Q4_0.gguf|chfm/Boogu-Image-Turbo_GGUFs/resolve/main/boogu-turbo-dit-Q4_0.gguf|6.84"
  "diffusion_models|boogu-edit-turbo-dit-Q4_0.gguf|realrebelai/Boogu-Image-Edit-Turbo_GGUFs/resolve/main/boogu-edit-turbo-dit-Q4_0.gguf|6.78"
  "text_encoders|qwen3vl_8b_fp8_scaled.safetensors|Comfy-Org/Qwen3-VL/resolve/main/text_encoders/qwen3vl_8b_fp8_scaled.safetensors|10.6"
  "vae|ae.safetensors|Comfy-Org/Lumina_Image_2.0_Repackaged/resolve/main/split_files/vae/ae.safetensors|0.33"
)
LICENCE="Boogu-Image is Apache 2.0: https://huggingface.co/Boogu/Boogu-Image-0.1-Turbo (GGUF files: https://huggingface.co/chfm/Boogu-Image-Turbo_GGUFs)"
TRY="gen \"a lighthouse on a fjord at dusk, synthwave\" -p boogu_q4 --open"
if [ ! -d "${COMFY_MODELS:-$HOME/comfyui/models}/../custom_nodes/ComfyUI-GGUF" ]; then
  echo "note: the ComfyUI-GGUF node isn't installed yet (see: $0 --help)"
fi
# shellcheck source=models/_fetch.sh
source "$(dirname "$0")/_fetch.sh"
