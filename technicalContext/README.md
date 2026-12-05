# Technical context index

Purpose: a compact, source-grounded latent map of Skopje 242 for quick agent orientation. It records relationships and implementation intent that are expensive to rediscover. It is not copied source and cannot replace checking current code. Target size is below 50,000 tokens. Current code and data always win when they disagree with this guide.

## Identity and architecture

Skopje 242 is a Windows-first Python 3D open-world driving and story sandbox, rendered with raylib and selected custom OpenGL paths. Its city geometry is generated from OSM and terrain inputs, with authored/procedural detail. The runtime consumes a baked world directory rather than parsing source map data every launch.

Architecture is a modular monolith. `src/main.py` is the composition root and owns startup, world readiness, long-lived simulation objects, and the frame loop. Most feature modules expose functions, data, or small stateful classes consumed by that root. The build pipeline is a separate tool application under `tools/`. Shared geographic or gameplay data conventions appear in modules under `src/`, while specialized build-only geometry lives in `tools/`.

Quick path map:

| Need | Begin at | Related implementation |
| --- | --- | --- |
| Launch, CLI, startup, frame composition | `run.bat`, `src/main.py` | `src/settings.py`, `src/updater.py`, `src/ui.py` |
| World source acquisition and build | `tools/build_world.py` | `tools/stages.py`, `tools/fetch_world.py`, `tools/terrain.py`, `tools/pack_world.py` |
| Runtime world loading and spatial queries | `src/world.py` | `src/geo.py`, `src/roadwidth.py`, `src/crosswalks.py` |
| Rendering and GPU resources | `src/render.py` | `src/gfx.py`, `src/gl3d.py`, `src/fastrl.py`, `src/present.py`, `src/lightmap.py` |
| Surface texture packs | `src/surfacepack.py` | `assets/textures/*/README.md`, `tools/process_texture_mosaics.py` |
| Player and AI simulation | `src/actors.py` | `src/driving.py`, `src/vehicles.py`, `src/trafficproc.py` |
| Dialogue and character identity | `src/characters.py` | `src/talk.py`, `src/texts.py`, `src/strings.py`, line/profile modules |
| Network session and replicated play | `src/mp.py` | `src/mpnet.py`, `src/discovery.py`, `src/mpgame.py`, `src/mpprofile.py` |
| Sound and music | `src/audio.py` | `src/soundlib.py`, `src/soundproc.py`, `src/radio.py`, `src/voice.py` |
| Data/visual quality checks | `tools/*_audit.py`, `tools/check_*.py` | Feature-specific test scripts in `tools/` |

## Runtime lifecycle and ownership

On Windows, `src/gpu_choice.py` asks DXGI for the high-performance adapter by default. Graphics offers a power-saving override on restart. Hover over the GPU description for the executable path and Windows settings. When Windows reports the same first adapter for both policies on a multi-GPU PC, dedicated video memory breaks the tie. A shared Python installation gets a game-specific executable under `.runtime/graphics` so its Windows graphics preference is isolated. The splash and gameplay paths verify the live OpenGL adapter by Windows LUID where available, otherwise by normalized renderer name. A mismatch stops launch with the exact executable and Windows Graphics instructions in the dialog and `logs/gpu-error.log`.

`run.bat` is the supported launch path. It creates or uses the managed Python environment, installs requirements as needed, and enters the game startup. `src/main.py` first establishes logging and an early splash path, optionally checks for updates, imports the broad runtime system set, parses launch arguments, ensures the selected world exists and is usable, then constructs the runtime systems and enters interactive play. Startup paths include demo world, custom world, refresh/build, menu, and multiplayer host/join. Confirm exact flags and sequencing in current source.

`src/updater.py` compares only the `Тековно ажурирање` notes at the installed commit with the new commit, so archive backfills are not mistaken for changes in the current update. The update prompt shows those notes first, then a scrollable archive grouped by the active major's sub-major bands and the chronological major releases. It also shows a Macedonian fallback when notes are unavailable.

The launcher monitors full city bakes for an hour without output. Download limits still apply to total elapsed time. The launcher passes UTF-8 to its tools so Macedonian build messages also work in redirected logs.

`main.py` is deliberately large as the integration/composition point. Feature logic should normally live in an appropriate focused module and be passed the needed state from main. Before changing initialization order, search constructors and update/draw call sites in main because a subsystem may rely on another subsystem already existing.

Frame ownership is split between game state and presentation. Simulation systems update entities and world state. Renderer and UI functions consume that state to draw. The `render.py` / `present.py` / `gfx.py` / `gl3d.py` division is a useful first map, but verify concrete ownership from imports and calls before touching a rendering path. Window and GPU operations generally belong on the main thread. Startup helpers such as `loading_task` keep the window responsive while CPU or I/O work runs off-thread.

Long-running and CPU-heavy work has explicit support: `src/cpusched.py` pins the main frame thread to hybrid P-cores (`ABOVE_NORMAL`) and worker processes to E-cores (`BELOW_NORMAL` + EcoQoS), `src/trafficproc.py` runs sharded 2-worker traffic and distant-pedestrian AI (`PEDS_ON=True`, decoupled ~30 Hz dispatch with 60+ Hz coasting, lag-compensated pose sync, and border-only ped IPC), `src/modelpool.py` builds procedural `car`, `carlod`, `carbody`, `trailer`, and `ped` meshes off-thread (capped uploads in `render._collect_models`), and `src/bake.py` streams chunks. Avoid adding expensive repeated work to per-frame paths. Profile using `tools/perf_bench.py`, `tools/perf.py`, `tools/perf_gl.py`, and `tools/perf_report.py` when changing hot paths.

## World data model and coordinate flow

The source world pipeline starts from OSM and elevation inputs fetched or placed under `data/`. `tools/build_world.py` interprets source features, applies project-specific procedural rules, and emits mesh layers and runtime metadata. The output is packed into a versioned world directory with a manifest. `src/world.py` validates that manifest, loads the baked components, and provides runtime world geometry, collision/spatial indexes, routing data, and terrain access. Its `lean=True` load mode intentionally omits expensive visual/collision structures for worker processes that only need road routing and heights.

After writing the world parts, `tools/build_world.py` runs `tools/bake_compounds.py` as the separate `baking compounds` phase. The baker uses a lean `World` and `Compounds.bake_layout` without constructing `actors.Sim`; a fingerprint in `manifest.json` reuses `compounds.json` only when the placement code, relevant world parts, and compound source data match. On a cache miss it rebuilds the layout from those inputs.

