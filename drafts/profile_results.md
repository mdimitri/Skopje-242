# Profile results, build 1250, real world, 1920x1080 window

Intel Iris Xe (how the game launches today) unless marked rtx. i9-13900H, AC power, Balanced plan.
Default traffic and pedestrians (level 3 = 1.0x, forced in memory; settings.json has 6 and 5 and was not changed).
1800 warm-up frames (40 s or more of play), 1500 measured, vsync off, muted, --gpu. The autopilot drives away from the start spot during warm-up.
The RTX runs use SHIM_MCCOMPAT=0x800000001 for that process only.

Spots: s1 = 0,0; s2 = -12,250; s3 = 1036,-154 (Goce Delchev / Krste Misirkov); s4 = -1819,-1080 (8 Septemvri / Ilinden); s5 = 1977,1047 (Jane Sandanski / K. J. Pitu)

| run | mean ms | median | p95 | worst | fps | GPU scene ms | draw calls | 3 biggest CPU spans (own ms/frame) |
|---|---|---|---|---|---|---|---|---|
| s1_top | 22.08 | 21.59 | 30.56 | 43.84 | 45.3 | 11.6 | 117 | fx.draw 5.7, actors.Peds.update 2.4, render._draw_vehicle_models 2.1 |
| s1_chase | 29.48 | 28.09 | 42.64 | 76.51 | 33.9 | 13.2 | 819 | render 5.2, farprep 3.7, actors.Peds.update 2.5 |
| s2_top | 22.4 | 21.82 | 29.24 | 35.91 | 44.6 | 10.6 | 140 | fx.draw 5.6, actors.Peds.update 2.7, render._draw_vehicle_models 2.0 |
| s2_chase | 27.92 | 26.37 | 41.61 | 65.93 | 35.8 | 12.5 | 859 | render 4.1, farprep 3.9, actors.Peds.update 2.5 |
| s3_top | 24.59 | 24.01 | 33.45 | 39.16 | 40.7 | 12.3 | 120 | render._draw_vehicle_models 4.2, fx.draw 4.0, render._decals 2.9 |
| s3_chase | 26.94 | 25.3 | 38.8 | 62.54 | 37.1 | 12.0 | 781 | render 3.7, farprep 3.4, render._decals 3.0 |
| s4_top | 25.83 | 25.01 | 34.21 | 51.55 | 38.7 | 11.3 | 133 | render 7.6, actors.Peds.update 3.6, render._decals 2.3 |
| s4_chase | 25.93 | 24.8 | 33.72 | 70.03 | 38.6 | 14.4 | 640 | render 4.2, actors.Peds.update 2.7, sim 2.1 |
| s5_top | 23.97 | 23.75 | 32.18 | 38.05 | 41.7 | 11.7 | 94 | fx.draw 5.7, render 2.8, actors.Peds.update 2.5 |
| s5_chase | 26.57 | 25.75 | 34.92 | 70.31 | 37.6 | 15.1 | 629 | render 4.6, render._decals 2.7, actors.Peds.update 2.6 |
| s1_top_rtxm | 25.26 | 24.65 | 32.6 | 57.1 | 39.6 | 3.9 | 117 | actors.Peds.update 4.2, sim 3.1, transit.Transit.update 2.2 |
| s1_chase_rtxm | 44.62 | 37.29 | 80.46 | 195.1 | 22.4 | 14.3 | 778 | farprep 7.0, render 6.6, render._actors 6.4 |

## Detail per run

### s1_top
JSON: logs/perf_s1_top.json. Cores busy 0.66. Population {'cars': [143, 152], 'car_target': [147, 152], 'pedestrians': [179, 196], 'pedestrian_target': [152, 159]}. Errors none. Hitches 0.
CPU own ms/frame: render/fx.draw 5.73, sim/actors.Peds.update 2.42, render/render._actors/render._draw_vehicle_models 2.06, sim 1.84, sim/transit.Transit.update 1.24, hud 0.97, render 0.73, render/render._decals 0.71
GPU ms/frame: scene 11.58, overlays 0.53, composite 0.41
Per-frame parts, inclusive ms: render 10.5, sim 7.49, fx.draw 5.74, render._actors 2.87, render._draw_vehicle_models 2.45, actors.Peds.update 2.43, transit.Transit.update 1.25, hud 0.97, render._decals 0.72, trafficproc.step 0.72, night 0.66, night.draw 0.65, labels 0.52

Top functions (logs/perf_s1_top_prof.json and .prof; cProfile run, mean 39.43 ms, inflated):

| own ms | total ms | calls | function |
|---|---|---|---|
| 6.151 | 6.151 | 8302 | ~:0 <raylib rlDrawRenderBatchActive> |
| 2.138 | 2.138 | 7302 | ~:0 <raylib BeginBlendMode> |
| 2.081 | 5.179 | 1630364 | world.py:458 ground_y |
| 1.575 | 1.575 | 17181218 | ~:0 <method 'get' of 'dict' objects> |
| 1.519 | 2.571 | 1774528 | world.py:880 _road_surface_height |
| 0.947 | 5.973 | 1500 | actors.py:1807 update |
| 0.83 | 1.131 | 7628 | transit.py:1016 _near |
| 0.621 | 0.621 | 1714364 | world.py:359 quay_cut |

### s1_chase
JSON: logs/perf_s1_chase.json. Cores busy 0.98. Population {'cars': [144, 152], 'car_target': [147, 152], 'pedestrians': [179, 192], 'pedestrian_target': [152, 159]}. Errors none. Hitches 3.
CPU own ms/frame: render 5.22, farprep 3.70, sim/actors.Peds.update 2.45, sim 2.16, sim/transit.Transit.update 1.39, night/night.draw 1.31, hud 1.24, render/signals.draw 1.16
GPU ms/frame: scene 13.22, before sun 2.44, composite 1.33
Per-frame parts, inclusive ms: render 11.16, sim 8.2, render._actors 3.99, farprep 3.71, night 2.68, night.draw 2.67, actors.Peds.update 2.46, night._glow 1.55, transit.Transit.update 1.4, hud 1.25, render._draw_vehicle_models 1.19, signals.draw 1.17, render._shadow_batch 1.1, trafficproc.step 0.82, render._draw_ped_models 0.71, night._seen 0.55
Hitch 76.5 ms: farprep 48.1, render 12.6, sim 9.5, render._actors 5.6
Hitch 72.6 ms: farprep 43.5, render 13.0, sim 10.1, render._actors 4.2
Hitch 71.4 ms: farprep 40.9, render 13.0, sim 9.9, render._actors 5.6

Top functions (logs/perf_s1_chase_prof.json and .prof; cProfile run, mean 49.61 ms, inflated):

| own ms | total ms | calls | function |
|---|---|---|---|
| 2.303 | 2.303 | 986620 | ~:0 <raylib DrawModel> |
| 2.022 | 2.022 | 19470333 | ~:0 <method 'get' of 'dict' objects> |
| 1.941 | 5.003 | 1408684 | world.py:458 ground_y |
| 1.444 | 2.463 | 1534876 | world.py:880 _road_surface_height |
| 1.287 | 2.364 | 43889 | crews.py:658 _cone |
| 1.026 | 1.349 | 244668 | render.py:56 half |
| 0.896 | 5.581 | 1500 | actors.py:1807 update |
| 0.864 | 0.864 | 7269236 | ~:0 <raylib rlVertex3f> |

### s2_top
JSON: logs/perf_s2_top.json. Cores busy 0.68. Population {'cars': [144, 152], 'car_target': [147, 152], 'pedestrians': [171, 184], 'pedestrian_target': [152, 159]}. Errors none. Hitches 0.
CPU own ms/frame: render/fx.draw 5.64, sim/actors.Peds.update 2.70, render/render._actors/render._draw_vehicle_models 1.96, sim 1.70, render/render._decals 1.65, sim/transit.Transit.update 1.07, hud 0.92, render 0.80
GPU ms/frame: scene 10.62, overlays 0.43, composite 0.40
Per-frame parts, inclusive ms: render 11.31, sim 7.3, fx.draw 5.65, render._actors 2.94, actors.Peds.update 2.71, render._draw_vehicle_models 2.21, render._decals 1.65, transit.Transit.update 1.08, hud 0.92, trafficproc.step 0.68, labels 0.6

Top functions (logs/perf_s2_top_prof.json and .prof; cProfile run, mean 44.28 ms, inflated):

| own ms | total ms | calls | function |
|---|---|---|---|
| 7.42 | 7.42 | 7543 | ~:0 <raylib BeginBlendMode> |
| 2.609 | 6.123 | 1584309 | world.py:458 ground_y |
| 2.446 | 2.446 | 7588 | ~:0 <raylib rlDrawRenderBatchActive> |
| 1.794 | 1.794 | 18344159 | ~:0 <method 'get' of 'dict' objects> |
| 1.667 | 2.79 | 1705997 | world.py:880 _road_surface_height |
| 1.202 | 7.456 | 1500 | actors.py:1807 update |
| 0.753 | 1.164 | 420831 | actors.py:872 _near |
| 0.692 | 4.519 | 1500 | render.py:894 _decals |

### s2_chase
JSON: logs/perf_s2_chase.json. Cores busy 0.99. Population {'cars': [143, 152], 'car_target': [147, 152], 'pedestrians': [172, 185], 'pedestrian_target': [152, 159]}. Errors none. Hitches 0.
CPU own ms/frame: render 4.08, farprep 3.87, sim/actors.Peds.update 2.48, render/render._decals 1.95, sim 1.88, sim/transit.Transit.update 1.23, night/night.draw 1.06, hud 1.06
GPU ms/frame: scene 12.53, before sun 2.35, composite 1.56
Per-frame parts, inclusive ms: render 10.9, sim 7.56, farprep 3.88, render._actors 3.62, actors.Peds.update 2.49, night 2.12, night.draw 2.11, render._decals 1.96, transit.Transit.update 1.24, night._glow 1.2, hud 1.07, render._draw_vehicle_models 1.01, render._shadow_batch 0.98, signals.draw 0.84, render._draw_ped_models 0.74, trafficproc.step 0.72

Top functions (logs/perf_s2_chase_prof.json and .prof; cProfile run, mean 68.49 ms, inflated):

