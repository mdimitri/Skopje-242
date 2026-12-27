# Skopje 242 sandbox development strategy

[Minigame development standard](minigame-standard.md) · [Illustrated Word edition](minigame-standard.docx) · Use section 11 to brief the next activity.

**First milestone** — Make one courtyard in Aerodrom worth stopping for. A player should follow smoke to a stove, roast a pepper badly, understand why, improve on the next pepper, and take a jar home. That experience is the test of our infrastructure.

[Progress, decisions and recovery history](progress.md) · [Creative catalogue, 108 entries](../sandboxes/Skopje%20242%20-%20Sandbox%20Ideas.docx) · [Game technical context](../technicalContext/README.md)

This is the proposed development plan. The progress file records what actually exists. Numbers refer to Word headings, independent of production order. Keep 11 as the electrical part of 07. The existing wash and mowing are reference implementations outside the 108. Preserve the original shortlist as a creative ranking. Production order weighs technical reuse and variety as well.

## 1. What players should experience

A player should be able to spend an evening in Skopje without taking a story mission. A bouncing ball, wedding horns or smoke between apartment blocks should lead to play. Show the activity taking place before the hero arrives. Give the player a meaningful physical action immediately, a reason to improve and a result they can see later.

- **Physical control.** For a wheel bolt, select the socket, align it, apply pressure and rotate. Show increasing resistance. A damaged thread should change the next action. Use a meter only when it helps read the object.
- **Learnable mistakes.** Predict what will go wrong, show it on the object, let the player react and explain permanent damage before committing. A torn sheet can be patched. A scorched batch stays scorched. Allow a fresh attempt.
- **Depth.** Combine at least two relevant skills such as timing and observation, dexterity and planning, memory and judgement, or design and resource management. Teach them separately before combining them.
- **Variation.** Author combinations of starting condition, customer, equipment, material quality, place, weather, time, interruption and rare encounter. Keep the underlying rules consistent. A familiar customer remembers a favour. A different oven changes timing. Shuffle combinations without immediate repetition and retain a reproducible seed for debugging.
- **Personality.** Give every activity a signature moment. A pigeon chooses the hero’s head, a paint customer brings a torch, or a neighbour catches the player’s missed oro step. Keep jokes responsive to the actual mistake and vary the line on repeat visits.
- **Consequences.** Keep something specific, such as a labelled jar, a tune, a dent, a new acquaintance or a story another NPC can retell. Let creative players continue without a timer or leaderboard.

### What the burek test should reveal

| Action | Visible result | Player response |
|---|---|---|
| Spin too fast | A thin patch opens into a tear | Slow down and fold a thicker edge over it |
| Oil less than 90% | Dry pale patches | Tilt the light to find gaps before rolling |
| Cover less than 90% evenly with filling | A cut reveals an empty sector | Redistribute before baking or choose which portions to serve |
| Too hot | Exterior burns while the centre stays soft | Adjust heat earlier on the next order |
| Too long | Dry edges spread inward | Remove the next tray sooner |
| Cut unequal quarters or eighths | Customers compare portions | Use the radial guide or compensate the customer |

A good playtest ends with the player explaining the difference between too hot and too long without reading a failure message.

## 2. Choose how each activity runs

| Mode | World and camera | First examples | Main risk to test |
|---|---|---|---|
| Dedicated 3D scene | Pause solo city simulation, retain location and hero, stage detailed objects under a close camera | Ajvar, burek, mechanic, billiards | Return to exactly the right car, seat or foot position, input and audio state |
| Live world | Keep traffic, pedestrians, light and weather running in the streamed city | Fishing, graffiti, photography, parking | Moving targets, blocked sightlines, streaming boundaries and interruptions |
| Hybrid | Keep the real site and actors, temporarily take control of the camera or local action | Basketball, welding, wedding, pigeon flight | Actors leaving range, conflicting controls and safe camera return |
| Persistent activity | Store compact changes and update from elapsed game time when revisited | Apartment, loft, garden, friendships | Save compatibility, duplication and missing assets |

Persistence can accompany any of the first three. Document which clock advances, what happens to an active quest and what survives exit for each activity. Start solo. A paused scene must never freeze a multiplayer session. Add spectators or co-op only after defining ownership, synchronised actions, late join and disconnect behaviour.