`tools/landmarks.py` supplies ID-keyed procedural meshes for 18 Skopje landmark types (Millennium Cross with 12-column apostle platform and 4-face lattice truss, Assembly/Sobranie with 3 ribbed glass domes, Government House as a 7-pavilion neoclassical superstructure matching its 41-vertex OSM cluster, Central Post Office with flared lotus petals, National Arena Toše Proeski with `SKIP_IDS` suppressing the 4 duplicate OSM grandstand ways, Archaeological Museum, Macedonian National Theatre, Museum of the Macedonian Struggle, Old Railway Station / Museum of the City of Skopje with its 5:17 clock and ruined east wing, National Opera and Ballet, Macedonian Philharmonic, Daut Pasha and Chifte Hammams, Boris Trajkovski Arena, Universal Hall, Cevahir Sky City towers A–D, MRT Center, and Kenzo Tange's Skopje Railway Station) plus crenellated Kale Fortress walls with alternating tower types. `tools/arch.py` (Porta Macedonia) and `tools/monument.py` (8-lion Warrior on a Horse fountain and single-sided Stone Bridge with central mihrab bastion) and `tools/worship.py` (Soborna Crkva, Sacred Heart, Ottoman mosques, Orthodox churches) provide the remaining bespoke landmarks. These meshes are baked into the world pack (world `VERSION = 96`), so changes require a `build_world.VERSION` bump. Verify with `python tools/test_landmarks.py [--render]`. Public hospital, clinic, school and kindergarten compounds use service-specific signs and entry warnings in `compounds.py` and `compoundart.py`.

Road lane and width tags flow from OSM through `tools/build_world.py` and `tools/roadclean.py` into the graph and road mesh. Explicit OSM lane counts, directional splits, and widths are preserved; class lane caps and inferred widths apply only when OSM has no corresponding tag. Keep junction and bridge surface widths tied to the stored carriageway width, while lane markings use the directional lane counts.

The ground-road mesh uses the compiler in `tools/roadvault/road_candidate.py` for every world build; the former environment switch no longer selects another road builder and candidate tile failures stop the build. The `roads3d` stage passes original OSM ways to `tools/roads_candidate.py` through `tools/roads_designer.py`. The adapter splits ways at shared nodes, like the preview, and uses the authored Partizanski–Glavinov core when its OSM inputs match. It retains reviewed inference windows for eight other reference sites. Both `roads_candidate.build_tile` and `build_site` (via `_extra_ground_edges` and `run_candidate.infer_site`) also inject cooked ground drive edges omitted from raw OSM `at_grade()` ways—specifically bridge ramps demoted to street level by `ramps.py` (such as Kiro Gligorov / Aleksandar Makedonski at Avtokomanda), nonzero-layer non-bridge/non-tunnel ground streets, and the ground halves of OSM ways partially extended onto a bridge—while keeping tunnels excluded and hashing those extra edges in `road_cache.key`. For the candidate builder, `roads_candidate.sync_graph_sections` derives ground and bridge lane counts, widths and tapers from the same OSM cross-sections, and graph cleanup preserves junction geometry. At bridge mouths, eligible one-way lane changes use the same profile on approach geometry, deck geometry and runtime traffic. `junction_net.port_decks` follows the profile for deck width and markings and uses the land-road asphalt palette. `roadwidth.lane_offset` and `actors.Traffic` follow the taper and keep cars out of lanes too narrow for them. Bridge decks retain their separate graph and elevation handling; authored junction movements and dynamic vehicle turns still need verification against the finished mesh. Startup checks baked world versions before accepting a prebuilt pack.

Before building meshes, `tools/building_move.py` tries to move whole road-overlapping building footprints by at most half their width in the direction of movement, while checking neighboring footprints, water and the road corridor. `tools/build_world.py` updates the building mesh inputs, collision footprint, chunk, rooftop positions and occupancy masks; buildings that cannot be moved safely use the existing clipping fallback.

The `road_controls` stage adds citywide traffic controls with the candidate's signal meshes and live phases. It selects junctions from mapped signal locations and the road network, matches existing zebra sections where possible and adds stop lines, approach warnings and pedestrian signals. The approved Glavinov control plan takes precedence.

Both control passes place gantries on the painted stop line, looking farther outward for clear supports. The city pass checks for a stop within 50 m along the same directed through route before adding another. Inferred slip yield teeth are moved upstream if they overlap an adjoining carriageway footprint.

Starting the road tiles early beside the one-core stages was measured and rejected: on the 20-thread laptop the contention slowed the main process by more than the overlap saved. Any triangle subdivision before terrain draping must go through `tools/subdivide.py` (an edge is split by a rule on that edge alone): per-triangle splitting opens hairline cracks. Worn footpaths draw from one random sequence per sample / building / POI and derive node ids from positions, so a map edit stays local. `tools/footpaths.py` chooses several building frontages, adds road-network shortcuts, and checks routes against buildings, water, rail, roads and slope; emitted paths are walkable and never drivable. Quay-adjacent mapped walking and cycling paths are widened to shared two-way routes in `tools/quays.py`, with a dashed center divider placed just above the path surface.

`tools/rail.py` keeps ballast and sleepers out of level-crossing panels. Crossing panels follow the road mesh elevation, remain below lane markings, and meet the crossing rails; the level-crossing posts stay beyond the carriageway edge.

`tools/rail.py` emits 3D ballast, sleepers and rails for ground track, grades joins between ground and viaduct sections, and builds level-crossing panels and barriers. `src/trains.py` draws passenger, cargo and tanker consists; `Sim.try_enter` boards from a stopped station-side train and uses F to alight at ground level. Ground rail corridors are cleared of trees, lamps and parked cars in `tools/build_world.py`. Street parking intensity follows building density and city-center distance; mapped parking lots use lower occupancy for large or peripheral lots. Park and hedge shrubs use sentinel kind 255 in the tree rows and eight alpha-card variants from `src/treegen.py`.

`tools/landmarks.py`, `tools/arch.py`, `tools/monument.py`, and `tools/worship.py` supply the bespoke Skopje landmark and worship meshes (verified by `tools/test_landmarks.py`); check OSM IDs and official/history sources before changing landmark overrides.

Road work runs as one batch on all cores (`roads_designer.add_tiles`): 300 m road tiles (150 m tiles were tried and dropped footpaths), one job per reviewed window (`roads_candidate.build_site`; the tiles leave those windows empty) and the deck tiles, longest first. `tools/road_cache.py` stores each road tile and window under a hash of the builder code and the inputs it reads; change what `build_tile` reads from graph edges and its `_used` filter together. Outlines are merged within 5 mm (`roadvault/mesh.py` `MERGE`, also on traced road sides before polygon work) and buffers use `road_candidate.ARC` segments per quarter circle. The 90 m tile margin matters: narrower margins drop footpaths whose attachment lies outside it.

The candidate tiles store a compressed half-metre height map of their asphalt and raised polygons in the baked surface data. `World.ground_y` and `World.kerb` use it to put pedestrians and vehicle wheels at the rendered surface height. Earlier worlds retain the graph-based height lookup. Tunnels use the draped road ribbon because the ground candidate excludes tunnel ways. From world version 91, an explicitly negative-layer carriageway that crosses a higher bridge without sharing a node also enters the underpass pipeline. Inferred median noses leave room for the generated vehicle envelopes. The paired Goce Delcev tunnel carriageways get a concrete median raised twice the sidewalk height, tapered over 25 m and omitted from the traffic graph; `World.pedestrian_ground` rejects its corridor. It remains physically climbable at speed under the road rulebook.

The candidate infers missing zebra crossings at substantial ground junctions, verifies both landings against the finished walkable surfaces, and links opposing carriageways across a known median. It tapers eligible one- or two-lane width changes, widens urban single-lane slips by 50%, and links enclosed slip refuges to the outer sidewalk where both landings join walkable surfaces. It generates turn arrows, slip yield markings and mapped cycle-lane markings. Candidate gantries span perpendicular to the local road heading and their heads share that span. Citywide controls use the nearby original OSM way for their local heading when it matches the traffic graph.

For eligible one- or two-lane additions and removals on a straight one-way or two-way continuation, including bridge mouths whose ways share a name, ref, or highway class, `lane_transition_profiles` targets a 25–50 m taper, aiming for 50 m, and extends the smoothstep taper across adjacent straight wide segments via negative hold offsets (`-elapsed`) so short segments still transition smoothly. The authored Glavinov queue length is a separate 25 m measurement. `align_slip_forks` shifts the main and right-hand slip cross-sections smoothly at eligible shared nodes, and `sync_graph_sections` carries those shifts into `roadwidth.lane_offset` so traffic follows the same geometry.

All road-network builds and algorithm adaptations are also governed by the user’s [RoadNet rulebook](../RoadNet%20rulebook/RoadNet%20rulebook.txt). Consult it before each such change, verify each applicable constraint in the output, attempt corrections for violations, and report any constraint that remains unmet.

Bridge approaches trimmed by `roads_designer.deck_feet` are explicit candidate edges joined through original OSM endpoint IDs. Grounded stretches use a 2 cm terrain tolerance; short portals remain at ground junctions so the compiler sees the bridge arm. `roads_designer.drape_feet` lifts their vertices onto the deck profile, including immediately rising ramps. `junction_net.port_decks` uses runtime lane bounds and directional counts for deck markings, follows lane-width profiles along the carriageway, matches the land-road asphalt palette, restricts solid abutment walls to grounded ends (`0.15 < H - G < 2.2 m` within 16 m) with sealed breast-walls, fascia cornices and expansion joints so open river/underpass/motorway spans stay unobstructed, and checks heights before blending twin-carriageway medians. `roads3d._piers` and `rail.viaduct` emit transverse portal bent caps and base plinths; `roads3d._refine` subdivides symmetrically on both crests and concave sags; `bake._quay_cells` chooses min-height-difference quad diagonals to prevent embankment/cutting sawtooth spikes. `underpass.roof` applies morphological wall-mask smoothing (`_smooth_mask`), bridges parallel twin roofs, smooths curved tangent frames, and builds 3D concrete portal lintels and pilasters; `rail.build` queries `underpass.StreetTerrain` over covered tunnels, while `furniture.build` (`dry()`) and `build_world.py` keep benches, bins, ground lamps, parked cars and trees out of rivers and underpass cuttings. `tools/test_bridge_interfaces.py` checks approach coverage, sloping deck heights, asymmetric lane markings, stacked-deck separation, open-span clearance, and underpass wall-mask smoothing. Traffic follows marked movements and uses contiguous left-turn lanes beginning at the leftmost lane, preserving lanes through parallel turns; unmarked turns and slip entries retain the outer-lane rules. The same `actors`/`driving` implementation runs in the traffic worker. The route bus controller in `src/transit.py` checks for room beside and behind the bus before lining up in the leftmost lane for a left turn. It brakes before the junction if the bus is still to the right of that lane. Junction complexes count cumulative heading changes when filtering looping movements; `Traffic._pick` plans a simple route to a legal junction exit and does not revisit an interior node, preventing ambient traffic from repeatedly choosing links into a circle. Duplicate turns served by slip lanes are filtered even when the main route divides the turn into several shallow bends.

A driver can also consider a long-stopped traffic car in the existing obstruction-swerving logic, with the same road bounds and oncoming-lane checks as parked vehicles. Traffic attempts the fitted junction U-turn up to 40 m before the node, subject to steering, asphalt clearance, traffic and signal checks. Heavy vehicles and turns that cannot fit still use the ordinary junction path.

Traffic accelerates at 1.5 times its normal rate when a clear opening lets it pull away at low speed, close a following gap or advance through a junction. Unsignalized approaches reevaluate permission each tick using predicted exit occupancy, priority and conflicting paths. Compatible approaches feeding the same receiving lane use vehicle-size- and speed-based arrival spacing: the first car gets the acceleration boost while the following car yields if the gap is too short. A car already crossing carries its route through short connectors. Only signal-controlled approaches can hold an exclusive receiving-lane claim. At a merge from a one-way link onto a non-link road, `Traffic._mapped_lane` selects the rightmost receiving lane without an angle cutoff. This selects a traffic lane; it does not guarantee that a vehicle's turn trajectory stays on asphalt. At an unbalanced slip merge, `lane_transition_profiles` subtracts the lanes supplied by the slip and tapers any remaining width change; it still limits taper length to the available wide segment.

Jam recovery lets a stopped routed car nudge a same-lane leader forward by 0.45 m only after both have waited at least 3 seconds, the leader has no blocker, and its short forward path is clear. The nudge stays on the current edge, stops before the junction, and yields to signal approaches, narrow-road holds, rail stops, pullouts, junction exit occupancy, and physical obstructions. Both cars take 5% of normal light-impact health damage; the action emits no crash event and does not convert routed traffic into a wreck. Low-impact (up to 4 m/s) contacts between other AI-controlled cars also use 5% collision and dent damage and skip crash effects. Player contacts and stronger impacts retain the usual handling.

`Car.s` is progress in the current travel direction for both `d == 1` and `d == -1`. Remaining distance to the destination node is therefore always `edge["len"] - c.s`; signed gaps between cars traveling on the same `(edge, direction)` use `other.s - c.s` without multiplying by direction. Jam lane selection and its live inspector use this convention.

`tools/traffic_audit.py` measures a red-light crossing against each signal item's attached junction endpoint and mapped stop distance. A signal group can span several adjacent junctions, so its group centre is not a valid shared stop-line origin.

`Sim.ev("horn", body=...)` also starts a short flee response for walking pedestrians within 32 m; they run away from the honking vehicle. This covers both player and ambient traffic horns.

The road shader in `src/gl3d.py` uses the baked road palette and surface slope to choose asphalt, paving or ground vegetation detail. It uses world-space textures to keep grain continuous between tiles. Generated ground and building materials blend four spatially selected variants with warped patch boundaries and per-variant scales in `surfacepack.SHADER`. `src/bake.py` offsets the candidate paint palette at upload so that asphalt triangulated separately on the terrain does not hide the markings. City controls skip stop bars that would touch a generated zebra.

`src/geo.py` and the corresponding build helper define conversion from geographic coordinates to local projected coordinates. Keep transformations and dimensions consistent across source acquisition, build, runtime queries, and authored additions. Do not casually mix longitude/latitude with local world units. Inspect `HX`, `HY`, projection helpers, and relevant metadata at the call site.

Build products include metadata and distinct semantic layers such as areas, roads, edges, buildings, props, chunks, surface masks, and terrain. `World.PARTS` in `src/world.py` is a direct index of the current serialized parts. The exact schema is defined by writer and reader code. If changing it, inspect packing, manifest/version checks, loading, demo data, and any worker consumer together.

Generated geometry is designed to be plausible and performant at city scale. Build helpers triangulate polygons, chunk meshes, create collision/routing structures, and add deterministic variation for features without sufficient map detail. OSM identifiers and stable seeds help prevent random visual drift across builds. Continue using deterministic inputs when extending this layer.

## Incremental build system

`tools/par.py` keeps one spawn pool for the whole build; a call's shared context is written to a file that each worker reads once (`par.submit` runs jobs while the caller continues). `--tile N` builds an N x N m square (`tools/tile_crop.py` cuts the data, `tools/geo.py` reads `SK242_TILE`). Stage outputs must not contain clock times or `id()` keys, or later stages re-run needlessly. Module globals that a later stage reads must be listed in `stages.MODSTATE`, or a restart from a middle stage differs from a cold build. Stages marked `join=True` share the cache snapshot of the stage before them (saving a snapshot costs time on one core).

`tools/build_world.py` declares ordered build stages and performs the actual transformations. `tools/stages.py` parses the stage markers, fingerprints each stage's code dependencies and declared input data, and caches stage state and emitted mesh layers. It can reuse unchanged stage outputs and stop propagating rebuilds when an upstream stage's output digest remains unchanged. The final write stage serializes the world from cached layers. This means a helper or imported local module can affect cache validity even when the visible stage body does not change.

When investigating stale or incorrect output:

1. Identify the stage that owns the output in `tools/build_world.py`.
2. Trace helpers, local modules, and input files that stage reads.
3. Check stage fingerprint, cached state, and output digest logic in `tools/stages.py`.
4. Use the project rebuild controls documented in those source files when a forced rebuild is genuinely needed.

The splash map consumes tile plans and start/finish events from road and quay workers, mesh writes, and startup chunk preparation. `src/ui.py` batches map changes into one overlay texture, shows counts while tiles are progressing, and clears each finished tile overlay until the next plan.

Avoid bypassing the stage runner or editing generated cache files as a fix. Changes to output schema may also require a cache format or world version update. `build_world.VERSION` and the stage cache format serve distinct compatibility purposes, so inspect their comments and callers before changing them.

## Subsystem map

### Entities, vehicles, and traffic

`src/actors.py` contains entity/body and simulation foundations. `src/vehicles.py`, `src/vehicle_look.py`, and `src/carbody.py` define vehicle data and geometry. `src/driving.py` implements vehicle motion and control behavior. `src/engine_synth.py` and audio systems provide synthesized sound. `src/laneassist.py` and `src/roadwidth.py` centralize lane/road related assistance and dimensions.

Every vehicle listed in `assets/cars/index.json` (vehicle name -> model key, optional `scale`, `rotor`, `turret`, `bed`) is drawn from a low-poly mesh, `assets/cars/<key>.glb`, loaded by `src/carmesh.py`; this covers all current kinds except the BTR-80, the two-wheelers and both helicopters, which keep their procedural models; Cyrillic lettering on the police, ambulance and fire vehicles is built by `src/livery.py` (word and placement per vehicle name) and laid on the body in `gl3d`. The procedural bodies in `src/gl3d.py` / `src/carbody.py` remain only as the fallback for a name without a mesh. A model holds a body (materials paint, glass, trim, headlight, taillight, indicator) and one node per wheel centred on its hub. Paint vertices carry baked shade and take the game's body colour (with the two-tone roof and the player's roof mark). `gl3d.front_wheel` and `rear_axles` take wheel meshes and positions from the model, and indicator rectangles and night lamp positions come from the lamp materials. The body also carries smooth normals (glTF NORMAL); `carmesh.pack_normals` puts them in uv.y and the glossy car shader (`gl3d.CAR_VS` / `CAR_FS`) uses them for reflections, falling back to facets where they are 0 (procedural models, dents). Vehicles with a trailer are described by `vehicles.RIGS` (semi, tractor); `vehicles.ARTICULATED` adds the bendy bus. `actors.tow` makes the rear axle follow without sideways slip and `actors.locked_yaw` turns both parts together when the joint is on its stop. `actors.CARS_PER_DENSITY` and `actors.road_pull` set how much traffic there is and how it favours multi-lane roads. A car's colour number is turned into paint, roof and stripe colours by `gl3d.paint_scheme`; racing stripes are cut into the mesh's paint triangles (`carmesh.striped`). `vehicles.CAR_KINDS` are the everyday cars: `TRAFFIC_W` gives the three spoiler-equipped sporty models half the relative weight of other everyday cars while preserving the total car traffic weight, and `vehicles.mix_parked` uses the same weighted mix for `PARKED_KINDS`. Rotors, the BTR turret, the semi trailer and the carjack door are still built by `gl3d`. `assets/cars/<key>.jpg` shows each model's reference photo, render and wireframe; `assets/cars/CREDITS.md` lists photo attributions.

