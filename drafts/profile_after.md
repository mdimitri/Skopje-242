# Heavy load before (build 1250) and after (build 1255)

Traffic 4x, pedestrians 3x in memory only, Intel Iris Xe, 1920x1080 window, vsync off, muted, 1800 warm-up and 1500 measured frames, --gpu. One run each.

**Do not read the difference as a code regression.** Code that did not change also ran slower in most 'after' runs (for example s1 top: hud 1.3 to 2.5 ms, labels 0.5 to 1.1 ms), and the processor read 73% of nominal performance afterwards. The PC was most likely slower during these runs. A fair comparison needs both builds run back to back on a cooled machine.

| run | mean ms | p95 | worst | fps | GPU scene ms | cars / peds at end | hud ms (unchanged code) | top 3 CPU before | top 3 CPU after |
|---|---|---|---|---|---|---|---|---|---|
| s1 top | 32.35 -> 50.64 | 39.49 -> 67.72 | 52.4 -> 86.94 | 30.9 -> 19.7 | 12.5 -> 17.4 | 547 / 511 -> 573 / 507 | 1.3 -> 2.5 | actors.Peds.update 7.8, render._draw_vehicle_models 5.0, render 4.2 | actors.Peds.update 10.5, render._draw_vehicle_models 7.1, transit.Transit.update 5.0 |
| s1 chase | 52.22 -> 45.94 | 75.35 -> 59.18 | 137.41 -> 84.25 | 19.1 -> 21.8 | 26.8 -> 16.9 | 523 / 505 -> 594 / 508 | 1.7 -> 1.4 | actors.Peds.update 8.6, render._actors 6.5, render 6.0 | actors.Peds.update 6.3, render._actors 5.7, render 4.4 |
| s2 top | 34.53 -> 38.6 | 42.61 -> 47.51 | 73.46 -> 80.62 | 29.0 -> 25.9 | 14.5 -> 14.6 | 469 / 506 -> 491 / 504 | 1.1 -> 1.6 | render 8.5, actors.Peds.update 7.7, render._draw_vehicle_models 2.8 | actors.Peds.update 7.7, fx.draw 6.1, render._draw_vehicle_models 4.0 |
| s2 chase | 52.83 -> 65.99 | 76.7 -> 93.96 | 131.04 -> 129.52 | 18.9 -> 15.2 | 15.1 -> 16.2 | 485 / 503 -> 539 / 505 | 1.5 -> 2.1 | actors.Peds.update 8.8, farprep 6.0, render 5.2 | actors.Peds.update 9.3, render._actors 8.3, render 5.9 |
| s3 top | 34.38 -> 46.49 | 44.33 -> 55.46 | 54.74 -> 110.1 | 29.1 -> 21.5 | 13.5 -> 17.9 | 435 / 486 -> 449 / 491 | 1.3 -> 2.2 | render 10.6, actors.Peds.update 7.6, render._decals 2.8 | actors.Peds.update 9.0, fx.draw 7.9, render._draw_vehicle_models 3.9 |
| s3 chase | 48.82 -> 57.04 | 78.72 -> 78.43 | 161.94 -> 112.53 | 20.5 -> 17.5 | 16.6 -> 15.0 | 438 / 488 -> 441 / 494 | 1.5 -> 2.2 | actors.Peds.update 7.8, render._actors 5.6, farprep 5.1 | actors.Peds.update 8.9, render._decals 5.4, render 4.9 |
| s4 top | 41.85 -> 52.87 | 51.55 -> 67.88 | 72.64 -> 1873.97 | 23.9 -> 18.9 | 16.7 -> 19.0 | 402 / 512 -> 416 / 516 | 1.5 -> 2.2 | actors.Peds.update 10.0, render 7.4, render._draw_vehicle_models 5.4 | actors.Peds.update 10.1, render._draw_vehicle_models 9.8, sim 5.1 |
| s4 chase | 43.48 -> 71.18 | 65.02 -> 102.86 | 94.24 -> 2052.82 | 23.0 -> 14.0 | 21.0 -> 20.9 | 389 / 492 -> 438 / 502 | 1.5 -> 2.4 | actors.Peds.update 9.0, render 4.3, farprep 3.4 | render._actors 12.4, actors.Peds.update 9.9, render 6.0 |
| s5 top | 34.06 -> 47.97 | 41.4 -> 57.08 | 54.31 -> 142.32 | 29.4 -> 20.8 | n/a -> 17.4 | 596 / 510 -> 564 / 512 | 1.4 -> 2.3 | render 8.6, actors.Peds.update 8.1, transit.Transit.update 2.7 | fx.draw 11.8, actors.Peds.update 9.5, transit.Transit.update 4.1 |
| s5 chase | 50.64 -> 65.05 | 66.17 -> 88.94 | 95.26 -> 141.43 | 19.7 -> 15.4 | 27.9 -> 28.6 | 611 / 521 -> 601 / 521 | 1.6 -> 2.3 | actors.Peds.update 8.4, render 5.0, render._actors 4.0 | actors.Peds.update 9.3, render._actors 7.4, render 6.7 |

