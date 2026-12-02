# Heavy-load profile: traffic 4x, pedestrians 3x

Build 1250, real world, 1920x1080 window, vsync off, muted, Intel Iris Xe, i9-13900H on AC power, Balanced plan. Traffic 4x (the menu stops at 3x) and pedestrians 3x, set in memory only; settings.json unchanged. One run per spot and view, 1800 warm-up frames, 1500 measured, --gpu. The autopilot drives away from the start spot during warm-up. Baseline: the earlier 1x runs with the same frames. In real play the game thins traffic to as low as 60% when it is slow; these test runs do not. No function-level profile was taken at this load (one run per spot and view). Single runs, so expect some run-to-run variation. n/a = invalid GPU timer reading.

Spots: s1 = 0,0; s2 = -12,250; s3 = 1036,-154 (Goce Delchev / Krste Misirkov); s4 = -1819,-1080 (8 Septemvri / Ilinden); s5 = 1977,1047 (Jane Sandanski / K. J. Pitu)

## Findings

- Traffic and pedestrians do cause the slowdown: top view goes from 22-26 ms to 32-42 ms and chase view from 26-29 ms to 43-53 ms at the same spots. No run reaches 60 fps (16.7 ms); the best is 31 fps.
- The largest growth in CPU time is actors.Peds.update: about 2.5 ms at 1x and 8-10 ms at 3x pedestrians, more than three times as much.
- The rise in the 'render' row in top view is mostly time moving from render/fx.draw (together 7.1 ms to 8.4 ms). Both are probably waiting on the graphics driver, so do not read it as new render code cost.
- Transit.update roughly doubles. Vehicle and pedestrian drawing and far-away shadows (_shadow_batch) grow strongly in chase view.
- GPU: in chase view the Intel Iris Xe alone takes up to 28 ms per frame, which is over the 16.7 ms budget before any CPU work.
- The game runs on the Intel chip, not the RTX 4070. A 1x test on the RTX was slower overall, so changing the GPU alone is not a proven fix.

## Results

| run | mean ms | p95 | worst | fps | fps at 1x | GPU scene ms | cars (end / target) | peds (end / target) | draw calls |
|---|---|---|---|---|---|---|---|---|---|
| s1 top | 32.35 | 39.49 | 52.4 | 30.9 | 45.3 | 12.5 | 547 / 611 | 511 / 478 | 149 |
| s1 chase | 52.22 | 75.35 | 137.41 | 19.1 | 33.9 | 26.8 | 523 / 611 | 505 / 478 | 987 |
| s2 top | 34.53 | 42.61 | 73.46 | 29.0 | 44.6 | 14.5 | 469 / 611 | 506 / 478 | 141 |
| s2 chase | 52.83 | 76.7 | 131.04 | 18.9 | 35.8 | 15.1 | 485 / 611 | 503 / 478 | 1143 |
| s3 top | 34.38 | 44.33 | 54.74 | 29.1 | 40.7 | 13.5 | 435 / 611 | 486 / 478 | 127 |
| s3 chase | 48.82 | 78.72 | 161.94 | 20.5 | 37.1 | 16.6 | 438 / 611 | 488 / 478 | 1108 |
| s4 top | 41.85 | 51.55 | 72.64 | 23.9 | 38.7 | 16.7 | 402 / 611 | 512 / 478 | 145 |
| s4 chase | 43.48 | 65.02 | 94.24 | 23.0 | 38.6 | 21.0 | 389 / 611 | 492 / 478 | 976 |
| s5 top | 34.06 | 41.4 | 54.31 | 29.4 | 41.7 | n/a | 596 / 611 | 510 / 478 | 96 |
| s5 chase | 50.64 | 66.17 | 95.26 | 19.7 | 37.6 | 27.9 | 611 / 611 | 521 / 478 | 981 |

## What grew, top view (average of 5 spots, mean frame 23.8 ms to 35.4 ms)

| CPU item (own time) | 1x ms | 4x/3x ms | added ms |
|---|---|---|---|
| sim/actors.Peds.update | 2.73 | 8.26 | +5.54 |
| render | 2.55 | 7.88 | +5.33 |
| render/render._actors/render._draw_vehicle_models | 1.72 | 2.70 | +0.98 |
| sim/transit.Transit.update | 1.28 | 2.69 | +1.41 |
| sim | 1.79 | 2.27 | +0.49 |
| render/render._decals | 1.98 | 1.99 | +0.02 |
| hud | 1.02 | 1.34 | +0.31 |
| sim/trafficproc.step | 0.73 | 0.81 | +0.08 |
| sim/actors._traffic_crashes | 0.25 | 0.73 | +0.48 |
| render/render._actors | 0.41 | 0.60 | +0.19 |
| labels | 0.54 | 0.58 | +0.04 |
| render/fx.draw | 4.52 | 0.56 | -3.96 |

## What grew, chase view (average of 5 spots, mean frame 27.4 ms to 49.6 ms)

| CPU item (own time) | 1x ms | 4x/3x ms | added ms |
|---|---|---|---|
| sim/actors.Peds.update | 2.50 | 8.50 | +6.00 |
| render | 4.37 | 4.97 | +0.60 |
| render/render._actors | 0.95 | 4.72 | +3.77 |
| farprep | 2.91 | 4.08 | +1.17 |
| render/render._actors/render._shadow_batch | 1.03 | 3.10 | +2.07 |
| sim/transit.Transit.update | 1.43 | 2.92 | +1.49 |
| sim | 1.95 | 2.66 | +0.71 |
| render/render._decals | 1.84 | 2.31 | +0.47 |
| render/render._actors/render._draw_ped_models | 0.51 | 1.76 | +1.25 |
| render/render._actors/render._draw_vehicle_models | 0.80 | 1.73 | +0.92 |
| hud | 1.19 | 1.56 | +0.37 |
| night/night.draw | 0.86 | 1.08 | +0.22 |

