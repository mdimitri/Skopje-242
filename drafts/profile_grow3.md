# Growth re-test, paint baked after 3 s (build 1261)

Normal sessions, chase view, car standing, 4x traffic / 3x pedestrians in memory only, 1920x1080 render, borderless, Intel Iris Xe. Same outside timing wrappers as the build 1259 runs (columns marked old).

| measure | old s1 240 s (1259) 10-40 s | old s1 240 s (1259) last 30 s | s1 240 s 10-40 s | s1 240 s last 30 s | old s4 120 s (1259) 10-40 s | old s4 120 s (1259) last 30 s | s4 120 s 10-40 s | s4 120 s last 30 s |
|---|---|---|---|---|---|---|---|---|
| frame ms | 40.2 | 183.6 | 57.6 | 74.1 | 53.6 | 133.4 | 54.1 | 68.3 |
| fps | 24.9 | 5.4 | 17.4 | 13.5 | 18.6 | 7.5 | 18.5 | 14.6 |
| swap ms | 0.4 | 35.5 | 30.4 | 30.4 | 30.3 | 30.4 | 30.2 | 30.4 |
| Crews.draw3d ms | 6.0 | 103.1 | 2.2 | 2.4 | 5.0 | 31.8 | 2.6 | 2.8 |
| Crews._bake_cell ms | 0.0 | 0.0 | 0.0 | 0.1 | 0.0 | 0.0 | 0.0 | 0.1 |
| Night.draw ms | 2.7 | 9.4 | 1.9 | 7.6 | 0.6 | 30.2 | 0.7 | 8.3 |
| actor drawing (own) ms | 1.8 | 1.8 | 1.2 | 1.5 | 0.9 | 1.1 | 0.9 | 1.0 |
| particles draw ms | 0.1 | 0.7 | 0.1 | 1.0 | 0.1 | 0.3 | 0.2 | 0.4 |
| particles update ms | 0.1 | 0.6 | 0.0 | 0.8 | 0.1 | 0.2 | 0.1 | 0.3 |
| ground marks draw ms | 0.0 | 0.5 | 0.0 | 0.5 | 0.0 | 0.2 | 0.0 | 0.0 |
| far view draw ms | 0.9 | 1.7 | 0.5 | 1.7 | 1.0 | 1.1 | 1.1 | 1.2 |
| far view prepare ms | 4.1 | 0.2 | 3.4 | 0.2 | 1.2 | 0.2 | 1.2 | 0.2 |
| pedestrians ms | 3.7 | 2.8 | 2.3 | 2.9 | 1.7 | 3.1 | 2.3 | 3.6 |
| paint | 670 | 8818 | 1044 | 11762 | 766 | 5321 | 762 | 6621 |
| paint_baked | 0 | 154 | 753 | 11445 | 0 | 0 | 604 | 5574 |
| baked_cells | 4 | 6 | 4 | 6 | 3 | 9 | 3 | 9 |
| ground_marks | 1 | 106 | 1 | 110 | 0 | 30 | 2 | 4 |
| particles | 21 | 299 | 18 | 377 | 34 | 95 | 39 | 112 |
| cars | 252 | 231 | 252 | 202 | 176 | 262 | 173 | 252 |
| peds | 213 | 267 | 200 | 284 | 135 | 252 | 151 | 254 |
| dark | 0.00 | 0.17 | 0.00 | 0.29 | 0.00 | 0.05 | 0.00 | 0.09 |
| private memory MB | 4151 | 4387 | 4131 | 4434 | 4039 | 4030 | 4029 | 4033 |

## old s1 240 s (1259)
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