### Reuse what works

- [Carwash](../src/carwash.py) and [sites](../src/washlots.py) demonstrate 62 physical locations, surface hits, foam and rinse, a specialised camera and paid sessions. Preserve low-speed entry, threefold local rinse with foam and the 90% one-star reward. Its 10 cm surface cells are a reference for coverage. Fine writing and tiny decals need a finer representation.
- [Mowing](../src/mowing.py) demonstrates local activity on streamed lawns, eligible sites and growth. Test the original shift and regrowth when changing shared controls.
- [Missions](../missions/README.md) already cover 50 solo quests with GPS, interactions, narration, pickups, choices and progression. Reuse relevant features. Existing precision parking, social basketball and pigeon flight are starting points for their standalone counterparts.
- [Main loop](../src/main.py), [awards](../src/actors.py) and [saves](../src/savegame.py) are integration boundaries. Review the current Tab wheel before adding a tool. An equipment catalogue describes gear, and the inventory determines ownership.

## 3. Repository layout and responsibility

Use singular `sandbox/` for this plan and ledger. Keep the existing plural `sandboxes/` catalogue in place. The following runtime and asset paths are proposals. Add files only when a playable activity needs them.

| Proposed path | Responsibility |
|---|---|
| `sandboxes/catalog.json` | Stable ID, name key, mode, entry conditions, site types, icon and activity module. Register once. |
| `sandboxes/runtime/manager.py` | One active session, offer, enter, update, completion, cancellation and cleanup |
| `sandboxes/runtime/interaction.py` | Shared selection, reach, tool and object manipulation where proven reusable |
| `sandboxes/runtime/camera.py` and `controls.py` | Camera transitions, cursor, input context, remapping and assist settings |
| `sandboxes/runtime/rewards.py` and `persistence.py` | Apply an outcome once, save durable changes and read older slots |
| `sandboxes/activities/001_ajvar/` | Activity rules, simulation, view, local tools, site integration and authored variations |
| `sandboxes/designs/001_ajvar.md` | Playable specification, design decisions, acceptance tests and links to the catalogue |
| `assets/sandboxes/shared/` and `assets/sandboxes/001_ajvar/` | Common props and activity-specific content, subject to packaging rules |
| `tools/sandboxes/` | Site checks, asset generation, isolated launch and tests |

Use zero-padded numeric prefixes for directories, never a title as a saved key. Preserve existing IDs on rename or merge. Reference external localisation through the game’s text system. Keep generated player files outside tracked assets.

### Session contract

1. **Discover.** A site offers an activity only when nearby and eligible. Show hours, cost, expected commitment, required item and an explanation if unavailable. Avoid covering mission icons.
2. **Enter.** Check mission, map, wheel, vehicle and other modal state. Capture camera, cursor, equipment, movement, audio and clock state. Load required assets before charging. A failed load returns cleanly.
3. **Play.** Route input to one owner. Pass game time and real time deliberately. Activities own their mechanics and scene. Keep activity-specific branches out of the main loop. Release transient effects when switching stages.
4. **Resolve.** Produce one result containing quality, earnings, costs, inventory changes, relationships and authored output. Apply rewards through the existing economy after checking money and combo multipliers. Pay once per result. Avoid awarding money per rapid input.
5. **Leave.** Confirm loss of meaningful work. Define refunds, consumed ingredients and saved partial work in the design. Restore controls, camera, audio and position on success, cancellation, failure or interruption. Suppress the closing input so it cannot fire again in free roam.
6. **Return.** Load per-slot mastery, records, site changes and item references with defaults for old saves. Keep large images outside save JSON. A missing preview must not destroy the item. Test repeated loads and switching between heroes.

## 4. Mechanics to share once demonstrated

