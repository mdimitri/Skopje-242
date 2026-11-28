# Live debug inspector

Pause the running game, click a car (or person, light, cone), describe the problem, and a Claude session on the same PC answers inside the game.

Start with **runDebug.bat** (a normal run.bat start has no inspector).

## In the game
| Key | What it does |
|---|---|
| **F8** | Pause the simulation and turn the inspector on / off. Arrow keys pan (Shift = faster), the wheel zooms. Dots: cars (orange = standing, red = stuck 3 s+), lights (their colour). |
| click | Pick the nearest thing (car, person, light, cone, sign, pole, billboard, tree, garbage container; on bare ground the lane / sidewalk / crossing under the pointer, with the nearby road edges) and open a text box. Type what is wrong, **Enter** adds the note to a basket that survives unpausing (collect several, over several pauses), **F6** sends the whole basket as one request, **Esc** cancels / steps back. |
| **F7** | Restart the AI traffic process with the code now on disk. Cars stay where they are, so a changed `actors.py` Traffic rule can be tried at once (works paused or not). Game-side code (renderer, player, peds) still needs a restart. |
| click on an answer | Closes it. |

## Files (relative to the game folder, `D:\GTA`)
- `debug/inbox.jsonl` one request (= the F6 basket) per line: `id, text, notes[]`, each note `id, text, selected, snapshot, screenshot`.
- `debug/snapshots/<note id>.json` the scene within 90 m: every car (all AI fields, edge, distance to the stop line, signal at its end, and the worker's `blk` / junction queues / reservations), people, bodies, signals with phase, cones, the blocker chain from the clicked car, the last 10 s of history.
- `debug/shots/<id>.png` the screen at click time.
- `debug/outbox.jsonl` answers: `{"id": "<request id>", "text": "..."}`; shown next to the clicked thing.

## The analysing side (a Claude session with Remote Control on D:\GTA)
1. `python tools/livedebug.py watch` (or just read `debug/inbox.jsonl`) to see new requests with a digest.
2. Read the snapshot and screenshot, find the cause in `src/actors.py` (Traffic.update), reply with
   `python tools/livedebug.py reply <id> "what blocks it and why"`.
3. To try a fix: edit the code, tell Martin to press **F7**, ask him to unpause (F8) and watch.
