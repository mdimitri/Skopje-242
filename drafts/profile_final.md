# Adaptive vsync and capped night lights (build 1267)

Normal sessions, chase view, car standing, no SK242_VSYNC set, back to back, Intel Iris Xe. s1 and s4: 4x traffic / 3x pedestrians, 1920x1080 render. Own: the player settings (1600x900, 3x / 2x). Overrides in memory only; outside timing wrappers.

| measure | s1 4x/3x 180 s 10-40 s | s1 4x/3x 180 s last 30 s | s4 4x/3x 150 s 10-40 s | s4 4x/3x 150 s last 30 s | s1 own 1600x900 3x/2x 150 s 10-40 s | s1 own 1600x900 3x/2x 150 s last 30 s |
|---|---|---|---|---|---|---|
| frame ms | 27.0 | 44.3 | 29.6 | 52.9 | 31.4 | 38.9 |
| fps | 37.1 | 22.6 | 33.8 | 18.9 | 31.9 | 25.7 |
| swap ms | 0.3 | 0.3 | 0.3 | 0.3 | 0.3 | 0.3 |
| Crews.draw3d ms | 0.8 | 1.9 | 1.2 | 4.9 | 1.3 | 1.1 |
| Crews._bake_cell ms | 0.0 | 0.1 | 0.0 | 0.1 | 0.0 | 0.0 |
| Night.draw ms | 2.0 | 8.4 | 1.0 | 13.7 | 2.6 | 7.6 |
| actor drawing (own) ms | 1.4 | 4.9 | 1.4 | 1.5 | 1.6 | 2.3 |
| particles draw ms | 0.1 | 1.1 | 0.3 | 0.9 | 0.1 | 0.8 |
| particles update ms | 0.1 | 0.8 | 0.2 | 0.7 | 0.1 | 0.6 |
| ground marks draw ms | 0.1 | 0.2 | 0.1 | 0.5 | 0.0 | 0.4 |
| far view draw ms | 0.9 | 1.8 | 1.5 | 1.3 | 0.9 | 2.1 |
| far view prepare ms | 2.7 | 0.3 | 0.8 | 0.2 | 3.3 | 0.3 |
| pedestrians ms | 2.7 | 3.6 | 3.7 | 5.0 | 2.4 | 2.6 |
| paint | 41 | 4857 | 54 | 7473 | 167 | 4555 |
| paint_baked | 21 | 4641 | 29 | 6760 | 113 | 4484 |
| baked_cells | 4 | 6 | 2 | 11 | 4 | 6 |
| ground_marks | 6 | 43 | 14 | 72 | 2 | 62 |
| particles | 16 | 356 | 42 | 231 | 17 | 209 |
| cars | 261 | 203 | 214 | 224 | 198 | 167 |
| peds | 225 | 278 | 206 | 275 | 158 | 185 |
| dark | 0.00 | 0.29 | 0.00 | 0.20 | 0.00 | 0.21 |
| private memory MB | 4191 | 4399 | 4050 | 4088 | 4136 | 4381 |