| own ms | total ms | calls | function |
|---|---|---|---|
| 4.138 | 9.94 | 2045056 | world.py:458 ground_y |
| 3.416 | 3.416 | 1195994 | ~:0 <raylib DrawModel> |
| 2.942 | 2.942 | 21480805 | ~:0 <method 'get' of 'dict' objects> |
| 2.689 | 4.539 | 2156786 | world.py:880 _road_surface_height |
| 1.361 | 8.258 | 1500 | actors.py:1807 update |
| 1.258 | 1.258 | 2370190 | world.py:359 quay_cut |
| 1.219 | 3.453 | 963716 | __init__.py:47 wrapped_func |
| 1.178 | 1.545 | 196576 | render.py:56 half |

### s3_top
JSON: logs/perf_s3_top.json. Cores busy 0.68. Population {'cars': [145, 152], 'car_target': [147, 152], 'pedestrians': [160, 171], 'pedestrian_target': [152, 159]}. Errors none. Hitches 0.
CPU own ms/frame: render/render._actors/render._draw_vehicle_models 4.20, render/fx.draw 3.96, render/render._decals 2.89, sim/actors.Peds.update 2.36, sim 1.58, sim/transit.Transit.update 1.29, hud 1.14, render 0.80
GPU ms/frame: scene 12.33, overlays 0.56, composite 0.49
Per-frame parts, inclusive ms: render 13.2, sim 7.36, render._actors 5.32, render._draw_vehicle_models 4.54, fx.draw 3.97, render._decals 2.9, actors.Peds.update 2.37, transit.Transit.update 1.29, hud 1.15, trafficproc.step 0.78, labels 0.59

Top functions (logs/perf_s3_top_prof.json and .prof; cProfile run, mean 39.99 ms, inflated):

| own ms | total ms | calls | function |
|---|---|---|---|
| 6.11 | 6.11 | 1588 | ~:0 <raylib EndMode3D> |
| 2.147 | 5.804 | 1722655 | world.py:458 ground_y |
| 1.773 | 2.97 | 1831202 | world.py:880 _road_surface_height |
| 1.712 | 1.712 | 17358275 | ~:0 <method 'get' of 'dict' objects> |
| 1.071 | 6.642 | 1500 | actors.py:1807 update |
| 0.806 | 4.722 | 1500 | render.py:894 _decals |
| 0.715 | 0.715 | 1764771 | world.py:359 quay_cut |
| 0.676 | 1.067 | 319526 | actors.py:872 _near |

### s3_chase
JSON: logs/perf_s3_chase.json. Cores busy 0.99. Population {'cars': [144, 152], 'car_target': [147, 152], 'pedestrians': [164, 179], 'pedestrian_target': [152, 159]}. Errors none. Hitches 0.
CPU own ms/frame: render 3.67, farprep 3.44, render/render._decals 2.99, sim/actors.Peds.update 2.24, sim 1.66, sim/transit.Transit.update 1.26, hud 1.14, render/render._actors/render._shadow_batch 1.10
GPU ms/frame: scene 11.99, before sun 3.53, composite 1.46
Per-frame parts, inclusive ms: render 11.39, sim 7.19, render._actors 3.96, farprep 3.44, render._decals 3.0, actors.Peds.update 2.25, night 1.43, night.draw 1.42, transit.Transit.update 1.26, render._draw_vehicle_models 1.2, hud 1.14, render._shadow_batch 1.11, night._glow 0.8, trafficproc.step 0.77, render._draw_ped_models 0.6

Top functions (logs/perf_s3_chase_prof.json and .prof; cProfile run, mean 56.36 ms, inflated):

| own ms | total ms | calls | function |
|---|---|---|---|
| 3.388 | 9.242 | 2785577 | world.py:458 ground_y |
| 2.71 | 4.572 | 2881997 | world.py:880 _road_surface_height |
| 2.597 | 2.597 | 1067184 | ~:0 <raylib DrawModel> |
| 2.384 | 2.384 | 21823718 | ~:0 <method 'get' of 'dict' objects> |
| 1.469 | 8.35 | 1500 | render.py:894 _decals |
| 1.27 | 1.27 | 2935351 | world.py:359 quay_cut |
| 1.212 | 1.601 | 259684 | render.py:56 half |
| 1.069 | 1.069 | 7225842 | ~:0 <raylib rlVertex3f> |

### s4_top
JSON: logs/perf_s4_top.json. Cores busy 0.69. Population {'cars': [145, 152], 'car_target': [147, 152], 'pedestrians': [171, 202], 'pedestrian_target': [152, 159]}. Errors none. Hitches 0.
CPU own ms/frame: render 7.61, sim/actors.Peds.update 3.60, render/render._decals 2.32, sim 1.89, render/fx.draw 1.61, sim/transit.Transit.update 1.48, hud 1.05, sim/trafficproc.step 0.78
GPU ms/frame: scene 11.30, overlays 0.42, composite 0.38
Per-frame parts, inclusive ms: render 12.96, sim 9.08, actors.Peds.update 3.61, render._decals 2.32, fx.draw 1.61, transit.Transit.update 1.48, render._actors 1.17, hud 1.06, trafficproc.step 0.79, render._draw_vehicle_models 0.63

Top functions (logs/perf_s4_top_prof.json and .prof; cProfile run, mean 54.23 ms, inflated):

| own ms | total ms | calls | function |
|---|---|---|---|
| 8.648 | 8.655 | 9112 | ~:0 <raylib rlDrawRenderBatchActive> |
| 3.095 | 8.041 | 2076090 | world.py:458 ground_y |
| 2.342 | 3.906 | 2202609 | world.py:880 _road_surface_height |
| 2.323 | 2.323 | 21619909 | ~:0 <method 'get' of 'dict' objects> |
| 1.616 | 10.953 | 1500 | actors.py:1807 update |
| 1.31 | 1.803 | 8246 | transit.py:1016 _near |
| 1.152 | 1.824 | 463968 | actors.py:872 _near |
| 1.071 | 6.18 | 1500 | render.py:894 _decals |

### s4_chase
JSON: logs/perf_s4_chase.json. Cores busy 0.98. Population {'cars': [146, 152], 'car_target': [147, 152], 'pedestrians': [172, 184], 'pedestrian_target': [152, 159]}. Errors none. Hitches 1.
CPU own ms/frame: render 4.25, sim/actors.Peds.update 2.70, sim 2.08, sim/transit.Transit.update 1.82, farprep 1.81, hud 1.28, render/render._decals 1.04, render/render._actors/render._draw_vehicle_models 0.96
GPU ms/frame: scene 14.39, before sun 2.18, composite 1.33
Per-frame parts, inclusive ms: render 10.04, sim 9.04, render._actors 3.95, actors.Peds.update 2.71, farprep 1.82, transit.Transit.update 1.82, render._draw_vehicle_models 1.65, night 1.3, night.draw 1.29, hud 1.28, render._decals 1.05, trafficproc.step 0.91, render._shadow_batch 0.77, night._glow 0.73, render._draw_ped_models 0.72, render._proj_shadow 0.61
Hitch 70.0 ms: farprep 40.2, sim 14.0, render 9.7, transit.Transit.update 3.6

Top functions (logs/perf_s4_chase_prof.json and .prof; cProfile run, mean 81.0 ms, inflated):

| own ms | total ms | calls | function |
|---|---|---|---|
| 4.951 | 12.741 | 2694044 | world.py:458 ground_y |
| 3.643 | 3.643 | 1190308 | ~:0 <raylib DrawModel> |
| 3.597 | 6.067 | 2814412 | world.py:880 _road_surface_height |
| 3.394 | 3.394 | 23343233 | ~:0 <method 'get' of 'dict' objects> |
| 1.812 | 10.452 | 1500 | render.py:894 _decals |
| 1.654 | 1.654 | 8369941 | ~:0 <raylib rlVertex3f> |
| 1.615 | 1.615 | 2837484 | world.py:359 quay_cut |
| 1.502 | 9.713 | 1500 | actors.py:1807 update |

### s5_top
JSON: logs/perf_s5_top.json. Cores busy 0.69. Population {'cars': [146, 152], 'car_target': [147, 152], 'pedestrians': [177, 190], 'pedestrian_target': [152, 159]}. Errors none. Hitches 0.
CPU own ms/frame: render/fx.draw 5.65, render 2.82, sim/actors.Peds.update 2.54, render/render._decals 2.32, sim 1.92, sim/transit.Transit.update 1.30, hud 1.04, sim/trafficproc.step 0.72
GPU ms/frame: scene 11.74, overlays 0.42, composite 0.41
Per-frame parts, inclusive ms: render 12.02, sim 7.67, fx.draw 5.66, actors.Peds.update 2.55, render._decals 2.33, transit.Transit.update 1.3, hud 1.04, render._actors 0.77, trafficproc.step 0.73, night 0.62, night.draw 0.61, labels 0.5

Top functions (logs/perf_s5_top_prof.json and .prof; cProfile run, mean 55.08 ms, inflated):

| own ms | total ms | calls | function |
|---|---|---|---|
| 7.427 | 7.427 | 9057 | ~:0 <raylib rlDrawRenderBatchActive> |
| 3.855 | 9.401 | 1972889 | world.py:458 ground_y |
| 2.63 | 4.336 | 2100937 | world.py:880 _road_surface_height |
| 2.368 | 2.368 | 19030390 | ~:0 <method 'get' of 'dict' objects> |
| 1.431 | 9.202 | 1500 | actors.py:1807 update |
| 1.268 | 8.277 | 1500 | render.py:894 _decals |
| 1.231 | 1.717 | 7394 | transit.py:1016 _near |
| 1.078 | 1.078 | 2056865 | world.py:359 quay_cut |

### s5_chase
JSON: logs/perf_s5_chase.json. Cores busy 0.99. Population {'cars': [146, 152], 'car_target': [147, 152], 'pedestrians': [170, 182], 'pedestrian_target': [152, 159]}. Errors none. Hitches 1.
CPU own ms/frame: render 4.61, render/render._decals 2.74, sim/actors.Peds.update 2.65, sim 1.99, farprep 1.72, sim/transit.Transit.update 1.45, hud 1.25, render/render._actors/render._shadow_batch 1.24
GPU ms/frame: scene 15.08, composite 1.56, before sun 0.77
Per-frame parts, inclusive ms: render 12.18, sim 8.0, render._actors 4.09, render._decals 2.75, actors.Peds.update 2.66, farprep 1.72, transit.Transit.update 1.45, render._draw_vehicle_models 1.31, hud 1.25, render._shadow_batch 1.25, night 1.08, night.draw 1.07, trafficproc.step 0.79, render._draw_ped_models 0.59, night._glow 0.57
Hitch 70.3 ms: farprep 44.2, render 12.5, sim 8.6, render._actors 4.4