`vehicles.CAR_COLORS` now holds 40 base paints, plus nine two-tone and seven stripe codes. Golf Shestka Uvezen, BMW E46 Tjunirana, and Seat Leon Kupra make up the spoiler-equipped sporty group. `vehicles.random_color` samples pearlescent palette codes for 30% of everyday cars, preserving the existing multiplayer color format. `gl3d.car_arrays` marks pearlescent body panels for view-angle/sun sheen. Both vehicle shader paths add subtle road dust and fine scratches to paint-tagged panels. New collision dents are capped at 0.32 m and `gl3d._finish_arrays` shapes them as localized smooth crumples with a shallow raised edge.

Police patrol-car and van meshes receive physical box flashers on the roof and at the windshield base in `gl3d`; `night.Night.draw` places alternating red / blue glows at both locations while their emergency lights are active.

`livery.plate_number` assigns each ground vehicle model and paint variant a deterministic Macedonian registration in `CITY-123-AB` format with a 50% СК share. `gl3d.car_arrays` adds the raised EU-style Cyrillic plate geometry, with `livery.plate_mesh` mirroring the front face's width layout so both sides read correctly from outside the vehicle; trailer meshes carry rear plates, and helicopters are excluded from road-plate rendering.

`actors.ride` raises a vehicle enough to keep each imported wheel contact point at or above the sampled road surface through slope changes and crests; it retains the four-point fallback for procedural and articulated vehicles.

