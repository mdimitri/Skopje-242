# Странични мисии

The Skopje single-player map has 50 interactive side quests. Use **F** at a pulsing magenta contact. The briefing pauses the city, opens again for each new intermediate task, ducks all other game audio and radio by 90%, reads the mission or task text aloud clearly, and provides a **Повтори [R]** button to replay the reading. During a quest, **K** or **Мисија** reopens the briefing, and the pink GPS arrow follows the current objective (switching to in-world search mode inside search zones).

## Interactive mission dynamics

`missions/challenges.py` layers authored interactive gameplay across all 50 quests without altering the Markdown structure or artwork slots:
- **Search zones & decoys (`search`)**: GPS guides to a neighborhood search ring (`missions/view.py` draws the ground ring and 3D candidates); players inspect clues and reject decoys without hard-failing, with acoustic/radio/scent proximity homing on audio/signal quests (`16`, `23`, `29`).
- **Forensic & negotiation puzzles (`puzzle`)**: Interactive clue-board modal (`mode == "puzzle"`) with deterministically shuffled options, Macedonian TTS narration, and instant low-cost retry on wrong guesses.
- **Hands-on HUD micro-games (`steady`, `spotter`, `wires`, `tension`)**: Precision flow/calibration gauges, active target spotting, 3-switch circuit/load isolation (`[1][2][3]` + `[Space]`), and timed lookout cutting/stamping.
- **Social basketball (`basket_social`, Quest `02`)**: Adds a **Сомнеж од осми** suspicion meter on the rigged 9-point route and `[E]` teammate passing/faking on the honest 11-point route.
- **Live vehicle dynamics**: Fragile cargo / taxi passenger comfort (`fragile`, `fragile_park`, `taxi_mood`), 3-stage mechanical road diagnostics (`diag_test`, Quest `49`), overheating sputtering engine during pursuit (`overheat`, Quest `03`), and 3D precision parking bays (`precision`).
- **Asymmetric choices, reputation & mastery**: Every choice carries real cash, wanted-risk, and persistent **Образ** (honor) vs **Врски** (street cred) trade-offs, cross-quest continuity bonuses (`01`→`07`, `03`→`38`, `24`→`25`), and an **S / A / B** mastery rank debrief card (+25% / +10% bonus).

## Investigations

Each quest opens one optional investigation at a task boundary. The location, puzzle type, Macedonian setup and puzzle nouns live in `cases.json`. Keep the two-digit IDs. A bill needs two item names, an order puzzle needs five distinct labels, and other kinds use the setup alone. `cases.AFTER` gives the number of tasks completed before the investigation, defaulting to one. The trigger must precede the last task. `cases.SCENES` places three clickable clues on each quadrant of scenes.png in car, stall, studio and garage order. Documents use fictional office rules. A repair case continues through a coupled three-gauge brake test and registration.

Solving earns 400, 500 or 600 base denars. Each scene has its own story. On the third success choose a witness or sell the evidence. The sixth pays out the ending. Both paths give a total of 1,000 extra base denars, with 400 paid early for selling. Skipping keeps the base quest available but gives no investigation credit. Wrong submissions count against mastery. Only finishing the enclosing quest commits the flags.

Quest 06 starts a 3D chase after the album pickup. W/S adjust pace, A/D move across the route, Q/E lower and raise the bird, and holding R follows the runner. Use Space or a click to drop. Land one hit on the square and then one on Stone Bridge. The target turns back so a miss can be retried. Escape returns to the flight card.

Run `python tools/test_mission_cases.py` for generated solutions, both winds, save round trips and story outcomes.

## Editing a brief

Each numbered Markdown file matches the same ID in [catalog.json](catalog.json). Edit the Macedonian words in the numbered file. The first heading is the mission title, followed by the introduction and the contact's quote. Each second-level heading starts a task, in play order. For a choice, its two bullet lines are the two buttons, in order. Keep the task headings and choice lines in that order so they keep their original gameplay and artwork.

A quest may have a timed objective, a vehicle or equipment requirement, a reported crime, or a point at which failure permanently closes the offer. Changing those rules, positions, or rewards takes a catalog or logic change. Artwork is kept in `assets/side quests/<id>/`. Image `0.jpg` is the contact and each remaining number is its corresponding task.

The preview shows base pay at the next global rate. Success adds **0.03**, **0.07** or **0.15** by difficulty, up to **4×**. Loading also caps an older rate at 4× and keeps the existing cash balance. The ongoing multiplier applies to all money earned from actions and crimes, and repeated similar hits or crimes within 2 seconds escalate progressively by **1.5×** per successive hit (up to 12 steps). Saves hold the active step, decisions that affect later tasks, timers, completed and permanently failed offers, money multiplier, persistent `honor`/`hustle` reputation, cross-quest `flags`, and per-quest `ranks`.

From the project root, run `python tools/test_side_quests.py --world data/cache/world` with the game runtime to verify the catalog, interactive challenges, images, world positions, state transitions and old-save defaults.
