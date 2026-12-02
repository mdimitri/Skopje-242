# Growth re-test with baked crew paint (build 1259)

Normal sessions, chase view, car standing, 4x traffic / 3x pedestrians in memory only, 1920x1080 render, borderless, Intel Iris Xe. Same outside timing wrappers as the build 1257 run (first two columns).

| measure | old s1 120 s (1257) 10-40 s | old s1 120 s (1257) last 30 s | s1 120 s 10-40 s | s1 120 s last 30 s | s1 240 s 10-40 s | s1 240 s last 30 s | s4 120 s 10-40 s | s4 120 s last 30 s |
|---|---|---|---|---|---|---|---|---|
| frame ms | 29.5 | 97.4 | 65.5 | 107.0 | 40.2 | 183.6 | 53.6 | 133.4 |
| fps | 33.9 | 10.3 | 15.3 | 9.3 | 24.9 | 5.4 | 18.6 | 7.5 |
| swap ms | 1.4 | 31.4 | 30.3 | 30.3 | 0.4 | 35.5 | 30.3 | 30.4 |
| Crews.draw3d ms | 1.2 | 15.7 | 6.2 | 38.9 | 6.0 | 103.1 | 5.0 | 31.8 |
| Crews._bake_cell ms | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| Night.draw ms | 2.1 | 10.6 | 3.4 | 6.0 | 2.7 | 9.4 | 0.6 | 30.2 |
| actor drawing (own) ms | 1.5 | 5.8 | 1.4 | 1.7 | 1.8 | 1.8 | 0.9 | 1.1 |
| particles draw ms | 0.1 | 0.8 | 0.1 | 0.3 | 0.1 | 0.7 | 0.1 | 0.3 |
| particles update ms | 0.1 | 0.6 | 0.0 | 0.2 | 0.1 | 0.6 | 0.1 | 0.2 |
| ground marks draw ms | 0.0 | 0.2 | 0.0 | 0.1 | 0.0 | 0.5 | 0.0 | 0.2 |
| far view draw ms | 0.9 | 2.0 | 0.6 | 1.3 | 0.9 | 1.7 | 1.0 | 1.1 |
| far view prepare ms | 3.0 | 3.0 | 3.8 | 3.7 | 4.1 | 0.2 | 1.2 | 0.2 |
| pedestrians ms | 2.9 | 3.7 | 2.7 | 3.2 | 3.7 | 2.8 | 1.7 | 3.1 |
| paint | 87 | 2068 | 863 | 5113 | 670 | 8818 | 766 | 5321 |
| paint_baked | 0 | 0 | 0 | 0 | 0 | 154 | 0 | 0 |
| baked_cells | 0 | 0 | 3 | 6 | 4 | 6 | 3 | 9 |
| ground_marks | 5 | 26 | 0 | 16 | 1 | 106 | 0 | 30 |
| particles | 24 | 216 | 15 | 73 | 21 | 299 | 34 | 95 |
| cars | 262 | 257 | 255 | 269 | 252 | 231 | 176 | 262 |
| peds | 226 | 246 | 197 | 243 | 213 | 267 | 135 | 252 |
| dark | 0.00 | 0.07 | 0.00 | 0.02 | 0.00 | 0.17 | 0.00 | 0.05 |
| private memory MB | 4193 | 4399 | 4132 | 4266 | 4151 | 4387 | 4039 | 4030 |

## old s1 120 s (1257)
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3897, 3506], 13335], ['end', 120.4, [4397, 4134], 104125]]
CPU clock % of nominal: min 72, max 127, last 72. Paint segments at end: 2555
```
00:20:19 [scale] render scale 0.85 (26.5 ms/frame, crowd 0.75)
00:20:20 33.0 fps, render 11.0 ms, cars 182, peds 164
00:20:23 [scale] render scale 0.70 (26.5 ms/frame, crowd 0.45)
00:20:25 37.5 fps, render 9.6 ms, cars 241, peds 207
00:20:27 [scale] render scale 0.60 (28.1 ms/frame, crowd 0.45)
00:20:30 34.2 fps, render 10.3 ms, cars 258, peds 217
00:20:35 33.1 fps, render 10.7 ms, cars 260, peds 223
00:20:40 34.7 fps, render 10.4 ms, cars 262, peds 228
00:20:45 33.7 fps, render 11.0 ms, cars 264, peds 230
00:20:50 34.0 fps, render 11.3 ms, cars 266, peds 232
00:20:55 33.9 fps, render 11.6 ms, cars 268, peds 234
00:21:00 22.7 fps, render 12.1 ms, cars 270, peds 233
00:21:05 16.0 fps, render 14.4 ms, cars 272, peds 238
00:21:10 13.3 fps, render 24.9 ms, cars 273, peds 236
00:21:15 13.0 fps, render 26.2 ms, cars 274, peds 239
00:21:20 12.9 fps, render 19.3 ms, cars 274, peds 241
00:21:25 14.0 fps, render 20.1 ms, cars 271, peds 240
00:21:30 13.1 fps, render 21.3 ms, cars 269, peds 239
00:21:35 11.1 fps, render 22.6 ms, cars 267, peds 237
00:21:40 11.5 fps, render 31.9 ms, cars 265, peds 240
00:21:45 13.1 fps, render 23.9 ms, cars 263, peds 241
00:21:50 12.4 fps, render 25.2 ms, cars 260, peds 245
00:21:55 11.8 fps, render 27.3 ms, cars 258, peds 245
00:22:00 8.4 fps, render 45.8 ms, cars 257, peds 247
00:22:05 9.8 fps, render 37.6 ms, cars 255, peds 248
00:22:11 10.0 fps, render 37.4 ms, cars 253, peds 244
```

