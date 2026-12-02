# What grows with play time (build 1257, s1, chase, 4x traffic / 3x pedestrians)

Measurement only; timing and counters wrapped from outside. Intel Iris Xe, 1920x1080 render. The wrappers add a little overhead.

## Normal session, 120 s, car standing

| normal session s1 | 10-40 s | 90-120 s | change |
|---|---|---|---|
| frame ms | 29.51 | 97.62 | +68.11 |
| swap own ms | 1.39 | 31.39 | +30.00 |
| Crews.draw3d own ms | 1.17 | 15.79 | +14.63 |
| Night.draw own ms | 2.14 | 10.67 | +8.54 |
| Renderer._actors own ms | 1.46 | 5.81 | +4.35 |
| FarView.draw own ms | 0.86 | 2.04 | +1.17 |
| Peds.update own ms | 2.90 | 3.72 | +0.82 |
| Particles.draw own ms | 0.11 | 0.77 | +0.66 |
| Particles.update own ms | 0.07 | 0.58 | +0.51 |
| Renderer._shadow_batch own ms | 1.53 | 1.94 | +0.40 |
| Hud.draw own ms | 1.35 | 1.74 | +0.39 |
| DrawModel calls | 175.00 | 175.00 | +0.00 |
| DrawMeshInstanced calls | 14.44 | 32.92 | +18.48 |
| count paint | 87.15 | 2067.90 | +1980.75 |
| count cones | 15.38 | 10.00 | -5.38 |
| count cars | 261.82 | 257.40 | -4.42 |
| count peds | 225.68 | 246.40 | +20.72 |
| count bodies | 41.82 | 47.90 | +6.08 |
| count particles | 24.47 | 216.00 | +191.53 |
| count ground_marks | 4.53 | 26.00 | +21.47 |
| count meshes_loaded | 34.00 | 34.00 | +0.00 |
| count meshes_drawn | 15.00 | 15.00 | +0.00 |
| count dark | 0.00 | 0.07 | +0.07 |
| private memory MB | 4192.71 | 4398.60 | +205.89 |

Memory (private MB, working set MB), Python objects tracked by gc: [['start', 0.0, [3897, 3506], 13335], ['end', 120.4, [4397, 4134], 104125]]

