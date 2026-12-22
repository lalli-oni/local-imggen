#!/usr/bin/env bash
# Opt-in setup of ostris/ai-toolkit, the LoRA trainer for the #134 comparison (FLUX.2 klein 4B, FLUX.3 Image Klein,
# Qwen-Image 2.1, Boogu 0.1 are all in its supported list).
#   ~/imagegen/training/check.sh                  # first: what is already here (read-only)
#   ~/imagegen/training/setup-ai-toolkit.sh       # shows the plan, asks y/N
#   ~/imagegen/training/setup-ai-toolkit.sh -y    # no prompt
# What it does, in order:
#   1. COPIES the working ComfyUI venv (~/venvs/comfy) to ~/venvs/lora-train. The copy has AMD's ROCm torch,
#      including the WSL fix for libhsa-runtime64, so nothing torch-related is downloaded or rebuilt. ~/venvs/comfy
#      is only read, never changed (the project rule: no pip install into it).
#   2. Writes the exact torch/torchvision/torchaudio/triton versions of the copy to a constraints file, so pip fails
#      loudly instead of replacing the ROCm build with a generic one.
#   3. Clones ai-toolkit into ~/ai-toolkit (AI_TOOLKIT_REV=<commit> pins it; the commit used is printed) and
#      installs its requirements into the COPY with those constraints.
#   4. Checks that torch is unchanged and still sees the GPU.
# Not done on purpose: bitsandbytes for gfx1201 (use `optimizer: adamw`, not `adamw8bit`, in the first configs),
# no sudo, no apt, no model downloads, comfyui is not touched (stop it yourself before training: it holds the GPU).
# Safe to re-run: an existing copy is kept (delete ~/venvs/lora-train to start over), an existing clone is reused.
# ai-toolkit's README assumes an Nvidia GPU with newer torch pins than our torch 2.9.1 ROCm: if its requirements
# refuse the constraints, stop and report the message rather than loosening them.
set -euo pipefail

SRC="${COMFY_VENV:-$HOME/venvs/comfy}"
VENV="${LORA_VENV:-$HOME/venvs/lora-train}"
TOOLKIT="${AI_TOOLKIT_DIR:-$HOME/ai-toolkit}"
REPO="${AI_TOOLKIT_URL:-https://github.com/ostris/ai-toolkit}"
REV="${AI_TOOLKIT_REV:-}"

ASSUME_YES=0
for a in "$@"; do
  case "$a" in
    -y|--yes) ASSUME_YES=1 ;;
    -h|--help) sed -n '2,/^set -/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "usage: $0 [-y]" >&2; exit 2 ;;
  esac
done

die() { echo "!! $*" >&2; exit 1; }
command -v git >/dev/null || die "git not found"
[ -x "$SRC/bin/python" ] || die "$SRC/bin/python not found: is ComfyUI installed (venv ~/venvs/comfy)?"

torch_line() {  # "version hip gpu" of the torch in the given venv python
  "$1" -c 'import torch; print(torch.__version__, "hip", torch.version.hip, "gpu", torch.cuda.is_available())' 2>&1 | tail -1
}

have=$(torch_line "$SRC/bin/python")
echo "==> torch in $SRC: $have"
case "$have" in *"gpu True"*) ;; *) die "torch in $SRC does not see the GPU (wsl --shutdown from Windows if /dev/dxg is missing). Nothing was changed." ;; esac

echo
echo "Plan:"
if [ -d "$VENV" ]; then echo "  keep     $VENV (already there)"; else
  echo "  copy     $SRC -> $VENV ($(du -sh "$SRC" 2>/dev/null | cut -f1), free: $(df -BG --output=avail "$HOME" | tail -1 | tr -d ' '))"; fi
if [ -d "$TOOLKIT/.git" ]; then echo "  reuse    $TOOLKIT (existing clone)"; else echo "  clone    $REPO${REV:+ @ $REV} -> $TOOLKIT"; fi
echo "  install  ai-toolkit requirements into $VENV, torch family frozen to the versions above"
echo "  never    changes $SRC, runs sudo/apt, or downloads models"

if [ $ASSUME_YES -eq 0 ]; then
  if { exec 3</dev/tty; } 2>/dev/null; then
    printf 'Go ahead? [y/N] '
    read -r answer <&3 || answer=''
  else
    answer=''
  fi
  [[ $answer =~ ^[Yy] ]] || { echo "Nothing done."; exit 1; }
fi

if [ ! -d "$VENV" ]; then
  echo "==> copying the venv"
  cp -a "$SRC" "$VENV"
  # the copy's scripts (pip, activate) still name the old folder
  grep -rlI -- "$SRC" "$VENV/bin" 2>/dev/null | xargs -r sed -i "s|$SRC|$VENV|g"
fi
PY="$VENV/bin/python"
[ "$(torch_line "$PY")" = "$have" ] || die "torch in the copy differs from the original; delete $VENV and re-run"

CONS="$VENV/torch-constraints.txt"
"$PY" - >"$CONS" <<'PYEOF'
import importlib.metadata as m
for n in ("torch", "torchvision", "torchaudio", "triton", "pytorch-triton-rocm"):
    try:
        print(f"{n}=={m.version(n)}")
    except m.PackageNotFoundError:
        pass
PYEOF
echo "==> constraints ($CONS):"; sed 's/^/    /' "$CONS"

if [ ! -d "$TOOLKIT/.git" ]; then
  echo "==> cloning ai-toolkit"
  git clone "$REPO" "$TOOLKIT"
fi
[ -n "$REV" ] && git -C "$TOOLKIT" checkout -q "$REV"
echo "==> ai-toolkit at $(git -C "$TOOLKIT" rev-parse HEAD)"

echo "==> installing requirements (this can take a while)"
"$PY" -m pip install -c "$CONS" -r "$TOOLKIT/requirements.txt"

now=$(torch_line "$PY")
echo "==> torch after install: $now"
[ "$now" = "$have" ] || die "torch changed: $have -> $now. Delete $VENV and report this."
echo
echo "Done. Next: stop comfyui (sudo systemctl stop comfyui), then run ai-toolkit from $VENV."
echo "Record this commit with the results: $(git -C "$TOOLKIT" rev-parse HEAD)"
