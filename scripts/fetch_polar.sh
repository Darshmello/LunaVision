#!/usr/bin/env bash
# Downloads ONE scene of the NASA POLAR stereo dataset (~930 MB zip, ~1.2 GB unpacked).
# Source: https://ti.arc.nasa.gov/dataset/IRG_PolarDB/  (cite: Wong et al., NASA Ames, 2017)
set -euo pipefail
DEST="${1:-data/polar}"
mkdir -p "$DEST"
URL="https://ti.arc.nasa.gov/dataset/IRG_PolarDB/PolarDB_download/Terrain11_FreshCrater.zip"
curl -L --fail -o "$DEST/Terrain11_FreshCrater.zip" "$URL"
# only what run_polar.py needs: calibration, position-A images, position-A LIDAR truth
unzip -o -q "$DEST/Terrain11_FreshCrater.zip" \
  'Terrain11_FreshCrater/stereo.calibration' \
  'Terrain11_FreshCrater/PosA_1500_Loff/*' \
  'Terrain11_FreshCrater/GroundTruth_ascii/PosA.xyz' -d "$DEST"
echo "Done: $DEST/Terrain11_FreshCrater"