## Normal session, per 10 s
```
bucket ['0s', '10s', '20s', '30s', '40s', '50s', '60s', '70s', '80s', '90s', '100s', '110s']
frame ms [28.3, 29.8, 29.2, 29.5, 52.7, 76.0, 74.3, 82.4, 81.6, 82.0, 109.4, 106.7]
-- own ms/frame (calls/frame at first->last)
swap                               [1.5, 1.3, 1.3, 1.6, 17.2, 31.6, 31.3, 32.5, 29.6, 30.1, 33.0, 31.6] calls 1->1
Crews.draw3d                       [0.4, 0.7, 1.3, 1.5, 2.7, 7.1, 8.5, 9.7, 11.0, 12.7, 15.3, 20.3] calls 1->1
Night.draw                         [2.2, 2.2, 2.1, 2.1, 2.1, 2.2, 2.2, 5.5, 6.7, 7.0, 12.5, 13.7] calls 1->1
FarView.prepare                    [3.0, 3.2, 3.2, 2.5, 8.0, 3.6, 8.4, 3.6, 2.8, 3.7, 4.9, 0.3] calls 1->1
FarView.draw                       [1.0, 0.6, 0.9, 1.1, 1.2, 1.3, 1.5, 1.6, 1.7, 1.8, 2.0, 2.4] calls 1->1
Renderer._actors                   [1.4, 1.5, 1.4, 1.5, 1.5, 5.3, 1.6, 1.7, 1.8, 2.2, 13.6, 3.0] calls 1->1
Peds.update                        [2.3, 3.1, 2.8, 2.8, 2.8, 3.1, 3.0, 3.4, 3.3, 3.4, 3.6, 4.3] calls 1->1
Particles.draw                     [0.1, 0.1, 0.1, 0.1, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 1.1, 1.2] calls 1->1
Transit.update                     [1.2, 1.8, 1.7, 1.7, 1.5, 1.8, 1.7, 2.0, 1.7, 1.7, 1.9, 2.9] calls 1->1
Particles.update                   [0.0, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.8, 0.9] calls 1->1
Hud.draw                           [1.3, 1.4, 1.3, 1.3, 1.4, 1.5, 1.5, 1.5, 1.5, 1.6, 1.7, 2.0] calls 1->1
Renderer._shadow_batch             [1.3, 1.7, 1.5, 1.5, 1.6, 1.6, 1.6, 1.8, 1.8, 1.9, 1.8, 2.2] calls 1->1
Batch.flush                        [0.2, 0.1, 0.2, 0.3, 0.3, 0.3, 0.4, 0.4, 0.5, 0.5, 0.5, 0.6] calls 1->1
Renderer._draw_vehicle_models      [1.0, 0.9, 0.8, 0.8, 0.9, 0.9, 0.9, 1.1, 1.2, 1.1, 1.1, 1.3] calls 1->1
Signals.draw                       [1.3, 1.3, 1.2, 1.2, 1.2, 1.3, 1.3, 1.3, 1.4, 1.4, 1.3, 1.7] calls 1->1
Renderer._decals                   [0.0, 0.0, 0.0, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.2, 0.3] calls 1->1
Renderer._draw_ped_models          [0.7, 0.8, 0.7, 0.7, 0.8, 0.8, 0.8, 0.9, 0.9, 0.9, 0.9, 1.1] calls 1->1
Renderer._proj_shadow              [0.4, 0.4, 0.4, 0.4, 0.4, 0.5, 0.5, 0.6, 0.6, 0.6, 0.5, 0.7] calls 49->68
-- inclusive
Renderer.draw                      [10.3, 10.5, 10.7, 11.5, 13.1, 25.7, 19.7, 21.9, 27.6, 25.9, 40.7, 37.7]
Renderer._actors                   [4.9, 5.3, 5.0, 5.3, 5.5, 9.6, 5.9, 6.5, 6.8, 7.2, 18.3, 8.8]
Renderer._decals                   [0.0, 0.0, 0.0, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.2, 0.3]
Renderer._garbage                  [1.3, 1.2, 1.1, 1.0, 1.1, 4.9, 1.1, 1.2, 5.4, 1.3, 1.2, 1.4]
Garbage.draw                       [1.1, 1.0, 0.9, 0.9, 1.0, 1.0, 1.0, 1.0, 1.1, 1.1, 1.0, 1.3]
-- raylib calls per frame
#DrawMeshInstanced                 [7.36, 7.48, 15.36, 20.4, 22.4, 23.89, 27.04, 28.78, 29.92, 29.0, 34.04, 37.02]
#DrawModel                         [164.73, 175.0, 175.0, 175.0, 175.0, 175.0, 175.0, 175.0, 175.0, 175.0, 175.0, 175.0]
-- objects (last sample of each bucket)
bodies                             [39, 41, 43, 43, 44, 44, 45, 44, 43, 45, 51, 49]
cars                               [244, 260, 264, 268, 271, 274, 271, 267, 258, 259, 256, 253]
cones                              [8, 14, 19, 12, 18, 14, 8, 6, 5, 11, 10, 7]
convoys                            [1, 2, 3, 3, 3, 3, 3, 3, 2, 3, 3, 2]
dark                               [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.02, 0.03, 0.05, 0.06, 0.08, 0.09]
far_drawn                          [84, 84, 84, 84, 84, 84, 84, 84, 84, 84, 84, 84]
garbage.dents                      [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
garbage.done                       [2, 5, 5, 5, 5, 5, 5, 5, 6, 6, 6, 6]
garbage.emptied                    [2, 4, 4, 4, 4, 4, 4, 4, 5, 5, 5, 5]
garbage.grid                       [11761, 11761, 11761, 11761, 11761, 11761, 11761, 11761, 11761, 11761, 11761, 11761]
garbage.jobs                       [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
garbage.sites                      [14420, 14420, 14420, 14420, 14420, 14420, 14420, 14420, 14420, 14420, 14420, 14420]
ground_marks                       [0, 0, 8, 12, 14, 14, 14, 16, 16, 16, 34, 40]
ground_marks_in_view               [0, 0, 8, 12, 14, 14, 14, 16, 16, 16, 34, 40]
hour                               [17.09, 17.18, 17.27, 17.36, 17.43, 17.48, 17.55, 17.61, 17.66, 17.71, 17.76, 17.8]
meshes_drawn                       [15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15, 15]
meshes_loaded                      [34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 34, 34]
paint                              [9, 46, 124, 174, 758, 1182, 1379, 1545, 1698, 1847, 2209, 2555]
particles                          [6, 16, 27, 29, 29, 45, 112, 43, 50, 54, 485, 153]
peds                               [208, 223, 229, 234, 238, 239, 240, 238, 241, 246, 248, 247]
shots                              [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
wall_marks                         [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
private MB [4157, 4164, 4210, 4247, 4290, 4305, 4326, 4339, 4355, 4397, 4407, 4410]
memory [['start', 0.0, [3897, 3506], 13335], ['end', 120.4, [4397, 4134], 104125]] missing ['Hud.draw_labels']
```