| Capability | First proving ground | Next applications |
|---|---|---|
| Surface layers, coverage, wetness, masking and removal | Wash reference and graffiti | Spray booth, apartment paint, polish |
| Grab, inspect, rotate, place, snap and stack | Ajvar | Produce, furniture, parts, firewood |
| Tools, alignment, torque, impact and assembly | Vulcaniser | Handyman, mechanic, scrapyard |
| Heating, burning, consistency, deformation and mixing | Ajvar and burek | Grill, preserves, kiflichki |
| Casting, winding, snagging, tension and swinging | Magnet fishing | Fishing, towing, kites |
| Beat cues, holds, balance and coordinated movement | Wedding oro | DJ, music, street performances |
| Trust, conversation, negotiation, gossip and memory | Bit Pazar and café | Taxi, pensioners, credit book |
| Trajectory, spin, collision and rebound | Stone skipping and basketball | Football, billiards, pinball |
| Colour, typography, layering, stencils and previews | Jar labels and graffiti | Posters, paint, vinyl and postcards |
| Curiosity, trust, feeding, following and personality | Pigeons | Cats, dogs, ducks |
| Focus, exposure, framing, subject recognition and capture | Photography | Weddings, cat IDs, filmmaking |
| Ownership, placement, records and display | Jar collection and apartment | Trophies, clothing and handmade souvenirs |

Keep the first implementation local where appropriate. Extract the common part when a second activity demonstrates the same need. A steering arc, a tightening sleeve and a vibrating rod are different ways to teach the next move.

## 5. Controls and visual design

| Default | Activity meaning |
|---|---|
| Left mouse | Primary physical action |
| Right mouse | Secondary action, grip or inspection |
| Wheel | Pressure, size, rotation or selection |
| WASD | Movement, stance or physical positioning |
| Space | Context action such as a hop, test or release |
| Shift | Fine control |
| Alt | Alternative inspection view |
| Tab | Contextual tool selection when available |
| H | Optional demonstration or assistance where available |
| Esc | Back, pause or leave with clear consequences |

These are suggested bindings. Check conflicts against the active game build, especially Tab, Alt, H and mission keys. Show actual bindings beside the relevant object. Separate reusable portable gear such as a camera, rod, magnet and rope, torch, recorder or umbrella from the stove, tyre balancer, lift and DJ desk supplied at a site. Never grant ownership from a preview. Restore what the hero was carrying.

Integrate with the [existing Tab wheel](../src/equipment.py). Its solo slow motion and blur belong to the wheel. Multiplayer keeps normal time. Preserve camera, binoculars, umbrella and GPS actions. Keep mission items under mission ownership. Update the [Q guide](../src/gearbook.py) as each activity ships, gate temporary gear to the valid session and verify with `python tools/test_equipment.py --render`.

Use a short demonstration, then guided attempts, then optional independent play. Let players hide guides separately, repeat a step, adjust sensitivity and use a visual cue alongside sound or colour. Check Cyrillic, text scaling, contrast and controller or keyboard alternatives when offered. Avoid covering the working area with tutorials.

| Setting | Interface and feedback |
|---|---|
| Ajvar | Handwritten kitchen notebook, ingredient illustrations, wood and oil controls, live rotating jar proof |
| Burek | Stainless counter, pinned orders, mechanical dials and impatient callouts |
| Mechanic | Physical gauges, diagnostic diagrams and movable inspection lights |
| Graffiti | Sketchbook, pressure and nozzle previews, stencil library, undo and wall history |
| Fishing | Water, float, line bend and subtle tension cues |
| Basketball | Court markings, animated scoreboards and street graphics |
| Wedding | Macedonian patterns, gold accents, foot placements and sleeve tension |
| Market | Price tags, three-item list, scale pointer and seller gestures |
| Photography | Viewfinder, focus, histogram, clipping warning and contact sheet |
| Kafana | Worn menus, stained receipts, hand-written orders and table sightlines |

## 6. Populate the city and produce assets

**Distant.** Stream inexpensive silhouettes, signage, appropriate lighting, smoke and ambient sound. Select active sites by season, local hours and neighbourhood. Avoid ticking every stove in Skopje.

**Nearby.** Show simplified workers, queues, moving equipment, visible stock and contextual invitations. Let the player watch. Use a discoverable triangle and an optional leisure filter on both maps. Keep inactive locations understandable.

**Active.** Promote only the selected site to full interaction. Stream or stage high-detail tools, hands, props and local effects. Retain the same customer, time of day and object layout across the transition. Downgrade on exit. Check memory after repeated visits and preserve distant performance against a matching route.

### Art and placement checklist