## Top cost items per run

| run | top cost items, own ms per frame |
|---|---|
| s1 top | actors.Peds.update 7.8, render._draw_vehicle_models 5.0, render 4.2, transit.Transit.update 2.8, sim 2.3, hud 1.3 |
| s1 chase | actors.Peds.update 8.6, render._actors 6.5, render 6.0, render._shadow_batch 3.6, transit.Transit.update 3.3, farprep 3.2 |
| s2 top | render 8.5, actors.Peds.update 7.7, render._draw_vehicle_models 2.8, transit.Transit.update 2.3, sim 2.2, render._decals 1.6 |
| s2 chase | actors.Peds.update 8.8, farprep 6.0, render 5.2, render._actors 4.6, render._shadow_batch 3.2, transit.Transit.update 3.0 |
| s3 top | render 10.6, actors.Peds.update 7.6, render._decals 2.8, transit.Transit.update 2.5, sim 1.9, hud 1.3 |
| s3 chase | actors.Peds.update 7.8, render._actors 5.6, farprep 5.1, render 4.3, render._decals 3.1, render._shadow_batch 3.0 |
| s4 top | actors.Peds.update 10.0, render 7.4, render._draw_vehicle_models 5.4, transit.Transit.update 3.1, render._decals 2.7, sim 2.5 |
| s4 chase | actors.Peds.update 9.0, render 4.3, farprep 3.4, render._actors 2.8, transit.Transit.update 2.7, sim 2.6 |
| s5 top | render 8.6, actors.Peds.update 8.1, transit.Transit.update 2.7, sim 2.4, render._decals 2.3, hud 1.4 |
| s5 chase | actors.Peds.update 8.4, render 5.0, render._actors 4.0, render._shadow_batch 3.8, render._decals 3.6, sim 3.1 |

## Per-frame parts

| run | per-frame parts, inclusive ms (1 ms and over) |
|---|---|
| s1 top | sim 15.77, render 11.92, actors.Peds.update 7.85, render._actors 6.3, render._draw_vehicle_models 5.62, transit.Transit.update 2.77, hud 1.35 |
| s1 chase | render 23.02, sim 18.15, render._actors 14.89, actors.Peds.update 8.58, render._shadow_batch 3.65, transit.Transit.update 3.3, farprep 3.24, night 3.24, night.draw 3.23, render._draw_vehicle_models 2.57, render._draw_ped_models 2.15, night._glow 1.82, hud 1.67, signals.draw 1.22, actors._traffic_crashes 1.03 |
| s2 top | sim 15.1, render 15.09, actors.Peds.update 7.75, render._actors 3.98, render._draw_vehicle_models 3.15, transit.Transit.update 2.32, render._decals 1.6, hud 1.08 |
| s2 chase | render 21.57, sim 17.91, render._actors 12.47, actors.Peds.update 8.77, farprep 6.01, render._shadow_batch 3.26, transit.Transit.update 3.03, night 2.84, night.draw 2.83, render._draw_ped_models 2.34, render._decals 2.26, render._draw_vehicle_models 2.25, night._glow 1.6, hud 1.53, trafficproc.step 1.2, signals.draw 1.07 |
| s3 top | render 15.33, sim 14.63, actors.Peds.update 7.63, render._decals 2.79, transit.Transit.update 2.54, render._actors 1.42, hud 1.32 |
| s3 chase | render 22.05, sim 15.72, render._actors 13.5, actors.Peds.update 7.77, farprep 5.14, render._decals 3.14, render._shadow_batch 3.04, transit.Transit.update 2.68, render._draw_ped_models 2.6, render._draw_vehicle_models 2.25, night 1.71, night.draw 1.7, hud 1.51 |
| s4 top | sim 18.71, render 18.31, actors.Peds.update 10.06, render._actors 6.8, render._draw_vehicle_models 5.98, transit.Transit.update 3.13, render._decals 2.66, hud 1.52, fx.draw 1.13 |
| s4 chase | sim 17.51, render 16.96, render._actors 9.62, actors.Peds.update 9.01, farprep 3.37, transit.Transit.update 2.66, render._draw_vehicle_models 2.57, render._draw_ped_models 2.45, render._decals 2.07, render._shadow_batch 1.8, hud 1.54, render._proj_shadow 1.44, night 1.42, night.draw 1.41 |
| s5 top | sim 16.02, render 12.94, actors.Peds.update 8.07, transit.Transit.update 2.7, render._decals 2.33, hud 1.44, render._actors 1.05 |
| s5 chase | render 23.08, sim 18.28, render._actors 12.39, actors.Peds.update 8.43, render._shadow_batch 3.81, render._decals 3.63, transit.Transit.update 2.94, render._draw_vehicle_models 2.72, farprep 2.69, render._draw_ped_models 1.9, hud 1.6, fx.draw 1.38, night 1.32, night.draw 1.31, trafficproc.step 1.2, fx.Particles.update 1.15, actors._traffic_crashes 1.02 |

## Suggested improvements (not yet measured)

1. Pedestrians: find the per-pedestrian work in Peds.update (neighbour checks, ground height) and update distant ones less often.
2. world.ground_y / _road_surface_height: called millions of times per capture at 1x; cache or batch the lookups.
3. Transit.update: replace the repeated neighbour searches with one shared spatial grid per frame.
4. Chase view: cheaper far shadows, fewer draw calls for vehicles and pedestrians, and remove the farprep spikes.
5. GPU in chase view: lower scene cost (shadows, far view, resolution scale) or solve the slow RTX path.