## Traced perf run (autopilot driving), 6000 frames, 600 warm-up, first vs last 1000 measured

Not the same situation: no road paint was laid, traffic was still filling up in the first block, and it drove into wrecks.

frames 5400 mean {'mean': 49.29, 'median': 47.01, 'p95': 71.19, 'worst': 1495.72} errors {}
| measure | first 1000 | last 1000 | change |
| frame ms | 36.09 | 65.18 | +29.09 |
| own ms render/render._decals | 0.22 | 4.26 | +4.04 |
| own ms render/fx.draw | 0.19 | 3.10 | +2.91 |
| own ms sim/actors.Peds.update | 4.74 | 7.65 | +2.90 |
| own ms fx.Particles.update | 0.11 | 2.60 | +2.49 |
| own ms farprep | 2.71 | 0.55 | -2.16 |
| own ms farwindows | 0.00 | 1.62 | +1.62 |
| own ms night/night.draw | 1.41 | 2.92 | +1.51 |
| own ms render | 3.95 | 5.44 | +1.49 |
| own ms sim/services.Services.update | 0.00 | 1.37 | +1.37 |
| own ms night/night.draw/lightmap.windows | 0.00 | 1.33 | +1.33 |
| own ms sim | 3.90 | 5.19 | +1.29 |
| own ms sim/transit.Transit.update | 2.35 | 3.56 | +1.21 |
| own ms night/night.draw/night._beam | 0.00 | 1.17 | +1.17 |
| own ms render/render._actors/render._shadow_batch | 2.13 | 3.23 | +1.09 |
| own ms sim/trafficproc.step | 0.85 | 1.93 | +1.08 |
| own ms night/night.draw/night._glow | 0.88 | 1.83 | +0.95 |
| GPU ms scene | 17.81 | 20.31 | +2.51 |
| GPU ms composite | 2.09 | 1.39 | -0.69 |
| GPU ms overlays | 0.23 | 3.31 | +3.08 |
| GPU ms before sun | 1.54 | 2.40 | +0.87 |
| draw calls calls | 770.58 | 994.97 | +224.39 |
| draw calls calls_render | 561.52 | 620.79 | +59.27 |
| draw calls calls_render._actors | 297.35 | 317.69 | +20.34 |
| draw calls calls_night | 0.00 | 274.00 | +274.00 |
| draw calls calls_farprep | 206.63 | 13.27 | -193.37 |
| draw calls calls_sun | 2.43 | 7.59 | +5.16 |
| method own ms Night.draw | 2.77 | 8.99 | +6.21 |
| method own ms Renderer._decals | 0.23 | 4.27 | +4.04 |
| method own ms Particles.draw | 0.20 | 3.11 | +2.91 |
| method own ms Peds.update | 4.75 | 7.66 | +2.91 |
| method own ms Particles.update | 0.11 | 2.61 | +2.50 |
| method own ms FarView.prepare | 2.69 | 0.53 | -2.16 |
| method own ms FarView.draw | 0.82 | 2.11 | +1.29 |
| method own ms Transit.update | 2.35 | 3.57 | +1.21 |
| method own ms Renderer._shadow_batch | 2.14 | 3.24 | +1.09 |
| method own ms Renderer._draw_vehicle_models | 1.24 | 1.78 | +0.54 |
| method own ms Renderer._actors | 1.90 | 2.27 | +0.36 |
| method own ms Renderer._draw_ped_models | 1.01 | 0.78 | -0.23 |
| method own ms Renderer._proj_shadow | 0.69 | 0.46 | -0.23 |
| method own ms Crews.update | 0.23 | 0.45 | +0.21 |
| raylib calls DrawMeshInstanced | 18.84 | 20.81 | +1.97 |
| raylib calls DrawModel | 176.06 | 146.34 | -29.73 |
| raylib calls rlDrawRenderBatchActive | 11.00 | 11.00 | +0.00 |
| count bodies | 41.76 | 84.18 | +42.42 |
| count cars | 409.03 | 555.21 | +146.18 |
| count cones | 13.74 | 18.48 | +4.75 |
| count convoys | 1.88 | 4.15 | +2.27 |
| count dark | 0.00 | 0.10 | +0.10 |
| count far_drawn | 80.18 | 80.97 | +0.79 |
| count garbage.dents | 0.00 | 1.00 | +1.00 |
| count garbage.done | 4.00 | 9.24 | +5.24 |
| count garbage.emptied | 4.00 | 9.24 | +5.24 |
| count garbage.grid | 11761.00 | 11761.00 | +0.00 |
| count garbage.jobs | 0.00 | 0.00 | +0.00 |
| count garbage.sites | 14420.00 | 14420.00 | +0.00 |
| count ground_marks | 38.41 | 683.94 | +645.53 |
| count ground_marks_in_view | 38.41 | 683.94 | +645.53 |
| count hour | 17.17 | 17.83 | +0.67 |
| count meshes_drawn | 17.26 | 16.06 | -1.20 |
| count meshes_loaded | 37.00 | 42.00 | +5.00 |
| count paint | 0.00 | 0.00 | +0.00 |
| count particles | 32.76 | 897.58 | +864.81 |
| count peds | 362.38 | 545.82 | +183.44 |
| count shots | 0.00 | 0.00 | +0.00 |
| count wall_marks | 0.00 | 0.00 | +0.00 |
| private memory MB | 4410.74 | 5016.45 | +605.72 |
ninths frame [38.0, 35.8, 48.9, 47.4, 45.4, 49.4, 50.6, 60.3, 67.7]
ninths paint [0, 0, 0, 0, 0, 0, 0, 0, 0]
ninths crews [0.5, 0.8, 1.0, 0.9, 0.9, 0.8, 0.9, 0.7, 0.7]
memory [['start', 0.0, [3909, 3522], 13331], ['end', 291.9, [4646, 4433], 251597]]