Top functions (logs/perf_s5_chase_prof.json and .prof; cProfile run, mean 48.06 ms, inflated):

| own ms | total ms | calls | function |
|---|---|---|---|
| 2.989 | 7.452 | 2264770 | world.py:458 ground_y |
| 2.105 | 2.105 | 21937108 | ~:0 <method 'get' of 'dict' objects> |
| 2.088 | 2.088 | 856004 | ~:0 <raylib DrawModel> |
| 2.066 | 3.445 | 2386232 | world.py:880 _road_surface_height |
| 1.121 | 1.478 | 263448 | render.py:56 half |
| 1.051 | 1.051 | 8262974 | ~:0 <raylib rlVertex3f> |
| 0.983 | 6.188 | 1500 | render.py:894 _decals |
| 0.976 | 6.004 | 1500 | actors.py:1807 update |

### s1_top_rtxm
JSON: logs/perf_s1_top_rtxm.json. Cores busy 1.08. Population {'cars': [143, 152], 'car_target': [147, 152], 'pedestrians': [179, 191], 'pedestrian_target': [152, 159]}. Errors none. Hitches 0.
CPU own ms/frame: sim/actors.Peds.update 4.25, sim 3.12, sim/transit.Transit.update 2.18, hud 1.96, render/render._actors/render._draw_vehicle_models/render.flush 1.14, labels 1.05, sim/trafficproc.step 0.94, render 0.91
GPU ms/frame: scene 3.92, composite 0.49, overlays 0.40
Per-frame parts, inclusive ms: sim 12.58, render 5.15, actors.Peds.update 4.26, render._actors 2.4, transit.Transit.update 2.19, hud 1.96, render._draw_vehicle_models 1.72, night 1.15, render.flush 1.15, night.draw 1.13, labels 1.05, trafficproc.step 0.95, render._decals 0.68, signals.draw 0.6, night._glow 0.59, stream 0.55, actors._traffic_crashes 0.51

### s1_chase_rtxm
JSON: logs/perf_s1_chase_rtxm.json. Cores busy 1.14. Population {'cars': [144, 152], 'car_target': [147, 152], 'pedestrians': [179, 208], 'pedestrian_target': [152, 159]}. Errors none. Hitches 37.
CPU own ms/frame: farprep 6.99, render 6.57, render/render._actors 6.42, sim/actors.Peds.update 3.10, sim 2.48, sim/transit.Transit.update 1.79, night/night.draw 1.62, hud 1.55
GPU ms/frame: scene 14.32, before sun 7.09, composite 0.92
Per-frame parts, inclusive ms: render 19.82, render._actors 10.94, sim 9.84, farprep 6.99, night 3.29, night.draw 3.27, actors.Peds.update 3.11, render._draw_vehicle_models 2.02, night._glow 1.91, transit.Transit.update 1.79, hud 1.56, render._shadow_batch 1.5, signals.draw 1.35, render._draw_ped_models 1.02, render.flush 0.92, trafficproc.step 0.86, night._seen 0.62, render._proj_shadow 0.62, selfie.sky 0.61, stream 0.54, render._decals 0.53
Hitch 195.1 ms: farprep 107.2, render 63.8, render._actors 49.5, sim 14.4
Hitch 172.2 ms: farprep 100.3, render 48.5, render._actors 35.8, sim 13.2
Hitch 165.2 ms: farprep 92.8, render 48.0, render._actors 34.9, sim 14.9