## s1 4x/3x 180 s
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3877, 3494], 13302], ['end', 180.8, [4398, 4138], 199234]]
CPU clock % of nominal: min 63, max 107, last 71. Paint segments at end: 5828
```
01:44:12 [vsync] off (76.4 ms/frame)
01:44:13 15.4 fps, render 10.3 ms, cars 142, peds 124
01:44:14 [scale] render scale 0.85 (23.7 ms/frame, crowd 0.75)
01:44:18 43.4 fps, render 8.7 ms, cars 251, peds 192
01:44:18 [scale] render scale 0.70 (23.8 ms/frame, crowd 0.45)
01:44:22 [scale] render scale 0.60 (24.6 ms/frame, crowd 0.45)
01:44:23 40.1 fps, render 9.3 ms, cars 257, peds 217
01:44:28 40.4 fps, render 9.4 ms, cars 258, peds 222
01:44:33 37.1 fps, render 10.2 ms, cars 261, peds 229
01:44:38 35.2 fps, render 11.2 ms, cars 263, peds 231
01:44:43 35.5 fps, render 11.0 ms, cars 266, peds 233
01:44:48 34.7 fps, render 11.1 ms, cars 268, peds 235
01:44:53 35.4 fps, render 11.2 ms, cars 270, peds 235
01:44:58 33.6 fps, render 11.6 ms, cars 272, peds 239
01:45:03 32.5 fps, render 11.9 ms, cars 274, peds 241
01:45:08 33.1 fps, render 12.0 ms, cars 273, peds 240
01:45:13 33.0 fps, render 11.8 ms, cars 269, peds 239
01:45:18 29.5 fps, render 12.0 ms, cars 266, peds 241
01:45:23 30.2 fps, render 12.4 ms, cars 263, peds 243
01:45:28 30.6 fps, render 11.9 ms, cars 259, peds 248
01:45:33 15.0 fps, render 29.8 ms, cars 257, peds 251
01:45:38 22.1 fps, render 20.9 ms, cars 253, peds 249
01:45:43 26.0 fps, render 14.9 ms, cars 250, peds 254
01:45:48 25.5 fps, render 15.9 ms, cars 246, peds 256
01:45:53 25.9 fps, render 15.8 ms, cars 243, peds 258
01:45:58 25.2 fps, render 16.3 ms, cars 239, peds 259
01:46:04 24.5 fps, render 16.9 ms, cars 236, peds 265
01:46:09 24.0 fps, render 16.9 ms, cars 232, peds 267
01:46:14 23.8 fps, render 16.9 ms, cars 228, peds 266
01:46:19 25.0 fps, render 14.8 ms, cars 226, peds 267
01:46:24 25.3 fps, render 14.9 ms, cars 222, peds 270
01:46:29 25.8 fps, render 14.0 ms, cars 218, peds 269
01:46:34 25.4 fps, render 14.4 ms, cars 215, peds 274
01:46:39 24.9 fps, render 15.5 ms, cars 213, peds 272
01:46:44 25.6 fps, render 14.9 ms, cars 209, peds 275
01:46:49 26.3 fps, render 14.4 ms, cars 205, peds 278
01:46:54 24.9 fps, render 15.9 ms, cars 201, peds 280
01:46:59 25.0 fps, render 15.6 ms, cars 198, peds 281
01:47:04 19.3 fps, render 27.4 ms, cars 195, peds 282
```

## s4 4x/3x 150 s
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3863, 3463], 12676], ['end', 150.8, [4090, 3781], 152767]]
CPU clock % of nominal: min 58, max 96, last 79. Paint segments at end: 8832
```
01:48:22 [vsync] off (58.1 ms/frame)
01:48:24 [scale] render scale 0.85 (20.0 ms/frame, crowd 0.75)
01:48:24 26.4 fps, render 6.8 ms, cars 70, peds 51
01:48:28 [scale] render scale 0.70 (26.6 ms/frame, crowd 0.45)
01:48:29 40.1 fps, render 7.8 ms, cars 138, peds 105
01:48:32 [scale] render scale 0.60 (27.6 ms/frame, crowd 0.45)
01:48:34 36.2 fps, render 8.2 ms, cars 175, peds 167
01:48:39 36.3 fps, render 9.8 ms, cars 203, peds 215
01:48:44 36.3 fps, render 9.7 ms, cars 221, peds 225
01:48:49 36.5 fps, render 9.8 ms, cars 238, peds 228
01:48:54 28.2 fps, render 12.6 ms, cars 250, peds 230
01:48:59 29.3 fps, render 12.0 ms, cars 263, peds 232
01:49:04 27.7 fps, render 13.1 ms, cars 270, peds 235
01:49:09 24.1 fps, render 14.9 ms, cars 273, peds 237
01:49:14 25.8 fps, render 14.4 ms, cars 273, peds 241
01:49:19 30.3 fps, render 12.1 ms, cars 271, peds 244
01:49:24 27.4 fps, render 12.1 ms, cars 266, peds 247
01:49:29 19.9 fps, render 16.0 ms, cars 264, peds 249
01:49:34 19.2 fps, render 16.1 ms, cars 260, peds 251
01:49:39 22.8 fps, render 13.4 ms, cars 258, peds 253
01:49:44 20.1 fps, render 14.8 ms, cars 254, peds 252
01:49:49 17.6 fps, render 15.4 ms, cars 253, peds 254
01:49:54 22.7 fps, render 13.1 ms, cars 249, peds 256
01:49:59 21.9 fps, render 13.2 ms, cars 246, peds 254
01:50:04 20.3 fps, render 15.9 ms, cars 242, peds 259
01:50:09 19.0 fps, render 15.3 ms, cars 240, peds 262
01:50:14 18.4 fps, render 16.4 ms, cars 236, peds 264
01:50:19 19.1 fps, render 15.6 ms, cars 233, peds 269
01:50:24 18.9 fps, render 16.4 ms, cars 230, peds 270
01:50:29 20.0 fps, render 16.2 ms, cars 227, peds 275
01:50:34 19.8 fps, render 15.7 ms, cars 221, peds 277
01:50:39 17.8 fps, render 15.9 ms, cars 220, peds 278
01:50:44 19.0 fps, render 16.8 ms, cars 218, peds 278
```

