# 01 • Ајвар сезона

[Strategy](../../sandbox/strategy.md) · [Ledger](../../sandbox/progress.md)

Solo, paused cooking scene. Start on foot near a courtyard stove or select the same scene in the splash sandbox. QC has a temporary inventory and can skip to reproducible stage fixtures. City entry supplies peppers at no charge. Abandoning an unfinished batch discards the ingredients. A sealed jar survives leaving the table.

The menu uses the baked blocks around Biser. City play reads nearby meshes, terrain and tree positions at the stove you approached. A local camera chooses a view with room for pacing and football. Baba and Tetkica react throughout the session. The children, ball, walkers and foliage move with the kitchen clock while the host city stays paused. The stove site still owns the gift history. A first launch without built city data uses a small substitute courtyard.

## Controls and feedback

| Phase | Gesture | What changes |
|---|---|---|
| Courtyard | Approach the stove on foot between 08:00 and 20:00, then press U within 5 m. | Smoke and the family appear during working hours. Solid walls and upper floors block entry. The closest site to the Biser start is at (3185.677, 1364.529). |
| Roast | Click the stove door, a log, the opening, the match and the open door to kick it shut. Once roasting, W/S tilt the camera, A/D orbit and R resets. Heat waits for the door to close. Click to turn, hold right mouse to inspect, hold H for readings and use Space or the wheel over a pepper to remove it. | Only the underside heats. A lifted pepper pauses while its neighbours continue. The heat band aims at 0.80–1.04 per face. Both faces must reach 80%. Each face needs about 104–160 seconds to reach 80%. The ring above a lifted pepper reads its underside. Over-roasting browns the whole batch in proportion to the heat on each face. |
| Peel | Rotate with A and D or right-click for half a turn. Click a skin patch to pinch it off. Hold H for missed patches. | Each pepper has 20 uneven skin patches. Remove the core and at least 50% by weighted area. Seeds are optional. Only the exposed core and seeds in the cut are selectable. Remaining skin and seeds lower quality and show up in the pot, ladle, jar, photo and on the bread. |
| Grind | Drag a pepper to the hopper and release. Hold the handle and trace circles around the spindle. | The enamel basin holds the same five shapes with their remaining patches. Six revolutions per pepper make 30 per batch. Empty turns earn nothing. |
| Cook | The paddle rests inside the pot during refueling. Open the door and add a split log. The embers last 90 seconds after roasting. Use a match if cold, then kick the door shut. Right mouse pours oil at the pointer. Hold left mouse to stir. The tip follows the rim when dragged outside. Floating oil beads follow the same flow as the oil concentration. | Each closed load adds 13.5 seconds of fuel. Reach 58–82 °C, 39–73% consistency and at least 78% even mixing for 42 seconds of stirring. Extra oil above 82% spoils the batch. A scorched batch can still be finished, sealed and eaten. |
| Fill | Hold left mouse in the pot to scoop. Follow the dotted line. Release when the jar rim turns green. The stream stays fixed while the bowl drains. At 90% or more, choose the cloth and drag it around the glass rim until clean. Fit the lid. | Accelerating too fast, missing the neck or pouring past capacity spills food and lowers quality. |
| Design | Click either text field, use Backspace or Delete, Enter to finish. Select a colour, wheel or click through seals and fonts. Drag sideways to turn the held jar and vertically to tilt it, or use A and D. | Two lines of up to 30 characters. 208 stickers in 13 albums, 52 typefaces and ten palettes. Small Скопје 242 text sits below the sticker. Saving creates a unique jar ID and a front-facing 2048 × 2048 JPEG on a woven towel in the current courtyard. A callout shows the saved path. A failed image write leaves the jar usable. |
| Pantry | Click a jar or browse with arrows. Keep it by leaving, sell it or gift it to Баба. To eat, hold the left mouse button and spread ajvar on at least 70% of the bread and click Касни! five times. Each bite changes the slice. Only the fifth consumes the jar. | Eating restores up to 25 health. Sale pays 30 plus three times quality in denars before the game multiplier. A gift changes the next greeting at that site. Save normally to persist city outcomes. |

## Reproduce a run

From the splash choose **МИНИ ИГРИЦИ → 01 Ајвар сезона**. For a known seed use `run.bat sandbox ajvar --seed 242`. F1–F6 reset to the six work phases. F7 advances the seed. F8 exposes timings, pointer location, temperature and quality. While visible, F9 cycles quarter, double and normal speed and F10 restarts the stage. Esc leaves a text field first, then offers to abandon a live batch. Y confirms and N resumes.

Run `tools/test_ajvar.py --render` and `tools/test_sessions.py` using the game's Python. Check cooking errors deliberately, repeat a label with the same name, and reopen the saved slot without its photograph. Test preview exports in `ajvari/qc` separately from city exports in `ajvari/user`.