## s1 120 s
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3899, 3517], 13305], ['end', 120.4, [4287, 4002], 70736]]
CPU clock % of nominal: min 93, max 134, last 123. Paint segments at end: 5271
```
01:02:55 16.1 fps, render 12.0 ms, cars 141, peds 122
01:02:57 [scale] render scale 0.85 (56.9 ms/frame, crowd 0.75)
01:03:00 17.6 fps, render 9.6 ms, cars 210, peds 148
01:03:01 [scale] render scale 0.70 (56.1 ms/frame, crowd 0.46)
01:03:05 17.5 fps, render 10.6 ms, cars 254, peds 167
01:03:05 [scale] render scale 0.60 (57.9 ms/frame, crowd 0.45)
01:03:10 16.9 fps, render 11.5 ms, cars 259, peds 187
01:03:15 16.0 fps, render 13.6 ms, cars 260, peds 204
01:03:20 15.0 fps, render 17.5 ms, cars 262, peds 232
01:03:25 12.9 fps, render 20.6 ms, cars 263, peds 229
01:03:30 13.6 fps, render 24.7 ms, cars 265, peds 228
01:03:36 10.4 fps, render 36.6 ms, cars 266, peds 231
01:03:41 11.3 fps, render 39.7 ms, cars 264, peds 232
01:03:46 11.8 fps, render 34.6 ms, cars 268, peds 239
01:03:51 10.1 fps, render 37.9 ms, cars 269, peds 237
01:03:56 9.1 fps, render 60.8 ms, cars 271, peds 238
01:04:01 9.8 fps, render 42.2 ms, cars 271, peds 242
01:04:06 10.8 fps, render 44.1 ms, cars 273, peds 243
01:04:11 9.4 fps, render 56.0 ms, cars 273, peds 244
01:04:16 7.5 fps, render 85.0 ms, cars 275, peds 245
01:04:21 8.4 fps, render 69.8 ms, cars 274, peds 246
01:04:26 8.5 fps, render 68.8 ms, cars 272, peds 243
01:04:31 10.3 fps, render 46.4 ms, cars 267, peds 242
01:04:36 9.9 fps, render 47.0 ms, cars 269, peds 242
01:04:41 9.7 fps, render 47.9 ms, cars 266, peds 243
01:04:46 9.7 fps, render 48.5 ms, cars 263, peds 244
```

