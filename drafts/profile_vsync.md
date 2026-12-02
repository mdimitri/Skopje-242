# Vsync on and off (build 1263)

Normal sessions at s1, chase view, car standing, 150 s each, back to back, Intel Iris Xe. A and B: 4x traffic / 3x pedestrians, 1920x1080 render. C: the player settings (1600x900, 3x / 2x). Overrides in memory only; outside timing wrappers.

| measure | A vsync on 10-40 s | A vsync on last 30 s | B vsync off 10-40 s | B vsync off last 30 s | C vsync off 1600x900 3x/2x 10-40 s | C vsync off 1600x900 3x/2x last 30 s |
|---|---|---|---|---|---|---|
| frame ms | 59.3 | 76.6 | 28.3 | 49.7 | 34.5 | 39.9 |
| fps | 16.9 | 13.1 | 35.3 | 20.1 | 29.0 | 25.0 |
| swap ms | 30.3 | 30.4 | 0.3 | 0.3 | 0.3 | 0.3 |
| Crews.draw3d ms | 2.2 | 3.1 | 0.9 | 1.3 | 2.0 | 1.0 |
| Crews._bake_cell ms | 0.0 | 0.1 | 0.0 | 0.0 | 0.0 | 0.0 |
| Night.draw ms | 1.9 | 6.9 | 2.1 | 8.2 | 3.4 | 6.6 |
| actor drawing (own) ms | 1.3 | 1.4 | 1.4 | 1.9 | 1.6 | 2.0 |
| particles draw ms | 0.1 | 1.8 | 0.1 | 1.2 | 0.1 | 0.9 |
| particles update ms | 0.0 | 0.4 | 0.1 | 1.0 | 0.1 | 0.7 |
| ground marks draw ms | 0.0 | 0.2 | 0.1 | 0.7 | 0.0 | 0.1 |
| far view draw ms | 0.5 | 1.7 | 0.9 | 2.3 | 1.0 | 2.2 |
| far view prepare ms | 3.3 | 5.0 | 2.9 | 0.3 | 3.7 | 0.3 |
| pedestrians ms | 2.4 | 2.9 | 2.8 | 4.2 | 2.6 | 2.9 |
| paint | 951 | 7906 | 87 | 5507 | 367 | 5044 |
| paint_baked | 675 | 7486 | 51 | 5396 | 249 | 4978 |
| baked_cells | 4 | 6 | 4 | 6 | 4 | 6 |
| ground_marks | 2 | 24 | 16 | 101 | 1 | 16 |
| particles | 19 | 167 | 35 | 329 | 20 | 236 |
| cars | 256 | 243 | 262 | 224 | 196 | 167 |
| peds | 207 | 257 | 225 | 268 | 158 | 189 |
| dark | 0.00 | 0.13 | 0.00 | 0.20 | 0.00 | 0.21 |
| private memory MB | 4121 | 4388 | 4185 | 4397 | 4133 | 4384 |

## A vsync on
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3886, 3502], 13302], ['end', 150.6, [4399, 4143], 99554]]
CPU clock % of nominal: min 62, max 114, last 100. Paint segments at end: 9064
```
01:30:54 15.6 fps, render 15.8 ms, cars 162, peds 129
01:30:56 [scale] render scale 0.85 (62.5 ms/frame, crowd 0.75)
01:30:59 16.7 fps, render 13.9 ms, cars 210, peds 153
01:31:00 [scale] render scale 0.70 (62.8 ms/frame, crowd 0.49)
01:31:04 [scale] render scale 0.60 (56.3 ms/frame, crowd 0.45)
01:31:04 17.9 fps, render 9.1 ms, cars 256, peds 175
01:31:09 17.9 fps, render 9.1 ms, cars 259, peds 205
01:31:14 17.2 fps, render 10.0 ms, cars 261, peds 223
01:31:19 17.0 fps, render 11.7 ms, cars 262, peds 228
01:31:24 16.2 fps, render 13.1 ms, cars 264, peds 232
01:31:29 14.8 fps, render 19.0 ms, cars 266, peds 231
01:31:35 13.1 fps, render 21.0 ms, cars 267, peds 233
01:31:40 16.3 fps, render 12.8 ms, cars 269, peds 231
01:31:45 16.1 fps, render 13.4 ms, cars 271, peds 232
01:31:50 16.6 fps, render 12.4 ms, cars 273, peds 238
01:31:55 16.6 fps, render 12.2 ms, cars 274, peds 238
01:32:00 16.8 fps, render 11.5 ms, cars 273, peds 238
01:32:05 16.7 fps, render 10.8 ms, cars 270, peds 236
01:32:10 16.2 fps, render 10.5 ms, cars 267, peds 238
01:32:15 15.6 fps, render 11.1 ms, cars 265, peds 240
01:32:20 14.1 fps, render 11.2 ms, cars 262, peds 241
01:32:25 15.5 fps, render 10.7 ms, cars 259, peds 245
01:32:31 11.2 fps, render 31.6 ms, cars 257, peds 247
01:32:36 12.8 fps, render 20.5 ms, cars 255, peds 249
01:32:41 12.7 fps, render 22.1 ms, cars 253, peds 247
01:32:46 11.4 fps, render 13.6 ms, cars 251, peds 248
01:32:51 13.1 fps, render 21.3 ms, cars 248, peds 252
01:32:56 13.0 fps, render 22.3 ms, cars 247, peds 253
01:33:01 12.9 fps, render 14.7 ms, cars 244, peds 255
01:33:06 12.7 fps, render 15.1 ms, cars 242, peds 259
01:33:11 9.9 fps, render 15.7 ms, cars 240, peds 261
01:33:16 15.1 fps, render 13.6 ms, cars 230, peds 262
```

