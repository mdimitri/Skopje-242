# 01 • Ајвар сезона

[Strategy](../../sandbox/strategy.md) · [Ledger](../../sandbox/progress.md)

Solo, paused cooking scene. Start on foot near a courtyard stove or select the same scene in the splash sandbox. QC has a temporary inventory and can skip to reproducible stage fixtures. City entry supplies peppers at no charge. Abandoning an unfinished batch discards the ingredients. A sealed jar survives leaving the table.

1. Turn each pepper independently. The underside continues cooking until lifted. Blisters, smoke and blackening reveal the heat. Pull a finished pepper off the hot zone. Expect a different heat distribution each run.
2. Drag strips from both faces, inspect missed char with H and remove seeds. Require at least 90% by area. Move cleaned peppers through the grinder by rotating the handle.
3. Stir the pot in circles. Wood releases heat over time. Oil affects consistency separately. Keep both in range and scrape around the pot. Too much oil or scorching spoils the batch permanently. A fresh attempt starts with new peppers.
4. Fill the jar, then preview two lines of Cyrillic text, typefaces and 200 distinct emblems on curved glass. Save a PNG outside the tracked game data.
5. The shelf stores the recipe result independently of the PNG. Eat, sell or gift a jar once. Remember mistakes and gifts on later visits. Preserve normal game save behaviour.

## Controls and feedback

| Phase | Gesture | What changes |
|---|---|---|
| Courtyard | Approach the stove on foot between 08:00 and 20:00, then press U within 5 m. | Smoke and the family appear during working hours. Solid walls and upper floors block entry. The closest site to the Biser start is at (3185.677, 1364.529). |
| Roast | Start the stove. Click to turn, hold right mouse to inspect, hold H for readings and use Space or the wheel over a pepper to remove it. | Only the underside heats. A lifted pepper pauses while its neighbours continue. The heat band aims at 0.80–1.04 per face. Removal is possible from 0.55 on both faces at a quality cost. |
| Peel | Drag over the skin, right-click to flip, click each seed and hold H to show missed patches. | Each face has 12 removable bands. Their width and the face's roast determine the estimated blackened area. Both 90% clean and zero seeds are required. |
| Grind | Drag a pepper to the hopper and release. Hold the handle and trace circles around the spindle. | The grinder accepts up to five peppers. Five revolutions produce the whole batch. Empty turns earn nothing. |
| Cook | Click a log or the wood control for 4.5 seconds of fuel. Hold the oil control in short bursts and stir with circular drags. | Reach 58–82 °C and 39–73% consistency. Keep stirring for 14 seconds in range. A little excess oil can blend in. Above 82% the batch separates. Five seconds of scorching is fatal and extreme heat doubles the rate. |
| Fill | Hold left mouse over the opening. Release near 95% and close the jar from 90%. | Missing the neck or pouring past capacity spills food and lowers quality. |
| Design | Click either text field, use Backspace or Delete, Enter to finish. Select a colour, wheel or click through seals and fonts. Drag the jar or press A and D. | Two lines of up to 30 characters. Twenty emblem variants in ten palettes with different borders. Saving creates a unique jar ID and a front-facing 2400 × 1500 PNG. A failed image write leaves the jar usable. |
| Pantry | Browse with arrows. Keep it by leaving, eat, sell or gift it to Баба. | Eating restores up to 25 health. Sale pays 30 plus three times quality in denars before the game multiplier. A gift changes the next greeting at that site. Save normally to persist city outcomes. |

## Reproduce a run

From the splash choose **МИНИ ИГРИЦИ → 01 Ајвар сезона**. For a known seed use `run.bat sandbox ajvar --seed 242`. F1–F6 reset to the six work phases. F7 advances the seed. F8 exposes timings, pointer location, temperature and quality. While visible, F9 cycles quarter, double and normal speed and F10 restarts the stage. Esc leaves a text field first, then offers to abandon a live batch. Y confirms and N resumes.

Run `tools/test_ajvar.py --render` and `tools/test_sessions.py` using the game's Python. Check cooking errors deliberately, repeat a label with the same name, and reopen the saved slot without its photograph. Test preview exports in `ajvari/qc` separately from city exports in `ajvari/user`.
