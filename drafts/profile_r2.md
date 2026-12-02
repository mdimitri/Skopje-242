# Startup timeline and normal session, build 1277

## Startup (one launch of run.bat, with --size 1600x900)

The only argument skips the update question: local git is behind GitHub, so a plain start stops at that question and waits for a click or key. I had no screen access, so progress bar movement, splash picture and radio clicks were NOT observed. Settings now say 1920x1200, so the render size differs from the player's. Log times are when each line appeared on disk.

| s after run.bat | what happened | gap to previous log step |
|---|---|---|
| 0.0 | run.bat started | |
| 0.4 | console window (minimised) | |
| 0.9 | main.py running (crash.log rewritten) | |
| 1.1 | game window visible, never reported 'not responding' | |
| 2.1 | log: CPU line | |
| 6.2 | log: world stale notice | 4.1 |
| 14.2 | log: world read (19005 buildings); four worker processes start | 8.0 |
| 14.6 | log: overview 0.2 s | 0.4 |
| 27.3 | log: startup models 1.00 s. Before it: textures and overview mesh, about 11.6 s | 12.7 |
| 37.9 | log: scooters, building sites, buses, playgrounds (pickups, simulation) | 10.6 |
| 39.0 | log: stray dog hubs | 1.1 |
| 43.0 | log: site meshes 3.5 s | 4.0 |
| 46.9 | log: ready (menu / playable); traffic process | 4.0 |
| 59.0 | window closed by me, exited at once | |

Previous start (this morning 09:45, from its log, measured from the CPU line): stale notice +5 s, world +13, startup models +33, buses +44, site meshes +48, ready +51 s. Today's from the CPU line: +4, +12, +25, +36, +41, +45 s.

Raw events:
```
0.00  run.bat started
   0.10  process cmd pid 27652
   0.25  process cmd pid 30220
   0.38  process python pid 24720
   0.41  visible window: cmd 'Skopje 242' minimised=True
   0.46  process python3.12 pid 6420
   0.87  logs/crash.log rewritten (python main.py running)
   1.13  visible window: python3.12 'Скопје · 242' minimised=False
   2.11  log: 10:10:44 [cpu] 20 logical CPUs, Intel64 Family 6 Model 186 Stepping 2, GenuineIntel; throttling off: process ok, frame thread ok; on AC power; window 
   6.20  log: 10:10:48 [build] world is stale; stages to rebuild: bmesh, graph, props, roads3d, road_controls
  14.16  log: 10:10:56 [game] world: 19005 buildings, 19733 roads, 40129 edges, 284669 trees, 21358 parked cars
  14.17  process python3.12 pid 5344
  14.23  process python3.12 pid 6564
  14.29  process python3.12 pid 18044
  14.35  process python3.12 pid 4244
  14.60  log: 10:10:57 [game] overview 5120px in 0.2s
  27.25  log: 10:11:09 [game] startup models in 1.00s
  36.94  process python3.12 pid 5928
  37.90  log: 10:11:20 [game] rental e-scooters: 564
  37.90  log: 10:11:20 [game] building sites: 302
  37.90  log: 10:11:20 [game] city buses: 48 JSP lines, 376 stops
  37.90  log: 10:11:20 [game] playgrounds / schools / pitches: 429
  38.95  log: 10:11:21 [game] stray dog hubs (kiosks, food places): 467
  42.97  log: 10:11:25 [game] site meshes prepared during loading in 3.53s
  46.93  log: 10:11:29 [game] ready
  46.93  log: 10:11:29 [traffic] AI traffic runs in its own process (pid 5928)
  59.04  closing the game window
  59.05  closed
```

## Normal session at s1, 150 s, 4x traffic / 3x pedestrians (memory only), 1920x1080 render