On hills, the player and ambient walkers keep at least 60% of their flat-ground pace uphill. Vehicle uphill gravity drag is capped at 40% of its current engine acceleration, preserving at least 60% of rated pull.

`actors.drive` keeps normal top speed on raised pavements and uses 70% throttle acceleration while the vehicle centre is on one. `actors.settle` applies a one-time speed loss and vertical jolt when new wheels mount a curb, rather than continuously slowing a car that remains on the pavement. `World.break_point` stores the impact direction for a fallen post, and multiplayer sync carries it to other players.

Traffic simulation has a separation boundary. `src/trafficproc.py` runs traffic work in a worker process and reconstructs a deliberately reduced simulation/world view. It communicates state through process connections and serializable values. Changes to live simulation types or road graph fields must be checked against the worker reconstruction/serialization protocol, startup/shutdown logic, and recovery paths. `src/traffic_tuning.py` stores tuning. `src/signals.py`, `src/transit.py`, `src/trains.py`, and `src/stations.py` cover traffic control and transport systems.

The multi-node junction route search in `Traffic._complex_route` checks the accumulated turn before accepting either an internal link or a final exit. This prevents a final turn from completing a boulevard reversal after several individually legal movements.

When a slow car following a reserved movement cannot take its intended step, traffic tries reduced, straight and opposite steering. The opposite-steering option requires the car's corners to remain on road or bridge surfaces and off kerbs, and all options still pass the vehicle and pedestrian clearance check.

When a junction has a left exit and another marked through lane, `driving.movement_lanes` reserves a shared leftmost lane for left turns. A shared lane can carry straight traffic when it is the only marked through lane or the node has no left exit.

`actors.Traffic` groups nearby junction nodes joined by short drive links for maneuver planning, including unsignalized boulevard intersections. Routes through a group cannot revisit a junction node or turn more than the allowed U-turn sweep. Unsignalized movement claims cover at most 1.5 vehicle lengths; a stopped car following another traffic car may creep into the pocket down to a half-vehicle-length gap only when no signal, yield, rail, lane-alignment, pedestrian, or crossing constraint is active. Static bodies still trigger the existing avoidance behavior.

Eligible junction U-turns favor the near receiving lane and use the tightest steerable semicircle when lane spacing is too small; they start at the approach edge and commit only when sampled body corners fit inside the junction width envelope and the trajectory clears traffic. `Traffic._courtesy` treats same-direction stopped or materially slower cars as passing obstacles when no signal or yield hold is active. Parked-obstacle avoidance can extend onto the right sidewalk of a ground road after a delay. It caps the extension at 0.8 m or 70% of vehicle width, whichever is smaller.

