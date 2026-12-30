# Skopje pigeon

Open `index.html` in Chrome (it needs internet the first time, for three.js). No build step.

| File | What it holds |
|---|---|
| `model.js` | Geometry and 345 bones, about 48,000 triangles. `PigeonModel.build(shape)` |
| `rig.js` | Turns a pose (named channels, degrees and cm) into bone transforms |
| `actions.js` | 121 actions, each a function of time that fills in a pose |
| `performer.js` | Plays actions on a bird and smooths every change between them |
| `player.js` | Playable walking and flying. No drawing or browser code, made to be ported to the game |
| `paint.js` | Paints colour, normal and roughness textures on the GPU |
| `wear.js` | 74 wear effects and where each starts on the slider |
| `birds.js` | 27 Skopje classes, random sampling, names |
| `props.js`, `elements.js` | 218 things around the bird, with the leg ring; food is eaten when pecked |
| `neighbours.js` | Sparrow, crow, magpie, dove, rival, hawk and squab from the pigeon builder; chicks, mouse and cat with their own bodies and hair. `KINDS` and `CATS` hold the variations; each new animal takes the next one. 39,000 to 131,000 triangles each |
| `sounds.js` | All sounds, synthesised in code. `emit(name, gain, pitch)` is the single exit, so the game can plug in its own audio. The game itself uses the takes made by `tools/pigeon_sounds.py` |
| `app.js` | Viewer, first-person camera, GLB export |
| `GEMINI_TEXTURES.md` | Prompts for the texture sheets; save the results in `textures/` |

Units are cm, x is forward, y is up, z is the bird's right.

## In the game

`game.py`, `player.py`, `bird.py`, `solids.py`, `beak.py`, `vision.py`, `perches.py` and `invite.py` are the game's side: the „Гулаб“ minigame and the flock invitation. See `technicalContext/README.md`.

## The browser side

- **Mesh:** "Save this bird as GLB" writes one bird with baked textures and all actions as clips (metres, +Z forward).
- **Control:** call `player.update(dt, input)` every frame. Input is `{fwd, back, left, right, up, tap, fast, hover, rollL, rollR, tumble, spin, free, yaw, pitch}`, with yaw and pitch as mouse movement in degrees. `up` is space held down and `tap` is 1 on the frame it is pressed: a tap is a hop of about 65 cm, holding for a second takes off. It returns a pose for `rig.apply()` and updates `pos`, `heading`, `look`, `mode` and `label`.
- **Ground:** the player assumes flat ground at y = 0. Real buildings need a height lookup in `ground()`, `jump()`, `air()` and `landing()`.
