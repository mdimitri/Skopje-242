# Skopje pigeon

Open `index.html` in Chrome (it needs internet the first time, for three.js). No build step.

| File | What it holds |
|---|---|
| `model.js` | Geometry and 345 bones, about 48,000 triangles. `PigeonModel.build(shape)` |
| `rig.js` | Turns a pose (named channels, degrees and cm) into bone transforms |
| `actions.js` | 121 actions, each a function of time that fills in a pose |
| `player.js` | Playable walking and flying. No drawing or browser code, made to be ported to the game |
| `paint.js` | Paints colour, normal and roughness textures on the GPU |
| `wear.js` | 74 wear effects and where each starts on the slider |
| `birds.js` | 27 Skopje classes, random sampling, names |
| `props.js`, `elements.js` | 217 things around the bird, with the leg ring; food is eaten when pecked |
| `app.js` | Viewer, first-person camera, GLB export |
| `GEMINI_TEXTURES.md` | Prompts for the texture sheets; save the results in `textures/` |

Units are cm, x is forward, y is up, z is the bird's right.

## Using it in the game later

- **Mesh:** "Save this bird as GLB" writes one bird with baked textures and all actions as clips (metres, +Z forward).
- **Control:** call `player.update(dt, input)` every frame. Input is `{fwd, back, left, right, up, fast, hover, rollL, rollR, tumble, spin, free, yaw, pitch}`, with yaw and pitch as mouse movement in degrees. It returns a pose for `rig.apply()` and updates `pos`, `heading`, `look`, `mode` and `label`.
- **Ground:** the player assumes flat ground at y = 0. Real buildings need a height lookup in `ground()`, `air()` and `landing()`.