The traffic worker builds the curb-height lookup index before reporting ready. This keeps the one-time citywide indexing work outside the per-frame reply deadline.

`signals.Signals.candidate_phases` clusters candidate signal groups by undirected approach axis (`|cos| >= 0.85`) so opposing boulevard approaches run simultaneously with road-rank-weighted green durations (`CANDIDATE_MAJOR_GREEN=22 s`, equal-rank cross axis `20 s`, minor `16 s`, solo crosswalk `24 s`) and balanced pedestrian walk windows (`WALK=6 s`, `WALK_CLEAR=5 s`). In `actors.Traffic`, pure unsignalized slip-lane diverge forks (`diverge_forks`: `in_arms <= 1` with a one-way `*_link` exit) are excluded from junction reservation stops, candidate signals resolve their graph endpoints into `junction_complex`, `_reserve_exits` allows moving green-light platoon followers and checks complex conflicts geometrically via `_claim_path`, `_give_way` filters non-conflicting vehicles inside wide boulevard boxes via `_seg_dist`, `_review_turn` reroutes stalled `lane_stop` vehicles against their physical lane, `_coordinate_jams` runs an $O(N)$ Wait-For Graph cycle detector for 3+ car circular deadlocks, and `driving.follow_speed` uses IDM+-inspired headway (`reaction=0.95 s`, `brake=4.5 m/s^2`, `gap-1.85 m`).

### People, story, and interaction

Pedestrian population follows the menu density and in-game hour profile; the frame-time scaler changes pedestrian model detail, not the spawn target. Traffic density remains subject to that scaler. Ambient pedestrian routing tries a direct walkable segment, then a route via both ends of a nearby zebra crossing, then a budgeted 2 m grid search with waypoint smoothing in `crosswalks.walk_path`. `actors.Peds` steers around corners and walls, uses a shared 2.5 m spatial grid to anticipate and resolve pedestrian overlaps, and allows spawning and roaming on open ground when building-wall queries are loaded.

When a pedestrian initiates a conversation, the opener uses a highlighted, larger world callout and the HUD shows a larger `[F]` prompt; F opens the existing conversation. Ambient pedestrian speech timing uses the performance quality scalar independently of spawn density.

`src/characters.py` coordinates character identity and behavior. Character-specific assets and presentation live in `characterart.py`, `faces.py`, `facerig.py`, and supporting art modules. Story/dialogue content is split by role and content type across `hero_lines.py`, `hood_lines.py`, `peds_lines.py`, `dog_lines.py`, `bible_lines.py`, `hero_stories.py`, `hero_profiles.py`, `hero_names.py`, `slang.py`, `texts.py`, and `strings.py`. `src/talk.py` is a runtime interaction point. Read `text/README.md`, `docs/Skopje_slang_bible.txt`, and `docs/TEXT_SOURCES.md` before changing language conventions or sourced text.

`src/characterart.py` poses the shared skinned pedestrian body from `src/herobody.py`, using the individual posture and motion profiles in `src/charactermotion.py`; `render.py` caches discrete gait and recovery frames. The nine vehicle riders use the shared skinned body; `gl3d._ped_special` supplies their bicycle, scooter, skate or cart geometry and `characterart.py` supplies their riding poses. `Walker.update` and `Peds._advance_vault` start a one-second landing roll and stand-up (frames 48–55) when jumping or leaping while running (or on hard falls), while static and walking jumps use the spread-leg jump pose (frame 16); movement remains controlled by the usual simulation. During a wanted level, nearby walking pedestrians flee and use a level-specific shout combined with a topic from their own `peds_lines.TOPICS` list; `src/kids.py` applies the same reaction to playground children. The compound and wanted arrest sequence escorts the cuffed player toward the nearest gate before the custody screen; `characterart.py` supplies cuffed walking poses. `tools/test_character_animation.py` checks the landing event and generated poses. `tools/shot_character_animation.py` renders pose sheets and GIFs; review captures are in `docs/character_animation/`.

`Sim.try_enter` boards a stopped train at a station and uses F to leave at ground level. Pedestrian fall damage starts above 7.5 m/s and is lethal when it exhausts walker health. `Wanted.clear("busted")` suppresses new reports for 15 seconds so crimes witnessed during arrest/release do not immediately restore the wanted level. `peds_lines.WANTED_PANIC` carries ten templates for each star tier, combined with each archetype's own topic list.

In `src/actors.py`, some walking pedestrians approach and address a nearby player. `src/main.py` opens the F interaction, and `src/convo.py` drives the branching conversations and shared topics in `src/convo_lines.py`. Ten short stories per pedestrian dialogue style, story-specific player suggestions and multi-step money-making schemes are authored in `src/convo_wild.py`. Story selection uses the pedestrian's style and language setting before the opening line; each adult style has clean, street and uncensored stories, while the child style has only age-appropriate stories. A conversation is dismissed if the setting is lowered below its level. Some adult suggestion branches lead to a persuasive choice that pays denars on success; a wrong answer pays nothing, and both outcomes leave the branch. Other suggested actions produce dialogue only. Choices can change mood, transfer money, or start a fight; leaving ends the conversation. `src/talk.py` retains separate encounter text helpers. Bumps use separate escalating speech and trigger a fight on the third bump; children flee instead. `tools/test_convo.py` checks story coverage, tiers, payouts and graph links.

The shared conversation hub presents four eligible choices drawn from the 64 in `convo_lines.HUB_CHOICES`, with 40 choices eligible at the polite level. One slot leads to a longer story; the order stays stable until the hub is entered again. The hub and pending replies respect language changes, and child pedestrians get the clean hub topics. `convo_topics.py` holds the new shared exchanges and mood-based exits. `convo_routes.py` connects three topics to longer stories about mapped Skopje places. The routes use side leads and successive pairs of authored responses. The text files for settings notes, walk-in POI guidance and neighbourhood banners are listed in [the text guide](../text/README.md). `street_speech.py` supplies tiered additions for idle nags and sayings, third-bump threats, H shouts and selected pursuit calls.

World interactions include locations, vendors, services, rentals, work activities, compounds, mall interiors, graffiti, garbage, and breakable chaos. Start from `places.py`, `poi.py`, `poi_vendors.py`, `services.py`, `rentals.py`, `works.py`, `compounds.py`, `mall.py`, or `chaos.py` depending on the feature, then trace main's integration. `World.pedestrian_ground` allows sidewalk kerbs but rejects traffic islands except at zebras; pedestrian placement and corner walking use it. `garbage.make_sites` checks a 3×3 sample of the whole container footprint against raised kerbs and rejects islands. Compound arrests store a per-arrest snapshot of newly reported crimes and bail details for the HUD; heroes with charisma 80 or higher get a random character guarantor and pay half the usual bail.

`compounds.py` builds police and army yards from mapped POIs and OSM military areas, and fenced public yards from mapped health and education POIs. `compoundart.py` renders Cyrillic service signs and uses `ui.mk` to transliterate army place names; gates and guards enforce access. Garbage trucks route to every serviceable container on their route; `garbage.py` animates collection crews near the player and resolves distant stops without visible actors.

Wanted officers and soldiers fire outside the close engagement band, then sprint to cuff a nearby on-foot player; the band is the smaller of half the visible ground-screen span and 55% of weapon range. Pursuit vehicles begin direct line-of-sight pursuit within 75 m, ignore the player car as an obstacle for a light ram, and take a clear-side waypoint around nearby traffic blockers. Helicopter searchlights in `wanted.py` pick randomized ground goals only along clear roof-aware sight lines and keep simultaneous spots apart; `polpads.py` draws a dim tapering cone and soft ground pool. A roughly 10 m/s building collision removes about 90 health from a helicopter; impact adds wobble, the existing damage effect adds smoke, and low health shakes the player camera. Roadblocks add a spike strip from three stars, barricades from four, and a second barrier row at six; a crossing player car receives two flat tires and reduced speed and acceleration. Crawling under a vehicle compares the stable traffic-car source because the collision body wrapper is rebuilt each frame, and its timer scales with vehicle length.