## Raw [perf] lines
```
[perf] s1_chase: 1500 frames  mean 29.48 ms  median 28.09  p95 42.64  worst 76.51  = 33.9 fps  cores busy 0.98 of 20
[perf] per frame (ms, calls = draw calls): calls 819.39, calls_render 496.41, calls_farprep 319.05, calls_render._actors 174.93, calls_render._draw_vehicle_models 87.54, calls_render._draw_ped_models 80.44, calls_render._proj_shadow 37.28, calls_render.flush 17.48, render 11.16, sim 8.2, render._actors 3.99, calls_sun 3.93, calls_sunshadow._draw_depth 3.93, farprep 3.71, night 2.68, night.draw 2.67, actors.Peds.update 2.46, night._glow 1.55, transit.Transit.update 1.4, hud 1.25, render._draw_vehicle_models 1.19, signals.draw 1.17, render._shadow_batch 1.1, calls_render._overview 1.0, trafficproc.step 0.82, render._draw_ped_models 0.71, night._seen 0.55, selfie.sky 0.49, render._decals 0.47, render._proj_shadow 0.41, swap 0.39, actors._traffic_crashes 0.31, birds.Birds.update 0.3, render.flush 0.27, stream 0.25, present.end 0.23, kids.Kids.update 0.2, dogs.Dogs.update 0.16, fx.draw 0.16, rentals.Rentals.update 0.13, fx.Particles.update 0.09, gloss 0.08, places 0.08, render._visible_meshes 0.08, sun 0.08, actors._dispatch 0.07, services.Services.update 0.07, actors._parked 0.06, present.ui_layer 0.06, exhaust 0.05, trains.draw 0.05
[perf] hitch frame 471: 71.4 ms  farprep 40.9, render 13.0, sim 9.9, render._actors 5.6
[perf] hitch frame 767: 76.5 ms  farprep 48.1, render 12.6, sim 9.5, render._actors 5.6
[perf] hitch frame 1013: 72.6 ms  farprep 43.5, render 13.0, sim 10.1, render._actors 4.2
[perf] wrote D:\GTA\logs\perf_s1_chase.json
[perf] s1_chase_prof: 1500 frames  mean 49.61 ms  median 47.22  p95 66.73  worst 106.14  = 20.2 fps  cores busy 0.98 of 20
[perf] per frame (ms, calls = draw calls): calls 754.95, calls_render 510.25, calls_farprep 240.77, calls_render._actors 184.96, render 20.56, sim 16.21, render._actors 8.63, actors.Peds.update 5.62, calls_sun 3.93, calls_sunshadow._draw_depth 3.93, farprep 3.92, night 3.73, night.draw 3.71, hud 2.3, render._decals 1.1, trafficproc.step 1.07, calls_render._overview 1.0, swap 0.31, stream 0.19, gloss 0.11, places 0.1, sun 0.09, effects 0.07, exhaust 0.07
[perf] top functions (calls, own ms/frame, total ms/frame):
      2.303    2.303   986620  ~:0 <built-in method raylib._raylib_cffi.DrawModel>
      2.022    2.022 19470333  ~:0 <method 'get' of 'dict' objects>
      1.941    5.003  1408684  world.py:458 ground_y
      1.444    2.463  1534876  world.py:880 _road_surface_height
      1.287    2.364    43889  crews.py:658 _cone
      1.026    1.349   244668  render.py:56 half
      0.896    5.581     1500  actors.py:1807 update
      0.864    0.864  7269236  ~:0 <built-in method raylib._raylib_cffi.rlVertex3f>
      0.763    0.763  1768684  world.py:359 quay_cut
      0.726    2.008   793858  __init__.py:47 wrapped_func
      0.723    0.723  3351356  ~:0 <method 'new' of '_cffi_backend.FFI' objects>
      0.665    0.910     6998  transit.py:1016 _near
      0.608    1.319  2574138  fastrl.py:61 make
      0.544    0.544  9765687  ~:0 <built-in method builtins.len>
      0.531    0.531  5520015  ~:0 <built-in method builtins.getattr>
      0.522    0.816   283069  actors.py:872 _near
      0.498    8.200     1500  render.py:1042 _actors
      0.462    2.273     1500  hud.py:477 draw
      0.460    1.947   123291  buildinglod.py:261 draw
      0.450    3.425      672  buildinglod.py:143 _capture
      0.438    0.438  8268728  ~:0 <built-in method builtins.abs>
      0.428    0.428  5634580  ~:0 <built-in method math.cos>
      0.413    0.774    52810  gl3d.py:416 grid_face
      0.392    0.392  5468323  ~:0 <built-in method math.sin>
      0.387    0.708     1500  actors.py:5571 _traffic_crashes
      0.381    0.381    36836  ~:0 <built-in method raylib._raylib_cffi.UploadMesh>
      0.377    0.377  1083693  __init__.py:106 is_cdata
      0.373    2.198     1500  render.py:963 _shadow_batch
      0.357    0.531   360000  world.py:418 th
      0.356    1.449   363000  signals.py:235 _candidate_lamps
[perf] wrote D:\GTA\logs\perf_s1_chase_prof.json
[perf] s1_chase_rtx: 1500 frames  mean 49.9 ms  median 46.85  p95 74.53  worst 145.65  = 20.0 fps  cores busy 1.03 of 20
[perf] per frame (ms, calls = draw calls): calls 1144.23, calls_render 497.39, calls_farprep 380.88, calls_night 220.32, calls_night.draw 220.32, calls_lightmap.windows 219.41, calls_render._actors 185.25, calls_render._draw_vehicle_models 92.88, calls_render._draw_ped_models 84.75, calls_farwindows 43.63, calls_render._proj_shadow 42.5, calls_render.flush 18.79, render 16.59, sim 11.07, night 8.73, night.draw 8.71, farprep 6.78, render._actors 5.42, night._glow 3.68, render._decals 3.57, actors.Peds.update 3.32, calls_sun 2.01, calls_sunshadow._draw_depth 2.01, transit.Transit.update 1.96, hud 1.77, render._draw_vehicle_models 1.61, night._seen 1.6, signals.draw 1.5, lightmap.windows 1.47, render._shadow_batch 1.42, farwindows 1.21, night._beam 1.19, render._draw_ped_models 1.08, calls_render._overview 1.0, trafficproc.step 1.0, calls_lightmap.overlay 0.91, render._proj_shadow 0.76, swap 0.68, nightprep 0.6, selfie.sky 0.57, lightmap.overlay 0.52, actors._traffic_crashes 0.45, birds.Birds.update 0.37, render.flush 0.35, services.Services.update 0.35, lightmap.render 0.29, stream 0.28, fx.draw 0.26, kids.Kids.update 0.26, present.end 0.22, dogs.Dogs.update 0.2, rentals.Rentals.update 0.17, fx.Particles.update 0.16, sun 0.13, gloss 0.1, places 0.1, render._visible_meshes 0.09, actors._parked 0.08, actors._dispatch 0.07, trains.draw 0.07, exhaust 0.06, present.ui_layer 0.06, works.Works.update 0.06
[perf] hitch frame 355: 121.8 ms  farprep 62.3, render 22.7, night.draw 15.1, night 15.1
[perf] hitch frame 867: 141.9 ms  farprep 59.3, render 30.2, sim 22.7, night.draw 18.2
[perf] hitch frame 871: 145.7 ms  farprep 72.1, render 26.0, sim 20.0, night.draw 16.4
[perf] hitch frame 1381: 129.3 ms  farprep 63.2, render 18.3, swap 15.6, sim 13.9
[perf] wrote D:\GTA\logs\perf_s1_chase_rtx.json
[perf] s1_chase_rtx2: 1500 frames  mean 48.66 ms  median 44.14  p95 79.24  worst 131.02  = 20.6 fps  cores busy 1.15 of 20
[perf] per frame (ms, calls = draw calls): calls 1058.6, calls_render 498.36, calls_farprep 281.63, calls_night 234.83, calls_night.draw 234.83, calls_lightmap.windows 233.92, calls_render._actors 186.75, calls_render._draw_vehicle_models 95.51, calls_render._draw_ped_models 86.22, calls_farwindows 41.51, calls_render._proj_shadow 36.76, calls_render.flush 21.11, render 14.94, sim 10.33, night 8.86, night.draw 8.84, farprep 7.71, render._actors 6.02, night._glow 3.51, actors.Peds.update 3.11, calls_sun 2.29, calls_sunshadow._draw_depth 2.29, render._draw_vehicle_models 2.11, transit.Transit.update 1.97, lightmap.windows 1.86, render._shadow_batch 1.65, night._seen 1.64, hud 1.63, signals.draw 1.39, farwindows 1.24, render._draw_ped_models 1.12, night._beam 1.11, calls_render._overview 1.0, render._decals 0.96, calls_lightmap.overlay 0.91, trafficproc.step 0.8, render.flush 0.78, nightprep 0.71, render._proj_shadow 0.68, lightmap.overlay 0.6, selfie.sky 0.59, stream 0.58, birds.Birds.update 0.39, actors._traffic_crashes 0.38, sun 0.34, lightmap.render 0.33, present.end 0.28, fx.draw 0.27, kids.Kids.update 0.25, dogs.Dogs.update 0.23, fx.Particles.update 0.2, services.Services.update 0.2, swap 0.19, rentals.Rentals.update 0.17, places 0.1, render._visible_meshes 0.1, gloss 0.09, actors._parked 0.08, trains.draw 0.07, actors._dispatch 0.06, exhaust 0.06, works.Works.update 0.06
[perf] hitch frame 509: 112.7 ms  farprep 46.6, render 25.8, sim 15.5, night.draw 15.5
[perf] hitch frame 627: 115.5 ms  farprep 68.8, render 14.9, sim 11.9, night.draw 10.3
[perf] hitch frame 633: 131.0 ms  farprep 81.5, render 14.9, sim 12.9, night.draw 10.9
[perf] hitch frame 836: 113.3 ms  farprep 70.2, render 15.2, night 9.7, night.draw 9.6
[perf] hitch frame 1059: 128.6 ms  farprep 78.9, render 18.4, night.draw 11.6, night 11.6
[perf] hitch frame 1066: 124.5 ms  farprep 81.3, render 16.3, night.draw 9.6, night 9.6
[perf] hitch frame 1275: 118.5 ms  farprep 71.2, render 16.6, sim 12.4, night.draw 10.4
[perf] wrote D:\GTA\logs\perf_s1_chase_rtx2.json
[perf] s1_chase_rtxm: 1500 frames  mean 44.62 ms  median 37.29  p95 80.46  worst 195.1  = 22.4 fps  cores busy 1.14 of 20
[perf] per frame (ms, calls = draw calls): calls 777.56, calls_render 505.24, calls_farprep 268.39, calls_render._actors 201.62, calls_render._draw_vehicle_models 102.08, calls_render._draw_ped_models 93.0, calls_render._proj_shadow 42.55, calls_render.flush 26.47, render 19.82, render._actors 10.94, sim 9.84, farprep 6.99, calls_sun 3.93, calls_sunshadow._draw_depth 3.93, night 3.29, night.draw 3.27, actors.Peds.update 3.11, render._draw_vehicle_models 2.02, night._glow 1.91, transit.Transit.update 1.79, hud 1.56, render._shadow_batch 1.5, signals.draw 1.35, render._draw_ped_models 1.02, calls_render._overview 1.0, render.flush 0.92, trafficproc.step 0.86, night._seen 0.62, render._proj_shadow 0.62, selfie.sky 0.61, stream 0.54, render._decals 0.53, actors._traffic_crashes 0.41, birds.Birds.update 0.36, present.end 0.31, sun 0.26, kids.Kids.update 0.25, fx.draw 0.2, dogs.Dogs.update 0.19, swap 0.19, rentals.Rentals.update 0.16, fx.Particles.update 0.14, places 0.1, render._visible_meshes 0.09, gloss 0.08, actors._parked 0.07, nightprep 0.07, actors._dispatch 0.06, exhaust 0.06, trains.draw 0.06, works.Works.update 0.05
[perf] hitch frame 68: 96.1 ms  farprep 57.5, render 24.1, render._actors 15.7, sim 6.9
[perf] hitch frame 173: 98.0 ms  farprep 56.3, render 12.8, sim 10.1, stream 8.5
[perf] hitch frame 257: 95.1 ms  farprep 62.1, render 14.0, sim 10.1, render._actors 5.6
[perf] hitch frame 295: 101.5 ms  farprep 63.2, render 17.6, sim 9.8, render._actors 7.7
[perf] hitch frame 340: 98.2 ms  farprep 66.1, render 15.8, sim 7.6, render._actors 6.3
[perf] hitch frame 395: 104.9 ms  farprep 68.9, render 15.8, sim 10.4, render._actors 6.2
[perf] hitch frame 412: 99.4 ms  farprep 67.8, render 15.8, sim 7.0, render._actors 6.4
[perf] hitch frame 475: 106.9 ms  farprep 67.0, render 17.3, sim 11.0, render._actors 7.3
[perf] wrote D:\GTA\logs\perf_s1_chase_rtxm.json
[perf] s1_top: 1500 frames  mean 22.08 ms  median 21.59  p95 30.56  worst 43.84  = 45.3 fps  cores busy 0.66 of 20
[perf] per frame (ms, calls = draw calls): calls 117.44, calls_render 116.19, calls_render._actors 53.71, calls_render._draw_vehicle_models 46.76, calls_render.flush 23.31, calls_render._proj_shadow 13.64, render 10.5, sim 7.49, fx.draw 5.74, calls_render._draw_ped_models 4.32, render._actors 2.87, render._draw_vehicle_models 2.45, actors.Peds.update 2.43, calls_sun 1.26, calls_sunshadow._draw_depth 1.26, transit.Transit.update 1.25, hud 0.97, render._decals 0.72, trafficproc.step 0.72, night 0.66, night.draw 0.65, labels 0.52, swap 0.48, signals.draw 0.31, night._glow 0.3, render.flush 0.29, actors._traffic_crashes 0.28, birds.Birds.update 0.26, kids.Kids.update 0.17, dogs.Dogs.update 0.15, render._proj_shadow 0.15, stream 0.15, present.end 0.12, rentals.Rentals.update 0.11, services.Services.update 0.11, fx.Particles.update 0.1, night._seen 0.1, gloss 0.09, render._visible_meshes 0.08, smog 0.08, places 0.07, render._draw_ped_models 0.07, sun 0.07, actors._dispatch 0.06, actors._parked 0.06, present.ui_layer 0.06, popups 0.05, trains.draw 0.05
[perf] wrote D:\GTA\logs\perf_s1_top.json
[perf] s1_top_prof: 1500 frames  mean 39.43 ms  median 39.1  p95 49.1  worst 66.57  = 25.4 fps  cores busy 0.79 of 20
[perf] per frame (ms, calls = draw calls): calls 130.59, calls_render 129.34, calls_render._actors 62.71, sim 16.65, render 16.48, actors.Peds.update 6.01, render._actors 4.28, render._decals 3.7, hud 2.14, calls_sun 1.26, calls_sunshadow._draw_depth 1.26, night 1.05, night.draw 1.03, trafficproc.step 1.01, labels 0.56, swap 0.23, smog 0.19, gloss 0.13, places 0.1, sun 0.09, effects 0.08, popups 0.07, stream 0.07, dust 0.06, exhaust 0.06
[perf] top functions (calls, own ms/frame, total ms/frame):
      6.151    6.151     8302  ~:0 <built-in method raylib._raylib_cffi.rlDrawRenderBatchActive>
      2.138    2.138     7302  ~:0 <built-in method raylib._raylib_cffi.BeginBlendMode>
      2.081    5.179  1630364  world.py:458 ground_y
      1.575    1.575 17181218  ~:0 <method 'get' of 'dict' objects>
      1.519    2.571  1774528  world.py:880 _road_surface_height
      0.947    5.973     1500  actors.py:1807 update
      0.830    1.131     7628  transit.py:1016 _near
      0.621    0.621  1714364  world.py:359 quay_cut
      0.602    3.650     1500  render.py:894 _decals
      0.595    0.928   329921  actors.py:872 _near
      0.539    0.553     1500  hud.py:263 draw_labels
      0.463    0.463  6000108  ~:0 <built-in method builtins.getattr>
      0.450    0.450  9112185  ~:0 <built-in method builtins.abs>
      0.441    0.441   141216  ~:0 <built-in method raylib._raylib_cffi.DrawModel>
      0.435    2.117     1500  hud.py:477 draw
      0.377    0.378  3571051  ~:0 <built-in method builtins.max>
      0.366    0.592     1500  actors.py:5571 _traffic_crashes
      0.340    0.010     2126  ~:0 <method 'acquire' of '_thread.lock' objects>
      0.333    0.337  3173912  ~:0 <built-in method builtins.min>
      0.329    0.940     1500  trafficproc.py:351 step
      0.326    0.708     1500  kids.py:23 update
      0.315    1.012    11664  actors.py:751 collide_static
      0.310    0.422   300749  world.py:684 edges_near
      0.307   16.416     1500  actors.py:5623 update
      0.304    0.304  2280256  ~:0 <built-in method raylib._raylib_cffi.rlVertex3f>
      0.301    0.301  3928133  ~:0 <built-in method math.hypot>
      0.290    0.290  1541811  hud.py:631 to_mm
      0.286    0.521    95874  actors.py:1467 _traffic_danger
      0.285    0.464     1500  selfie.py:80 tunnel
      0.270    0.270  1218943  ~:0 <method 'new' of '_cffi_backend.FFI' objects>
[perf] wrote D:\GTA\logs\perf_s1_top_prof.json
[perf] s1_top_rtx: 1500 frames  mean 20.62 ms  median 20.58  p95 25.31  worst 42.27  = 48.5 fps  cores busy 1.09 of 20
[perf] per frame (ms, calls = draw calls): calls 187.34, calls_render 139.14, calls_render._actors 72.6, calls_render._draw_vehicle_models 64.0, calls_night 47.15, calls_night.draw 47.15, calls_lightmap.windows 46.24, calls_render.flush 30.46, calls_render._proj_shadow 19.99, sim 8.64, calls_render._draw_ped_models 6.6, night 3.85, night.draw 3.84, render 3.47, actors.Peds.update 2.96, render._actors 1.74, transit.Transit.update 1.45, night._glow 1.41, render._draw_vehicle_models 1.29, hud 1.22, night._beam 1.13, calls_sun 1.05, calls_sunshadow._draw_depth 1.05, calls_lightmap.overlay 0.91, night._seen 0.87, render.flush 0.86, trafficproc.step 0.68, labels 0.65, nightprep 0.65, lightmap.overlay 0.48, actors._traffic_crashes 0.39, signals.draw 0.37, stream 0.36, lightmap.render 0.34, render._decals 0.31, birds.Birds.update 0.29, lightmap.windows 0.26, fx.draw 0.22, present.end 0.2, kids.Kids.update 0.19, fx.Particles.update 0.18, render._proj_shadow 0.17, dogs.Dogs.update 0.15, services.Services.update 0.15, sun 0.14, swap 0.14, rentals.Rentals.update 0.13, smog 0.11, gloss 0.08, places 0.08, render._draw_ped_models 0.07, render._visible_meshes 0.07, actors._parked 0.06, popups 0.06, exhaust 0.05, trains.draw 0.05
[perf] wrote D:\GTA\logs\perf_s1_top_rtx.json
[perf] s1_top_rtxm: 1500 frames  mean 25.26 ms  median 24.65  p95 32.6  worst 57.1  = 39.6 fps  cores busy 1.08 of 20
[perf] per frame (ms, calls = draw calls): calls 116.78, calls_render 114.89, calls_render._actors 54.48, calls_render._draw_vehicle_models 49.07, calls_render.flush 23.91, sim 12.58, calls_render._proj_shadow 12.29, render 5.15, actors.Peds.update 4.26, render._actors 2.4, transit.Transit.update 2.19, calls_render._draw_ped_models 2.0, hud 1.96, calls_sun 1.88, calls_sunshadow._draw_depth 1.88, render._draw_vehicle_models 1.72, night 1.15, render.flush 1.15, night.draw 1.13, labels 1.05, trafficproc.step 0.95, render._decals 0.68, signals.draw 0.6, night._glow 0.59, stream 0.55, actors._traffic_crashes 0.51, birds.Birds.update 0.49, present.end 0.33, fx.draw 0.32, kids.Kids.update 0.31, swap 0.26, fx.Particles.update 0.24, dogs.Dogs.update 0.23, rentals.Rentals.update 0.21, sun 0.21, render._proj_shadow 0.18, night._seen 0.17, smog 0.14, places 0.12, gloss 0.11, render._visible_meshes 0.11, nightprep 0.1, popups 0.1, actors._parked 0.09, render._shadow_batch 0.09, trains.draw 0.08, exhaust 0.07, services.Services.update 0.07, works.Works.update 0.07, actors._dispatch 0.06, bake._load_meshes 0.05
[perf] wrote D:\GTA\logs\perf_s1_top_rtxm.json
[perf] s2_chase: 1500 frames  mean 27.92 ms  median 26.37  p95 41.61  worst 65.93  = 35.8 fps  cores busy 0.99 of 20
[perf] per frame (ms, calls = draw calls): calls 858.73, calls_render 488.4, calls_farprep 365.38, calls_render._actors 166.67, calls_render._draw_ped_models 82.39, calls_render._draw_vehicle_models 76.23, calls_render._proj_shadow 34.45, calls_render.flush 14.6, render 10.9, sim 7.56, calls_sun 4.95, calls_sunshadow._draw_depth 4.95, farprep 3.88, render._actors 3.62, actors.Peds.update 2.49, night 2.12, night.draw 2.11, render._decals 1.96, transit.Transit.update 1.24, night._glow 1.2, hud 1.07, render._draw_vehicle_models 1.01, calls_render._overview 1.0, render._shadow_batch 0.98, signals.draw 0.84, render._draw_ped_models 0.74, trafficproc.step 0.72, night._seen 0.46, selfie.sky 0.39, swap 0.39, render._proj_shadow 0.37, actors._traffic_crashes 0.27, birds.Birds.update 0.25, fx.draw 0.25, stream 0.24, render.flush 0.23, present.end 0.22, kids.Kids.update 0.19, fx.Particles.update 0.17, dogs.Dogs.update 0.12, rentals.Rentals.update 0.12, compounds.Compounds.update 0.1, render._visible_meshes 0.08, sun 0.08, gloss 0.07, places 0.07, actors._dispatch 0.06, present.ui_layer 0.06, actors._parked 0.05, trains.draw 0.05
[perf] wrote D:\GTA\logs\perf_s2_chase.json
[perf] s2_chase_prof: 1500 frames  mean 68.49 ms  median 65.45  p95 94.85  worst 142.95  = 14.6 fps  cores busy 0.99 of 20
[perf] per frame (ms, calls = draw calls): calls 870.49, calls_render 472.44, calls_farprep 393.1, calls_render._actors 149.56, render 26.4, sim 22.17, farprep 8.65, actors.Peds.update 8.52, render._actors 7.76, render._decals 6.38, calls_sun 4.95, calls_sunshadow._draw_depth 4.95, night 4.49, night.draw 4.47, hud 2.95, trafficproc.step 1.42, calls_render._overview 1.0, swap 0.39, stream 0.26, gloss 0.14, places 0.14, sun 0.13, effects 0.08, escapes 0.08, exhaust 0.08
[perf] top functions (calls, own ms/frame, total ms/frame):
      4.138    9.940  2045056  world.py:458 ground_y
      3.416    3.416  1195994  ~:0 <built-in method raylib._raylib_cffi.DrawModel>
      2.942    2.942 21480805  ~:0 <method 'get' of 'dict' objects>
      2.689    4.539  2156786  world.py:880 _road_surface_height
      1.361    8.258     1500  actors.py:1807 update
      1.258    1.258  2370190  world.py:359 quay_cut
      1.219    3.453   963716  __init__.py:47 wrapped_func
      1.178    1.545   196576  render.py:56 half
      1.123    1.123  6289311  ~:0 <built-in method raylib._raylib_cffi.rlVertex3f>
      1.066    1.945    24594  crews.py:658 _cone
      1.044    7.837     1080  buildinglod.py:143 _capture
      1.020    1.020  3272658  ~:0 <method 'new' of '_cffi_backend.FFI' objects>
      0.972    1.307     7456  transit.py:1016 _near
      0.968    6.212     1500  render.py:894 _decals
      0.801    1.742  2333771  fastrl.py:61 make
      0.797    1.241   335675  actors.py:872 _near
      0.791    0.791    59728  ~:0 <built-in method raylib._raylib_cffi.UploadMesh>
      0.780    0.780  6770448  ~:0 <built-in method builtins.getattr>
      0.696    0.696  1365894  __init__.py:106 is_cdata
      0.683    0.683  8588423  ~:0 <built-in method builtins.len>
      0.634    0.634  8539290  ~:0 <built-in method builtins.abs>
      0.591    2.905     1500  hud.py:477 draw
      0.557    1.864    10500  actors.py:751 collide_static
      0.556    0.556    25115  ~:0 <built-in method raylib._raylib_cffi.EndTextureMode>
      0.556    7.020     1500  render.py:1042 _actors
      0.528    2.094   123525  buildinglod.py:261 draw
      0.520    0.705   338748  world.py:684 edges_near
      0.477    0.477  4313572  ~:0 <built-in method builtins.divmod>
      0.474    0.474  4355798  ~:0 <built-in method math.floor>
      0.473    0.473  2747992  ~:0 <built-in method builtins.max>
[perf] wrote D:\GTA\logs\perf_s2_chase_prof.json
[perf] s2_top: 1500 frames  mean 22.4 ms  median 21.82  p95 29.24  worst 35.91  = 44.6 fps  cores busy 0.68 of 20
[perf] per frame (ms, calls = draw calls): calls 139.72, calls_render 138.62, calls_render._actors 61.08, calls_render._draw_vehicle_models 29.84, calls_render._draw_ped_models 17.29, calls_render._proj_shadow 15.9, calls_render.flush 12.3, render 11.31, sim 7.3, fx.draw 5.65, render._actors 2.94, actors.Peds.update 2.71, render._draw_vehicle_models 2.21, render._decals 1.65, calls_sun 1.1, calls_sunshadow._draw_depth 1.1, transit.Transit.update 1.08, hud 0.92, trafficproc.step 0.68, labels 0.6, night 0.44, night.draw 0.43, swap 0.3, actors._traffic_crashes 0.25, birds.Birds.update 0.22, render._draw_ped_models 0.19, kids.Kids.update 0.18, render.flush 0.18, render._proj_shadow 0.17, night._glow 0.15, fx.Particles.update 0.14, signals.draw 0.14, stream 0.14, present.end 0.12, rentals.Rentals.update 0.12, dogs.Dogs.update 0.11, compounds.Compounds.update 0.1, gloss 0.09, render._shadow_batch 0.09, render._visible_meshes 0.08, places 0.07, present.ui_layer 0.07, sun 0.07, actors._dispatch 0.06, smog 0.06, actors._parked 0.05, escapes 0.05, night._seen 0.05, trains.draw 0.05
[perf] wrote D:\GTA\logs\perf_s2_top.json
[perf] s2_top_prof: 1500 frames  mean 44.28 ms  median 45.08  p95 51.74  worst 116.6  = 22.6 fps  cores busy 0.76 of 20
[perf] per frame (ms, calls = draw calls): calls 132.76, calls_render 131.55, calls_render._actors 54.02, render 19.0, sim 18.55, render._actors 9.76, actors.Peds.update 7.57, render._decals 4.61, hud 2.28, calls_sun 1.21, calls_sunshadow._draw_depth 1.21, trafficproc.step 1.04, labels 0.84, night 0.81, night.draw 0.79, swap 0.25, smog 0.15, gloss 0.14, places 0.11, escapes 0.09, popups 0.09, sun 0.09, dust 0.07, stream 0.07, effects 0.06, exhaust 0.06
[perf] top functions (calls, own ms/frame, total ms/frame):
      7.420    7.420     7543  ~:0 <built-in method raylib._raylib_cffi.BeginBlendMode>
      2.609    6.123  1584309  world.py:458 ground_y
      2.446    2.446     7588  ~:0 <built-in method raylib._raylib_cffi.rlDrawRenderBatchActive>
      1.794    1.794 18344159  ~:0 <method 'get' of 'dict' objects>
      1.667    2.790  1705997  world.py:880 _road_surface_height
      1.202    7.456     1500  actors.py:1807 update
      0.753    1.164   420831  actors.py:872 _near
      0.692    4.519     1500  render.py:894 _decals
      0.680    0.915     7038  transit.py:1016 _near
      0.671    0.824     1500  hud.py:263 draw_labels
      0.669    0.669  1632309  world.py:359 quay_cut
      0.539    0.539  5883563  ~:0 <built-in method builtins.getattr>
      0.501    0.501   149591  ~:0 <built-in method raylib._raylib_cffi.DrawModel>
      0.481    0.481  8585949  ~:0 <built-in method builtins.abs>
      0.478    1.481    11391  actors.py:751 collide_static
      0.465    2.254     1500  hud.py:477 draw
      0.448    0.000     2750  ~:0 <method 'acquire' of '_thread.lock' objects>
      0.435    0.438  3530189  ~:0 <built-in method builtins.min>
      0.419    0.575   354204  world.py:684 edges_near
      0.415    0.416  3377167  ~:0 <built-in method builtins.max>
      0.366    0.653     1500  actors.py:5571 _traffic_crashes
      0.363    0.801     1500  kids.py:23 update
      0.351    0.351  3968117  ~:0 <built-in method math.hypot>
      0.343    0.971     1500  trafficproc.py:351 step
      0.327    0.327  2159120  ~:0 <built-in method raylib._raylib_cffi.rlVertex3f>
      0.327    0.327  1510602  hud.py:631 to_mm
      0.321    0.521     1500  selfie.py:80 tunnel
      0.299    0.299  3411994  ~:0 <built-in method builtins.divmod>
      0.286    0.286  3500342  ~:0 <built-in method math.floor>
      0.279    0.279  1509102  hud.py:628 inside
[perf] hitch frame 956: 116.6 ms  sim 86.7, render 22.7, actors.Peds.update 8.2, render._decals 5.9
[perf] wrote D:\GTA\logs\perf_s2_top_prof.json
[perf] s3_chase: 1500 frames  mean 26.94 ms  median 25.3  p95 38.8  worst 62.54  = 37.1 fps  cores busy 0.99 of 20
[perf] per frame (ms, calls = draw calls): calls 781.19, calls_render 458.16, calls_farprep 319.64, calls_render._actors 174.29, calls_render._draw_vehicle_models 92.5, calls_render._draw_ped_models 68.09, calls_render._proj_shadow 30.38, calls_render.flush 20.2, render 11.39, sim 7.19, render._actors 3.96, farprep 3.44, calls_sun 3.39, calls_sunshadow._draw_depth 3.39, render._decals 3.0, actors.Peds.update 2.25, night 1.43, night.draw 1.42, transit.Transit.update 1.26, render._draw_vehicle_models 1.2, hud 1.14, render._shadow_batch 1.11, calls_render._overview 1.0, night._glow 0.8, trafficproc.step 0.77, render._draw_ped_models 0.6, signals.draw 0.44, selfie.sky 0.38, swap 0.37, night._seen 0.33, render._proj_shadow 0.33, dogs.Dogs.update 0.3, render.flush 0.3, stream 0.28, actors._traffic_crashes 0.26, birds.Birds.update 0.26, present.end 0.22, fx.draw 0.18, fx.Particles.update 0.14, rentals.Rentals.update 0.12, kids.Kids.update 0.09, sun 0.08, actors._parked 0.07, gloss 0.07, places 0.07, render._visible_meshes 0.07, actors._dispatch 0.06, present.ui_layer 0.06, services.Services.update 0.05, trains.draw 0.05
[perf] wrote D:\GTA\logs\perf_s3_chase.json
[perf] s3_chase_prof: 1500 frames  mean 56.36 ms  median 53.39  p95 79.49  worst 135.45  = 17.7 fps  cores busy 0.99 of 20
[perf] per frame (ms, calls = draw calls): calls 803.45, calls_render 459.73, calls_farprep 340.33, calls_render._actors 174.76, render 25.15, sim 17.05, render._decals 8.59, render._actors 8.11, farprep 6.19, actors.Peds.update 6.11, calls_sun 3.39, calls_sunshadow._draw_depth 3.39, hud 2.55, night 2.25, night.draw 2.23, trafficproc.step 1.23, calls_render._overview 1.0, swap 0.33, stream 0.26, gloss 0.11, places 0.11, sun 0.1, effects 0.07, exhaust 0.07
[perf] top functions (calls, own ms/frame, total ms/frame):
      3.388    9.242  2785577  world.py:458 ground_y
      2.710    4.572  2881997  world.py:880 _road_surface_height
      2.597    2.597  1067184  ~:0 <built-in method raylib._raylib_cffi.DrawModel>
      2.384    2.384 21823718  ~:0 <method 'get' of 'dict' objects>
      1.469    8.350     1500  render.py:894 _decals
      1.270    1.270  2935351  world.py:359 quay_cut
      1.212    1.601   259684  render.py:56 half
      1.069    1.069  7225842  ~:0 <built-in method raylib._raylib_cffi.rlVertex3f>
      1.035    6.048     1500  actors.py:1807 update
      0.905    2.591   895090  __init__.py:47 wrapped_func
      0.805    1.083     7029  transit.py:1016 _near
      0.784    0.784  3209323  ~:0 <method 'new' of '_cffi_backend.FFI' objects>
      0.729    0.729  8025040  ~:0 <built-in method builtins.getattr>
      0.727    5.537     1082  buildinglod.py:143 _capture
      0.623    1.350  2319994  fastrl.py:61 make
      0.592    0.592  9587642  ~:0 <built-in method builtins.len>
      0.589    0.931   278594  actors.py:872 _near
      0.585    0.585    51969  ~:0 <built-in method raylib._raylib_cffi.UploadMesh>
      0.497    0.497  1250919  __init__.py:106 is_cdata
      0.494    0.495  3828452  ~:0 <built-in method builtins.max>
      0.490    7.258     1500  render.py:1042 _actors
      0.489    2.497     1500  hud.py:477 draw
      0.486    0.486  5763994  ~:0 <built-in method builtins.divmod>
      0.478    0.478  5806966  ~:0 <built-in method math.floor>
      0.462    0.462  7821299  ~:0 <built-in method builtins.abs>
      0.444    2.609     1500  render.py:963 _shadow_batch
      0.433    1.770   121142  buildinglod.py:261 draw
      0.419    0.419    25196  ~:0 <built-in method raylib._raylib_cffi.EndTextureMode>
      0.410    0.747    11760  crews.py:658 _cone
      0.400    0.800     1500  actors.py:5571 _traffic_crashes
[perf] hitch frame 1447: 135.4 ms  farprep 68.6, render 32.8, sim 24.7, render._decals 12.3
[perf] wrote D:\GTA\logs\perf_s3_chase_prof.json
[perf] s3_top: 1500 frames  mean 24.59 ms  median 24.01  p95 33.45  worst 39.16  = 40.7 fps  cores busy 0.68 of 20
[perf] per frame (ms, calls = draw calls): calls 119.96, calls_render 119.12, calls_render._actors 58.16, calls_render._draw_vehicle_models 35.95, calls_render.flush 16.81, calls_render._proj_shadow 14.12, render 13.2, calls_render._draw_ped_models 9.16, sim 7.36, render._actors 5.32, render._draw_vehicle_models 4.54, fx.draw 3.97, render._decals 2.9, actors.Peds.update 2.37, transit.Transit.update 1.29, hud 1.15, calls_sun 0.84, calls_sunshadow._draw_depth 0.84, trafficproc.step 0.78, labels 0.59, dogs.Dogs.update 0.4, night 0.37, night.draw 0.36, birds.Birds.update 0.29, swap 0.29, actors._traffic_crashes 0.24, render.flush 0.24, render._proj_shadow 0.17, fx.Particles.update 0.15, render._shadow_batch 0.15, stream 0.14, present.end 0.13, render._draw_ped_models 0.13, rentals.Rentals.update 0.12, gloss 0.09, kids.Kids.update 0.09, night._glow 0.09, signals.draw 0.09, smog 0.09, places 0.08, render._visible_meshes 0.08, actors._parked 0.07, popups 0.07, present.ui_layer 0.07, sun 0.07, actors._dispatch 0.06, trains.draw 0.05, works.Works.update 0.05
[perf] wrote D:\GTA\logs\perf_s3_top.json
[perf] s3_top_prof: 1500 frames  mean 39.99 ms  median 36.61  p95 55.21  worst 98.89  = 25.0 fps  cores busy 1.09 of 20
[perf] per frame (ms, calls = draw calls): calls 130.34, calls_render 129.51, calls_render._actors 68.85, sim 17.3, render 15.69, actors.Peds.update 6.71, render._decals 4.79, hud 2.54, render._actors 2.48, trafficproc.step 1.16, calls_sun 0.83, calls_sunshadow._draw_depth 0.83, labels 0.7, night 0.64, night.draw 0.61, swap 0.35, smog 0.24, popups 0.14, gloss 0.13, places 0.11, sun 0.09, dust 0.07, exhaust 0.07, stream 0.07, effects 0.06
[perf] top functions (calls, own ms/frame, total ms/frame):
      6.110    6.110     1588  ~:0 <built-in method raylib._raylib_cffi.EndMode3D>
      2.147    5.804  1722655  world.py:458 ground_y
      1.773    2.970  1831202  world.py:880 _road_surface_height
      1.712    1.712 17358275  ~:0 <method 'get' of 'dict' objects>
      1.071    6.642     1500  actors.py:1807 update
      0.806    4.722     1500  render.py:894 _decals
      0.715    0.715  1764771  world.py:359 quay_cut
      0.676    1.067   319526  actors.py:872 _near
      0.666    0.897     6414  transit.py:1016 _near
      0.656    0.688     1500  hud.py:263 draw_labels
      0.523    0.523  5780193  ~:0 <built-in method builtins.getattr>
      0.508    2.501     1500  hud.py:477 draw
      0.469    0.469  4054027  ~:0 <built-in method builtins.max>
      0.441    0.441  2902724  ~:0 <built-in method raylib._raylib_cffi.rlVertex3f>
      0.437    0.437  7583257  ~:0 <built-in method builtins.abs>
      0.427    0.427  3766051  ~:0 <built-in method builtins.min>
      0.384    0.681     1500  actors.py:5571 _traffic_crashes
      0.378    0.711    99988  actors.py:1467 _traffic_danger
      0.369    0.475   342090  world.py:684 edges_near
      0.365    0.673     1500  fx.py:113 draw
      0.352    1.086     1500  trafficproc.py:351 step
      0.351    0.569     1500  kids.py:23 update
      0.340    0.340    26336  ~:0 <built-in method raylib._raylib_cffi.DrawMeshInstanced>
      0.336    0.336     1500  ~:0 <built-in method raylib._raylib_cffi.EndDrawing>
      0.333    0.333  3758289  ~:0 <built-in method math.hypot>
      0.330    0.330  1509894  hud.py:631 to_mm
      0.328    0.531     1500  selfie.py:80 tunnel
      0.316    0.316  3662404  ~:0 <built-in method builtins.divmod>
      0.314    1.180    10783  actors.py:751 collide_static
      0.312    0.312  3788340  ~:0 <built-in method math.floor>
[perf] hitch frame 401: 98.9 ms  sim 72.3, render 17.5, actors.Peds.update 9.3, render._decals 6.1
[perf] wrote D:\GTA\logs\perf_s3_top_prof.json
[perf] s4_chase: 1500 frames  mean 25.93 ms  median 24.8  p95 33.72  worst 70.03  = 38.6 fps  cores busy 0.98 of 20
[perf] per frame (ms, calls = draw calls): calls 639.98, calls_render 490.61, calls_render._actors 210.53, calls_farprep 147.3, calls_render._draw_vehicle_models 127.71, calls_render._draw_ped_models 80.81, calls_render._proj_shadow 60.98, calls_render.flush 31.77, render 10.04, sim 9.04, render._actors 3.95, actors.Peds.update 2.71, calls_sun 2.07, calls_sunshadow._draw_depth 2.07, farprep 1.82, transit.Transit.update 1.82, render._draw_vehicle_models 1.65, night 1.3, night.draw 1.29, hud 1.28, render._decals 1.05, calls_render._overview 1.0, trafficproc.step 0.91, render._shadow_batch 0.77, night._glow 0.73, render._draw_ped_models 0.72, render._proj_shadow 0.61, render.flush 0.45, selfie.sky 0.45, signals.draw 0.42, birds.Birds.update 0.34, night._seen 0.34, swap 0.33, actors._traffic_crashes 0.31, dogs.Dogs.update 0.31, stream 0.24, present.end 0.22, fx.draw 0.21, kids.Kids.update 0.18, rentals.Rentals.update 0.16, fx.Particles.update 0.15, places 0.12, actors._parked 0.1, render._visible_meshes 0.08, gloss 0.07, sun 0.07, actors._dispatch 0.06, exhaust 0.05, present.ui_layer 0.05, trains.draw 0.05
[perf] hitch frame 31: 70.0 ms  farprep 40.2, sim 14.0, render 9.7, transit.Transit.update 3.6
[perf] wrote D:\GTA\logs\perf_s4_chase.json
[perf] s4_chase_prof: 1500 frames  mean 81.0 ms  median 77.62  p95 109.36  worst 166.35  = 12.3 fps  cores busy 1.0 of 20
[perf] per frame (ms, calls = draw calls): calls 909.32, calls_render 545.47, calls_farprep 358.41, calls_render._actors 258.65, render 33.82, sim 27.5, render._actors 10.87, render._decals 10.85, actors.Peds.update 10.03, farprep 8.63, calls_sun 5.44, calls_sunshadow._draw_depth 5.44, hud 4.21, night 2.4, night.draw 2.38, trafficproc.step 1.64, calls_render._overview 1.0, swap 0.42, stream 0.39, sun 0.16, gloss 0.15, effects 0.13, exhaust 0.12, places 0.11, escapes 0.05
[perf] top functions (calls, own ms/frame, total ms/frame):
      4.951   12.741  2694044  world.py:458 ground_y
      3.643    3.643  1190308  ~:0 <built-in method raylib._raylib_cffi.DrawModel>
      3.597    6.067  2814412  world.py:880 _road_surface_height
      3.394    3.394 23343233  ~:0 <method 'get' of 'dict' objects>
      1.812   10.452     1500  render.py:894 _decals
      1.654    1.654  8369941  ~:0 <built-in method raylib._raylib_cffi.rlVertex3f>
      1.615    1.615  2837484  world.py:359 quay_cut
      1.502    9.713     1500  actors.py:1807 update
      1.388    1.929     8140  transit.py:1016 _near
      1.349    2.461    29225  crews.py:658 _cone
      1.303    3.618   940813  __init__.py:47 wrapped_func
      1.231    1.611   190078  render.py:56 half
      1.167    1.167  3581225  ~:0 <method 'new' of '_cffi_backend.FFI' objects>
      1.042    7.696     1114  buildinglod.py:143 _capture
      1.012    1.012  8527509  ~:0 <built-in method builtins.getattr>
      0.957    1.510   322269  actors.py:872 _near
      0.910    1.977  2520242  fastrl.py:61 make
      0.786    0.786  9212082  ~:0 <built-in method builtins.len>
      0.764    0.765    54565  ~:0 <built-in method raylib._raylib_cffi.UploadMesh>
      0.764    0.766  4447687  ~:0 <built-in method builtins.max>
      0.746    4.082     1500  hud.py:477 draw
      0.721    0.721  8973181  ~:0 <built-in method builtins.abs>
      0.713    0.713  1321002  __init__.py:106 is_cdata
      0.684    9.775     1500  render.py:1042 _actors
      0.666    0.666  5628824  ~:0 <built-in method builtins.divmod>
      0.640    1.171    93621  actors.py:1467 _traffic_danger
      0.629    0.629  5671444  ~:0 <built-in method math.floor>
      0.622    0.637  3617700  ~:0 <built-in method builtins.min>
      0.596    0.596  4953394  ~:0 <built-in method math.cos>
      0.595    2.435   116892  buildinglod.py:261 draw
[perf] wrote D:\GTA\logs\perf_s4_chase_prof.json
[perf] s4_top: 1500 frames  mean 25.83 ms  median 25.01  p95 34.21  worst 51.55  = 38.7 fps  cores busy 0.69 of 20
[perf] per frame (ms, calls = draw calls): calls 133.13, calls_render 132.36, calls_render._actors 57.85, calls_render._draw_vehicle_models 45.38, calls_render.flush 21.9, calls_render._proj_shadow 13.33, render 12.96, sim 9.08, actors.Peds.update 3.61, calls_render._draw_ped_models 3.4, render._decals 2.32, fx.draw 1.61, transit.Transit.update 1.48, render._actors 1.17, hud 1.06, trafficproc.step 0.79, calls_sun 0.77, calls_sunshadow._draw_depth 0.77, render._draw_vehicle_models 0.63, labels 0.49, night 0.41, night.draw 0.4, render.flush 0.29, dogs.Dogs.update 0.28, birds.Birds.update 0.27, actors._traffic_crashes 0.25, swap 0.23, fx.Particles.update 0.22, kids.Kids.update 0.18, stream 0.16, render._proj_shadow 0.15, present.end 0.12, signals.draw 0.12, night._glow 0.11, rentals.Rentals.update 0.11, actors._parked 0.08, gloss 0.08, places 0.08, smog 0.08, actors._dispatch 0.07, render._visible_meshes 0.07, sun 0.07, present.ui_layer 0.06, render._draw_ped_models 0.06, render._shadow_batch 0.05, trains.draw 0.05
[perf] wrote D:\GTA\logs\perf_s4_top.json
[perf] s4_top_prof: 1500 frames  mean 54.23 ms  median 53.12  p95 68.07  worst 134.48  = 18.4 fps  cores busy 0.83 of 20
[perf] per frame (ms, calls = draw calls): calls 133.51, calls_render 132.52, calls_render._actors 55.72, sim 25.52, render 20.42, actors.Peds.update 11.27, render._decals 6.39, hud 3.29, render._actors 2.37, trafficproc.step 1.32, calls_sun 1.0, calls_sunshadow._draw_depth 1.0, night 0.92, night.draw 0.89, labels 0.78, swap 0.27, smog 0.24, gloss 0.15, stream 0.15, sun 0.11, effects 0.1, exhaust 0.09, places 0.09, dust 0.08, popups 0.08
[perf] top functions (calls, own ms/frame, total ms/frame):
      8.648    8.655     9112  ~:0 <built-in method raylib._raylib_cffi.rlDrawRenderBatchActive>
      3.095    8.041  2076090  world.py:458 ground_y
      2.342    3.906  2202609  world.py:880 _road_surface_height
      2.323    2.323 21619909  ~:0 <method 'get' of 'dict' objects>
      1.616   10.953     1500  actors.py:1807 update
      1.310    1.803     8246  transit.py:1016 _near
      1.152    1.824   463968  actors.py:872 _near
      1.071    6.180     1500  render.py:894 _decals
      0.978    0.978  2142898  world.py:359 quay_cut
      0.910    1.668   139129  actors.py:1467 _traffic_danger
      0.736    0.736  7416954  ~:0 <built-in method builtins.getattr>
      0.725    0.766     1500  hud.py:263 draw_labels
      0.670    0.670 10314605  ~:0 <built-in method builtins.abs>
      0.644    0.645  4879253  ~:0 <built-in method builtins.max>
      0.632    3.235     1500  hud.py:477 draw
      0.582    0.585  4419186  ~:0 <built-in method builtins.min>
      0.535    0.536   150227  ~:0 <built-in method raylib._raylib_cffi.DrawModel>
      0.531    0.531  3126666  ~:0 <built-in method raylib._raylib_cffi.rlVertex3f>
      0.486    0.486  4995328  ~:0 <built-in method math.hypot>
      0.459    0.000     3347  ~:0 <method 'acquire' of '_thread.lock' objects>
      0.457    0.584   367786  world.py:684 edges_near
      0.453    0.721     1500  actors.py:5571 _traffic_crashes
      0.428    0.428  4405218  ~:0 <built-in method builtins.divmod>
      0.422   25.223     1500  actors.py:5623 update
      0.421    0.955     1500  kids.py:23 update
      0.411    1.237     1500  trafficproc.py:351 step
      0.407    0.407  4517324  ~:0 <built-in method math.floor>
      0.384    0.384  1555683  hud.py:631 to_mm
      0.361    0.361  5170674  ~:0 <built-in method builtins.len>
      0.360    0.585     1500  selfie.py:80 tunnel
[perf] hitch frame 1420: 134.5 ms  sim 55.6, render 53.5, actors.Peds.update 32.1, render._decals 25.6
[perf] wrote D:\GTA\logs\perf_s4_top_prof.json
[perf] s5_chase: 1500 frames  mean 26.57 ms  median 25.75  p95 34.92  worst 70.31  = 37.6 fps  cores busy 0.99 of 20
[perf] per frame (ms, calls = draw calls): calls 628.74, calls_render 474.39, calls_render._actors 173.44, calls_farprep 151.07, calls_render._draw_vehicle_models 98.71, calls_render._draw_ped_models 66.49, calls_render._proj_shadow 29.57, calls_render.flush 15.75, render 12.18, sim 8.0, render._actors 4.09, calls_sun 3.28, calls_sunshadow._draw_depth 3.28, render._decals 2.75, actors.Peds.update 2.66, farprep 1.72, transit.Transit.update 1.45, render._draw_vehicle_models 1.31, hud 1.25, render._shadow_batch 1.25, night 1.08, night.draw 1.07, calls_render._overview 1.0, trafficproc.step 0.79, render._draw_ped_models 0.59, night._glow 0.57, signals.draw 0.4, selfie.sky 0.37, swap 0.34, render._proj_shadow 0.33, actors._traffic_crashes 0.3, dogs.Dogs.update 0.27, render.flush 0.25, stream 0.24, present.end 0.23, night._seen 0.2, fx.draw 0.16, kids.Kids.update 0.16, rentals.Rentals.update 0.13, fx.Particles.update 0.12, places 0.1, actors._parked 0.09, render._visible_meshes 0.08, actors._dispatch 0.07, gloss 0.07, sun 0.07, present.ui_layer 0.06, exhaust 0.05, trains.draw 0.05
[perf] hitch frame 815: 70.3 ms  farprep 44.2, render 12.5, sim 8.6, render._actors 4.4
[perf] wrote D:\GTA\logs\perf_s5_chase.json
[perf] s5_chase_prof: 1500 frames  mean 48.06 ms  median 46.83  p95 60.49  worst 107.04  = 20.8 fps  cores busy 0.99 of 20
[perf] per frame (ms, calls = draw calls): calls 655.24, calls_render 481.48, calls_render._actors 180.53, calls_farprep 170.47, render 22.32, sim 16.2, render._actors 6.85, render._decals 6.29, actors.Peds.update 6.06, calls_sun 3.28, calls_sunshadow._draw_depth 3.28, farprep 2.79, hud 2.33, night 1.64, night.draw 1.62, trafficproc.step 1.11, calls_render._overview 1.0, swap 0.27, stream 0.19, places 0.13, gloss 0.11, effects 0.09, sun 0.08, exhaust 0.07
[perf] top functions (calls, own ms/frame, total ms/frame):
      2.989    7.452  2264770  world.py:458 ground_y
      2.105    2.105 21937108  ~:0 <method 'get' of 'dict' objects>
      2.088    2.088   856004  ~:0 <built-in method raylib._raylib_cffi.DrawModel>
      2.066    3.445  2386232  world.py:880 _road_surface_height
      1.121    1.478   263448  render.py:56 half
      1.051    1.051  8262974  ~:0 <built-in method raylib._raylib_cffi.rlVertex3f>
      0.983    6.188     1500  render.py:894 _decals
      0.976    6.004     1500  actors.py:1807 update
      0.942    1.719    30403  crews.py:658 _cone
      0.864    0.864  2394364  world.py:359 quay_cut
      0.724    1.008     7208  transit.py:1016 _near
      0.700    0.700  7391258  ~:0 <built-in method builtins.getattr>
      0.619    0.619  2917459  ~:0 <method 'new' of '_cffi_backend.FFI' objects>
      0.582    1.557   641940  __init__.py:47 wrapped_func
      0.558    0.897   296995  actors.py:872 _near
      0.537    1.160  2273265  fastrl.py:61 make
      0.512    0.512  9353623  ~:0 <built-in method builtins.len>
      0.495    6.420     1500  render.py:1042 _actors
      0.478    2.299     1500  hud.py:477 draw
      0.441    0.441  8417088  ~:0 <built-in method builtins.abs>
      0.425    1.760   122137  buildinglod.py:261 draw
      0.415    0.417  3621962  ~:0 <built-in method builtins.max>
      0.411    2.401     1500  render.py:963 _shadow_batch
      0.391    0.400  3396592  ~:0 <built-in method builtins.min>
      0.389    1.159   144940  garbage.py:371 _draw_one
      0.366    0.638     1500  actors.py:5571 _traffic_crashes
      0.365    1.835     1500  render.py:1362 _draw_vehicle_models
      0.362    0.362  4548230  ~:0 <built-in method math.cos>
      0.358    0.358  4814922  ~:0 <built-in method math.floor>
      0.357    1.026     1500  trafficproc.py:351 step
[perf] wrote D:\GTA\logs\perf_s5_chase_prof.json
[perf] s5_top: 1500 frames  mean 23.97 ms  median 23.75  p95 32.18  worst 38.05  = 41.7 fps  cores busy 0.69 of 20
[perf] per frame (ms, calls = draw calls): calls 93.91, calls_render 92.9, calls_render._actors 30.48, calls_render._draw_vehicle_models 20.11, render 12.02, calls_render.flush 9.51, sim 7.67, calls_render._proj_shadow 7.47, fx.draw 5.66, calls_render._draw_ped_models 5.33, actors.Peds.update 2.55, render._decals 2.33, transit.Transit.update 1.3, hud 1.04, calls_sun 1.01, calls_sunshadow._draw_depth 1.01, render._actors 0.77, trafficproc.step 0.73, night 0.62, night.draw 0.61, labels 0.5, swap 0.43, render._draw_vehicle_models 0.34, signals.draw 0.32, dogs.Dogs.update 0.29, fx.Particles.update 0.29, actors._traffic_crashes 0.26, night._glow 0.26, stream 0.16, render.flush 0.15, kids.Kids.update 0.14, present.end 0.12, rentals.Rentals.update 0.12, services.Services.update 0.12, gloss 0.09, places 0.09, render._proj_shadow 0.09, actors._parked 0.08, actors._dispatch 0.07, night._seen 0.07, render._draw_ped_models 0.07, render._visible_meshes 0.07, sun 0.07, present.ui_layer 0.06, popups 0.05, trains.draw 0.05
[perf] wrote D:\GTA\logs\perf_s5_top.json
[perf] s5_top_prof: 1500 frames  mean 55.08 ms  median 54.69  p95 64.9  worst 87.66  = 18.2 fps  cores busy 0.86 of 20
[perf] per frame (ms, calls = draw calls): calls 100.94, calls_render 99.9, calls_render._actors 37.48, sim 24.37, render 21.2, actors.Peds.update 9.48, render._decals 8.56, hud 3.47, render._actors 1.78, night 1.53, night.draw 1.5, trafficproc.step 1.4, calls_sun 1.04, calls_sunshadow._draw_depth 1.04, labels 0.91, swap 0.31, places 0.18, gloss 0.17, effects 0.13, smog 0.12, sun 0.12, stream 0.11, dust 0.1, popups 0.1, exhaust 0.09
[perf] top functions (calls, own ms/frame, total ms/frame):
      7.427    7.427     9057  ~:0 <built-in method raylib._raylib_cffi.rlDrawRenderBatchActive>
      3.855    9.401  1972889  world.py:458 ground_y
      2.630    4.336  2100937  world.py:880 _road_surface_height
      2.368    2.368 19030390  ~:0 <method 'get' of 'dict' objects>
      1.431    9.202     1500  actors.py:1807 update
      1.268    8.277     1500  render.py:894 _decals
      1.231    1.717     7394  transit.py:1016 _near
      1.078    1.078  2056865  world.py:359 quay_cut
      0.907    1.452   342809  actors.py:872 _near
      0.869    0.895     1500  hud.py:263 draw_labels
      0.784    0.784  6824338  ~:0 <built-in method builtins.getattr>
      0.711    3.422     1500  hud.py:477 draw
      0.657    0.657  8811501  ~:0 <built-in method builtins.abs>
      0.652    0.657  4182829  ~:0 <built-in method builtins.min>
      0.652    0.655  4162938  ~:0 <built-in method builtins.max>
      0.604    0.604  3029588  ~:0 <built-in method raylib._raylib_cffi.rlVertex3f>
      0.534    1.050     1500  actors.py:5571 _traffic_crashes
      0.531    1.005   100991  actors.py:1467 _traffic_danger
      0.513    0.513  4486442  ~:0 <built-in method math.hypot>
      0.512    0.512   119712  ~:0 <built-in method raylib._raylib_cffi.DrawModel>
      0.461   23.790     1500  actors.py:5623 update
      0.460    0.888     1500  kids.py:23 update
      0.458    0.458  4270731  ~:0 <built-in method math.floor>
      0.458    1.316     1500  trafficproc.py:351 step
      0.453    0.600   326437  world.py:684 edges_near
      0.452    0.452  4201874  ~:0 <built-in method builtins.divmod>
      0.443    0.443  1557161  hud.py:631 to_mm
      0.436    1.544    10398  actors.py:751 collide_static
      0.419    0.683     1500  selfie.py:80 tunnel
      0.402    0.804     7398  transit.py:725 drive_body
[perf] wrote D:\GTA\logs\perf_s5_top_prof.json
```