## s1 own 1600x900 3x/2x 150 s
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3857, 3454], 13306], ['end', 150.4, [4381, 4111], 161930]]
CPU clock % of nominal: min 60, max 129, last 83. Paint segments at end: 4726
```
01:52:16 [vsync] off (61.7 ms/frame)
01:52:17 20.2 fps, render 10.8 ms, cars 161, peds 134
01:52:18 [scale] render scale 0.85 (32.4 ms/frame, crowd 0.75)
01:52:22 [scale] render scale 0.70 (31.2 ms/frame, crowd 0.45)
01:52:22 30.6 fps, render 12.2 ms, cars 213, peds 150
01:52:26 [scale] render scale 0.60 (32.5 ms/frame, crowd 0.45)
01:52:27 31.1 fps, render 11.8 ms, cars 194, peds 151
01:52:32 33.5 fps, render 11.0 ms, cars 195, peds 155
01:52:37 33.0 fps, render 11.4 ms, cars 196, peds 160
01:52:42 30.6 fps, render 12.6 ms, cars 198, peds 161
01:52:47 30.8 fps, render 12.9 ms, cars 199, peds 162
01:52:52 32.2 fps, render 12.7 ms, cars 201, peds 164
01:52:57 31.5 fps, render 12.9 ms, cars 203, peds 162
01:53:02 30.0 fps, render 13.5 ms, cars 204, peds 167
01:53:07 32.0 fps, render 12.7 ms, cars 206, peds 168
01:53:12 31.3 fps, render 12.8 ms, cars 205, peds 166
01:53:17 28.5 fps, render 13.0 ms, cars 202, peds 165
01:53:22 26.9 fps, render 12.8 ms, cars 199, peds 166
01:53:27 28.5 fps, render 12.4 ms, cars 197, peds 167
01:53:32 25.6 fps, render 14.1 ms, cars 194, peds 172
01:53:37 16.0 fps, render 25.2 ms, cars 192, peds 171
01:53:42 18.7 fps, render 25.2 ms, cars 190, peds 171
01:53:47 26.1 fps, render 14.8 ms, cars 187, peds 175
01:53:53 25.5 fps, render 15.7 ms, cars 185, peds 176
01:53:58 25.0 fps, render 16.8 ms, cars 182, peds 177
01:54:03 25.1 fps, render 16.8 ms, cars 179, peds 185
01:54:08 23.7 fps, render 17.7 ms, cars 177, peds 186
01:54:13 23.4 fps, render 18.0 ms, cars 175, peds 188
01:54:18 24.6 fps, render 16.8 ms, cars 172, peds 186
01:54:23 26.2 fps, render 14.7 ms, cars 169, peds 187
01:54:28 26.9 fps, render 14.2 ms, cars 167, peds 183
01:54:33 27.5 fps, render 13.5 ms, cars 164, peds 184
01:54:38 28.1 fps, render 13.1 ms, cars 162, peds 188
```