## B vsync off
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3887, 3506], 13307], ['end', 150.1, [4395, 4138], 159967]]
CPU clock % of nominal: min 70, max 106, last 73. Paint segments at end: 5737
```
01:34:05 [scale] render scale 0.85 (23.5 ms/frame, crowd 0.75)
01:34:06 33.3 fps, render 10.6 ms, cars 196, peds 162
01:34:09 [scale] render scale 0.70 (25.0 ms/frame, crowd 0.45)
01:34:11 39.7 fps, render 9.7 ms, cars 255, peds 215
01:34:13 [scale] render scale 0.60 (27.2 ms/frame, crowd 0.45)
01:34:16 36.5 fps, render 10.0 ms, cars 256, peds 217
01:34:21 37.4 fps, render 10.1 ms, cars 260, peds 221
01:34:26 34.2 fps, render 11.4 ms, cars 262, peds 227
01:34:31 34.2 fps, render 11.3 ms, cars 264, peds 229
01:34:36 35.0 fps, render 11.4 ms, cars 266, peds 231
01:34:41 35.2 fps, render 11.4 ms, cars 268, peds 232
01:34:46 34.6 fps, render 11.8 ms, cars 270, peds 232
01:34:51 33.4 fps, render 12.2 ms, cars 271, peds 238
01:34:56 34.1 fps, render 11.6 ms, cars 275, peds 240
01:35:01 33.2 fps, render 12.1 ms, cars 272, peds 239
01:35:07 27.2 fps, render 14.0 ms, cars 269, peds 239
01:35:12 21.9 fps, render 15.8 ms, cars 265, peds 243
01:35:17 22.2 fps, render 15.8 ms, cars 262, peds 245
01:35:22 21.9 fps, render 18.0 ms, cars 257, peds 249
01:35:27 16.6 fps, render 26.3 ms, cars 256, peds 251
01:35:32 21.3 fps, render 19.5 ms, cars 253, peds 252
01:35:37 17.9 fps, render 17.3 ms, cars 250, peds 259
01:35:42 20.9 fps, render 19.5 ms, cars 247, peds 261
01:35:47 21.4 fps, render 19.3 ms, cars 243, peds 262
01:35:52 19.5 fps, render 19.1 ms, cars 240, peds 263
01:35:57 20.1 fps, render 20.1 ms, cars 236, peds 266
01:36:02 18.7 fps, render 19.1 ms, cars 233, peds 265
01:36:07 22.0 fps, render 17.7 ms, cars 230, peds 264
01:36:12 19.3 fps, render 16.7 ms, cars 227, peds 266
01:36:17 20.8 fps, render 17.7 ms, cars 223, peds 267
01:36:22 21.9 fps, render 17.0 ms, cars 219, peds 268
01:36:27 17.1 fps, render 18.9 ms, cars 217, peds 268
```