## s1 240 s
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3884, 3503], 13346], ['end', 241.8, [4387, 4130], 118087]]
CPU clock % of nominal: min 55, max 152, last 76. Paint segments at end: 8978
```
01:06:10 20.3 fps, render 18.1 ms, cars 151, peds 130
01:06:10 [scale] render scale 0.85 (43.3 ms/frame, crowd 0.75)
01:06:14 [scale] render scale 0.70 (34.4 ms/frame, crowd 0.45)
01:06:15 27.4 fps, render 13.4 ms, cars 201, peds 159
01:06:18 [scale] render scale 0.60 (35.5 ms/frame, crowd 0.45)
01:06:20 28.2 fps, render 13.6 ms, cars 230, peds 184
01:06:25 28.9 fps, render 13.2 ms, cars 254, peds 215
01:06:30 27.9 fps, render 14.6 ms, cars 262, peds 227
01:06:35 25.2 fps, render 17.5 ms, cars 263, peds 227
01:06:40 21.5 fps, render 23.8 ms, cars 266, peds 231
01:06:45 17.9 fps, render 31.3 ms, cars 263, peds 233
01:06:50 16.2 fps, render 36.9 ms, cars 270, peds 233
01:06:55 15.5 fps, render 41.0 ms, cars 271, peds 234
01:07:00 13.1 fps, render 49.3 ms, cars 271, peds 235
01:07:05 13.8 fps, render 48.5 ms, cars 274, peds 239
01:07:10 12.5 fps, render 52.7 ms, cars 274, peds 240
01:07:15 12.2 fps, render 55.8 ms, cars 272, peds 238
01:07:20 12.2 fps, render 55.1 ms, cars 270, peds 238
01:07:25 10.8 fps, render 57.1 ms, cars 268, peds 238
01:07:30 8.3 fps, render 71.9 ms, cars 267, peds 238
01:07:35 8.6 fps, render 71.2 ms, cars 265, peds 240
01:07:40 12.5 fps, render 49.9 ms, cars 263, peds 239
01:07:45 12.1 fps, render 50.9 ms, cars 260, peds 245
01:07:50 10.0 fps, render 61.0 ms, cars 259, peds 246
01:07:55 13.5 fps, render 48.9 ms, cars 257, peds 248
01:08:00 7.9 fps, render 50.5 ms, cars 255, peds 248
01:08:06 7.0 fps, render 70.4 ms, cars 254, peds 249
01:08:11 8.8 fps, render 53.6 ms, cars 252, peds 248
01:08:16 8.0 fps, render 66.5 ms, cars 251, peds 249
01:08:21 7.0 fps, render 56.6 ms, cars 250, peds 252
01:08:26 7.1 fps, render 84.9 ms, cars 249, peds 252
01:08:31 7.7 fps, render 43.6 ms, cars 246, peds 254
01:08:36 7.9 fps, render 58.3 ms, cars 246, peds 254
01:08:41 6.1 fps, render 78.8 ms, cars 245, peds 256
01:08:46 7.9 fps, render 74.0 ms, cars 243, peds 255
01:08:52 6.0 fps, render 82.2 ms, cars 241, peds 257
01:08:57 6.5 fps, render 82.6 ms, cars 241, peds 260
01:09:02 5.9 fps, render 103.4 ms, cars 240, peds 260
01:09:08 8.5 fps, render 54.4 ms, cars 239, peds 265
01:09:13 4.6 fps, render 141.8 ms, cars 238, peds 265
01:09:18 4.4 fps, render 171.8 ms, cars 235, peds 265
01:09:23 5.2 fps, render 134.1 ms, cars 236, peds 267
01:09:28 5.2 fps, render 135.2 ms, cars 234, peds 265
01:09:33 4.5 fps, render 144.5 ms, cars 233, peds 268
01:09:38 3.8 fps, render 176.4 ms, cars 233, peds 268
01:09:43 6.0 fps, render 109.4 ms, cars 232, peds 269
01:09:49 5.2 fps, render 97.8 ms, cars 232, peds 266
01:09:54 6.0 fps, render 108.5 ms, cars 231, peds 267
01:09:59 6.4 fps, render 95.4 ms, cars 229, peds 265
01:10:05 4.9 fps, render 129.7 ms, cars 229, peds 265
```

## s4 120 s
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3860, 3462], 12674], ['end', 120.8, [4031, 3722], 81300]]
CPU clock % of nominal: min 70, max 100, last 86. Paint segments at end: 5886
```
01:11:14 19.8 fps, render 5.0 ms, cars 59, peds 46
01:11:15 [scale] render scale 0.85 (45.6 ms/frame, crowd 0.75)
01:11:19 20.7 fps, render 4.7 ms, cars 103, peds 69
01:11:19 [scale] render scale 0.70 (49.0 ms/frame, crowd 0.45)
01:11:23 [scale] render scale 0.60 (49.1 ms/frame, crowd 0.45)
01:11:24 20.0 fps, render 6.1 ms, cars 137, peds 90
01:11:29 19.5 fps, render 8.1 ms, cars 167, peds 111
01:11:34 19.5 fps, render 10.0 ms, cars 181, peds 140
01:11:39 18.4 fps, render 12.2 ms, cars 204, peds 164
01:11:44 17.4 fps, render 14.8 ms, cars 221, peds 188
01:11:49 17.0 fps, render 15.4 ms, cars 234, peds 214
01:11:54 16.4 fps, render 17.0 ms, cars 243, peds 232
01:11:59 16.1 fps, render 18.1 ms, cars 249, peds 234
01:12:04 15.6 fps, render 19.1 ms, cars 262, peds 236
01:12:09 15.1 fps, render 20.9 ms, cars 271, peds 239
01:12:15 13.2 fps, render 29.2 ms, cars 269, peds 242
01:12:20 13.2 fps, render 23.2 ms, cars 271, peds 247
01:12:25 12.3 fps, render 32.7 ms, cars 270, peds 248
01:12:30 8.9 fps, render 37.2 ms, cars 266, peds 249
01:12:35 8.8 fps, render 27.2 ms, cars 266, peds 249
01:12:40 8.5 fps, render 29.0 ms, cars 265, peds 251
01:12:45 10.4 fps, render 31.2 ms, cars 263, peds 252
01:12:50 7.0 fps, render 54.1 ms, cars 262, peds 252
01:12:55 6.0 fps, render 65.6 ms, cars 262, peds 253
01:13:01 6.9 fps, render 47.3 ms, cars 260, peds 254
01:13:06 7.7 fps, render 74.6 ms, cars 259, peds 254
```

## Why so little is baked
Segments are baked only when 100 s old (DRY_T) on the crews clock, which advances by the capped frame step (at most 0.05 s per frame).
| run | real s | crew-clock s | segments at end | baked at end |
|---|---|---|---|---|
| s1 120 s | 120 | 70 | 5271 | 0 |
| s1 240 s | 240 | 123 | 8978 | 248 (first at 173 s) |
| s4 120 s | 120 | 81 | 5886 | 0 |
