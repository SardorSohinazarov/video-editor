#!/bin/bash
cd "C:/Users/Sardor/Desktop/video-editor/gfpgan_weights"

declare -A files=(
  ["GFPGANv1.4.pth"]="https://huggingface.co/leonelhs/gfpgan/resolve/main/GFPGANv1.4.pth"
  ["detection_Resnet50_Final.pth"]="https://huggingface.co/leonelhs/facexlib/resolve/main/detection_Resnet50_Final.pth"
  ["parsing_parsenet.pth"]="https://huggingface.co/leonelhs/facexlib/resolve/main/parsing_parsenet.pth"
)
declare -A sizes=(
  ["GFPGANv1.4.pth"]=348632874
  ["detection_Resnet50_Final.pth"]=109497761
  ["parsing_parsenet.pth"]=85331193
)

for name in "GFPGANv1.4.pth" "detection_Resnet50_Final.pth" "parsing_parsenet.pth"; do
  url="${files[$name]}"
  target="${sizes[$name]}"
  echo "=== Downloading $name (target ~$target bytes) ==="
  while true; do
    cur=0
    if [ -f "$name" ]; then cur=$(stat -c%s "$name"); fi
    if [ "$cur" -ge $((target - 1000)) ]; then
      echo "$name: DONE ($cur bytes)"
      break
    fi
    curl.exe -L -C - --max-time 300 -o "$name" "$url" || true
    sleep 2
  done
done
echo "ALL GFPGAN WEIGHTS DOWNLOADED"