## C vsync off 1600x900 3x/2x
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3861, 3466], 13323], ['end', 150.5, [4383, 4119], 159749]]
CPU clock % of nominal: min 61, max 104, last 78. Paint segments at end: 5296
```
01:37:30 23.5 fps, render 15.4 ms, cars 176, peds 145
01:37:30 [scale] render scale 0.85 (36.3 ms/frame, crowd 0.75)
01:37:34 [scale] render scale 0.70 (32.7 ms/frame, crowd 0.45)
01:37:35 31.2 fps, render 11.7 ms, cars 193, peds 154
01:37:38 [scale] render scale 0.60 (27.9 ms/frame, crowd 0.45)
01:37:40 33.7 fps, render 10.6 ms, cars 193, peds 151
01:37:45 26.5 fps, render 13.7 ms, cars 195, peds 154
01:37:50 32.9 fps, render 11.5 ms, cars 196, peds 160
01:37:55 29.5 fps, render 13.4 ms, cars 198, peds 161
01:38:00 22.7 fps, render 16.0 ms, cars 199, peds 162
01:38:05 28.6 fps, render 14.5 ms, cars 201, peds 164
01:38:10 32.0 fps, render 12.8 ms, cars 202, peds 162
01:38:15 30.6 fps, render 12.9 ms, cars 204, peds 166
01:38:20 30.4 fps, render 13.2 ms, cars 206, peds 168
01:38:25 29.8 fps, render 13.1 ms, cars 204, peds 166
01:38:30 26.8 fps, render 13.3 ms, cars 201, peds 167
01:38:35 23.4 fps, render 14.7 ms, cars 199, peds 169
01:38:40 25.4 fps, render 13.6 ms, cars 197, peds 169
01:38:45 23.1 fps, render 13.1 ms, cars 195, peds 173
01:38:50 21.8 fps, render 15.4 ms, cars 192, peds 175
01:38:55 24.3 fps, render 15.3 ms, cars 189, peds 173
01:39:00 26.5 fps, render 14.4 ms, cars 187, peds 177
01:39:05 24.2 fps, render 16.9 ms, cars 184, peds 179
01:39:10 25.3 fps, render 16.4 ms, cars 182, peds 180
01:39:15 25.9 fps, render 15.5 ms, cars 179, peds 184
01:39:20 26.6 fps, render 14.4 ms, cars 176, peds 186
01:39:25 26.0 fps, render 15.0 ms, cars 174, peds 184
01:39:30 25.6 fps, render 15.1 ms, cars 171, peds 188
01:39:35 26.9 fps, render 14.2 ms, cars 169, peds 190
01:39:40 25.5 fps, render 15.0 ms, cars 166, peds 188
01:39:45 21.9 fps, render 15.3 ms, cars 164, peds 189
01:39:50 24.6 fps, render 15.2 ms, cars 161, peds 192
```