`npcart.py` and `characterart.py` give the Pandur a dark uniform, chest armor, shoulder pads and utility pouches; its carried sidearm is dark. `gl3d._ped_special` uses the same dark chest plate in its fallback street model.

`src/crews.py` draws service and completed-road-crew rings. Service rings use measured task progress (CPR elapsed time, fire level extinguished, or the downed guard’s ten-second timer); a completed road crew shows a full static ring. Active work fades existing lane marks over a three-second window ahead of the spray gun, then fresh white paint is drawn over them; the cone worker's lead distance is 21 m.

Ambulance jobs have the first medic use the AED once during treatment, followed by CPR and revival; `gl3d.py` gives paramedics a red uniform, white patches and a carried AED case, and `render.py` draws the brief shock flash. Fire hoses split at the live centre of the firefighter team and draw as thicker ribbed lines that follow each worker's animated hand; each endpoint has a visible nozzle.

Helicopters are `actors.Heli` bodies. A roughly 10 m/s building collision removes about 90 health; impact or low health makes the flight wobble, and the existing damage effect adds smoke while `main.py` adds player-camera shake. `polpads.draw_beams` clips police and medical searchlights to 500 m; the medical beam is aimed with Ctrl+arrows at 70% of police strength. `actors.fly` ramps rotor speed up while piloted and down after exit, and `render.py` uses the live rotor angle for both blades.

New hero wallets use the profile's base amount times ten plus a 3,000-denar floor contribution. Loading restores the saved wallet as-is. The solo HUD shows a 10,000,000-denar cash target. Pump refueling charges for the missing fraction of a representative 45 L tank; the pedestrian fuel POI only offers directions, since the actual refuel is handled by the station interaction. The companion book's campaign multipliers and net-worth ledger are design proposals.

### Rendering, presentation, and world art

`buildinglod.Captures` combines adjacent vertex spans of each material within one building before uploading its day and night capture meshes. Gaps belong to other geometry and must stay separate. `tools/test_building_lod.py` checks both representations and foreground depth.

`src/render.py` and its imported rendering modules form the runtime drawing stack. `gfx.py`, `gl3d.py`, and `fastrl.py` provide graphics abstractions and optimized native bindings. `src/bake.py` prepares reusable visual data; `src/surfacepack.py`, `src/lightmap.py`, `src/sunshadow.py`, `src/night.py`, `src/smog.py`, and `src/fx.py` cover visual effects or environment behavior. Procedural building and compound helpers include `archkit.py`, `archlib.py`, `facade.py`, `compoundart.py`, and `treegen.py`.

Keep resource lifecycle, coordinate conventions, draw ordering, and batching in mind. For rendering defects, find whether geometry is produced at build time or at runtime before editing. Model and screenshot helpers under `tools/` are useful for inspecting visual output without conflating editor/build behavior with gameplay.

`Sim` creates the world's `billboards.Billboards` after the other static props are ready. The runtime catalog scans sorted 512 × 256 PNGs in `assets/billboards/`. It places up to 5,600 roadside and 2,000 facade panels using the drive graph, surface mask and building rings. The same renderer adds two readable faces to each back panel described by the baked `bus_stops` list. `tools/furniture.py` records mapped and synthetic shelters in that list. Small boards and shelter panels use fixed ads, and large boards rotate every five seconds. A spatial grid limits draw and hit queries to nearby panels. The catalog loads visible textures on demand with a per-frame upload budget. World packs already containing `bus_stops` need no rebuild. Baked color-block boards are separate scenery.

Mounts register in the normal world prop collision grid. `World.break_point` removes the mount, and `Billboards` tips the original artwork to the ground and removes it ten seconds from the hit. `projectiles.Projectiles` also tests the full panel, including elevated facades. Broken mounts use the existing multiplayer prop messages and late joins suppress already broken panels immediately.

Vehicle gloss in `gl3d.CAR_FS` combines a sky/ground gradient with two layers of directional cloud noise, Fresnel clear coat and sun/moon highlights. Ground-facing reflection rays skip the cloud calculation. `gloss_frame` supplies the live day/dusk/night palette for this procedural environment reflection. Matte material tags are excluded. `tools/car_reflection_shot.py` checks real GPU compilation and produces before/after close-ups for all three lighting periods in `output/car_reflections/`. `src/weather.py` drives an optional menu-controlled weather cycle (`settings["weather"]`: clear / auto cycle / always rain, CLI `--weather`) with 2D rain streaks/haze, while `gl3d.weather_frame` pushes `wetInfo`/`wetView`/`wetSkyZ`/`wetSkyH` to `DETAIL_FS`, `SOLID_FS`, and `BUILD_FS` for zero-extra-pass wet asphalt darkening, procedural puddles with rain ripples, and cheap Fresnel sky/neon reflections on wet surfaces and building glass.

`tools/perf.py` uses the normal chase camera for the airborne helicopter and runs third-person foot tests with sprint input. It reports active and target population ranges during the measured frames. A change out of the requested player mode invalidates the capture. `Selfie.chase` scales its rear distance with vehicle length and lowers smoothly in a road underpass; ramp-aware underpass camera paths start the top-view transition before the covered section.

Bridge lamps carry their absolute deck base from `tools/furniture.py` through world props to pole and bulb heights. `LightMap` drapes a finer overlay grid over terrain and elevated bridge decks. Vehicle headlight beams are screen-space shapes independent of source-glow occlusion, and reversing adds white rear light glows and pools. `Night._tail` places articulated bus and rig tail lights using rear headings and hinge transforms. `Night._underglow` draws paired, door-aligned soft spots; the light map filters them bilinearly and caps additive strengths, with the two current layers at 0.7 and 0.3745.

`main.ring_want` tests candidate chunks against the current `render.Frustum` and samples each chunk center's terrain elevation, so the streamed view follows helicopter and free-look turns without discarding high terrain. `Renderer.build_overview` samples the terrain grid through its last row and column; the coarse 3D overview reaches the world bounds. `gl3d.BUILD_FS` writes building fragments with alpha 1 so transparent source texels cannot make building walls see-through at night.

The third-person far ring captures each building's own facades and roof for textured prisms, then samples the same captures on depth-correct sprites beyond 420 m on foot/in ground vehicles (`view_far = 850 m`, chase mid-ring `1.35× VIEW`) or 1200 m in helicopters (`view_far = 2600 m`), with `farview.windows` culled to `BUILDING_WIN_R + S`. `render.Frustum.lod_fpx` caps LOD angular scale at 1080p so 4K does not push LODs outward; `render.py` batches contact shadows and skid decals in dynamic VBOs, sorts chunks by material via direct `RL.DrawMesh`, and `crews.py` instances traffic cones. `present.py` runs half-resolution bokeh DOF (`DOF_HALF_FS`) plus full-resolution sharp/FXAA composite (`DOF_COMP_FS`) at ≥1080p. `night.py` batches glows (`RL_QUADS` with a 64×64 linear radial gradient texture) and beams (`RL_TRIANGLES`), culls behind-camera vehicles, and refreshes `lightmap.render` at 20 Hz when stationary. World version 93 includes per-building mesh spans and the dedicated landmark models. See [building LOD rendering](building-lod.md) for capture ownership, range limits, night lighting, cache limits and verification.

