# `real/`: the NASA POLAR real-data test

> Real stereo images from a NASA lab, run through the **unchanged** v1 pipeline and scored against a laser scan. It's a lab analog, not the Moon.

![real data flow](../../../docs/real_data_flow.png)

## What POLAR is

[POLAR](https://ti.arc.nasa.gov/dataset/IRG_PolarDB/) (Wong et al., NASA Ames, 2017) is a 4 m × 4 m sandbox of regolith simulant, lit by a lamp at 8° elevation to mimic the lunar poles, photographed with a real stereo pair (cameras 30 cm apart). A LIDAR scan gives true height to about 2 mm. We use **terrain 11 (a fresh crater), camera position A, lights off, 4 sun directions.**

## The pipeline in [`polar.py`](polar.py)

```mermaid
flowchart LR
  I["load_pair()<br/>12-bit left + right images"] --> S["run_stereo()<br/>gamma-compress, OpenCV StereoSGBM<br/>disparity → 3D points"]
  C["StereoCalib.load()<br/>focal length, baseline"] --> S
  S --> G["GroundFrame.fit()<br/>fit the floor from OUR points"]
  G --> Q["grid_points()<br/>bin into 2 cm cells"]
  Q --> V["v1 estimator + tiers<br/>(unchanged)"]
  T["load_ground_truth()<br/>LIDAR .xyz"] -. scoring only .-> SC["scripts/run_polar.py<br/>missed drops, false alarms"]
  V --> SC
```

| Step | Why |
|---|---|
| `to8` gamma compression | the cameras are 12-bit. Squashing straight to 8-bit crushes shadows to 0; gamma keeps shadow texture so stereo can still match there |
| `Z = f·B/d` | turns pixel shift (disparity `d`) into distance. Error grows with `Z²`, so far things are fuzzy |
| Ground plane from our own points | perception never reads the ground truth. Only the scorer does |

## Results (full table: [`docs/polar_results.md`](../../../docs/polar_results.md))

| sun | basic map missed | v1 missed | v1 false alarms |
|---|---|---|---|
| 30 | 34% | 4% | 53% |
| 180 (into the camera) | 75% | 16% | 84% |
| 270 | 61% | 6% | 65% |
| 350 | 41% | 1% | 59% |

"Missed" = truly hazardous drop cells the map called safe.

1. **The blind-shadow rule holds**: 5-40× fewer missed drops than the basic map.
2. **v1 is too scared**: 97-100% of the sandbox is no-go.
3. **The sim was wrong about shadows**: real stereo found depth in 37-58% of shadowed ground at ~7 mm error.

## Run it

```bash
pip install -e ".[real]"          # adds opencv-python-headless + pandas
bash scripts/fetch_polar.sh       # ~930 MB zip into data/polar/ (git-ignored)
python scripts/run_polar.py       # -> outputs/polar_report.md, outputs/polar_overlay_v1*.png
```

## Assumptions (labelled in code)

- Rover scaled 1:8 to fit the lab (body radius 12.5 cm).
- "Dark" is one brightness threshold (Otsu's method) on one 256 ms exposure.
- The lamp direction is fitted from the laser scan's shadows `[CALIBRATION]`, standing in for knowing the sun's position.
- Stereo noise is assumed to be 0.5 px of disparity `[ASSUMPTION]`.