## Window, display and every-20-s breakdown
### A: {'win_borderless': {1: 75}, 'win_vsync_flag': {1: 75}, 'win_focused': {1: 75}, 'win_w': {1920: 5, 1632: 2, 1344: 2, 1152: 66}, 'win_h': {1080: 5, 918: 2, 756: 2, 648: 66}, 'refresh_hz': {59: 75}}
crowd targets at end: traffic 1.8, peds 1.35
- t 20: 17.0 fps, frame 59.0, swap 30.3 (median 30.3, p10 29.7), paint 2.2, night 1.9, particles 0.1, cars 258, peds 198, segments 361
- t 40: 16.4 fps, frame 61.2, swap 30.3 (median 30.3, p10 29.7), paint 2.9, night 1.9, particles 0.2, cars 265, peds 230, segments 2382
- t 60: 15.4 fps, frame 64.8, swap 30.4 (median 30.4, p10 29.7), paint 3.2, night 2.0, particles 0.2, cars 272, peds 236, segments 4519
- t 80: 16.6 fps, frame 60.2, swap 30.3 (median 30.3, p10 29.7), paint 1.3, night 2.6, particles 0.2, cars 268, peds 238, segments 5143
- t 100: 14.8 fps, frame 67.7, swap 30.3 (median 30.3, p10 29.7), paint 1.0, night 5.6, particles 0.4, cars 257, peds 247, segments 5603
- t 120: 11.8 fps, frame 84.8, swap 30.3 (median 30.3, p10 29.7), paint 4.1, night 5.7, particles 1.7, cars 248, peds 251, segments 6483
- t 140: 12.5 fps, frame 79.8, swap 30.4 (median 30.3, p10 29.7), paint 3.2, night 7.6, particles 3.0, cars 242, peds 256, segments 8197
- t 150: 13.0 fps, frame 76.8, swap 30.4 (median 30.3, p10 29.7), paint 3.2, night 5.6, particles 0.9, cars 237, peds 263, segments 9064
### B: {'win_borderless': {1: 133}, 'win_vsync_flag': {0: 133}, 'win_focused': {1: 133}, 'win_w': {1920: 5, 1632: 5, 1344: 5, 1152: 118}, 'win_h': {1080: 5, 918: 5, 756: 5, 648: 118}, 'refresh_hz': {59: 133}}
crowd targets at end: traffic 1.8, peds 1.35
- t 20: 36.6 fps, frame 27.3, swap 0.2 (median 0.2, p10 0.2), paint 0.5, night 2.1, particles 0.1, cars 260, peds 222, segments 36
- t 40: 34.7 fps, frame 28.9, swap 0.3 (median 0.2, p10 0.2), paint 1.1, night 2.2, particles 0.3, cars 268, peds 233, segments 190
- t 60: 33.7 fps, frame 29.6, swap 0.3 (median 0.2, p10 0.2), paint 0.8, night 2.1, particles 0.4, cars 272, peds 238, segments 291
- t 80: 23.0 fps, frame 43.5, swap 0.3 (median 0.2, p10 0.2), paint 1.1, night 6.6, particles 1.3, cars 258, peds 248, segments 820
- t 100: 19.2 fps, frame 52.0, swap 0.2 (median 0.2, p10 0.2), paint 2.8, night 8.6, particles 2.6, cars 247, peds 261, segments 2617
- t 120: 20.0 fps, frame 50.1, swap 0.3 (median 0.2, p10 0.2), paint 4.0, night 7.8, particles 2.0, cars 234, peds 265, segments 4949
- t 140: 21.0 fps, frame 47.6, swap 0.3 (median 0.3, p10 0.2), paint 1.6, night 8.1, particles 2.2, cars 220, peds 268, segments 5665
- t 150: 20.3 fps, frame 49.3, swap 0.3 (median 0.3, p10 0.2), paint 0.9, night 8.3, particles 2.3, cars 215, peds 274, segments 5737
### C: {'win_borderless': {1: 134}, 'win_vsync_flag': {0: 134}, 'win_focused': {1: 134}, 'win_w': {1600: 5, 1360: 4, 1120: 4, 960: 121}, 'win_h': {900: 5, 764: 4, 630: 4, 540: 121}, 'refresh_hz': {59: 134}}
crowd targets at end: traffic 1.35, peds 0.9
- t 20: 28.8 fps, frame 34.7, swap 0.3 (median 0.2, p10 0.2), paint 0.9, night 3.0, particles 0.2, cars 195, peds 153, segments 151
- t 40: 28.4 fps, frame 35.2, swap 0.3 (median 0.2, p10 0.2), paint 2.5, night 3.7, particles 0.2, cars 201, peds 164, segments 1096
- t 60: 30.7 fps, frame 32.6, swap 0.3 (median 0.2, p10 0.2), paint 1.2, night 2.7, particles 0.3, cars 205, peds 166, segments 1329
- t 80: 24.6 fps, frame 40.6, swap 0.3 (median 0.2, p10 0.2), paint 1.0, night 6.8, particles 1.2, cars 195, peds 173, segments 1673
- t 100: 24.2 fps, frame 41.3, swap 0.3 (median 0.2, p10 0.2), paint 2.5, night 6.6, particles 0.9, cars 184, peds 177, segments 3162
- t 120: 26.0 fps, frame 38.5, swap 0.3 (median 0.2, p10 0.2), paint 3.0, night 6.5, particles 0.9, cars 174, peds 187, segments 4735
- t 140: 25.0 fps, frame 40.0, swap 0.3 (median 0.2, p10 0.2), paint 1.1, night 6.5, particles 1.6, cars 164, peds 189, segments 5089
- t 150: 24.4 fps, frame 40.9, swap 0.2 (median 0.2, p10 0.2), paint 0.8, night 6.8, particles 1.6, cars 160, peds 190, segments 5296

win_w / win_h above are the render buffer size reported by the game (it shrinks with the render scale), not the physical window. Monitor 1920x1200 at 59 Hz, Windows scaling 125%.