## Game [fps] lines
```
00:20:19 [scale] render scale 0.85 (26.5 ms/frame, crowd 0.75)
00:20:20 [fps] 33.0 fps, 30.3 ms/frame; main thread CPU 27.6 ms/frame, whole process 0.99 cores, 4 threads; timed parts 27.1 ms: render 11.0, sim 6.9, farprep 3.6, night 2.2, stream 1.6, hud 1.3, sun 0.2, places 0.1; traffic worker 25.8 ms, waited 0.2 ms; cars 182 peds 164 bodies 37; frame thread on CPUs [0, 2, 4, 5, 6, 7, 8, 9, 10, 18, 19]
00:20:23 [scale] render scale 0.70 (26.5 ms/frame, crowd 0.45)
00:20:25 [fps] 37.5 fps, 26.7 ms/frame; main thread CPU 24.9 ms/frame, whole process 0.95 cores, 4 threads; timed parts 23.9 ms: render 9.6, sim 7.7, farprep 2.7, night 2.2, hud 1.3, stream 0.1, places 0.1, gloss 0.1; traffic worker 30.8 ms, waited 0.0 ms; cars 241 peds 207 bodies 39; frame thread on CPUs [0, 1, 2, 3, 4, 5, 6, 8, 9, 10]
00:20:27 [scale] render scale 0.60 (28.1 ms/frame, crowd 0.45)
00:20:30 [fps] 34.2 fps, 29.2 ms/frame; main thread CPU 28.0 ms/frame, whole process 0.97 cores, 4 threads; timed parts 26.9 ms: render 10.3, sim 9.2, farprep 3.5, night 2.2, hud 1.4, stream 0.1, places 0.1, gloss 0.1; traffic worker 33.4 ms, waited 0.0 ms; cars 258 peds 217 bodies 39; frame thread on CPUs [0, 2, 4, 5, 6, 8, 10, 11, 19]
00:20:35 [fps] 33.1 fps, 30.2 ms/frame; main thread CPU 28.5 ms/frame, whole process 0.96 cores, 4 threads; timed parts 27.1 ms: render 10.7, sim 9.4, farprep 2.9, night 2.2, hud 1.4, stream 0.1, places 0.1, gloss 0.1; traffic worker 28.9 ms, waited 0.3 ms; cars 260 peds 223 bodies 41; frame thread on CPUs [0, 2, 3, 4, 5, 6, 7, 8, 9, 11]
00:20:40 [fps] 34.7 fps, 28.8 ms/frame; main thread CPU 28.2 ms/frame, whole process 0.98 cores, 4 threads; timed parts 26.7 ms: render 10.4, sim 9.1, farprep 3.3, night 2.1, hud 1.3, stream 0.1, places 0.1, gloss 0.1; traffic worker 20.5 ms, waited 0.3 ms; cars 262 peds 228 bodies 43; frame thread on CPUs [0, 2, 4, 6, 8, 9, 11]
00:20:45 [fps] 33.7 fps, 29.7 ms/frame; main thread CPU 28.0 ms/frame, whole process 0.96 cores, 4 threads; timed parts 26.5 ms: render 11.0, sim 8.5, farprep 3.1, night 2.1, hud 1.3, stream 0.1, places 0.1, gloss 0.1; traffic worker 24.5 ms, waited 0.3 ms; cars 264 peds 230 bodies 43; frame thread on CPUs [0, 2, 4, 6, 8, 9, 11]
00:20:50 [fps] 34.0 fps, 29.4 ms/frame; main thread CPU 28.0 ms/frame, whole process 0.97 cores, 4 threads; timed parts 26.6 ms: render 11.3, sim 8.8, farprep 2.6, night 2.1, hud 1.3, stream 0.1, places 0.1, gloss 0.1; traffic worker 40.6 ms, waited 0.3 ms; cars 266 peds 232 bodies 43; frame thread on CPUs [0, 2, 4, 6, 9, 11]
00:20:55 [fps] 33.9 fps, 29.5 ms/frame; main thread CPU 27.8 ms/frame, whole process 0.95 cores, 4 threads; timed parts 26.5 ms: render 11.6, sim 8.7, farprep 2.4, night 2.1, hud 1.3, stream 0.1, places 0.1, gloss 0.1; traffic worker 35.4 ms, waited 0.3 ms; cars 268 peds 234 bodies 43; frame thread on CPUs [0, 2, 4, 6, 8, 9, 11]
00:21:00 [fps] 22.7 fps, 44.0 ms/frame; main thread CPU 28.4 ms/frame, whole process 0.65 cores, 4 threads; timed parts 35.7 ms: render 12.1, farprep 11.3, sim 8.5, night 2.1, hud 1.3, stream 0.1, places 0.1, gloss 0.1; traffic worker 30.4 ms, waited 0.3 ms; cars 270 peds 233 bodies 43; frame thread on CPUs [0, 2, 4, 5, 6, 8, 9, 11, 13]
00:21:05 [fps] 16.0 fps, 62.5 ms/frame; main thread CPU 32.6 ms/frame, whole process 0.52 cores, 4 threads; timed parts 30.9 ms: render 14.4, sim 9.1, farprep 3.3, night 2.1, hud 1.5, stream 0.2, sun 0.1, places 0.1; traffic worker 22.3 ms, waited 0.3 ms; cars 272 peds 238 bodies 44; frame thread on CPUs [0, 1, 2, 4, 6, 8, 9, 10, 11]
00:21:10 [fps] 13.3 fps, 74.9 ms/frame; main thread CPU 35.4 ms/frame, whole process 0.47 cores, 4 threads; timed parts 42.4 ms: render 24.9, sim 9.7, farprep 3.7, night 2.2, hud 1.5, stream 0.1, places 0.1, gloss 0.1; traffic worker 25.9 ms, waited 0.3 ms; cars 273 peds 236 bodies 44; frame thread on CPUs [0, 1, 2, 4, 5, 6, 8, 10]
00:21:15 [fps] 13.0 fps, 76.8 ms/frame; main thread CPU 37.2 ms/frame, whole process 0.49 cores, 4 threads; timed parts 43.2 ms: render 26.2, sim 9.4, farprep 3.6, night 2.2, hud 1.5, stream 0.1, places 0.1, gloss 0.1; traffic worker 31.5 ms, waited 0.3 ms; cars 274 peds 239 bodies 44; frame thread on CPUs [0, 1, 2, 4, 6, 8, 10]
00:21:20 [fps] 12.9 fps, 77.2 ms/frame; main thread CPU 37.5 ms/frame, whole process 0.50 cores, 4 threads; timed parts 44.3 ms: render 19.3, farprep 11.7, sim 9.1, night 2.2, hud 1.5, stream 0.1, gloss 0.1, places 0.1; traffic worker 20.5 ms, waited 0.3 ms; cars 274 peds 241 bodies 44; frame thread on CPUs [0, 2, 4, 5, 6, 8, 10]
00:21:25 [fps] 14.0 fps, 71.5 ms/frame; main thread CPU 39.1 ms/frame, whole process 0.55 cores, 4 threads; timed parts 38.9 ms: render 20.1, sim 9.4, farprep 5.3, night 2.2, hud 1.5, stream 0.1, places 0.1, gloss 0.1; traffic worker 18.8 ms, waited 0.3 ms; cars 271 peds 240 bodies 45; frame thread on CPUs [0, 1, 2, 4, 6, 8, 9, 10]
00:21:30 [fps] 13.1 fps, 76.1 ms/frame; main thread CPU 42.9 ms/frame, whole process 0.57 cores, 4 threads; timed parts 42.0 ms: render 21.3, sim 9.8, night 4.6, farprep 3.4, hud 1.5, farwindows 0.7, nightprep 0.3, stream 0.1; traffic worker 30.5 ms, waited 0.3 ms; cars 269 peds 239 bodies 45; frame thread on CPUs [0, 2, 4, 5, 6, 8, 10]
00:21:35 [fps] 11.1 fps, 89.8 ms/frame; main thread CPU 49.1 ms/frame, whole process 0.55 cores, 4 threads; timed parts 46.8 ms: render 22.6, sim 10.0, night 6.5, farprep 3.8, hud 1.6, farwindows 1.2, nightprep 0.6, stream 0.1; traffic worker 35.5 ms, waited 0.3 ms; cars 267 peds 237 bodies 44; frame thread on CPUs [0, 1, 2, 4, 5, 6, 8, 10]
00:21:40 [fps] 11.5 fps, 87.0 ms/frame; main thread CPU 47.4 ms/frame, whole process 0.55 cores, 4 threads; timed parts 55.9 ms: render 31.9, sim 9.5, night 6.6, farprep 4.1, hud 1.5, farwindows 1.3, nightprep 0.6, stream 0.1; traffic worker 20.7 ms, waited 0.3 ms; cars 265 peds 240 bodies 43; frame thread on CPUs [1, 2, 5, 6, 8, 9, 10]
00:21:45 [fps] 13.1 fps, 76.6 ms/frame; main thread CPU 46.2 ms/frame, whole process 0.61 cores, 4 threads; timed parts 45.7 ms: render 23.9, sim 9.6, night 6.8, farprep 1.6, hud 1.5, farwindows 1.3, nightprep 0.6, stream 0.1; traffic worker 39.7 ms, waited 0.3 ms; cars 263 peds 241 bodies 43; frame thread on CPUs [1, 2, 4, 5, 6, 8, 10, 11]
00:21:50 [fps] 12.4 fps, 80.6 ms/frame; main thread CPU 49.1 ms/frame, whole process 0.61 cores, 4 threads; timed parts 49.9 ms: render 25.2, sim 9.7, night 6.9, farprep 4.1, hud 1.6, farwindows 1.4, nightprep 0.6, stream 0.1; traffic worker 30.3 ms, waited 0.3 ms; cars 260 peds 245 bodies 45; frame thread on CPUs [1, 2, 5, 6, 8, 10, 11]
00:21:55 [fps] 11.8 fps, 84.8 ms/frame; main thread CPU 50.8 ms/frame, whole process 0.60 cores, 4 threads; timed parts 51.5 ms: render 27.3, sim 9.7, night 7.1, farprep 3.3, hud 1.6, farwindows 1.4, nightprep 0.6, stream 0.1; traffic worker 24.7 ms, waited 0.3 ms; cars 258 peds 245 bodies 46; frame thread on CPUs [1, 2, 5, 6, 8, 10]
00:22:00 [fps] 8.4 fps, 119.4 ms/frame; main thread CPU 73.3 ms/frame, whole process 0.61 cores, 4 threads; timed parts 84.1 ms: render 45.8, night 18.7, sim 10.7, farprep 4.8, hud 1.6, farwindows 1.4, nightprep 0.6, stream 0.1; traffic worker 27.1 ms, waited 0.3 ms; cars 257 peds 247 bodies 50; frame thread on CPUs [1, 2, 5, 6, 8, 10]
00:22:05 [fps] 9.8 fps, 101.8 ms/frame; main thread CPU 67.8 ms/frame, whole process 0.67 cores, 4 threads; timed parts 66.6 ms: render 37.6, sim 11.7, night 7.4, farprep 5.0, hud 1.7, farwindows 1.6, nightprep 0.7, stream 0.3; traffic worker 99.2 ms, waited 0.3 ms; cars 255 peds 248 bodies 51; frame thread on CPUs [0, 1, 2, 4, 5, 6, 8, 10, 16]
00:22:11 [fps] 10.0 fps, 100.2 ms/frame; main thread CPU 68.6 ms/frame, whole process 0.69 cores, 4 threads; timed parts 67.0 ms: render 37.4, sim 14.4, night 8.4, hud 2.1, farwindows 1.9, nightprep 1.5, stream 0.3, farprep 0.3; traffic worker 65.0 ms, waited 0.4 ms; cars 253 peds 244 bodies 50; frame thread on CPUs [0, 2, 4, 5, 6, 8, 10]
```