The Expanded pack shares one color and height atlas across world and object shaders. Runtime trees use bark detail on wood and foliage detail on solid crown LODs; individual leaf sprites retain their own atlas texture. `treegen.LEAF_RETAIN` reduces leaf counts from 50% for dense broadleaf kinds through 80% to 90% for already sparse kinds; the preexisting crown-crowding filter uses the unscaled density to preserve its gap pattern. The surface shader spatially hashes 20 variants per family, varies tile scale and offset, and blends warped neighboring patches. Mall geometry stores the atlas family in UV.x so floors, walls, fixtures and displays can share one draw while glass and lights skip surface relief. Distant geometry fades the detail to limit shimmer. Runtime particles draw after the night-lighting passes with their own explicit alpha blend mode, preserving transparent smoke sprites at dusk and night.

Open-ground scrub from `tools/fill.py` and mapped natural-scrub areas from `tools/build_world.py` are stored as kind-255 tree rows and rendered by `treegen`'s alpha-cut bush cards, rather than polygon tree meshes. World version 94 refreshes earlier baked shrub geometry.

### Audio and voice

`src/audio.py` coordinates game audio and generated/cached sounds, decoding and resampling library clips to native 48 kHz int16 PCM on a background thread and loading them directly from memory via `rl.load_sound_from_wave` (avoiding temp WAV disk I/O and AV scan hitches). Sound building and processing support live in `soundlib.py`, `soundcat.py`, `soundproc.py`, `sfx_synth.py`, `loudness.py`, and `engine_synth.py`. Music selection/playback is handled by `radio.py` and `loadmusic.py`; the player radio works only in vehicles and hides its icon while off, with 1–5 selecting stations and Shift+comma/period changing tracks. Voice playback, generation, and speech workers are separated into `voice.py`, `speech.py`, and `voicelab.py`.

Vehicle horn samples are procedural in `audio.build()` and `vehicles.HORN_SOUND` assigns them by vehicle type; the current set includes normal, compact, truck, jingle, vintage and dual-tone horns.

Follow the documented asset provenance and mix standards in `docs/SOUND_LIBRARY.md` and `docs/SOUND_LEVELS.md`. Inspect cache keys and generation settings when modifying generated sounds so cached results do not silently mask a change.

### Multiplayer

`src/mpnet.py` handles low-level networking primitives. `src/discovery.py` and `src/joinwords.py` support discovery and human-readable join codes. `src/mp.py` owns session states, players, transport lifecycle, and host/join connection behavior. `src/mpgame.py` owns replicated gameplay state and interpolation. `src/mpprofile.py` holds profile-related multiplayer data. Changes to packet fields or entity replication should be traced end-to-end across encoder, decoder, tick ordering, late/stale packet handling, and tests such as `tools/test_mp*.py`.

`Game._late_sync` splits late-join parked-car removals and broken-prop state by both item count and `mpnet.MAX_PAYLOAD`; its byte sizing uses the same compact JSON encoding as `send_rel`. `_apply_late` retains per-message count caps.

## Context lookup recipes

Use these producer-to-consumer paths to locate the complete contract before editing.

| Change request | Trace in this order | Common hidden dependency |
| --- | --- | --- |
| A map feature is missing | Acquisition scripts and `data/osm/` inputs → stage in `tools/build_world.py` → pack/write code → `src/world.py` consumer → render/gameplay consumer | The feature may require a side-list JSON file, a POI kind mapping, or a dedicated stage input declaration for cache invalidation. |
| World build did not rerun | `src/main.py` world freshness checks → `tools/stages.py` fingerprint/stale logic → stage marker and declared data in `tools/build_world.py` | A stage's helper or imported local module is part of the dependency graph. Generated cache state is user/build output. |
| World loads but geometry is wrong | Build producer and coordinate conversion → serialized part writer → `World` load/index/query → collision or renderer consumer | Coordinate handedness, height sampling, chunk indexing, and semantic layer can differ. Identify the layer first. |
| Road graph or AI routing is wrong | Graph stage → runtime graph fields in `src/world.py` → route/traffic consumer → `src/trafficproc.py` reduced worker world | Worker reconstruction can have separate graph-dependent logic. |
| Vehicle handles or collides incorrectly | `src/vehicles.py` dimensions/data → `src/actors.py` physics/collision → `src/driving.py` controls → `src/render.py`/`src/gl3d.py` visual model | Visual dimensions and physics dimensions can be defined separately. Search all `kind`-specific tables. |
| Menu/HUD text is wrong | `TXT("module.NNNN")` call → `text/*.txt` key → `src/texts.py` loader → `tools/check_text.py` | Keep keys stable, retain placeholders, preserve UTF-8 Cyrillic. Some text is matched against OSM or baked into world content. |
| Text appears in world geometry | Text key or source list → build tool reader → stage input declaration/fingerprint → generated sign/poster/world output | Runtime text loading does not update baked signs. Check `text/README.md` for rebuild implications. |
| Setting does not persist | Menu/UI writer → defaults and validation in `src/settings.py` → JSON serialization filter → runtime readers | Exact Python types are validated against defaults. Session-only options intentionally do not persist. |
| Save/restore is incomplete | Simulation capture fields → `src/savegame.py` version and JSON → restore behavior → menu and slot summary | Traffic and pedestrians respawn. Save format changes need compatibility/version handling. |
| Audio change is inaudible or stale | Gameplay caller → `src/audio.py` routing/cache → synthesis/library helper → volume settings → sound audit/docs | Generated cache keys, category gain, and master/category settings all affect output. |
| Multiplayer state desyncs | Gameplay mutation → `src/mpgame.py` serialize/apply/interpolate → `src/mp.py` session → `src/mpnet.py` transport → connection/recovery path | Packet order/tick comparison and local prediction may hide a one-sided protocol change. |
| Rendering regression | State/data producer → `Renderer` draw path → GPU/model/texture helper → present/postprocess path | Resource lifetime, LOD, batching, coordinate transforms, and draw order are frequent causes. |

Hospital helipads are runtime additions in `Sim._make_helis` (`src/actors.py`), rendered by `src/render.py`. Their circular walkable surfaces in `World.pg2` sit 0.18 m above the stored deck height to clear the H marking. Helicopters spawn there, and `_heli_floor` includes `World.plat_h` so they settle on raised decks rather than the roof below. `tools/test_helipads.py` checks all five locations for spawning, parking, landing and departure on ground and raised pads.

### World build stages at a glance

Current markers in `tools/build_world.py` establish stage ownership. Recheck names and inputs in source after pipeline edits.

| Stage | Main concern |
| --- | --- |
| `map` | Read map elements and terrain source, establish normalized/projected feature data. |
| `bmesh` | Build building geometry and related mesh output. |
| `graph` | Derive road/routing graph and map connections, with POI and bus-stop data. |
| `props` | Generate local props and environmental details. |
| `furniture` | Signals, stops, street furniture, and side lists. |
| `leisure`, `monument`, `construction`, `stations` | Dedicated place and infrastructure additions. |
| `fill`, `cleanup` | Fill remaining urban lots and normalize/remove invalid output. |
| `rail`, `roads3d` | Rail and detailed road geometry. |
| `rasters`, `escapes`, `index` | Surface/raster products, traversal escape routes, and spatial indexes. |
| `write` | Emit final runtime world files and manifest from stage products. |

Exact dependencies are expressed by `stage(name, data=...)` declarations and code analysis in `tools/stages.py`. For a data file to invalidate a stage, verify it is declared or included by the runner's broader fingerprint rules.