## Every 20 s (from the timing wrappers)
### s1: vsync flag samples {1: 2, 0: 167}, borderless {1: 169}, focused {1: 169}, end crowd targets 1.8/1.35
- t 20: 35.1 fps, frame 28.5 (p95 54), swap 3.3, paint 0.4, night 2.0, particles 0.1, cars 258, peds 222, dark 0.0
- t 40: 35.6 fps, frame 28.1 (p95 35), swap 0.3, paint 1.0, night 2.1, particles 0.1, cars 268, peds 234, dark 0.0
- t 60: 33.7 fps, frame 29.7 (p95 37), swap 0.3, paint 0.7, night 2.1, particles 0.3, cars 272, peds 240, dark 0.01
- t 80: 30.1 fps, frame 33.2 (p95 41), swap 0.2, paint 0.5, night 4.8, particles 0.5, cars 259, peds 248, dark 0.06
- t 100: 22.2 fps, frame 45.0 (p95 65), swap 0.2, paint 1.8, night 6.9, particles 2.7, cars 246, peds 256, dark 0.11
- t 120: 24.9 fps, frame 40.2 (p95 45), swap 0.2, paint 2.7, night 6.4, particles 2.1, cars 232, peds 267, dark 0.17
- t 140: 25.0 fps, frame 40.0 (p95 46), swap 0.2, paint 1.3, night 7.0, particles 2.1, cars 219, peds 269, dark 0.22
- t 160: 25.5 fps, frame 39.2 (p95 44), swap 0.2, paint 1.3, night 6.9, particles 1.8, cars 204, peds 278, dark 0.28
- t 179: 21.0 fps, frame 47.7 (p95 68), swap 0.3, paint 2.1, night 9.5, particles 2.0, cars 194, peds 282, dark 0.33
scale/vsync lines (4): 01:44:12 [vsync] off (76.4 ms/frame) | 01:44:14 [scale] render scale 0.85 (23.7 ms/frame, crowd 0.75) | 01:44:18 [scale] render scale 0.70 (23.8 ms/frame, crowd 0.45) | 01:44:22 [scale] render scale 0.60 (24.6 ms/frame, crowd 0.45)
game fps/render ms every 5 s: 15.4/10.3, 43.4/8.7, 40.1/9.3, 40.4/9.4, 37.1/10.2, 35.2/11.2, 35.5/11.0, 34.7/11.1, 35.4/11.2, 33.6/11.6, 32.5/11.9, 33.1/12.0, 33.0/11.8, 29.5/12.0, 30.2/12.4, 30.6/11.9, 15.0/29.8, 22.1/20.9, 26.0/14.9, 25.5/15.9, 25.9/15.8, 25.2/16.3, 24.5/16.9, 24.0/16.9, 23.8/16.9, 25.0/14.8, 25.3/14.9, 25.8/14.0, 25.4/14.4, 24.9/15.5, 25.6/14.9, 26.3/14.4, 24.9/15.9, 25.0/15.6, 19.3/27.4
errors: 0
### s4: vsync flag samples {1: 2, 0: 122}, borderless {1: 124}, focused {1: 124}, end crowd targets 1.8/1.35
- t 20: 34.8 fps, frame 28.8 (p95 53), swap 2.8, paint 0.7, night 0.9, particles 0.3, cars 205, peds 221, dark 0.0
- t 40: 32.4 fps, frame 30.8 (p95 41), swap 0.3, paint 1.4, night 1.1, particles 0.5, cars 263, peds 232, dark 0.0
- t 60: 27.1 fps, frame 36.9 (p95 48), swap 0.3, paint 2.4, night 1.2, particles 0.8, cars 271, peds 244, dark 0.01
- t 80: 22.3 fps, frame 44.9 (p95 62), swap 0.3, paint 4.3, night 8.2, particles 0.7, cars 258, peds 253, dark 0.07
- t 100: 20.6 fps, frame 48.6 (p95 59), swap 0.3, paint 3.9, night 10.4, particles 0.8, cars 245, peds 254, dark 0.11
- t 120: 19.2 fps, frame 52.1 (p95 69), swap 0.3, paint 3.4, night 12.1, particles 1.9, cars 235, peds 265, dark 0.16
- t 140: 19.1 fps, frame 52.4 (p95 63), swap 0.3, paint 5.0, night 14.0, particles 1.6, cars 221, peds 278, dark 0.22
- t 150: 18.7 fps, frame 53.5 (p95 63), swap 0.3, paint 4.9, night 14.2, particles 1.7, cars 216, peds 279, dark 0.24
scale/vsync lines (4): 01:48:22 [vsync] off (58.1 ms/frame) | 01:48:24 [scale] render scale 0.85 (20.0 ms/frame, crowd 0.75) | 01:48:28 [scale] render scale 0.70 (26.6 ms/frame, crowd 0.45) | 01:48:32 [scale] render scale 0.60 (27.6 ms/frame, crowd 0.45)
game fps/render ms every 5 s: 26.4/6.8, 40.1/7.8, 36.2/8.2, 36.3/9.8, 36.3/9.7, 36.5/9.8, 28.2/12.6, 29.3/12.0, 27.7/13.1, 24.1/14.9, 25.8/14.4, 30.3/12.1, 27.4/12.1, 19.9/16.0, 19.2/16.1, 22.8/13.4, 20.1/14.8, 17.6/15.4, 22.7/13.1, 21.9/13.2, 20.3/15.9, 19.0/15.3, 18.4/16.4, 19.1/15.6, 18.9/16.4, 20.0/16.2, 19.8/15.7, 17.8/15.9, 19.0/16.8
errors: 0
### own: vsync flag samples {1: 2, 0: 134}, borderless {1: 136}, focused {1: 136}, end crowd targets 1.35/0.9
- t 20: 29.2 fps, frame 34.3 (p95 57), swap 3.3, paint 0.7, night 2.6, particles 0.1, cars 195, peds 156, dark 0.0
- t 40: 31.6 fps, frame 31.7 (p95 42), swap 0.3, paint 1.6, night 2.5, particles 0.2, cars 201, peds 164, dark 0.0
- t 60: 31.2 fps, frame 32.1 (p95 42), swap 0.3, paint 1.2, night 2.6, particles 0.2, cars 205, peds 166, dark 0.01
- t 80: 27.1 fps, frame 36.9 (p95 48), swap 0.3, paint 0.8, night 5.4, particles 0.4, cars 194, peds 171, dark 0.06
- t 100: 21.6 fps, frame 46.3 (p95 60), swap 0.3, paint 2.1, night 7.2, particles 1.8, cars 185, peds 176, dark 0.11
- t 120: 24.3 fps, frame 41.2 (p95 46), swap 0.3, paint 3.6, night 6.9, particles 1.5, cars 175, peds 188, dark 0.17
- t 140: 26.3 fps, frame 38.0 (p95 44), swap 0.3, paint 1.2, night 6.8, particles 1.4, cars 164, peds 184, dark 0.22
- t 150: 25.9 fps, frame 38.6 (p95 53), swap 0.3, paint 0.7, night 7.9, particles 1.1, cars 160, peds 187, dark 0.24
scale/vsync lines (4): 01:52:16 [vsync] off (61.7 ms/frame) | 01:52:18 [scale] render scale 0.85 (32.4 ms/frame, crowd 0.75) | 01:52:22 [scale] render scale 0.70 (31.2 ms/frame, crowd 0.45) | 01:52:26 [scale] render scale 0.60 (32.5 ms/frame, crowd 0.45)
game fps/render ms every 5 s: 20.2/10.8, 30.6/12.2, 31.1/11.8, 33.5/11.0, 33.0/11.4, 30.6/12.6, 30.8/12.9, 32.2/12.7, 31.5/12.9, 30.0/13.5, 32.0/12.7, 31.3/12.8, 28.5/13.0, 26.9/12.8, 28.5/12.4, 25.6/14.1, 16.0/25.2, 18.7/25.2, 26.1/14.8, 25.5/15.7, 25.0/16.8, 25.1/16.8, 23.7/17.7, 23.4/18.0, 24.6/16.8, 26.2/14.7, 26.9/14.2, 27.5/13.5, 28.1/13.1
errors: 0
