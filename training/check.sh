#!/usr/bin/env bash
# Read-only check before any LoRA trainer is installed (#134): what is already on this machine?
#   ~/imagegen/training/check.sh
# Prints python, git, venvs, the torch build inside ~/venvs/comfy (read, never changed), free disk and RAM, the GPU
# device, and which LoRA trainers are already cloned. No sudo, no pip, no downloads, writes nothing.
# Paste the output into the thread: the trainer install steps are written from it.
set -uo pipefail

row() { printf '%-22s %s\n' "$1" "$2"; }
have() { command -v "$1" >/dev/null 2>&1; }

echo "==> LoRA training: what is here"
row "python3" "$(have python3 && python3 -V 2>&1 || echo missing)"
row "git" "$(have git && git --version || echo missing)"
row "node" "$(have node && node -v || echo 'not installed (not needed for training)')"
row "/dev/dxg (GPU)" "$([ -e /dev/dxg ] && echo present || echo 'MISSING: wsl --shutdown from Windows')"

for v in comfy imagegen; do
  d="$HOME/venvs/$v"
  if [ -x "$d/bin/python" ]; then row "venv $v" "$d ($("$d/bin/python" -V 2>&1))"; else row "venv $v" "not found"; fi
done
if [ -x "$HOME/venvs/comfy/bin/python" ]; then
  row "torch in comfy venv" "$("$HOME/venvs/comfy/bin/python" -c 'import torch;print(torch.__version__, "hip", torch.version.hip, "gpu", torch.cuda.is_available())' 2>&1 | tail -1)"
fi
for t in lora-train ai-toolkit musubi-tuner; do
  [ -e "$HOME/venvs/$t" ] && row "venv $t" "$HOME/venvs/$t (already there)"
  [ -d "$HOME/$t" ] && row "folder ~/$t" "already cloned"
done

row "free disk (~)" "$(df -BG --output=avail "$HOME" | tail -1 | tr -d ' ')"
row "RAM / swap" "$(free -g | awk '/Mem:/ {m=$2" GB"} /Swap:/ {s=$2" GB"} END {print m" / "s}')"
row "comfyui service" "$(systemctl is-active comfyui 2>/dev/null || echo unknown) (stop it before training: it holds the GPU)"
row "HF token" "$([ -r "$HOME/.cache/huggingface/token" ] && echo saved || echo 'none (needed for the gated klein3 Base)')"