1. Collect local references and record provenance. Separate an establishment, moving machinery, handheld props and generated artwork. Identify what the player will see behind removable panels.
2. For each model record scale, pivot, moving parts, sockets, collision, affected materials, texture sets, animation range, detail levels and fallback. Test reach and hand placement in the actual activity camera.
3. Use a sandbox showroom building on the existing gallery where practical. Inspect tools, food, machines, animation, lighting, worn variants, materials and collisions in isolation. Test the same objects in the city.
4. Check site access, approaches, slopes, entrances, blocked doors, overlaps and duplicate OSM shells. Follow the road rulebook for any road-network adaptation. Keep signs and map markers consistent. Verify with and without optional Ultra content.
5. Use the existing Ultra publisher for building GLBs and manifests. Decide how to distribute large interactive objects after measuring a representative pack. Keep raw building files and ZIPs off main. Check clean install, upgrade, missing asset and fallback behaviour.

Carry forward the catalogue’s specific targets. Each workshop service gets at least ten locations with 07/11 sharing premises. The scrapyard needs ten dismantlable models. Triple basketball court density, double small football pitch density and aim for about 20 billiards clubs. Record baseline counts before measuring increases. Include two or three lofts per neighbourhood courtyard where proposed and audit fit. Vodno needs both terminals, towers, cables and independent circulating cabins. Validate the specific Skopje saw vehicle for 27 before final art.

## 7. Progression and connected outcomes

| Mastery | Proposed unlock |
|---|---|
| 1 Почетник | Basic tools, demonstrations and guided play |
| 2 Чирак | Additional equipment and opportunities |
| 3 Мајстор | Professional tools and demanding customers |
| 4 Легенда од маало | Local recognition and special challenges |
| 5 Скопска легенда | Unique commissions, trophies and cosmetics |

Reward quality, different approaches and repeatable skill. Avoid advancement through idle time or rapid clicks. Let relaxed play remain useful after mastery. Keep ownership, neighbourhood reactions and per-activity mastery distinct from existing quest reputation. Record any explicit crossovers in both designs.

- **Food chain.** Buy peppers at Bit Pazar → cook ajvar → design a label → sell at your stall → improve local standing → buy equipment → enter a competition → display a trophy.
- **Car chain.** Salvage a wreck → repair the vehicle → balance wheels → apply paint and graphics → wash → attend a meet → photograph the car for a billboard.

Ship each link independently. Supply starter peppers and a simple shelf before the market and apartment exist. Keep the specific item identity, quality, creator and appearance when later integrations arrive.

## 8. Production waves and exit criteria

