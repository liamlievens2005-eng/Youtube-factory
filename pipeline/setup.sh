#!/bin/bash
# One-time setup in a fresh workspace (about 1 minute).
set -e
if ! command -v blender >/dev/null || ! command -v xvfb-run >/dev/null; then
  (apt-get install -y -q blender xvfb libgl1-mesa-dri libglx-mesa0 ffmpeg >/tmp/apt.log 2>&1) || \
  (apt-get update -q >/dev/null 2>&1 && apt-get install -y -q blender xvfb libgl1-mesa-dri libglx-mesa0 ffmpeg >/tmp/apt.log 2>&1)
fi
python3 -c "import PIL" 2>/dev/null || pip install -q pillow --break-system-packages
blender --version | head -1
echo SETUP_OK