When a direct build finds the world version, stage fingerprints, and manifest file sizes current, it skips rewriting the unchanged world and refreshes the compound sidecar.

## Data contracts and compatibility

### World files

`src/world.py` declares semantic part names and validates manifest-recorded file sizes before loading. `tools/build_world.py` writes the format and world version. `tools/pack_world.py` includes manifest-listed files, `compounds.json` when present, and an explicit set of OSM inputs consumed at runtime. Pack format and world version metadata are distinct, and `tools/world_pack.json` carries release download metadata and a digest. When touching a world file, inspect stage output, writer/manifest, runtime loader, packer, and downloader. A local world can work while a distributable pack omits a required file.

`World.ground_y` memoizes exact coordinate queries in a two-generation 32,768-entry cache per `World`; `World.on_island` and `World.pedestrian_ground` also memoize static 0.5 m and 0.25 m grid cells in bounded 131,072-entry caches. Their terrain, surface, and road-height inputs are fixed after world loading.

### Text files

`src/texts.py` loads all `text/*.txt` entries by stable key; some player-facing strings also remain in code. Format, escapes, placeholders, source annotations, and validation are in `text/README.md`. `tools/check_text.py` checks syntax and literal code references, but reports dynamically generated keys as unused; `--smart-editor` adds conservative language checks. The separate `smartEditor/` package exposes a JSON CLI and Python API; game code can call `texts.check_candidate(...)` or `import smart_editor`. Its bundled `rulepacks/mk_standard/` adds selected cited orthography, quote-pairing, and subject–copula agreement checks; coverage remains partial, so agents or a Macedonian human must review context, meaning, and Skopje slang. The rule packs are local code and add no runtime web/API dependency. Preserve numeric keys. Check for `WARNING: lookup` before rephrasing strings compared with map/data names. Build-baked text needs a world refresh or corresponding asset-generation step. Vendor menu labels and replies are serialized in `data/cache/poi_menus.json`; bump `poi_vendors.VERSION` when editing them. The runtime graffiti atlas is keyed by its text, so edited graffiti refreshes without a world rebuild. Loading-screen tile labels use the translations in `src/strings.py` and `src/ui.py`; unknown labels are still transliterated rather than translated.

### Settings and saves

`src/settings.py` constructs defaults, reads `settings.json`, admits known keys whose values have the expected Python type, bounds selected values, and writes atomically via a temporary file. Session-only fields are omitted. This is user state and must not be committed. `src/optmenu.py` implements the kinetic settings/pause menu (critically damped springs, inertial scroll, Latin+Cyrillic fuzzy search, modified-only filter, game-linked row controls, and live audio bus previews), paired with `src/optstage.py` for the live 3D `RenderTexture2D` Skopje car/hero stage and contextual 2D telemetry overlays (24h rush-hour/smog graph, 7-band audio mixer, display/AA loupe, and hero dossier); `main.py` passes `aud` and `game_ctx={"sim": sim}` through `menu.run`.

`src/savegame.py` stores a selected subset of simulation state in `saves/slot<N>.json`. Saves carry a version and are written through a temporary path then replaced. Traffic and pedestrians respawn by design. Each saved slot records its hero; choose a hero when starting a new game, and load another slot or return to the title for a different game. Verify capture, validation, restore, reset, and UI summary when changing save behavior.

### Geometry and units

`src/geo.py` uses a local equirectangular approximation centered at Skopje (41.9973, 21.4280), with local +y south. Its constants align with `tools/geo.py`. Runtime position tuples often distinguish planar x/y from vertical height h, while graphics code may name vertical axes differently. Never infer axis meaning from `z` alone. Check function signatures and transforms.

## Common verification entry points

| Concern | First check |
| --- | --- |
| Text key coverage and syntax | `python tools/check_text.py` |
| Slang/content conventions | `python tools/check_slang.py` and `docs/Skopje_slang_bible.txt` |
| Road network/data integrity | Relevant `tools/road_audit.py`, `tools/network_audit.py`, `tools/joint_audit.py`, or focused audit |
| Traffic simulation behavior | `tools/test_traffic_recovery.py`, traffic audits, then traffic lab for scenario-level issues |
| Multiplayer behavior | Narrow `tools/test_mp*.py` script and both ends of encode/apply path |
| World stage output | Stage-specific audit/render script and cache fingerprint/status |
| Runtime visual behavior | `run.bat demo` for demo-only issues, otherwise affected world and screenshot tools |
| Surface texture pack layout | `src/surfacepack.py` family/variant constants and `assets/textures/expanded/README.md` |
| Sound content | `tools/sound_audit.py`, `tools/test_soundproc.py`, and standards in `docs/` |

These are entry points, not a promise every script is side-effect free. Read arguments first. Some tools download data, rewrite caches, launch windows, or emit screenshots.

## Tools and experiments

`tools/` is an operational codebase of its own, not merely scripts. It includes source fetching, world generation, geometry and road design, content audits, performance capture, and screenshot workflows. `tools/trafficlab/` separates traffic simulation, parameters, exploration, batch execution, reports, tips, and UI. `tools/roadvault/` is a distinct road/interchange design and fitting toolkit. Use the local README and rules in those packages before extending them. The road candidate there shares one geometry compiler between reviewed layouts and OSM inference. See [the road vault guide](../tools/roadvault/README.md) for inputs, review diagnostics, and the Partizanski–Glavinov regression fixture.

Files in `drafts/` can contain experiments or migration patches and are not automatically production guidance. Check whether a draft is referenced by shipped paths before relying on it.

## Project conventions and methodology

- Keep changes narrow and follow existing module boundaries. Reuse local functions, representations, and formats before adding new abstractions.
- Trace data from producer to consumer. For serialized worlds, network packets, generated audio caches, or save data, inspect both sides of the boundary and compatibility/version logic.
- Treat per-frame performance, process ownership, and main-thread graphics constraints as architecture, not incidental details.
- Keep language content and authored asset choices consistent with project references. Preserve Macedonian Cyrillic and established terminology.
- Prefer deterministic procedural generation where reproducibility matters. Keep random seeds tied to stable inputs when the surrounding implementation does so.
- Use narrow diagnostics and audit scripts where they exercise the affected interface. Check the script's side effects before running it.
- User state and generated products are not source. Never commit `settings.json`, `saves/`, `tmp/`, `output/`, or generated world data.

## Repository map

- `src/`: runtime game code and shared runtime helpers.
- `tools/`: world generation, data acquisition, audits, profiling, screenshots, and traffic/road applications.
- `data/`: map inputs, world metadata, and related data. Inspect exact subdirectories locally because they can include large generated files.
- `assets/`: images, models, UI, and other bundled assets.
- `text/`: player-facing text source and content notes.
- `library/`: audio and reference library, including generated cache metadata.
- `docs/`: asset source references, style rules, manuals, and visual records.
- `drafts/`: experiments and work in progress.
- `run.bat`, `requirements.txt`, `make_exe.bat`: setup, launch dependencies, and packaging.

## Agent workflow

1. Start with `AGENTS.md`, this index, and the closest feature source.
2. Trace the actual entry point, interfaces, state ownership, and persistent formats involved.
3. Implement the smallest complete change while preserving existing callers and saved/build data compatibility.
4. Verify through the normal feature path or the narrowest suitable diagnostic. Inspect diff and status.
5. Refresh this guide only when facts, pointers, or durable design decisions change.

Repository sync instructions are in `AGENTS.md`. Current source takes precedence over every summary here.
