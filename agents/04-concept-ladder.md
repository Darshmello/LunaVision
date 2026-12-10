# Concept ladder

> The 9 learning steps, from pinhole camera to uncertainty. Part of the agent guide. The entry point is [AGENTS.md](../AGENTS.md).

## 8. The concept ladder

Climb in order. Each rung builds on the one before. Only go one rung deeper than the current task needs. Each rung: **picture → why it matters here → where it is in the code → do it yourself → quiz seeds**.

```
 9. Uncertainty      how sure are we? (variance, blind ≠ safe, calibrated risk)
 8. Planning         pick a path through the costs (A*)
 7. Costmap          turn hazards into "how bad is it to stand here"
 6. Occupancy        known / hazard / UNKNOWN (the 3rd state is the whole project)
 5. Height grid      bin the cloud into a 2.5D elevation map
 4. Point cloud      every pixel with depth becomes an (x, y, z) point
 3. Depth            Z = f·B/d
 2. Disparity        how far a point shifts between left and right images
 1. Pinhole camera   3D world → 2D pixels
```

### Rung 1: Pinhole camera
- **Picture:** a box with a tiny hole. A 3D point `(X, Y, Z)` lands on the image at `u = f·X/Z + cx`, `v = f·Y/Z + cy`.
- **Why here:** every pixel is a ray. Depth is the one thing a single image throws away. That's the whole reason we need stereo.
- **Code:** `real/polar.py` `StereoCalib` (`K1`, `K2` hold `f`, `cx`, `cy`).
- **Do it:** project 3 hand-made 3D points with numpy and plot them. Move one point farther away and watch it slide toward the center.
- **Quiz seeds:** predict where a point at twice the distance lands. Explain what `f` means physically.

### Rung 2: Disparity
- **Picture:** two pinhole cameras side by side, `B` apart. The same rock appears at `u_L` in the left image and `u_R` in the right. `d = u_L − u_R`.
- **Why here:** disparity needs *texture* to match. Black shadow has little texture, so matching fails. That's the start of the shadow problem.
- **Code:** `real/polar.py` `run_stereo` (OpenCV `StereoSGBM`), and `to8` (why gamma-compressing 12-bit images rescues shadow texture).
- **Do it:** find one rock by hand in a POLAR left and right image and measure `d` in pixels.
- **Quiz seeds:** predict: near or far objects have bigger disparity? Explain why a perfectly black region gives no disparity.

### Rung 3: Depth, `Z = f·B/d`  🔴
- **Picture:** similar triangles. `Z / B = f / d`.
- **Why here:** turns pixel shifts into meters. And since `dZ ≈ Z²/(f·B) · dd`, depth error grows with distance squared. That's why `SensorConfig.stereo_sigma_k` models `sigma = k·r²`.
- **Code:** `config.py` `SensorConfig`, `sim/sensors.py` `StereoDepth`, `real/polar.py` disparity range (`f*B/6.0`, `f*B/2.2`).
- **Do it (🔴):** derive the formula on paper, then write `depth_from_disparity(d, f, B)` and plot error vs. range for 0.5 px of disparity noise.
- **Quiz seeds:** predict the depth error at 16 m vs. 8 m. Explain why a far crater rim is hard to see.

### Rung 4: Point cloud
- **Picture:** every valid pixel + its depth → a 3D dot. Millions of dots.
- **Why here:** a cloud is in the camera's frame. To compare against the LIDAR truth we move it into a shared frame (`cam_to_lidar`, `GroundFrame`).
- **Code:** `real/polar.py` `reprojectImageTo3D`, `StereoCalib.cam_to_lidar`, `GroundFrame.fit`.
- **Do it:** plot a POLAR stereo cloud from the side and spot the crater.
- **Quiz seeds:** predict where holes in the cloud will be. Explain what a coordinate frame is.

### Rung 5: Height grid (2.5D map)  🟡
- **Picture:** lay a chessboard over the ground, drop each point into its square, keep the average height. `NaN` = no points landed there.
- **Why here:** planners want "how high is the ground at (x, y)?", not a million dots. `NaN` is honest: "I don't know".
- **Code:** `types.py` `GridSpec`, `real/polar.py` `grid_points`, `negative_obstacle.py` `WorldModel` (fuses many frames with inverse-variance weighting).
- **Do it:** bin a cloud into 5 cm cells yourself and compare with `grid_points`.
- **Quiz seeds:** predict what happens to `NaN` cells if the cell size doubles. Explain why we average many frames.

### Rung 6: Occupancy: known / hazard / UNKNOWN  🔴 (the heart of LunaVision)
- **Picture:** three colors, not two. Green = known safe, red = known hazard, **grey = unknown**. Most maps forget grey and paint it green.
- **Why here:** a negative obstacle (crater) hides its own wall, and shadow hides the rest. Unknown ≠ safe. **Dark + no trusted depth = BLIND.**
- **Code:** `NegativeObstacleEstimator.estimate`: `known`, `shadow_blind`, `occluded`, `blind_edge`, `geom_hazard`. Compare with `BaselineEstimator` (no unknown state at all).
- **Do it (🔴):** rewrite the 4 lines that compute `known` and `shadow_blind`. Then flip `trust_dark_depth` and predict what happens to POLAR misses and false alarms.
- **Quiz seeds:** predict what the baseline does at a dark crater. Explain occluded vs. shadow-blind.

### Rung 7: Costmap  🔴 margin math
- **Picture:** a heat map. Lethal cells = wall. Around each hazard, a hard floor ring (never cross) and a soft band (costs more, crossable if needed).
- **Why here:** "respond in proportion". A 1.5 m pit and a 16 m crater shouldn't get the same margin.
- **Code:** `planning/tiers.py` `classify`, `build_regions`, `ClearanceBudget`; `planning/planner.py` `hard_floor_m`, `build_costmap`.
- **Formula:** `required = footprint + tier_margin + shadow_margin·ambiguity + speed·latency_p95`.
- **Do it (🔴):** compute one region's budget by hand from `config.py`, then check against `explain()` output.
- **Quiz seeds:** predict how the path changes if `shadow_margin_m` goes 1.5 → 3.0. Explain hard floor vs. soft band.

### Rung 8: Planning  🟡
- **Picture:** water flowing downhill on the cost map, finding the cheapest route. A* = Dijkstra + a "which way is the goal" hint.
- **Why here:** the planner is where safety becomes behaviour. `explain()` writes down *why* it detoured, which is the demo's second panel.
- **Code:** `planner.py` `astar`, `plan`, `explain`; `runner.py` closed loop (sense → map → plan → drive → watchdog).
- **Do it:** hand-run A* on a 5×5 grid on paper. Optional: rewrite `astar` from scratch.
- **Quiz seeds:** predict what A* does if the goal is fully walled in by lethal cells. Explain why we replan every tick.

### Rung 9: Uncertainty  🟡/🔴
- **Picture:** every number gets error bars. Variance shrinks as you look more. Blind regions have *infinite* variance.
- **Why here:** the honest answer to "how safe is this path?" is a probability, not a yes/no. The latency watchdog is uncertainty in time (a stale map).
- **Code:** `WorldModel.var`, `sigma_trusted_m`, `LatencyConfig.max_frame_age_s`, the POLAR `trust_dark_depth` trade-off.
- **Do it:** plot fused variance over time as the rover approaches a crater.
- **Quiz seeds:** predict what happens to variance after 4 views vs. 1. Explain why "confident and wrong" (mono depth in shadow) is worse than "unsure".
- **Later reading:** Kendall & Gal 2017 (aleatoric vs. epistemic uncertainty), Heckman 2007 (occlusion labeling).