Files synced from main: src/actors.py, src/build.txt, src/buildinglod.py, src/main.py. No tools/ file changed, so the world was not rebuilt.

## Normal play (not --test), chase view, 90 s, quality scaler on

Vsync and the 144 fps cap as in the game; car left standing (no input). The scaler value is not logged; at its 0.45 floor the targets would be about 275 cars and 215 pedestrians.

### s1 (0,0)
```
23:53:56 [fps] 12.0 fps, 83.1 ms/frame; main thread CPU 81.2 ms/frame, whole process 0.98 cores, 4 threads; timed parts 80.5 ms: render 55.9, sim 14.0, farprep 4.6, night 3.3, hud 2.1, exhaust 0.1, stream 0.1, places 0.1; traffic worker 37.6 ms, waited 0.5 ms; cars 271 peds 233 bodies 42; frame thread on CPUs [1, 2, 5, 6, 8, 9]
23:53:56 [hitch] 104 ms (car): render 65, sim 22, farprep 7, night 3, hud 3
23:53:56 [hitch] 100 ms (car): render 60, farprep 19, sim 12, night 3, hud 3
23:53:57 [hitch] 110 ms (car): render 75, sim 17, farprep 9, night 3, hud 2
23:53:57 [hitch] 107 ms (car): render 58, farprep 22, sim 16, night 4, hud 3
23:53:59 [hitch] 113 ms (car): render 72, farprep 18, sim 14, hud 3, night 3
23:53:59 [hitch] 105 ms (car): render 75, sim 12, farprep 8, night 4, hud 2
23:54:00 [hitch] 114 ms (car): render 73, farprep 16, sim 16, night 3, hud 2
23:54:00 [hitch] 110 ms (car): render 81, sim 19, night 3, hud 2, farprep 2
23:54:01 [hitch] 104 ms (car): render 59, sim 32, farprep 5, hud 3, night 3
23:54:01 [fps] 11.4 fps, 87.9 ms/frame; main thread CPU 85.0 ms/frame, whole process 0.98 cores, 4 threads; timed parts 85.2 ms: render 59.9, sim 14.3, farprep 5.0, night 3.2, hud 2.1, stream 0.1, exhaust 0.1, places 0.1; traffic worker 34.0 ms, waited 0.5 ms; cars 272 peds 237 bodies 44; frame thread on CPUs [1, 2, 5, 8]
23:54:01 [hitch] 103 ms (car): render 62, sim 18, farprep 13, night 5, hud 3
23:54:04 [hitch] 107 ms (car): render 59, sim 31, farprep 9, night 3, hud 2
23:54:05 [hitch] 102 ms (car): render 55, farprep 29, sim 10, night 3, hud 2
23:54:06 [fps] 11.7 fps, 85.7 ms/frame; main thread CPU 85.0 ms/frame, whole process 1.00 cores, 4 threads; timed parts 83.2 ms: render 58.1, sim 14.0, farprep 5.3, night 3.0, hud 2.1, exhaust 0.1, stream 0.1, places 0.1; traffic worker 29.4 ms, waited 0.5 ms; cars 274 peds 239 bodies 44; frame thread on CPUs [4, 5, 8]
23:54:09 [hitch] 101 ms (car): render 71, sim 19, night 3, hud 2, farprep 2
23:54:09 [hitch] 108 ms (car): render 72, sim 22, night 5, hud 3, farprep 3
23:54:09 [hitch] 105 ms (car): render 69, farprep 13, sim 13, night 3, hud 2
23:54:09 [hitch] 100 ms (car): render 67, sim 17, farprep 6, night 3, hud 2
23:54:10 [hitch] 112 ms (car): render 64, sim 36, farprep 5, night 3, hud 2
23:54:11 [fps] 11.1 fps, 89.8 ms/frame; main thread CPU 89.3 ms/frame, whole process 1.00 cores, 4 threads; timed parts 87.1 ms: render 62.9, sim 14.9, night 3.3, farprep 3.1, hud 2.2, exhaust 0.1, stream 0.1, places 0.1; traffic worker 33.0 ms, waited 0.4 ms; cars 275 peds 240 bodies 44; frame thread on CPUs [2, 4, 8]
23:54:15 [hitch] 106 ms (car): render 58, farprep 25, sim 15, night 3, hud 2
23:54:16 [fps] 11.6 fps, 86.0 ms/frame; main thread CPU 85.8 ms/frame, whole process 1.01 cores, 4 threads; timed parts 83.6 ms: render 59.6, sim 13.3, farprep 4.9, night 3.1, hud 2.1, exhaust 0.1, stream 0.1, places 0.1; traffic worker 30.4 ms, waited 0.4 ms; cars 273 peds 237 bodies 44; frame thread on CPUs [2, 4, 5, 8, 10]
23:54:17 [hitch] 106 ms (car): render 66, sim 16, night 13, hud 5, swap 1
23:54:17 [hitch] 111 ms (car): render 66, sim 34, night 4, hud 2, farprep 1
23:54:21 [fps] 11.9 fps, 84.0 ms/frame; main thread CPU 82.0 ms/frame, whole process 0.99 cores, 4 threads; timed parts 81.5 ms: render 60.1, sim 13.1, night 3.2, farprep 2.4, hud 2.1, stream 0.1, exhaust 0.1, places 0.1; traffic worker 28.0 ms, waited 0.3 ms; cars 271 peds 239 bodies 44; frame thread on CPUs [2, 4, 8]
23:54:22 [hitch] 102 ms (car): render 63, sim 23, farprep 7, night 3, hud 3
23:54:22 [hitch] 105 ms (car): render 68, sim 12, farprep 7, night 3, hud 2
23:54:22 [hitch] 106 ms (car): render 66, farprep 21, sim 12, night 3, hud 2
23:54:22 [hitch] 101 ms (car): render 66, sim 16, farprep 8, night 4, hud 3
23:54:23 [hitch] 142 ms (car): render 63, farprep 55, sim 15, night 3, hud 2
23:54:23 [hitch] 101 ms (car): render 64, sim 18, farprep 10, night 3, hud 3
23:54:24 [hitch] 100 ms (car): render 65, night 12, sim 11, nightprep 3, hud 3, farprep 2
23:54:24 [hitch] 102 ms (car): render 62, sim 15, night 10, farprep 8, hud 2, farwindows 1
23:54:26 [fps] 10.9 fps, 92.2 ms/frame; main thread CPU 90.6 ms/frame, whole process 0.99 cores, 4 threads; timed parts 89.4 ms: render 61.7, sim 13.4, night 5.7, farprep 5.0, hud 2.1, farwindows 0.5, nightprep 0.4, exhaust 0.1; traffic worker 28.0 ms, waited 0.3 ms; cars 269 peds 237 bodies 44; frame thread on CPUs [2, 4, 6, 8]
23:54:28 [hitch] 101 ms (car): render 59, sim 18, farprep 9, night 7, hud 2, farwindows 1
23:54:28 [hitch] 102 ms (car): render 59, sim 18, night 10, farprep 8, hud 2, farwindows 1
23:54:30 [hitch] 101 ms (car): render 57, farprep 22, sim 9, night 7, hud 2, farwindows 1
23:54:30 [hitch] 113 ms (car): render 58, farprep 32, sim 10, night 7, hud 2, farwindows 1
23:54:31 [hitch] 104 ms (car): render 60, sim 16, night 10, hud 8, farwindows 3, nightprep 1
```

