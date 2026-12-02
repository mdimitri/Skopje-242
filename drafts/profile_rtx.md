# RTX check, build 1283

Normal sessions at s1, car standing, 4x traffic / 3x pedestrians in memory only, 1920x1080 render. Registry preference for python3.12.exe and the venv python.exe read 2 (high performance).
'RTX forced' sets SHIM_MCCOMPAT=0x800000001 for that one process; it saves nothing. The chase 90 s comparison is the first 90 s of the 150 s runs.

## Chase, 150 s

| measure | 1277 Intel (earlier), 10-40 s | 1277 Intel (earlier), last 30 s | 1283 Intel, preference set, 10-40 s | 1283 Intel, preference set, last 30 s | 1283 RTX forced, 10-40 s | 1283 RTX forced, last 30 s |
|---|---|---|---|---|---|---|
| frame ms | 27.7 | 40.7 | 27.1 | 39.2 | 28.0 | 49.3 |
| fps | 36.0 | 24.6 | 37.0 | 25.5 | 35.7 | 20.3 |
| Renderer.draw incl. ms | 9.7 | 15.2 | 9.4 | 14.2 | 8.8 | 17.8 |
| swap ms | 0.3 | 0.3 | 0.3 | 0.3 | 0.1 | 0.1 |
| paint draw ms | 0.9 | 0.9 | 0.9 | 0.7 | 1.2 | 1.3 |
| night draw ms | 2.2 | 7.1 | 2.2 | 6.9 | 2.3 | 9.4 |
| actor drawing (own) ms | 1.5 | 3.6 | 1.5 | 3.1 | 1.3 | 3.5 |
| vehicle models ms | 1.0 | 1.3 | 0.8 | 1.3 | 0.6 | 1.4 |
| ped models ms | 0.7 | 0.8 | 0.7 | 0.8 | 0.5 | 1.1 |
| shadow: far batch ms | 0.5 | 0.6 | 0.5 | 0.6 | 0.6 | 0.8 |
| shadow: projected ms | 0.1 | 0.2 | 0.1 | 0.2 | 0.1 | 0.2 |
| particles draw ms | 0.1 | 1.4 | 0.1 | 0.9 | 0.1 | 1.4 |
| particles update ms | 0.1 | 1.2 | 0.1 | 0.7 | 0.1 | 1.2 |
| pedestrians update ms | 2.9 | 3.6 | 2.8 | 3.6 | 3.0 | 4.5 |
| transit update ms | 1.8 | 1.9 | 1.7 | 1.9 | 1.9 | 2.3 |
| HUD ms | 1.3 | 1.4 | 1.3 | 1.4 | 1.5 | 1.9 |
| cars | 262 | 222 | 262 | 221 | 261 | 222 |
| peds | 226 | 275 | 226 | 268 | 227 | 269 |
| particles | 24 | 517 | 26 | 280 | 26 | 380 |
| paint | 60 | 3885 | 68 | 3273 | 196 | 6000 |
| dark | 0.00 | 0.21 | 0.00 | 0.21 | 0.00 | 0.21 |

## Chase, 60-90 s

| measure | chase, Intel, 60-90 s | chase, RTX forced, 60-90 s |
|---|---|---|
| frame ms | 36.5 | 43.2 |
| fps | 27.4 | 23.2 |
| Renderer.draw incl. ms | 14.1 | 14.1 |
| swap ms | 0.3 | 0.1 |
| paint draw ms | 0.8 | 1.3 |
| night draw ms | 5.4 | 6.8 |
| actor drawing (own) ms | 4.1 | 3.0 |
| vehicle models ms | 1.0 | 1.0 |
| ped models ms | 0.8 | 0.7 |
| shadow: far batch ms | 0.5 | 0.6 |
| shadow: projected ms | 0.1 | 0.2 |
| particles draw ms | 0.5 | 0.7 |
| particles update ms | 0.4 | 0.6 |
| pedestrians update ms | 3.2 | 3.7 |
| transit update ms | 1.8 | 2.2 |
| HUD ms | 1.4 | 1.7 |
| cars | 262 | 262 |
| peds | 243 | 247 |
| particles | 173 | 209 |
| paint | 419 | 1152 |
| dark | 0.05 | 0.05 |

