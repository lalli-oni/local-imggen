#!/usr/bin/env bash
# Build the Qwen run 2 dataset (#134): a copy of lora-dataset with four captions corrected, plus a folder of images
# that count extra. The original folder and its captions (used by the klein runs) are only read.
# Safe to run again: it rebuilds its own two folders. Usage: qwen21-v2-dataset.sh [PROJECT_DIR]
set -euo pipefail

project="${1:-/mnt/c/Users/lalli/Pictures/imagegen/projects/tulu}"
src="$project/lora-dataset"
main="$project/lora-dataset-qwen-v2"
extra="$project/lora-dataset-qwen-v2-repeat"

# file | words in the caption now | words that match the picture
fixes=(
  "02|waving one hand|waving one open hand with the fingers spread"
  "08|sitting on the floor with legs out in front|sitting on the floor with legs out in front and hands resting on its feet"
  "14|calm face|scowling"
  "26|calm face looking to the side|scowling and looking to the side"
)

[ "$(find "$src" -maxdepth 1 -name '[0-9][0-9].png' | wc -l)" = 27 ] || { echo "Expected 27 images in $src. Nothing was changed." >&2; exit 1; }
for fix in "${fixes[@]}"; do
  IFS='|' read -r n old _ <<<"$fix"
  grep -qF -- "$old" "$src/$n.txt" || { echo "$src/$n.txt does not say \"$old\". Nothing was changed." >&2; exit 1; }
done

mkdir -p "$main" "$extra"
for d in "$main" "$extra"; do rm -rf "$d/_t_e_cache" "$d/_latent_cache"; done  # cached from older captions and images
cp "$src"/[0-9][0-9].png "$src"/[0-9][0-9].txt "$main/"
for fix in "${fixes[@]}"; do
  IFS='|' read -r n old new <<<"$fix"
  caption="$(cat "$src/$n.txt")"
  printf '%s\n' "${caption/"$old"/"$new"}" > "$main/$n.txt"
done
for n in 02 11 23 26 27; do  # the only wave, and the back views (as in the earlier runs)
  cp "$main/$n.png" "$main/$n.txt" "$extra/"
done

for fix in "${fixes[@]}"; do echo "${fix%%|*}: $(cat "$main/${fix%%|*}.txt")"; done
echo "Ready: $(find "$main" -name '*.png' | wc -l) images, $(find "$extra" -name '*.png' | wc -l) of them counted extra."