## s1 240 s
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3892, 3506], 13328], ['end', 240.8, [4410, 4152], 143594]]
CPU clock % of nominal: min 68, max 130, last 98. Paint segments at end: 12886
```
01:20:01 15.4 fps, render 16.9 ms, cars 144, peds 123
01:20:03 [scale] render scale 0.85 (54.9 ms/frame, crowd 0.75)
01:20:06 18.5 fps, render 7.9 ms, cars 192, peds 152
01:20:07 [scale] render scale 0.70 (53.9 ms/frame, crowd 0.45)
01:20:11 18.5 fps, render 8.6 ms, cars 235, peds 164
01:20:11 [scale] render scale 0.60 (54.0 ms/frame, crowd 0.45)
01:20:16 18.0 fps, render 8.9 ms, cars 259, peds 190
01:20:21 17.3 fps, render 10.0 ms, cars 261, peds 202
01:20:26 17.3 fps, render 11.1 ms, cars 262, peds 225
01:20:31 16.4 fps, render 12.7 ms, cars 264, peds 230
01:20:36 16.7 fps, render 12.0 ms, cars 266, peds 232
01:20:41 14.6 fps, render 12.7 ms, cars 268, peds 233
01:20:46 16.7 fps, render 12.1 ms, cars 270, peds 232
01:20:51 16.6 fps, render 12.4 ms, cars 271, peds 236
01:20:56 16.9 fps, render 12.0 ms, cars 272, peds 238
01:21:01 16.9 fps, render 10.9 ms, cars 275, peds 240
01:21:06 17.2 fps, render 10.6 ms, cars 272, peds 239
01:21:11 13.1 fps, render 18.6 ms, cars 270, peds 237
01:21:16 15.8 fps, render 10.7 ms, cars 268, peds 239
01:21:21 15.5 fps, render 11.1 ms, cars 265, peds 241
01:21:26 13.9 fps, render 18.0 ms, cars 262, peds 243
01:21:32 13.7 fps, render 11.2 ms, cars 259, peds 247
01:21:37 10.6 fps, render 27.6 ms, cars 257, peds 250
01:21:42 10.3 fps, render 29.3 ms, cars 256, peds 249
01:21:47 12.9 fps, render 14.6 ms, cars 253, peds 248
01:21:52 12.9 fps, render 14.0 ms, cars 251, peds 253
01:21:57 14.1 fps, render 13.9 ms, cars 248, peds 259
01:22:02 14.1 fps, render 14.6 ms, cars 247, peds 258
01:22:07 14.1 fps, render 14.4 ms, cars 244, peds 260
01:22:12 12.5 fps, render 22.9 ms, cars 242, peds 261
01:22:17 14.3 fps, render 15.0 ms, cars 239, peds 266
01:22:22 14.8 fps, render 14.3 ms, cars 237, peds 267
01:22:27 14.7 fps, render 14.6 ms, cars 233, peds 269
01:22:32 11.7 fps, render 14.8 ms, cars 232, peds 270
01:22:37 14.6 fps, render 14.6 ms, cars 229, peds 269
01:22:42 14.8 fps, render 13.2 ms, cars 227, peds 271
01:22:47 15.0 fps, render 12.7 ms, cars 225, peds 271
01:22:52 15.1 fps, render 12.8 ms, cars 222, peds 271
01:22:57 13.5 fps, render 12.8 ms, cars 219, peds 273
01:23:02 15.0 fps, render 12.6 ms, cars 217, peds 274
01:23:07 14.6 fps, render 13.9 ms, cars 213, peds 278
01:23:13 9.6 fps, render 39.6 ms, cars 213, peds 278
01:23:18 7.7 fps, render 49.2 ms, cars 211, peds 276
01:23:23 7.6 fps, render 36.2 ms, cars 210, peds 278
01:23:28 12.5 fps, render 17.0 ms, cars 208, peds 279
01:23:33 12.9 fps, render 14.5 ms, cars 205, peds 282
01:23:38 14.4 fps, render 14.7 ms, cars 203, peds 284
01:23:43 14.3 fps, render 15.2 ms, cars 201, peds 286
01:23:48 14.2 fps, render 15.0 ms, cars 199, peds 288
01:23:53 13.9 fps, render 15.8 ms, cars 196, peds 282
```

## old s4 120 s (1259)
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

## s4 120 s
Memory (label, s, [private MB, working set MB], gc objects): [['start', 0.0, [3858, 3459], 12676], ['end', 120.4, [4039, 3731], 96257]]
CPU clock % of nominal: min 0, max 104, last 89. Paint segments at end: 7369
```
01:25:06 19.7 fps, render 5.4 ms, cars 65, peds 42
01:25:07 [scale] render scale 0.85 (45.2 ms/frame, crowd 0.75)
01:25:11 21.1 fps, render 4.5 ms, cars 104, peds 72
01:25:11 [scale] render scale 0.70 (47.5 ms/frame, crowd 0.45)
01:25:15 [scale] render scale 0.60 (48.5 ms/frame, crowd 0.45)
01:25:16 18.4 fps, render 10.8 ms, cars 130, peds 90
01:25:21 20.2 fps, render 6.2 ms, cars 151, peds 122
01:25:26 20.1 fps, render 7.5 ms, cars 176, peds 157
01:25:31 19.2 fps, render 8.3 ms, cars 198, peds 191
01:25:36 17.0 fps, render 10.5 ms, cars 225, peds 215
01:25:41 16.1 fps, render 15.4 ms, cars 232, peds 234
01:25:46 17.0 fps, render 10.5 ms, cars 247, peds 232
01:25:51 17.4 fps, render 9.9 ms, cars 262, peds 234
01:25:56 17.1 fps, render 10.3 ms, cars 266, peds 236
01:26:01 16.6 fps, render 11.3 ms, cars 274, peds 237
01:26:06 16.8 fps, render 11.1 ms, cars 273, peds 242
01:26:11 16.7 fps, render 10.6 ms, cars 270, peds 247
01:26:16 14.9 fps, render 10.6 ms, cars 263, peds 248
01:26:21 15.2 fps, render 10.2 ms, cars 263, peds 250
01:26:26 14.0 fps, render 12.5 ms, cars 263, peds 251
01:26:31 14.5 fps, render 11.0 ms, cars 260, peds 253
01:26:36 15.2 fps, render 10.1 ms, cars 255, peds 250
01:26:41 15.3 fps, render 10.1 ms, cars 254, peds 253
01:26:46 14.3 fps, render 11.4 ms, cars 252, peds 254
01:26:51 13.5 fps, render 9.8 ms, cars 250, peds 256
01:26:56 15.1 fps, render 9.5 ms, cars 247, peds 257
```

## Baking
| run | real s | crew-clock s | segments at end | baked at end | bake calls | bake ms total / worst frame |
|---|---|---|---|---|---|---|
| s1 240 s | 240 | 172 | 12886 | 12412 | 521 | 228 / 1.9 |
| s4 120 s | 120 | 99 | 7369 | 6415 | 275 | 98 / 2.0 |
One CPU clock sample in the s4 run read 0% and is a bad reading.