## Top view, 90 s

| measure | top, Intel, 10-40 s | top, Intel, 60-90 s | top, RTX forced, 10-40 s | top, RTX forced, 60-90 s |
|---|---|---|---|---|
| frame ms | 24.5 | 27.0 | 16.9 | 23.5 |
| fps | 40.8 | 37.0 | 59.2 | 42.5 |
| Renderer.draw incl. ms | 9.5 | 5.3 | 3.2 | 4.3 |
| swap ms | 0.3 | 0.3 | 0.1 | 0.1 |
| paint draw ms | 0.0 | 0.0 | 0.0 | 0.0 |
| night draw ms | 0.9 | 5.2 | 0.6 | 3.8 |
| actor drawing (own) ms | 0.7 | 0.8 | 0.6 | 0.6 |
| vehicle models ms | 0.7 | 1.0 | 0.2 | 0.4 |
| ped models ms | 0.0 | 0.0 | 0.0 | 0.0 |
| shadow: far batch ms | 0.0 | 0.0 | 0.0 | 0.0 |
| shadow: projected ms | 0.1 | 0.2 | 0.1 | 0.1 |
| particles draw ms | 6.2 | 1.1 | 0.1 | 1.0 |
| particles update ms | 0.1 | 0.5 | 0.1 | 0.9 |
| pedestrians update ms | 3.2 | 3.7 | 3.9 | 3.4 |
| transit update ms | 1.9 | 2.0 | 1.8 | 1.8 |
| HUD ms | 1.5 | 1.6 | 1.2 | 1.3 |
| cars | 262 | 261 | 338 | 262 |
| peds | 225 | 243 | 321 | 247 |
| particles | 22 | 205 | 29 | 365 |
| paint | 8 | 37 | 0 | 4 |
| dark | 0.00 | 0.05 | 0.00 | 0.05 |

## Details

### main
fps per 20 s: 20s 39.0, 40s 36.3, 60s 35.2, 80s 29.3, 100s 24.8, 120s 25.9, 140s 27.0, 150s 25.0
game fps/render ms every 5 s: 38.5/9.2, 41.1/8.1, 38.8/8.2, 37.8/8.9, 36.8/9.3, 36.3/9.9, 36.3/10.1, 36.0/9.9, 35.2/10.4, 34.8/10.7, 35.4/10.7, 35.7/10.6, 31.9/10.5, 30.3/10.6, 31.4/10.5, 25.1/18.1, 20.0/24.8, 25.6/14.5, 26.8/13.2, 26.5/14.2, 26.1/14.1, 26.1/14.2, 25.6/14.5, 25.6/14.4, 26.7/12.6, 26.5/12.6, 27.3/12.2, 27.4/12.2, 26.3/12.8
vsync lines: 10:37:50 [vsync] off (33.7 ms/frame)
errors: 0
- samples while drawing: 20
- game process Intel 3D %: 22-76 (avg 51)
- game process NVIDIA 3D %: 0-0 (avg 0)
- NVIDIA copy %: 0-0 (avg 0)
- game process NVIDIA dedicated MB: 0-0 (avg 0)
- game process Intel shared MB: 997-1435 (avg 1331)
- nvidia-smi memory MiB: 0-0 (avg 0)
- nvidia-smi power W: 6-7 (avg 6)
- nvidia-smi clock MHz: 210-210 (avg 210)
- CPU clock % (0 readings dropped): 101-124 (avg 112)