### s4 (-1819,-1080)
```
23:55:32 [hitch] 270 ms (car): render 101, sim 88, farprep 54, stream 7, escapes 4, gloss 3
23:55:37 [fps] 32.1 fps, 31.2 ms/frame; main thread CPU 28.7 ms/frame, whole process 0.93 cores, 4 threads; timed parts 27.4 ms: sim 9.0, render 8.9, farprep 3.8, stream 2.1, hud 1.9, night 1.0, sun 0.2, places 0.2; traffic worker 9.2 ms, waited 0.2 ms; cars 87 peds 59 bodies 42; frame thread on CPUs [0, 2, 4, 5, 7, 8, 10]
23:55:42 [fps] 33.0 fps, 30.3 ms/frame; main thread CPU 28.4 ms/frame, whole process 0.95 cores, 4 threads; timed parts 26.1 ms: sim 9.4, render 8.4, farprep 4.5, hud 2.0, night 1.0, places 0.2, stream 0.1, gloss 0.1; traffic worker 16.9 ms, waited 0.3 ms; cars 152 peds 91 bodies 43; frame thread on CPUs [0, 2, 5, 7, 8, 10]
23:55:47 [fps] 27.9 fps, 35.9 ms/frame; main thread CPU 34.4 ms/frame, whole process 0.98 cores, 4 threads; timed parts 32.6 ms: sim 13.2, render 10.3, farprep 4.8, hud 2.2, night 1.3, places 0.2, stream 0.1, gloss 0.1; traffic worker 24.6 ms, waited 0.4 ms; cars 190 peds 133 bodies 44; frame thread on CPUs [0, 2, 5, 7, 8, 9, 10]
23:55:52 [fps] 27.4 fps, 36.5 ms/frame; main thread CPU 35.4 ms/frame, whole process 0.98 cores, 4 threads; timed parts 33.5 ms: sim 14.9, render 12.1, hud 2.3, farprep 2.2, night 1.3, places 0.2, stream 0.1, gloss 0.1; traffic worker 28.4 ms, waited 1.0 ms; cars 211 peds 160 bodies 46; frame thread on CPUs [0, 2, 4, 5, 7, 8, 9, 10]
23:55:57 [fps] 24.3 fps, 41.1 ms/frame; main thread CPU 38.4 ms/frame, whole process 0.95 cores, 4 threads; timed parts 36.5 ms: sim 16.8, render 14.9, hud 2.4, night 1.4, farprep 0.3, places 0.2, stream 0.2, gloss 0.1; traffic worker 28.4 ms, waited 0.5 ms; cars 237 peds 178 bodies 48; frame thread on CPUs [0, 2, 4, 5, 7, 8, 10]
23:56:02 [fps] 21.7 fps, 46.2 ms/frame; main thread CPU 44.9 ms/frame, whole process 0.97 cores, 4 threads; timed parts 42.9 ms: render 19.1, sim 18.8, hud 2.5, night 1.4, farprep 0.3, places 0.2, stream 0.1, gloss 0.1; traffic worker 37.6 ms, waited 0.5 ms; cars 263 peds 190 bodies 48; frame thread on CPUs [0, 2, 4, 5, 7, 8, 10]
23:56:07 [fps] 20.4 fps, 49.1 ms/frame; main thread CPU 48.6 ms/frame, whole process 0.99 cores, 4 threads; timed parts 46.5 ms: render 22.8, sim 18.6, hud 2.5, night 1.4, farprep 0.3, places 0.2, stream 0.1, exhaust 0.1; traffic worker 37.4 ms, waited 0.5 ms; cars 265 peds 207 bodies 48; frame thread on CPUs [2, 4, 8, 10]
23:56:12 [fps] 18.8 fps, 53.1 ms/frame; main thread CPU 52.0 ms/frame, whole process 1.00 cores, 4 threads; timed parts 50.4 ms: render 25.6, sim 19.8, hud 2.4, night 1.3, farprep 0.3, stream 0.3, places 0.2, exhaust 0.1; traffic worker 35.3 ms, waited 0.5 ms; cars 265 peds 216 bodies 48; frame thread on CPUs [2, 4, 5, 8]
23:56:17 [fps] 18.6 fps, 53.6 ms/frame; main thread CPU 53.4 ms/frame, whole process 1.00 cores, 4 threads; timed parts 50.9 ms: render 27.5, sim 18.7, hud 2.4, night 1.3, farprep 0.3, places 0.2, stream 0.1, exhaust 0.1; traffic worker 36.6 ms, waited 0.4 ms; cars 267 peds 222 bodies 48; frame thread on CPUs [0, 2, 4, 5, 8, 10]
23:56:22 [fps] 17.5 fps, 57.2 ms/frame; main thread CPU 56.6 ms/frame, whole process 1.00 cores, 4 threads; timed parts 54.7 ms: render 29.7, sim 20.2, hud 2.4, night 1.3, farprep 0.3, places 0.2, stream 0.1, exhaust 0.1; traffic worker 32.0 ms, waited 0.5 ms; cars 272 peds 234 bodies 48; frame thread on CPUs [0, 4, 8, 10]
23:56:27 [fps] 16.1 fps, 62.1 ms/frame; main thread CPU 61.5 ms/frame, whole process 1.00 cores, 4 threads; timed parts 59.5 ms: render 33.6, sim 20.9, hud 2.5, night 1.4, farprep 0.3, places 0.2, exhaust 0.1, stream 0.1; traffic worker 34.4 ms, waited 0.5 ms; cars 271 peds 240 bodies 50; frame thread on CPUs [4, 5, 8, 10]
23:56:32 [fps] 16.3 fps, 61.3 ms/frame; main thread CPU 60.4 ms/frame, whole process 0.99 cores, 4 threads; timed parts 58.8 ms: render 34.9, sim 19.2, hud 2.3, night 1.3, farprep 0.3, places 0.2, exhaust 0.1, stream 0.1; traffic worker 35.9 ms, waited 0.5 ms; cars 270 peds 241 bodies 49; frame thread on CPUs [2, 4, 8, 9]
23:56:37 [fps] 15.2 fps, 65.9 ms/frame; main thread CPU 65.4 ms/frame, whole process 0.99 cores, 4 threads; timed parts 63.3 ms: render 38.5, sim 20.1, hud 2.4, night 1.3, farprep 0.3, places 0.2, exhaust 0.1, stream 0.1; traffic worker 37.6 ms, waited 0.5 ms; cars 270 peds 246 bodies 51; frame thread on CPUs [4, 9, 11]
23:56:42 [fps] 13.9 fps, 72.0 ms/frame; main thread CPU 71.4 ms/frame, whole process 1.00 cores, 4 threads; timed parts 69.6 ms: render 40.7, sim 19.5, night 5.1, hud 2.3, nightprep 0.5, farwindows 0.4, farprep 0.3, places 0.2; traffic worker 35.6 ms, waited 0.4 ms; cars 268 peds 242 bodies 51; frame thread on CPUs [4, 8, 9]
23:56:47 [fps] 12.5 fps, 79.8 ms/frame; main thread CPU 78.9 ms/frame, whole process 1.00 cores, 4 threads; timed parts 77.4 ms: render 42.3, sim 18.9, night 10.5, hud 2.2, nightprep 1.4, farwindows 1.0, farprep 0.3, places 0.2; traffic worker 36.4 ms, waited 0.4 ms; cars 265 peds 249 bodies 52; frame thread on CPUs [1, 2, 4, 9]
23:56:52 [fps] 12.4 fps, 80.6 ms/frame; main thread CPU 80.1 ms/frame, whole process 1.00 cores, 4 threads; timed parts 78.2 ms: render 45.0, sim 17.5, night 10.6, hud 2.1, nightprep 1.1, farwindows 1.0, farprep 0.3, places 0.2; traffic worker 34.9 ms, waited 0.4 ms; cars 265 peds 248 bodies 51; frame thread on CPUs [0, 4, 9]
23:56:55 [hitch] 103 ms (car): render 48, sim 33, night 14, hud 2, nightprep 1, farwindows 1
23:56:58 [fps] 12.1 fps, 82.9 ms/frame; main thread CPU 81.7 ms/frame, whole process 0.99 cores, 4 threads; timed parts 80.7 ms: render 47.7, sim 17.3, night 10.6, hud 2.1, nightprep 1.0, farwindows 1.0, farprep 0.3, places 0.2; traffic worker 31.8 ms, waited 0.4 ms; cars 263 peds 245 bodies 52; frame thread on CPUs [4, 6, 8, 9, 11]
23:57:01 [hitch] 103 ms (car): render 55, sim 21, night 19, hud 3, nightprep 2
23:57:01 [hitch] 101 ms (car): render 53, sim 24, night 15, hud 2, nightprep 1, farwindows 1
23:57:01 [hitch] 100 ms (car): render 53, sim 27, night 12, hud 3, nightprep 2, farwindows 1
23:57:02 [hitch] 102 ms (car): render 52, sim 26, night 15, hud 3, nightprep 2, farwindows 1
```