## CPU / GPU samples during the normal session
```
00:19:12 cpuperf 102% cpubusy 36% gpu3d 0002013f=1 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:19:20 cpuperf 103% cpubusy 27% gpu3d 0002013f=0 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:19:30 cpuperf 88% cpubusy 42% gpu3d 0002013f=0 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:19:38 cpuperf 87% cpubusy 20% gpu3d 0002013f=5 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:19:47 cpuperf 127% cpubusy 17% gpu3d 0002013f=3 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:19:55 cpuperf 113% cpubusy 19% gpu3d 0002013f=4 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:20:03 cpuperf 106% cpubusy 29% gpu3d 0002013f=6 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:20:12 cpuperf 122% cpubusy 25% gpu3d 0002013f=21 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:20:20 cpuperf 110% cpubusy 38% gpu3d 0002013f=47 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:20:28 cpuperf 119% cpubusy 23% gpu3d 0002013f=47 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:20:36 cpuperf 107% cpubusy 24% gpu3d 0002013f=32 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:20:44 cpuperf 109% cpubusy 16% gpu3d 0002013f=53 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:20:52 cpuperf 102% cpubusy 18% gpu3d 0002013f=59 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:21:00 cpuperf 114% cpubusy 20% gpu3d 0002013f=27 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:21:10 cpuperf 104% cpubusy 18% gpu3d 0002013f=23 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:21:18 cpuperf 96% cpubusy 11% gpu3d 0002013f=12 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:21:28 cpuperf 105% cpubusy 19% gpu3d 0002013f=22 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:21:36 cpuperf 85% cpubusy 14% gpu3d 0002013f=13 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:21:46 cpuperf 104% cpubusy 19% gpu3d 0002013f=24 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:21:54 cpuperf 103% cpubusy 19% gpu3d 0002013f=24 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:22:04 cpuperf 100% cpubusy 21% gpu3d 0002013f=18 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
00:22:12 cpuperf 72% cpubusy 27% gpu3d 0002013f=18 00020603=0 0002063e=0 nvidia 0 %, 0 MiB
```
