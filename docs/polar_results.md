# LunaVision on real NASA POLAR data (terrain 11, fresh crater, position A, rover lights off)

Exposure 256 ms, rover scaled 1:8 (body radius 0.125 m). Scored against LIDAR ground truth on a 2 cm grid. 'Missed' = truly hazardous drop cells the map marked as safe.

| policy | sun | dark | stereo depth found (all / in dark) | depth error (lit / dark) | basic map missed drops | LunaVision missed drops | LunaVision false alarm | marked blind | no-go area | crater tier | crater depth est / true |
|---|---|---|---|---|---|---|---|---|---|---|---|
| v1 as-is | Sun_30 | 24% | 68% / 48% | 7 / 8 mm | 34% | 4% | 53% | 24% | 100% | NO_GO | 0.59 / 0.29 m |
| v1 as-is | Sun_180 | 60% | 49% / 44% | 8 / 8 mm | 75% | 16% | 84% | 60% | 100% | NO_GO | 0.64 / 0.30 m |
| v1 as-is | Sun_270 | 50% | 68% / 58% | 6 / 7 mm | 61% | 6% | 65% | 50% | 100% | NO_GO | 0.52 / 0.31 m |
| v1 as-is | Sun_350 | 29% | 62% / 37% | 7 / 7 mm | 41% | 1% | 59% | 29% | 100% | NO_GO | 0.49 / 0.29 m |
| v1.1 trust dark depth | Sun_30 | 24% | 68% / 48% | 7 / 8 mm | 34% | 0% | 46% | 15% | 99% | NO_GO | 0.48 / 0.29 m |
| v1.1 trust dark depth | Sun_180 | 60% | 49% / 44% | 8 / 8 mm | 75% | 12% | 63% | 37% | 100% | NO_GO | 0.77 / 0.30 m |
| v1.1 trust dark depth | Sun_270 | 50% | 68% / 58% | 6 / 7 mm | 61% | 17% | 41% | 26% | 98% | NO_GO | 0.51 / 0.31 m |
| v1.1 trust dark depth | Sun_350 | 29% | 62% / 37% | 7 / 7 mm | 41% | 1% | 51% | 21% | 99% | NO_GO | 0.50 / 0.29 m |
