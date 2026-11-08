#!/bin/bash
# LivePortrait (odam) modellarini HuggingFace'dan uzilsa ham davom ettirib yuklaydi
cd "$(dirname "$0")/liveportrait" || exit 1
BASE="https://huggingface.co/KwaiVGI/LivePortrait/resolve/main"
files=(
  "liveportrait/retargeting_models/stitching_retargeting_module.pth"
  "liveportrait/base_models/appearance_feature_extractor.pth"
  "insightface/models/buffalo_l/2d106det.onnx"
  "insightface/models/buffalo_l/det_10g.onnx"
  "liveportrait/base_models/motion_extractor.pth"
  "liveportrait/landmark.onnx"
  "liveportrait/base_models/warping_module.pth"
  "liveportrait/base_models/spade_generator.pth"
)
for f in "${files[@]}"; do
  out="pretrained_weights/$f"
  mkdir -p "$(dirname "$out")"
  size=$(curl.exe -sIL --max-time 30 "$BASE/$f" | grep -i '^x-linked-size' | tr -dc '0-9')
  while [ "$(stat -c%s "$out" 2>/dev/null || echo 0)" -lt "${size:-1}" ]; do
    curl.exe -sS -L -C - --max-time 300 -o "$out" "$BASE/$f" || sleep 2
  done
  echo "$f DONE"
done
echo "ALL LIVEPORTRAIT WEIGHTS DONE"
