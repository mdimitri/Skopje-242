# Sandbox progress and recovery ledger

[Strategy](strategy.md) · [Word catalogue](../sandboxes/Skopje%20242%20-%20Sandbox%20Ideas.docx) · [Activity register](#activity-register) · [History](#change-history) · [Recovery](#recovery-procedure)

**First playable** — Wave 0 hosts [01 Ajvar](../sandboxes/designs/001_ajvar.md) from both the title and solo city. Use **МИНИ ИГРИЦИ → Сезона на ајвар** or `run.bat sandbox ajvar --seed 242` for isolated QA. See [the test record](#a01-test-record).

**Manual wash QC** — **МИНИ ИГРИЦИ → Автоперална** or `run.bat sandbox carwash` opens the [vehicle and paint picker](../sandboxes/designs/manual-wash.md). The trial uses a temporary vehicle, without city payment or rewards. The same wash continues without a timer from 90%. F switches to drying, waxing and polishing. Space opens inspection and P saves a photo. Regression checks cover 600 paint codes, scrolling, reward once, continued washing, local drying and buffing. Render checks used the Yugo, Golf 2, Niva and a BMW. Check other models and avatars in player QC.

## Starting point

**[Спринт 242](../sandboxes/designs/sprint.md) and Тешка смена** — `run.bat sandbox sprint` opens practice. On foot in solo play, press U in a manual wash bay. Q/E cycles the Yugo, semi, tanker, mixer and fire engine. A/D selects a rival. Use `python tools/test_sprint.py --render`. The timing tests cover three car races, twelve truck pairings, a sub-tick finish, a missed shift, recovery, a timeout and separate records. Both default and installed detailed mesh paths passed the hidden-window tests. Checked the picker, pause, a PNG export, a temporary slot round trip and approach coordinates at all 62 cached bays. The car wash and traffic data stay unchanged. Revert the sprint change to withdraw the activity. Existing slots keep the extra shelf key.

On the RTX 4070 Laptop GPU, the final hidden runs measured median frame submission of 1.05–1.22 ms at 1280 × 720 and 1.10–1.35 ms at 854 × 480, excluding screenshot frames. These runs used different vehicles and cameras. They measure CPU elapsed time through presentation, not isolated GPU cost. Captures exposed a blocked finish camera, a premature shift hint during wheelspin and a cropped semi. We moved the finish camera, gated the hint and widened the truck views. The strip uses an inferred industrial backdrop, procedural surfaces and approximate shadows. The city cast and vehicle detail remain stylised. Human timing and audio review, a live walk through the city and a wider hardware pass remain open.

The truck course now climbs through a simulated Vodno forest. Recheck using C at launch, at the patched depression at 9 m and during a boosted shift. Finish foliage once obscured the line and transparent exhaust exposed stale HUD text. The revised captures show the bumper, road edge and prompts clearly. The four hidden runs took 4.93–5.14 ms median per frame through presentation, excluding capture frames, with day and dusk split across the two resolutions. Wheel heights follow the surface. Cab springs and frame flex approximate load, with no tyre deformation or individual leaf spring meshes. The closed course leaves the city network untouched. Old flat truck records remain under their original keys.

| Reference | What was verified | Boundary |
|---|---|---|
| Catalogue revision `78fdbb57`, Word blob `5af6aa3ffaf85eded2b7edca1eeb072d929d03eb` | 108 numbered headings including 11 within 07, plus 30 photography assignments | Heading numbers are permanent. Assignments are part of 21. |
| Source snapshot `cdffa9b4` | [Wash](../src/carwash.py), [mowing](../src/mowing.py), [mission system](../missions/README.md) | Reuse candidates. No standalone catalogue completion inferred. |
| Equipment revision `43530817` | [Tab wheel](../src/equipment.py), [Q guide](../src/gearbook.py), [tests](../tools/test_equipment.py) | Solo slows to 1/50 with soft focus. Multiplayer stays at normal speed. The guide grants no items. |

Current status means evidence recorded here, not a claim that no related game code exists. The first six flagships are **01 → 24 → 19 → 06 → 18 → 29**. Later assignments are proposals. No release date is assumed.

## Wave 0 and first build

| Key | Work | State | Passing evidence required |
|---|---|---|---|
| F01 | Session and launch | QA | Title → picker → stove → picker → title exercised with no world. Missing font returns to the picker. Direct seed 242 launched without the city. |
| F02 | Camera, cursor, input and sound | Integration | Six cancellation paths and a city return exercised. Listening and physical mouse recapture need a human pass. |
| F03 | Equipment and missions | Integration | Updated Q guide. Wheel GL and all 50 quest checks passed. Solo-only entry, no inventory grant. |
| F04 | Discovery and streaming | Integration | 49 sites selected on the full map with 717 Ultra buildings. The first is 59 m from Biser. |
| F05 | Outcome and saves | QA | All 13 session checks passed including old slots and a jar without its PNG. Single-use gift, sale and consumption checked. |
| F06 | Art and diagnostics | Integration | F1–F6 stage fixtures, F7 batch change, F8 telemetry, F9 speed and F10 replay while telemetry is visible. |
| F07 | Regression baseline | QA | Wash, mowing, equipment, field gear and quests passed. Sustained performance comparison remains open. |
| A01a | Pepper | QA | Independent sides, lifting and removal checked at 30, 60 and 144 simulated Hz. |
| A01b | Batch | QA | Two-sided area estimate, seeds, grinder travel, delayed heat, recoverable oil excess and permanent spoilage. |
| A01c | Jar | QA | 208 distinct label renders and 2400 × 1500 export. Slot reload works without its PNG. |
| A01d | City | Integration | Tested Biser entry and return on the city map. Revisit and review the other placements in person. |

## How to update this file

1. Claim a row with a short work key, owner or chat, current revision and next check in the active work table. Include shared files at risk of overlap. Use the activity ID in commits and test notes.
2. Update the row’s stage and link the work key to dated evidence. Stages follow **Idea → Design → References → Prototype → Assets → Gameplay → Presentation → Integration → QA → Released**. Record partial or blocked work at the last demonstrated stage. Mark the blocker separately.
3. Record commands actually run, observed results, failure seeds, hardware and links to captures where relevant. Identify skipped tests. Keep generated data and personal saves out of commits.
4. For a release record the last good revision, new commit, content tag, save schema and compatibility, release notes and retest. Move closed work into history. Keep older decisions and add a superseding entry when the direction changes.
5. Count each ID once. 11 follows its parent for delivery but requires its own test. Do not count it as a second workshop launch. Refresh the summary after changing the register.

### Active work

| Key | Owner or chat | Start revision | Scope and dependencies | Next check or blocker |
|---|---|---|---|---|
| A02 | Codex | 03706e8e | F01–F07 and A01a–d | Review at normal speed with a new player. Tune difficulty, check audio and profile a longer run. |
| V06 / R20 | Codex | 8b3802eb | Workshop and float fishing, title host, solo sites, guide and saves | Human playthrough for pacing, material and reach review. |

## Activity register

Baseline on 2026-12-26. All 108 entries have a creative brief. **Idea** means a production design and playable evidence have yet to be logged. **Linked** retains a combined item’s original reference. The test in each row is the first demonstration, not the full release gate.

### Wave 1 — Flagships (6)

| ID | Activity | Stage | First playable check | Evidence |
|---|---|---|---|---|
| 01 | Making ajvar — Ајвар сезона | Integration | Turn one pepper and compare both sides at equal heat | [A01](#a01-test-record) |
| 24 | Graffiti sandbox | Idea | Save two pieces, reload and remove just one | — |
| 19 | Magnet fishing in the Vardar | Idea | Distinguish a snag from a catch and free the line | — |
| 06 | Вулканизер | QC | Remove wobble with weights on both rim faces | V06 |
| 18 | Голубар | Idea | Fly a recognisable bird back to its own loft | — |
| 29 | Свадба simulator | Idea | Recover a missed step without breaking the moving chain | — |

### Wave 2 — Everyday Skopje (10)

| ID | Activity | Stage | First playable check | Evidence |
|---|---|---|---|---|
| 02 | Бурек мајстор | Idea | Tear and patch dough, then check the two 90% layers separately | — |
| 03 | Бит Пазар bargaining simulator | Idea | Spot a false scale reading on a three-item shop | — |
| 04 | Кафе во маало | Idea | Trace one rumour to two apparently independent witnesses | — |
| 28 | Скара во маало | Idea | Serve a hot table despite a flare-up | — |
| 31 | Лубеница мајстор | Idea | Predict two melons by sound and compare the cut | — |
| 81 | Кифлички на број | Idea | Fit another crescent without joining neighbouring rolls | — |
| 20 | Риболов | QC | Land a fish by giving line during a surge | R20 |
| 21 | Скопје низ објектив | Idea | Capture an HDR night shot and reopen the saved frame | — |
| 26 | „Мајсторе, уште колку?“ | Idea | Locate a leak and pass the customer’s retest | — |
| 27 | Дрва за зима | Idea | Reject a poor cut and bounce-test a loaded trailer | — |

### Wave 3 — Car culture and street life (24)

| ID | Activity | Stage | First playable check | Evidence |
|---|---|---|---|---|
| 07 | Автолимар and автоелектричар | Idea | Match a patch in sunlight and booth light, then test 11 | — |
| 08 | Фарбање | Idea | Mask a light, spray a panel and inspect overspray | — |
| 09 | Автоотпад | Idea | Trade fast access against an intact salvage part | — |
| 10 | Технички преглед | Idea | Locate a brake imbalance and justify a failed inspection | — |
| 11 | Electrical work within workshop 07 | Linked to 07 | Reproduce a loose contact by moving the repaired door in 07 | — |
| 12 | Шлеп-служба | Idea | Winch a crooked car onto the bed without scraping it | — |
| 13 | Бензинска | Idea | Stop the pump on target while following a conversation | — |
| 25 | Паркинг мајстор | Idea | Reverse into a T bay with guides on and then off | — |
| 37 | Бас од багажник | Idea | Keep a coin bouncing below the neighbours’ noise limit | — |
| 38 | Маалски потпис | Idea | Read a mirrored signature when condensation returns | — |
| 40 | Југо на лулашка | Idea | Bring a twisting suspension back into rhythm | — |
| 41 | Блиц од Бисер | Idea | Complete a light response through a bus reflection | — |
| 55 | Ниско до земја | Idea | Clear a box under passenger load and steering lock | — |
| 56 | Лажен луксуз | Idea | Keep the illusion intact through a moving rehearsal | — |
| 57 | Чиј е звукот? | Idea | Identify a motor despite a loose prop | — |
| 58 | Хром до сабајле | Idea | Remove a scratch under a moving reflected line | — |
| 59 | Дуел со аларми | Idea | Recover the chorus after a fob swap | — |
| 60 | Рачка за мерак | Idea | Check the finished knob in cockpit view | — |
| 67 | Еден кадар низ ГТЦ | Idea | Pass the camera behind a pillar in one take | — |
| 68 | Постер преку ноќ | Idea | Align a wet poster and preserve the gig date | — |
| 69 | Сенки на Кале | Idea | Change a silhouette using lamp distance alone | — |
| 70 | Касета од гепек | Idea | Fit a track around a cassette side change | — |
| 71 | Папарацо во Дебар Маало | Idea | Select the candid frame from a short burst | — |
| 72 | Балконско жири | Idea | Recover a missed jacket toss before the judges score | — |

### Wave 4 — Social and neighbourhood play (29)

| ID | Activity | Stage | First playable check | Evidence |
|---|---|---|---|---|
| 05 | Табла with the pensioners | Idea | Replay a risky move against the same dice | — |
| 14 | Маалски баскет | Idea | Compare a bank shot and a direct shot from one location | — |
| 15 | Мал фудбал | Idea | Curl a shot around a defender and retrieve a miss | — |
| 16 | Флиперница | Idea | Play one cabinet twice and keep a local high score | — |
| 17 | Билијард | Idea | Change spin while keeping aim and power fixed | — |
| 30 | Последна 5-ка | Idea | Reach the exit while switching handholds through a bend | — |
| 32 | DJ simulator | Idea | Rescue an off-tempo transition in the live mix | — |
| 33 | Pirate radio station | Idea | Hear a recorded show in the car with its timing intact | — |
| 34 | Ноќна смена | Idea | Recognise a returning rider and an earlier promise | — |
| 39 | Кој е главен на клупа? | Idea | Time a comeback after the bench goes quiet | — |
| 42 | Последниот лифт | Idea | Stage a lift shot after an unexpected passenger enters | — |
| 43 | Кумот на чајот | Idea | Keep tea level and match a changed seating order | — |
| 44 | Пазар за прекари | Idea | Make a stitched nickname legible after bending the cloth | — |
| 45 | Три капачиња | Idea | Track the seed through a mirrored reversal | — |
| 46 | Златен заб | Idea | Detect a loose stage stone during speech playback | — |
| 47 | Кожна јакна | Idea | Flex a stitched sleeve without hiding a chosen scar | — |
| 48 | Договор без зборови | Idea | Correct a misread gesture before the deal closes | — |
| 49 | Крал на одбивката | Idea | Hit a floating target on the called skip | — |
| 50 | Бетонски бит | Idea | Record and reuse a quay sound in a loop | — |
| 51 | Кој ја држи круната? | Idea | Turn a raft with an indirect wave | — |
| 52 | Фарови на вода | Idea | Align two reflected beams through a ripple | — |
| 53 | Под мостот | Idea | Time a reply using the real echo delay | — |
| 54 | Вардарска берза | Idea | Verify an owner using a concealed engraving | — |
| 61 | Тефтерот | Idea | Resolve a disputed entry and carry the balance forward | — |
| 62 | Гајба за гајба | Idea | Find a mismatched return bottle under worn markings | — |
| 63 | Место за шефот | Idea | Seat rivals while preserving an accordion player’s space | — |
| 64 | Чувај ми го столчето | Idea | Give up a chair and still seat two friends together | — |
| 65 | Ситно немам | Idea | Make change with a substitute the customer accepts | — |
| 66 | Помирување на хауба | Idea | Survive a bonnet shake without lifting the elbow | — |

### Wave 5 — Living in Skopje (39)

| ID | Activity | Stage | First playable check | Evidence |
|---|---|---|---|---|
| 22 | Rooftop antenna technician | Idea | Recover a drifting signal from picture and audio clues | — |
| 23 | Vodno cable car operator | Idea | Board a cabin already circulating before entry | — |
| 35 | Midnight rooftop astronomy | Idea | Separate a moving light across three exposures | — |
| 36 | A home that changes as you play | Idea | Place a souvenir without blocking a usable door | — |
| 73 | Маче во мотор | Idea | Coax a kitten out and recognise it on a later visit | — |
| 74 | Кучето од Бисер | Idea | Find the buried item by following slack-lead cues | — |
| 75 | Хотел за ежови | Idea | Trace a leak and identify the overnight guest | — |
| 76 | Врапчиња на тераса | Idea | Teach one melody and recognise it at sunrise | — |
| 77 | Патчиња на кеј | Idea | Bring the last duckling over a low ramp | — |
| 78 | Лични карти за маалските мачки | Idea | Reverse an incorrect merge of two cat identities | — |
| 79 | Мекици за цела зграда | Idea | Send a balanced plate up the pulley | — |
| 80 | Слатко од смокви | Idea | Compare syrup trails from two batches | — |
| 82 | Тегла што не се отвора | Idea | Hand off the jar with partial progress intact | — |
| 83 | Баница со паричка | Idea | Resolve a cut through the hidden tray marker | — |
| 84 | Последно парче торта | Idea | Divide one strawberry between conflicting requests | — |
| 85 | Чаршиски филигран | Idea | Keep the final span intact as wire springs back | — |
| 86 | Скопје во снежна топка | Idea | Reveal the bus through settling flakes | — |
| 87 | Сендвичара за играчки | Idea | Pass a loaded sandwich through the hatch | — |
| 88 | Шарени чорапи | Idea | Match a deliberate stitch variation on both socks | — |
| 89 | Старо радио | Idea | Fill a gap in the recording with a neighbour’s tune | — |
| 90 | Разгледница од Скопје | Idea | Realign a drifting second print layer | — |
| 91 | Сапуница до небо | Idea | Frame a reflection before a bubble bursts | — |
| 92 | Кучешка изложба без правила | Idea | Recover a refusal by widening a turn | — |
| 93 | Змеј над парк | Idea | Recover a stall in the lee of a tree | — |
| 94 | Листови за спомен | Idea | Use a broken leaf edge in a saved composition | — |
| 95 | Пикник на тркала | Idea | Deliver lemonade over an uneven route | — |
| 96 | Оркестар од клупи | Idea | Pass conducting to a child without breaking tempo | — |
| 97 | Облак над Водно | Idea | Keep a drawing attached to a moving cloud | — |
| 98 | Светулки на тераса | Idea | Route a light pattern around a closed blind | — |
| 99 | Семе на ветер | Idea | Land in an alternate planter and revisit the flower | — |
| 100 | Алишта пред дожд | Idea | Recover a swinging shirt before the rain | — |
| 101 | Поглед од жичница | Idea | Align a sticker while the cabin passes a tower | — |
| 102 | Најмалото кино | Idea | Refocus a windblown sheet over a recorded clip | — |
| 103 | Писмо без адреса | Idea | Resolve two matching balconies with a song | — |
| 104 | Чадор за двајца | Idea | Share the canopy through a narrow gap | — |
| 105 | Изгубено мече | Idea | Match a drawing to the correct upper-deck seat | — |
| 106 | Роденден под прозорец | Idea | Turn a wrong-window interruption into a duet | — |
| 107 | Цвеќе од последни пари | Idea | Keep the bouquet balanced when unwrapped | — |
| 108 | Добра ноќ, Скопје | Idea | Recognise a sleeper after a seat swap | — |

## Decision log

| Key | Date | Decision and reason | Revisit when |
|---|---|---|---|
| D01 | 2026-12-26 | Keep planning in singular sandbox and existing catalogue in plural sandboxes. Preserve references in the Q guide. | Any move or renumbering |
| D02 | 2026-12-26 | Start with one ajvar court to prove sensory feedback and persistence before scaling assets. | First observed playtest |
| D03 | 2026-12-26 | Keep 11 within 07 so a single customer, vehicle and invoice survive both repairs. | Workshop design review |
| D04 | 2026-12-26 | Start solo and separate paused, live and hybrid sessions. Save durable outcomes independently. | Multiplayer ownership designed |
| D05 | 2026-12-26 | Reuse existing inventory and mission ownership. Update the guide alongside each activity. | First portable-tool integration |
| D06 | 2026-12-26 | Keep 01 in the catalogue and use the importable slug `ajvar`. One shared scene runs in a temporary QC session or a paused solo city. Extend D02 with a generated shortlist of 49 sites. | Review placements and performance before adding more sites. |

## Change history

| Date and key | Change | Previous reference | New reference | Evidence and limitations |
|---|---|---|---|---|
| 2026-12-26 P01 | Established strategy, 108-ID register and proposed waves | Word revision 78fdbb57 | Initial strategy and ledger commit, retrievable below | Documentation only. Heading and link checks, no gameplay changes. |
| 2026-12-26 A01 | Wave 0, title picker and playable ajvar | b7d5e79e at start, courtyard fix 9f0af141 | `git log -1 --diff-filter=A -- sandboxes/activities/ajvar/batch.py` | [Test record](#a01-test-record). No new world format or Ultra inputs. |

### A01 test record

- On 2026-12-26, the Windows game Python on an RTX 4070 Laptop ran `tools/test_ajvar.py --render`. Hidden 960 × 540 GL input took seed 4 from five peppers to a jar and gift. Verified Cyrillic input, a separate print, six abandon prompts, title navigation and a simulated asset failure. Rules tests exercise undercooking, the 90% gate, both failure modes, unique jar IDs and single-use actions.
- `tools/test_sessions.py` covered old slots and durable jars. Also ran `tools/test_equipment.py --render`, `tools/test_fieldgear.py`, `tools/test_mowing.py`, `tools/test_carwash.py`, `tools/test_side_quests.py`, `tools/test_courtyards.py`, `tools/test_pathwear.py` and `tools/check_text.py`.
- Cold startup exposed a split paving polygon in chunk (-6, 5). Fixed in 9f0af141. The targeted rerun applied the cached city layout, rebuilt this page and (26, 11), and skipped the separate paving precompute. The test harness enabled the on-foot offer in test mode and requested the stove at (3185.677, 1364.529) at 15:00. All 49 sites were eligible. The scene opened and returned on foot with zero simulation or stream errors. Eight startup frames are insufficient for a performance baseline.
- Recovery uses the optional `sandbox` save field. Older slots start empty. Removing a PNG never consumes a jar. Back up slots before rolling back because an older writer can drop shelf state. QC never writes a slot. Exports live under ignored `ajvari/qc` or `ajvari/user`.
- Open checks include the entire cold city rebuild, sustained frame and memory measurements, new-player feedback, in-person sound and placement checks, and the optional executable bundle. Market and storage actions use the pantry until physical stalls and player homes are connected. The workbench uses a fixed view with shader surfaces and drawn tools. Free-camera assets, seasonal scheduling and photoreal finish remain open.

### Copy for each change or incident

- **Date, work key, owner, activity, affected sites and decision ID** —
- **Before and after** — last good and changed code revisions, affected paths, asset tag, world version and save format.
- **Reason and impact** — expected behaviour, observed behaviour, repro steps, seed and affected users.
- **Evidence** — commands, pass or fail, captures, hardware, route, timings and tests deferred.
- **Recovery** — reversible steps, compatibility risks, fallback, recovery commit and observed retest.
- **Handoff** — next action, owner, blockers, release status and links to superseding records.

### A02 • 2026-12-27 • Ajvar kitchen revision

Started from 03706e8e. Find the integrated revision with `git log -1 --diff-filter=A -- sandboxes/activities/ajvar/yard.py`. Earlier A01 measurements describe the first version. This pass keeps the menu, city entry, site memory and old four-field labels.

- Added a live local 3D courtyard using baked Biser building geometry, two children passing a ball, walkers and foliage. W/S tilt and A/D orbit the shared perspective camera. Pepper picking and smoke follow the same projection. Every site uses this same view and a substitute block layout is available before the city is built. No world tick, network actor or new Ultra input. The first neighbourhood concept guided the lighting. The actual visuals are stylized.
- Verified on Windows with the game Python and RTX 4070 Laptop. `tools/test_ajvar.py --render` passed eight rules tests and a hidden GL run from title through seal, spread, bite and gift. Seed 4 uses UI gestures plus deterministic simulation steps for long waits and ladle travel. Seed 10 exposed dry boundary cells diluting the oil forever. Normalizing the kernel now finishes at both 20 and 60 Hz. The tests cover the 80% gate per side, 90% peel, door sequence, 42 seconds of successful stirring, slow and fast transfer and 208 distinct prints.
- `tools/test_sessions.py` passed 13 tests, `tools/test_equipment.py --render` and `tools/check_text.py` passed. Direct QC smoke launched seed 242. Local captures at `tmp/sbox0.png` through `tmp/sbox6.png` use staged interaction states. Keep them out of source control.
- Next check at normal speed with a player. Assess picking small seeds, hand reach, the fire and voice mix, ladle difficulty, frame pacing and the stylized courtyard against the reference. No new full-city site sweep or packaged executable test in A02.

### A03 • 2026-12-27 • Family at the stove

Based on dfb353e4. In the roasting view the two full hero models pace on separate paths, hurry above 95% heat on the active side, and stop to gesture during their own lines. The footer carries their speech so the old cut-ins do not duplicate them. Other stages keep the close-up visitors. The actors are local to the paused activity.

Verified nine tests plus the hidden GL playthrough with `tools/test_ajvar.py --render` and ran `tools/check_text.py`. Inspected the default view, both sides and high tilt. The camera can crop a character at oblique angles. A local ten-second silent QC clip with staged callouts is in `tmp/ajvar-pacing.mp4`.

### A04 • 2026-12-27 • Local kitchen and jar portrait

Based on 3662d1af. Supersedes the fixed Biser camera, roast-only pacing, 2400 × 1500 print and graphic logo in earlier entries. Find the change with `git log -1 --diff-filter=A -- sandboxes/activities/ajvar/photo.fs`. No save migration. Older jar designs use the new typography on display. Existing files on disk are left alone.

- The cooker and outdoor workbench use the same local camera and light. The city uses the selected stove's live map geometry, terrain and tree placements. QC keeps Biser. The actors, shadows, foliage, cooking props and football are staged locally, with no simulation tick. The pantry is a separate interior. Baba and Tetkica respond to picking, grinding, fire, spills, labels, gifts and tasting.
- Cold start requires a log, ignition and a kick. Interstage embers last 90 seconds. Added smoke and fire glow, juice on the board, grinder spray, a heavier two-handed paddle, a thicker wake, a cloth wipe before sealing, hand-held tilt and rotation, and continuous knife strokes. The saved square photo uses the same jar identity with a front-facing camera, woven textile and softly focused city.
- Windows QC on RTX 4070 Laptop. Loaded 717 Ultra buildings, repeated the checks with all 733 after the market update, checked 49 stove origins for clear pacing and play lanes, rendered six sampled city sites, and checked a cold stove and a warm restart. The two tightest sites use shorter ball passes. The arm originally crossed the rim. After raising the elbows and grips, sampled both arms at 32 paddle directions across eight character models. Check other heroes and extreme reaches in person.
- Passed all 12 rules tests and the GL playthrough in `tools/test_ajvar.py --render`, 13 session checks in `tools/test_sessions.py` and `tools/check_text.py`. Local QC outputs include `tmp/aj-label.png` and `tmp/ajvar-kitchen.mp4` (silent montage of staged inputs). Check the fire mix and timing with a player. Unscheduled ideas for a later pass include steaming roasted peppers under a cover and varying crank resistance with the load.

### A05 • 2026-12-27 • Bread dialogue

Baba offers the bread and responds after the bite. Removed Мали from the speaking cast, including the peeling and idle lines. His sticker album and the courtyard football players remain. The GL test checks the speaker, line and absence of a side portrait.

### A06 • 2026-12-27 • Stove, imperfect batches and serving

- Start on the stove itself. Click the door, pick up a log, insert it, light it if cold and kick the door shut. Roasting takes three times as long as A05. Added a pulsing heat glow, refractive shimmer, wisps and intermittent crackle. Inspect with right mouse for the underside dial. Removed the student actor, speech and side portraits. Existing sticker indices stay valid.
- Peel at least half the skin by weighted area and take the core. Leave seeds or skin to see their effects. Six turns per pepper. The floral pot shows floating oil beads. Dragging past the rim retains the paddle. Overheating darkens the food and lowers quality without discarding it. Excess oil and running out of food still fail.
- Use the projected landing marker and green rim to pour. Release locks the stream until empty. Turn the jar with alternating hand grips. Save a 2048 × 2048 JPEG and check its path in the pantry. Five bites finish the slice. Existing PNGs remain untouched. Old jars still load.
- Regression checks in `tools/test_ajvar.py --render` cover both fire starts, half peeling, a scorched batch, slow roasting, stirring outside the pot, four mouse-driven pours, JPEG export, five bites and gift. Check the mix of crackles and the pacing of the longer roast during player QC.

### A07 • 2026-12-27 • Roasting controls and refueling

Hold the left mouse button to inspect or carry a pepper into the basin. Right-click flips. Each face contributes at most 70% to the halfway check. The second log uses residual heat, pauses the peppers and restores the previous camera. The on-screen heat reading drives roasting speed, door shimmer and glow. The plate has a weaker shimmer. Baba and Tetkica alternate 160 lines across seven situations, with a four-second gap between routine reactions and 13 seconds before idle chatter.

QC via `tools/test_ajvar.py --render` covers early and successful basin drops, inspection, flipping, refueling, camera restoration, heat response and dialogue uniqueness.

### A08 · 2026-12-27 · Courtyard, kitchen and souvenir

- W/S turns the pepper. Fingertips stain as scraps accumulate. Missed drops land on the bench. The hopper ring and circular crank guide support six turns per pepper. Added 110 lines across peeling, grinding and frying.
- Cooking uses WASD, optional paddle paths, a heat warning and stove effects. The pour shows the target and overflow. Wet pulp and seeds smear the glass. Moving the cloth clears 24 local sectors over two passes, three after overflow. The last marks are highlighted.
- The held jar has larger articulated hands and edit hints. Five bites progress up the slice. The city map and radar show peppers during opening hours.
- The JPEG pairs the portrait with two staged avatar views from the current batch. A separate background pass prevents terrain depth from masking props. Missing QC views are reconstructed on save. No change to shelf records.
- QC covers missed drops, crank drags, stirring past the rim, cleaning, both map sizes and the JPEG. Check other heroes and courtyard sightlines manually. Roll back the A08 changes together. Existing JPEGs remain readable.

### A09 · 2026-12-27 · Working courtyards and the minigame reference

- Regenerated 45 residential sites with a checked strip for the adults, crate, child and upright cellar shed. The six daytime batches follow game time. U opens the local scene with a fresh batch. The street routine stays separate from player inventory.
- Added 30 phase-specific street invitations and doubled repeat intervals. Six sampled roasting sounds replace the pitched blister and timed noise. The heat ring and panel use the same whole-percent values. Hold left to inspect, drag between positions, release to swap or drop and right-click to flip. The centre has the fastest rate.
- Thinned decorative benches by location and halved litter sites before collision registration. Transit and job seats stay intact. Courtyard source signatures invalidate the affected cached pages.
- [Design standard](minigame-standard.md) and [illustrated edition](minigame-standard.docx) record the review decisions, worked example, acceptance tests, next-activity sheet and dialogue.
- Recheck via tools/test_ajvar.py --render and tools/test_sessions.py. Inspect the first and last batches and shed clearance in city play. Roll back the site generator, coordinate map, rig frames and actor drawing together. Saved jars still load. Gifts for relocated sites remain attached to their old coordinates.

### R20 • Live river and shared hands

Track the eight development phases, checks and open work in [the fishing log](fishing-progress.md). Compare twelve bait profiles in the menu and in a solo session. The live view uses the player's bank or bridge. Check a seated cast, a standing cast and a reply to a passing neighbour. Inspect the shared finger rig on the wheel, on the rod and in Ajvar. Full-body animation has a separate rig.

### A01 • Courtyard visibility and props

At 17:00 check a pepper pin from the pavement, approach within five metres and press U. The loaded map failed the route check at 16 of 45 original plots. Reorient one and move 15 locally. Keep all original jar and gift IDs. Draw the cook group even below the traffic detail threshold. The 45 placement and actor checks pass on the baked layouts. Isolated meshes measured 12,016 triangles for the stove, 12,672 for the flowered pot, 10,932 for the open crate and 10,484 for the assembled shed. The street render at the player's particular marker remains unverified. Use `tools/ajvar_sites.py --repair` after map changes.

### V06 and R20 • 2026-12-28 • Tyre work and float fishing

- User priority brings normal fishing forward. Magnet fishing remains a separate brief. See [the two briefs](../sandboxes/designs/006_020.md). Start from Мини игрици or use `run.bat sandbox vulcanizer` and `run.bat sandbox fishing`.
- Solo entry uses U in a supported stopped car near a service bay or on foot at a dry bank. Save records are `tyre_slips`, `fishing_best` and `fishing_log` on the existing shelf. One passing job clears at most one flat. The temporary shelf never pays into the city. Session tools are loaned. P exports a separate keepsake.
- `tools/test_workshop_river.py --city --render --audio` covers rim vectors, tension at three frame rates, missed strikes, road retries, catches, records, GL and JPEG. The local world probe found 62 bays and 80 dry-bank samples. These are geometry checks, not 142 manual playthroughs. Ajvar, wash, sessions and equipment have separate regression suites.
- The visual review replaced plain backdrops, a flat tyre wall and separate bead-shaped scales. Added material and water shaders, sixteen audio clips, gameplay particles, and updated the materials in 01 and Автоперална. See sections 15–17 of both standard editions. The new scenes use generated fixed views behind real-time models. The road test is a short steering simulation. Full city views, HDR display output, close contact, controls, sound balance and performance on other GPUs need review.
- For rollback, revert the activity change together with its host registrations and city hooks. Existing save files can omit these three optional fields. Never remove the player's photographs or save to undo code.

## Recovery procedure

1. Preserve the affected save and user-created work privately. Reproduce in a separate test slot. Identify the last working code and content pair, activity ID, site, stage, clock, equipment and input sequence.
2. Compare the relevant revisions. Replace the sample revisions and paths below with the incident’s actual references. Inspect adjacent changes to shared camera, input, economy and saves.
3. Separate gameplay, package and data failures. Test with and without optional assets. For a data change verify that the previous reader understands the new save before attempting a downgrade.
4. Prefer a scoped corrective change. For an isolated regression, review a targeted revert on a clean integration checkout. Preserve unrelated work. Never reset the shared tree or overwrite player saves. Restore compatible asset metadata through the normal publisher and record both tags.
5. Repeat the original failure, cancel and retry, check the reward once, reload the slot and exercise neighbouring activities. Record results and remaining risks in history. Follow repository release instructions for any push.

```powershell
git log --reverse --oneline -- sandbox/strategy.md sandbox/progress.md
git log --follow --oneline -- "sandboxes/Skopje 242 - Sandbox Ideas.docx"
git show --stat 43530817
git diff cdffa9b4 43530817 -- src/main.py src/equipment.py src/gearbook.py
git log -S "A01a" --oneline -- sandbox/progress.md
```

## Меѓу блокови rehearsal

Start with rap.bat or МИНИ ИГРИЦИ → Меѓу блокови. The practice scene now has 504 core exchanges in four-act stories, 18 illustrated courts and a reversible word and line builder. Debug sessions freeze the countdown. [Brief, controls and review gaps](../sandboxes/activities/rap/README.md). The four formats share 90 topics and 40 backing selections. The scene slows to one tenth while answering. The shelf is local and shared with solo city sessions. The standalone opener shuffles the neighbourhood and set. Easy and Medium have timed word assistance. The shared street.py prop has an isolated render check. 18 sites are registered in solo play, including two guest sets. Check Активности → Рап дуел. X exports a replay from the shelf or results.

The first verse board obscured the speakers. The revised camera raises them above the choices. A timed miss followed by a strong reply produced the recovery line about the number five bus. The first runs showed large timing swings. Caching repeated poses reduced work. In the last hidden-window orbit at 1280 × 720 on the RTX 4070 Laptop, the 90 measured frames after warm-up took 3.65 ms median and 14.69 ms at the 95th percentile. Reduced detail measured 2.81 and 8.25 ms. These are frame-loop timings under varying system load, not isolated GPU timings. Earlier runs reached 50 ms median before caching. Test a cold scene and sustained play separately.

The street rigs, contact, projected shadows and speech remain stylised. Review the mic exchange, breaker transition and voice cadence in motion with Macedonian players before porting. Tests reconstruct a replay from a temporary shelf. They do not establish that people will enjoy several hours.
