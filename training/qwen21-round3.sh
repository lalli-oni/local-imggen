#!/usr/bin/env bash
# Round 3 of the Qwen tulu LoRA (#134): trains qwen21-v3 (1024 px), then qwen21-v4 (half the learning rate), and copies
# each run's samples to <output_dir>/lora-runs/. A run that fails does not stop the next one.
# Usage: qwen21-round3.sh   (stop comfyui first; it holds the GPU and the RAM)
set -uo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
toolkit="${AI_TOOLKIT:-$HOME/ai-toolkit}"
python="${TRAIN_PYTHON:-$HOME/venvs/lora-train/bin/python}"
runs="${LORA_RUNS:-$HOME/lora-runs}"
pictures="${IMAGEGEN_PICTURES:-/mnt/c/Users/lalli/Pictures/imagegen}"
export MODELS_PATH="${MODELS_PATH:-$HOME/comfyui/models}" PYTORCH_ALLOC_CONF=expandable_segments:True

if [ "$(systemctl is-active comfyui 2>/dev/null)" = active ]; then
  echo "comfyui is running. Stop it first: sudo systemctl stop comfyui" >&2; exit 1
fi
if ! [ -f "$pictures/projects/tulu/lora-dataset-qwen-v2/27.txt" ]; then
  echo "The round 2 dataset is missing. Build it first: $here/qwen21-v2-dataset.sh" >&2; exit 1
fi
cd "$toolkit" || exit 1

results=()
stopped=; trap 'stopped=1' INT  # ai-toolkit exits 0 on Ctrl-C, so its exit code can't tell
for v in v3 v4; do
  echo "=== qwen21-$v starts $(date '+%F %H:%M')"
  start=$SECONDS
  "$python" "$here/run-low-ram.py" "$here/configs/qwen21-$v.yaml" 2>&1 | tee -ai "$runs/qwen21-$v.log"
  code=${PIPESTATUS[0]}
  [ -n "$stopped" ] || [ "$code" = 130 ] && { echo "Stopped by Ctrl-C."; exit 130; }
  out="$pictures/lora-runs/qwen21-$v"
  mkdir -p "$out"
  count=0
  for f in "$runs/tulu_qwen21_$v/samples"/*.jpg; do  # <time>__<step>_<prompt>.jpg -> s<step>_p<prompt>.jpg
    [ -f "$f" ] || continue
    name="$(basename "$f" .jpg)"; name="${name#*__}"
    cp "$f" "$out/s$((10#${name%_*}))_p${name##*_}.jpg" && count=$((count + 1))
  done
  status=finished; [ "$code" = 0 ] || status="FAILED (exit $code), see $runs/qwen21-$v.log"
  results+=("qwen21-$v: $status, $(((SECONDS - start) / 60)) min, $count samples in $out")
done
echo; echo "=== Round 3"
printf '%s\n' "${results[@]}"