| measure | build 1267 (last night), 10-40 s | build 1267 (last night), 120-150 s | build 1277, 10-40 s | build 1277, 120-150 s |
|---|---|---|---|---|
| frame ms | 27.0 | 39.9 | 27.7 | 40.7 |
| fps | 37.1 | 25.1 | 36.0 | 24.6 |
| swap ms | 0.3 | 0.2 | 0.3 | 0.3 |
| Renderer.draw incl. ms | 10.4 | 15.0 | 9.7 | 15.2 |
| paint draw ms | 0.8 | 1.2 | 0.9 | 0.9 |
| night draw ms | 2.0 | 7.1 | 2.2 | 7.1 |
| actor drawing (own) ms | 1.4 | 1.7 | 1.5 | 3.6 |
| vehicle models ms | 0.9 | 1.3 | 1.0 | 1.3 |
| ped models ms | 0.7 | 0.9 | 0.7 | 0.8 |
| shadow: far batch ms | 1.6 | 1.6 | 0.5 | 0.6 |
| shadow: projected ms | 0.4 | 0.6 | 0.1 | 0.2 |
| shadow: sun depth pass ms | 0.0 | 0.0 | 0.0 | 0.0 |
| particles draw ms | 0.1 | 1.2 | 0.1 | 1.4 |
| particles update ms | 0.1 | 0.9 | 0.1 | 1.2 |
| pedestrians update ms | 2.7 | 3.5 | 2.9 | 3.6 |
| transit update ms | 1.6 | 1.9 | 1.8 | 1.9 |
| HUD ms | 1.3 | 1.4 | 1.3 | 1.4 |
| model draw calls | 175 | 175 | 175 | 175 |
| instanced draw calls | 13 | 56 | 25 | 62 |
| paint | 41 | 3781 | 60 | 3885 |
| particles | 16 | 369 | 24 | 517 |
| cars | 261 | 221 | 262 | 222 |
| peds | 225 | 269 | 226 | 275 |
| dark | 0.00 | 0.21 | 0.00 | 0.21 |

Build 1267 columns are the first 150 s of last night's 180 s run.

### Build 1277 every 20 s
- t 20: 38.3 fps, frame 26.1, render (inclusive) 8.9, swap 0.3
- t 40: 35.6 fps, frame 28.1, render (inclusive) 10.1, swap 0.3
- t 60: 33.0 fps, frame 30.3, render (inclusive) 11.1, swap 0.4
- t 80: 27.8 fps, frame 36.0, render (inclusive) 13.0, swap 0.3
- t 100: 21.9 fps, frame 45.7, render (inclusive) 19.9, swap 0.3
- t 120: 25.1 fps, frame 39.8, render (inclusive) 15.0, swap 0.3
- t 140: 25.4 fps, frame 39.4, render (inclusive) 13.9, swap 0.3
- t 150: 24.4 fps, frame 41.0, render (inclusive) 15.7, swap 0.3

game fps/render ms every 5 s: 38.5/9.4, 40.8/8.2, 36.9/8.9, 37.4/9.3, 36.3/9.5, 35.1/10.1, 36.1/10.2, 34.7/10.5, 34.7/10.5, 32.8/11.3, 31.2/11.6, 33.4/11.2, 30.3/11.1, 27.4/11.4, 30.0/10.8, 23.7/19.8, 14.8/39.9, 21.5/20.1, 25.8/13.5, 25.4/14.8, 25.8/14.6, 24.8/15.4, 25.1/15.2, 24.9/15.0, 24.9/14.7, 24.9/14.1, 25.5/13.8, 26.3/13.1, 26.0/13.3
vsync/scale lines: 10:12:55 [vsync] off (33.2 ms/frame)
window: {'win_borderless': [1], 'win_vsync_flag': [0, 1], 'win_focused': [1], 'win_w': [1920], 'win_h': [1080]}
CPU clock % of nominal: min 0, max 124, end 110
memory: [['start', 0.0, [3888, 3550], 13321], ['end', 150.3, [4434, 4202], 175151]]
errors: 0