The [register](progress.md#activity-register) assigns every ID a proposed wave. These are sequencing decisions, not deadlines. Bring a small comic or gentle activity forward when it can exercise a newly proven mechanic.

| Wave | Deliverable | Evidence to advance |
|---|---|---|
| 0 | Minimal session host, controls, camera, wheel boundary, maps, assets, save and reward path, isolated testing | Enter and leave the ajvar test scene repeatedly. Existing wash, mowing and missions still work. |
| 1 | Six flagships below, developed sequentially where they share dependencies | Each has a playable full loop, local identity, failure recovery, saved consequence and verified return to free roam. |
| 2 | Burek, Bit Pazar, café, grill, watermelon, kiflichki, fishing, photography, handyman and firewood | Demonstrate a market purchase used in cooking, a kept photograph and reuse of tools or tension. |
| 3 | Repair, paint, scrapyard, inspection, towing, fuel, parking, meets, sound systems, interiors and street cinema | The same car retains changes through a workshop, a meet and a reload. |
| 4 | Sports, arcades, pensioners, nightlife, pirate radio, DJ, taxis, buses and social encounters | Demonstrate a repeat visitor, an authored audio result and live travel without broken controls. |
| 5 | Apartments, pets, plants, family rituals, crafts, parks, rooftops, kindness and experiments | Revisit a home and neighbourhood after elapsed time and reload. Earlier creations still appear. |

### Flagship order

1. **01 Ajvar.** Establish hands, heat, ingredients, NPC commentary, labels and persistent output.
2. **24 Graffiti.** Paint a real wall, save the design, remove one layer without touching another. Target 150 original stencils, ten finishes, colour, masking, pressure and nozzle control.
3. **19 Magnet fishing.** Cast and feel the difference between a scrape, a catch and a snag. Recover from a bad angle and retain a specific find with its location.
4. **06 Vulcaniser.** Read fit, change a wheel, diagnose a puncture, balance both faces and verify the result on a drive.
5. **18 Pigeons.** Recognise one bird, gain trust, fly it in third person and return to the same loft. Extend to flock guidance, colour variation and breeding.
6. **29 Wedding.** Discover the convoy, join the circle, plant feet with A/D while balancing with the mouse, recover a missed step and lead a phrase. Integrate instruments, photos, guests, food and the album.

### First playable build, 01 Ajvar

- **One pepper.** Use inexpensive geometry before final art. Roast each side independently. Turning, dwell and heat affect blistering, char and smoke. Let players infer which side needs attention. Compare equal cooking time with different turning patterns.
- **One batch.** Add competing peppers, messy peeling, seed removal, a grinder and stirring. Measure removal of at least 90% of charred area. Test either side of the threshold. Wood changes heat with a delay. Oil affects consistency independently. Show when the result becomes irreversible.
- **One jar.** Fill it, edit two lines of Cyrillic text, rotate a live label and keep the result across reload. Grow the proof into a library of 200 original logos and a high-quality render under `GTA/ajvari/user/`. Test long text, duplicate names and missing renders. Keep user output out of source control.
- **One neighbourhood.** Follow smoke from the street into an Aerodrom courtyard. Hear Баба and тетка disagree about the peppers. Eat, store, sell or gift the jar once. Cancel at each stage and revisit. Add neighbourhood and seasonal variation after this works.
- **Readiness.** Capture a clean run, a ruined batch, recovery on another attempt and a reload. Compare slow and fast frame rates, input latency, memory and frame times. Ask a new player what caused their mistake and what they would change. Fix unclear feedback before scaling locations or artwork.

## 9. Repeatable production and testing

| Stage | Required output |
|---|---|
| Design | Numbered brief covering location, fantasy, stages, controls, UI, errors, assistance, variations, rewards and saved state |
| References | Local visual and audio references, equipment details and open research questions |
| Prototype | Playable core action with placeholder assets, one deliberate failure and a way to improve |
| Assets | Interactive meshes, textures, animation, audio, LODs and placement manifest |
| Gameplay | Complete rules, skill progression, variation, NPC responses and replay |
| Presentation | Activity-specific interface, effects, sound, voice, transition and tutorial |
| Integration | Real location, equipment, map, economy, interruption handling and load/save |
| QA | Automated results, observed play, screenshots or video, timing and memory comparison |
| Release | Reviewed package, Macedonian notes for the push, verified main revision, asset references and recovery record |

Proposed direct-launch commands, to implement with the first playable builds:

```powershell
run.bat sandbox ajvar
run.bat sandbox burek
run.bat sandbox vulcanizer
run.bat sandbox graffiti
```

A developer playground should select a stage, seed, weather and time, spawn an object, vary ingredient properties and difficulty, provoke a complaint, force success or failure, inspect geometry and collision, capture a replay or screenshot and benchmark frames. Isolate test saves from real progression. The normal city entry remains the final acceptance path.

Test deterministic rules without rendering where possible. Then verify camera, input, visible contact, sound and Cyrillic in the actual game. Compare the same route and hardware before and after the change. Record the observed results, including failures. Run relevant existing checks such as `python tools/test_carwash.py` and `python tools/test_side_quests.py` for affected integrations. Follow the current repository sync and packaging instructions in [AGENTS.md](../AGENTS.md).

## 10. Coordinate changes and recover safely

Assign one integration owner for shared contracts, startup and saves. Activity work owns its numbered folder, brief and tests. Art owns reference sheets, model checks and generation. QA owns reproducible evidence and regression cases. Separate chats can cover infrastructure, ajvar, graffiti, magnet fishing, workshops, art and testing. Register each handoff in the ledger before overlapping edits.

Use a branch or worktree boundary only where consistent with current repository instructions. Keep each release traceable by stable activity ID, exact code revision, content revision, save compatibility and test evidence. Record changed decisions as superseding entries. Follow the [recovery procedure](progress.md#recovery-procedure) before reverting a release. Keep this strategy current when durable decisions change.