### rtx
fps per 20 s: 20s 38.8, 40s 33.8, 60s 31.9, 80s 24.8, 100s 20.4, 120s 20.9, 140s 21.0, 150s 20.4
game fps/render ms every 5 s: 35.1/9.0, 41.2/7.4, 40.5/7.3, 38.4/7.8, 36.6/8.5, 33.9/9.6, 32.1/10.1, 33.1/10.0, 32.8/10.3, 31.4/10.7, 31.8/10.6, 31.9/10.6, 28.3/10.8, 24.7/11.4, 24.7/11.8, 22.1/15.7, 20.0/18.7, 19.2/18.6, 20.1/16.1, 22.0/17.5, 21.8/18.0, 20.5/18.9, 20.0/18.7, 21.2/17.4, 19.3/18.6, 20.8/16.6, 22.2/15.6, 21.7/15.7, 21.8/15.6
vsync lines: 10:41:01 [vsync] off (36.2 ms/frame)
errors: 0
- samples while drawing: 20
- game process Intel 3D %: 0-0 (avg 0)
- game process NVIDIA 3D %: 18-28 (avg 24)
- NVIDIA copy %: 0-11 (avg 7)
- game process NVIDIA dedicated MB: 626-1290 (avg 1159)
- game process Intel shared MB: 29-29 (avg 29)
- nvidia-smi memory MiB: 613-1272 (avg 1141)
- nvidia-smi power W: 7-13 (avg 12)
- nvidia-smi clock MHz: 225-945 (avg 588)
- CPU clock % (0 readings dropped): 67-112 (avg 89)

### inteltop
fps per 20 s: 20s 42.4, 40s 40.6, 60s 37.1, 80s 37.0, 90s 36.6
game fps/render ms every 5 s: 44.3/10.0, 41.8/10.2, 40.9/10.0, 41.0/9.7, 42.8/8.3, 40.8/9.0, 38.3/10.7, 41.1/9.6, 37.3/11.5, 37.1/11.3, 37.1/11.9, 36.7/11.5, 36.4/8.3, 39.5/4.2, 36.9/4.6, 36.1/4.8, 31.9/5.9
vsync lines: 10:34:49 [vsync] off (27.4 ms/frame)
errors: 0
- samples while drawing: 12
- game process Intel 3D %: 30-59 (avg 44)
- game process NVIDIA 3D %: 0-0 (avg 0)
- NVIDIA copy %: 0-0 (avg 0)
- game process NVIDIA dedicated MB: 0-0 (avg 0)
- game process Intel shared MB: 736-777 (avg 759)
- nvidia-smi memory MiB: 0-0 (avg 0)
- nvidia-smi power W: 6-6 (avg 6)
- nvidia-smi clock MHz: 210-210 (avg 210)
- CPU clock % (0 readings dropped): 72-116 (avg 88)

### rtxtop
fps per 20 s: 20s 59.1, 40s 59.3, 60s 60.0, 80s 44.8, 90s 40.0
game fps/render ms every 5 s: 58.2/7.9, 60.0/5.6, 60.0/3.7, 58.4/2.6, 57.3/2.7, 59.6/2.8, 60.1/3.3, 60.0/4.3, 59.9/4.5, 59.5/4.1, 60.4/4.0, 60.0/3.8, 52.0/3.8, 43.6/4.0, 46.4/3.7, 38.9/4.7, 34.8/5.4
vsync lines: 10:33:42 [vsync] off (20.1 ms/frame)
errors: 0
- samples while drawing: 12
- game process Intel 3D %: 0-0 (avg 0)
- game process NVIDIA 3D %: 16-20 (avg 17)
- NVIDIA copy %: 10-17 (avg 15)
- game process NVIDIA dedicated MB: 837-843 (avg 840)
- game process Intel shared MB: 29-29 (avg 29)
- nvidia-smi memory MiB: 820-826 (avg 823)
- nvidia-smi power W: 12-14 (avg 13)
- nvidia-smi clock MHz: 435-825 (avg 672)
- CPU clock % (0 readings dropped): 61-113 (avg 95)
