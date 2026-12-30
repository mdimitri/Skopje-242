# Building distance rendering

`tools/build_world.py` world version 87 adds `chunks[key]["lod"]`. Each record
contains `(low_xyz, high_xyz, spans)`, where a span is `(material, vertex_start,
vertex_count)` within that chunk's material arrays. The bmesh stage records these
while appending each building's actual geometry, before street props, cables and
other stages append more geometry. The incremental runner merges mesh layers in
stage order, preserving these offsets. Mesh arrays retain their existing layout;
read the complete material arrays with `World.mesh_arrays` before slicing a span.
No extra packed file is required. The normal world-version upgrade rebuilds the
affected stages. Old worlds and demo worlds without records retain legacy blocks.

`Renderer.prepare_far` runs before `present.begin`, alongside the other offscreen
preparation passes. `farview.FarView` plans visible chunks outside streamed meshes
and requests the original meshes for the closest visible detail.
Compatibility mode asks `buildinglod.Captures` to prepare the rest. Captures isolate each building by
its spans, preserving facade materials, vertex shading, roof, relief and clutter.
Four orthographic walls and one roof are packed into day and window-emission
atlases. The emission capture uses `lightmap.WIN_FS` with black depth-writing
occluders instead of discarded non-window surfaces. Capture targets must never be
nested inside the scene target: `end_texture_mode` returns to the default target.

## Resident exteriors

On the Windows native indirect path, `FarView.root_arrays` builds an independent set of per-building, per-material pages using `renderer_v2/exteriors.py`. The inputs are the post-replacement world LOD spans, including Ultra material 17, plain solids, roofs, glass and decals. Merge runs only within the record. Gaps can contain unrelated street props. The startup cache depends on the world manifest, Ultra inventory key, cooker code and native DLL. The 2,928-chunk test city used roughly 1,074 MiB for vertex streams and ranges. Rebuilding the table can add tens of seconds to a cold load.

`renderer_v2/exterior.h` optionally rasterizes nine temporary orthographic depth views per large material 17 span. This estimates exposure for ranking thin or obscured faces. Only original corners with full precision attributes enter the runtime pages. Consecutive coplanar pairs sharing two vertices receive the same area score. Protect small meshes, bronze, large panels and visible emissive features. The resident base keeps scores from 0.2 square metres upwards in half-octave area bins. This is a coverage heuristic. Unpaired thin triangles, recessed surfaces and small trim can still disagree with source geometry. It does not bound geometric error or guarantee crack-free cuts. The finer mesh stream remains important.

`SkylineMeshes.draw_all` draws a completed streamed owner first. `ExteriorDraw` excludes only actually drawn near and fine chunks. Its page list is independent of the forest tile merge, eight-million-corner streaming limit and loading order. `submit.comp` tests bounds, current depth and projected area and selects one of 16 nested prefix lengths. A 96-byte range stores low and high XYZ interleaved with integer first corner and owner, followed by 16 uint counts. With ARB indirect parameters the high owner byte selects a material batch. One dispatch compacts commands into disjoint regions. `geometry.cpp:draw_exteriors` submits GPU counts directly, preserving the projection matrix and material slots. Without the count extension, the same cuts use fixed-size indirect groups. The facade shader receives the far fade only during this pass. Current shadow and reflection probes still use the separate root geometry. Compatibility mode and worlds without source spans still need the old path. Create the five-view capture shaders, target and worker only if resident exteriors are absent. When the exterior and forest are both resident, `FarView._items` ends with merged tree tiles tested entirely on the GPU. Its `_sp` array covers only the sorted individual chunks at the front. Keep the whole list for tree ownership. Test with `tools/test_v2_lighting.py`.

Run `tools/test_exteriors.py` for ownership, source gaps, ordering and native versus fixed-command parity. The final sky pass is depth-tested. In the terrain transition, uncovered pixels must retain clear depth to avoid black mountain edges.

## Street surfaces in flight

`renderer_v2/streets.py` prepares a separate mipmapped terrain colour texture on the loader worker when a world has 3D roads and surface tiles. Keep the HUD overview independent. The city texture uses land-use triangles, the same apartment-block definition, lawn radius, noise and wear as yardground, courtyard beds, watercourses, and the 0.5 m surface height grid with yard paving installed. One 2 m texel integrates sixteen grid samples. Both distance bands use the mean sun bleaching from `gl3d.SOLID_FS` and its median grass tint. Raw asphalt and lawn colours create dark blue and bright green seams at the handover. The shader lights it on the existing foothill mesh and preserves the terrain's aerial perspective. Its cache includes the world, Ultra identity, yard keys and raster code.

For a closer band, the street stream reuses the actual material 3 positions for asphalt, markings, raised paving, verges and median tops. Exclude building spans, identify the 35 cm planted tops with `bake._median_grass`, and publish only outside chunks drawn by the regular street pass. The local model owns close wear, flower and coping geometry and roadwear's draped paint. The distance pass uses baked paint at its source height with one further depth bias for long sight lines. It leaves RoadNet geometry, routing, collision, driving behaviour and the minimap untouched. Loading order can temporarily expose the lower resolution texture.

The full material and street stream share `renderer_v2/shaders/streets.glsl`. The square root of the pixel footprint area on the world surface drives the blend from 0.16 to 0.42 m, with a near-distance guard. The detailed shader skips weathering and repair lookups on fully filtered asphalt, paint and lawns. The near reflection range is preserved in wet weather. Keep the street shader registered with sun and lamp maps, and check dry and wet GPU parity with `tools/test_street_lod.py`. The terrain texture stores approximate albedo only. Update its palette when the average material changes. Test `tools/test_street_lod.py`, `tools/test_road_paint.py` and `tools/test_road_network.py` and inspect the Jane Sandanski flight across streaming boundaries.

## Geometry beyond streamed chunks

For the finer tier, `renderer_v2/skyline_meshes.py` selects visible
Ultra chunks using projected building extent at capped focal length. Limit extra fine detail on top of resident exteriors using focal length and the projected area of a 0.2 square metre panel, plus a chunk of lookahead. Refresh
selection every 80 ms, enter at 20 px, leave below 14 px. Weight by distance
from screen centre and estimated upload cost, with a 15% retention bonus.
After admission, schedule reads by the sum of squared centre-weighted
projected spans in each group. When the first read is still pending, a
completed second read can start uploading. Never interrupt partial GPU
uploads to switch between two retained chunks.
The 900 m merge in `FarView._plan` exempts tiles containing Ultra sites
within the non-fading band. Otherwise flight can hide a landmark from the
selector even when it still spans dozens of pixels. Check the museum from
the southwest at 400, 700, 1100 and 1500 m with the city loaded. Verify
membership in the actual draw queue as well as selection and residency.
Two workers gather existing low or finer corner lookups, retaining source
geometry if none is cooked. The replacement includes neighbouring building spans and
plinths. Merge runs of the same material after removing intervening props,
preserving reverse draw order. After assigning the Ultra budget, admit
up to four ordinary chunks whose projected buildings exceed 64 pixels
(44 on retention). Skip ordinary chunks already in the near set. Only
Ultra chunks can exempt a distant tile from merging. Never submit the footprint or capture for a chunk in the draw queue.
Keep a source budget of eight million corners (192 MB of vertex attributes
before reductions). One chunk uploads at a time. The previous representation
stays visible until the whole replacement is ready. Spare capacity retains
recent meshes. On the native exterior path, large and over-budget views keep their
resident pages. Compatibility views can fall back to captures and footprint blocks. The main view draws the queue after nearby opaque
buildings with the same facade jitter and temporal reconstruction.

On Windows with indirect draws enabled, `renderer_v2/clusters.py` sorts
material 17 streams of at least 48,000 corners into spatial groups of 128
triangles. Each triangle inherits its connected component diameter. Lit
parts receive infinite diameter. The `CLUSTERS` path of `submit.comp`
culls bounds and binary searches each descending list at a nominal 0.8 px
threshold. CPU and shader layouts must agree on 136 floats per group. A fully visible page with little potential saving
uses a direct draw. This is a chunk cache with local cluster decisions.
When at least 65,536 clustered triangles are queued in the perspective street
view, `last_depth.comp` takes the farthest opaque depth in each 16×16 tile
before drawing the skyline. A cluster can be rejected only when every tile
overlapping its expanded projected bounds hides the nearest possible point.
Skip rejection near the eye and above 64 tiles per test. This uses the
current frame's depth texture, with slot 2 released after the skyline.
There is no GPU readback or individual cluster streaming. The surface error of
the source reduction is separate from the projected part cutoff.

Run tools/test_skyline_meshes.py --museum to isolate the museum, archives and court at their installed translations and compare full, box and clustered views at 400–1,500 m. The controlled fixture excludes competing chunks. Check actual flight residency separately.

`gl3d.DETAIL_VS` uses projection Z from clip W in perspective to avoid
cancellation between independent world-coordinate dot products. Bind
matProjection on custom indirect submissions too. This improves depth
stability but cannot separate coincident planes. The helicopter chase view
uses `selfie.flight_near` to increase the near plane to 4 m by 44 m of ground clearance. Nearby visual building bounds constrain the entire plane during free look.
The cockpit keeps its own near plane. For perspective cameras with depth
of field enabled, Present.set_dof caps background blur using a thin lens
with a 24 mm sensor height and f/1.8 aperture. The old focus band and
artistic falloff still apply. The limit scales with the actual field of
view and strength setting. Run tools/test_dof_history.py to check column
contrast at 400 m, both shader resolutions and image history. Run `tools/test_lod_depth.py`
and `tools/test_skyline_meshes.py` (optionally with `osm_market_biser`).
The latter requires installed and cached assets and compares full mesh,
capture and streamed geometry with the same camera. Its timings include
a clear and driver overhead, not a city frame.

## Native geometry and visibility

On Windows with a compatible raylib ABI, `main` attaches a `renderer_v2.geometry.Scene` to the native frame driver after graphics initialization. `SiteTable` packs all skyline building bounds once, then projects visible chunks in one native query. Admission limits and upload priority remain in `SkylineMeshes.select`. Keep `SiteTable.rank`, `project_sites` and the Python `_rank` fallback numerically aligned.

`gl3d.queue_geometry` registers immutable, non-indexed triangle lists with 9,216 to 1,500,000 corners. This includes selected streamed city materials, ordinary skyline meshes, car bodies, pedestrian poses, box props and market counters. Two native worker calls can build concurrently after a mesh draws in distinct frames. Waiting arrays are capped at 96 MiB, outstanding jobs at eight and extra resident table and index data at 256 MiB. `Scene.begin` drains up to one completed mesh each frame. Keep `gl3d.free_model` and in-place vertex updates paired with `forget` before VAO reuse. Only the context thread owns GL resources. Source draws or the earlier static hierarchy remain available during preparation.

The same workers hash the native DLL and complete contiguous input streams for `CookCache`. Each slot stores the source key, a checksum, node bytes and index bytes under `data/cache/v2/geometry`. Three direct-mapped size classes each hold at most 512 MiB of payload. A collision, stale version, invalid checksum or missing cache triggers the identical builder. Oversized results bypass storage. Cache hits still use the same GPU upload queue. Compare meshlet_hits and meshlet_misses on repeat runs with the same world.

`geometry.cpp` uses meshoptimizer 1.3 cluster LOD for reducible geometry. Weld only vertices matching on every stream. Shared group decisions avoid split boundaries. Authored Ultra finishes and unsimplifiable triangle lists preserve source order and use connected-component diameter. V at or below -4097 protects numbered openings. Fractional finishes between -4096 and -4097 are ordinary materials. The view-dependent test uses nearest sphere depth, transform scale, field of view, render height and an estimated 0.35 pixel tolerance. Up to 512 records use native CPU selection. Larger tables use `shaders/geometry.comp`, one 64-lane group at a time, and indexed indirect draws. Both combine contiguous selected runs. This test is a geometric estimate, with no bound on shading differences.

Rebuild `src/renderer_v2/geometry.dll` with `python tools/build_geometry.py` on Windows with ziglang 0.14.1. The script checks out the pinned MIT source under tmp and copies the license with the DLL. Run `tools/test_geometry.py --museum` for the CPU/GPU cut sweep, edge closure, opening codes, skyline equivalence and matched materials. The museum needs the three installed parts and their cache. Track meshlet_draws, meshlet_built, meshlet_resident and meshlet_bytes with `tools/perf_bench.py --routes`. The draw counter reports successful adaptive decisions including fully culled meshes.

### Frame submission and visibility

The main loop captures the post-simulation vehicles, bodies, towed car and pedestrians once in `frame_native.actor_view`. Keep camera and shadow queries independent. A caster behind the camera may still affect the image. Share the transforms of rigid traffic within this snapshot only. Steering, suspension and animated poses retain their own transforms.

`Renderer._submit_models` groups single-mesh terrain, sorted chunk materials and decals. `_frame.Draw` passes up to 128 consecutive references to `geometry.cpp::draw_packets`, preserving draw order. Pointers stay borrowed for the synchronous draw only. The camera, transform stack and framebuffer must stay fixed within each group. Special materials, incomplete VAOs, indexed and skinned geometry retain raylib submission. Clustered meshes and rigid actors can still use the existing cut and motion paths. `tools/test_draw_packets.py` compares the group boundary against the original draw in wet night and dry daylight.

`tools/frame_calls.py` generates Windows x64 bindings for short synchronous graphics calls. `src/fastrl.py` installs them only with matching signatures and struct sizes. Keep swap, readbacks and other blocking work outside the bindings. Compare with `SK242_FRAME_CALLS=0` on a fresh process. Run `tools/test_frame_calls.py` for GL pixel parity. The benchmark counters `native_commands` and `native_batches` count submitted meshes and packet calls, including any use of raylib within a group. Check `errors` in lean and profiled output for nested Guard failures.

## Other distance paths

`flagcloth.Cloth` stores a pole’s recording, wind delay and orientation at creation. Native `Draw.cloth` samples the four neighbouring frames into a fixed buffer for all 231 nodes and submits the original mesh and shader. Keep time in double precision for long sessions. Compare playback, visibility and lighting with the NumPy reference using `tools/test_flagcloth.py --render`.

Vehicle and pedestrian meshes still use projected size with authored tiers. Previous-pose vertex reprojection, tinted fades, instanced traffic and mutable hero meshes keep their own draws. Shadow passes use their existing caster sets. The grouped distant skyline has its own depth occlusion and cluster kernel. Screen-space HUD elements remain at display resolution.
`bake.Streamer._tree_want` scales its altitude-aware rings with the building
camera scale. `grass.draw` scales the CPU cell search and the shader's 3D
thinning distance together. The overhead map keeps horizontal distance.
Street furniture, terrain, animated models and the distant forest remain
separate paths. They do not consume the Ultra triangle clusters.

## Capture fallback

The always-resident skyline is also the immediate fallback while streamed meshes and captures are pending. With the full texture set `FarView.root_arrays` uses `skyline.shells` to pull the original wall and roof spans from ordinary building records. Match a unique chunk owner by horizontal bounds rounded to centimetres. Unmatched, ambiguous, missing-roof and special records keep the footprint mesh. Keep wall positions, UVs and RGB intact. Vertex alpha 255 minus the material number indexes the four-by-four layout in `farview.shell_atlas`. Tile zero also serves legacy blocks. Repeated borders isolate mip levels through level eight. The shader estimates footprint from unwrapped derivatives. Alpha in the *texture* estimates glazing from the cool glass colors of `gl3d.build_textures` before mip filtering. This approximation excludes roofs. The same geometry supplies the per-chunk and merged city ranges. Both city shading and the reflection probe use `shaders/shell.glsl`. A probe must set weather.y only for packed city textures. Test serial and parallel preparation with `tools/test_cityjobs.py` and the GPU atlas with `tools/test_geometry.py`. Changes to the shell extractor invalidate the startup cache.

Each atlas group contains at most 16 buildings, with 64-pixel face tiles and an
eight-pixel transparent border for mip filtering. Fit the horizontal and
vertical spans independently. Face order is −X, +X, −Z, +Z, +Y. Compute
texture derivatives before packing atlas offsets. Capture Ultra paint at
0.88 and decode bronze tone instead of sampling reserved UVs. Preparation uploads/captures
one building at a time under a default 0.8 ms budget (one call can exceed that budget),
staggering mipmap generation across steps when past the deadline.
The cache admits at most 128 groups; atlas heights fit the actual record count
rather than reserving 16 rows. Nearest visible groups take priority, including
streamed chunks so their captures can warm before they leave the full-mesh ring. Pending
or unadmitted chunks retain the footprint mesh. Trees retain their existing
crossed captures when a captured building group replaces a chunk. Resources
are released on eviction and normal shutdown. There is no disk capture cache.

The preparation worker deduplicates XZ vertices onto a 0.25 m grid before fitting
a minimum-area rectangle to each mesh in XZ.
Its yaw rotates the capture cameras and travels in the second UV component
of both stand-ins. The shader intersects rays in local space and restores
world normals and depth. Chunk culling keeps the original world bounds.
Uncaptured footprint blocks use facade A's pane layout and filtered window
emission in farview.FS. Constant UVs exclude roofs. A zero vertex alpha marks foliage for a separate alpha cutoff and sky-facing `farLight` shading before the window code.
Beyond the view's sprite threshold, each group uses one camera-facing quad per building. Both forms use
the same shader: intersect the camera ray with the building bounds, sample the
same captured face, discard transparent texels and write the intersection depth.
This preserves perspective and occlusion at the prism/sprite handoff without an
angle-indexed sprite bank. Silhouette detail and parallax inside the simplified
prism remain approximations of the original geometry. Captures use the source
textures and baked vertex lighting; near-only procedural surface relief is not
re-evaluated on the stand-ins.

The renderer caches bounds per atlas group and uploads camera uniforms when the
camera or render pass changes. The day pass samples the color atlas. The glow
pass also samples the window-emission atlas.

The far pass samples the captured albedo and window emission together. It
precompensates emission for `sunshadow.sun_city_tint`, so the later screen-wide
night tint darkens the facade while preserving the previous window brightness;
this replaces a second draw of every captured building. Live streetlamp and
headlight effects remain dynamic. New worlds' street-view full meshes and
captures share `lightmap.BUILDING_WIN_R`
(2600 m) and the same fade, strength and deterministic window selection. The far
ring is enabled for walking and driving in third-person chase view, as well as
helicopters. Street views request full meshes for a 1.35 × 150 m radius
with a prefetch ring, then use captured prisms to 420 m and sprites out to the active
view range (1000 m at night and 850 m by day). Helicopters retain
the 900 m sprite threshold and 4650 m far ring.
These are distance bands; chunk bounds and cached streamed meshes can overlap
them. `main.py` sets `renderer.far_sprite` and `view_far` each frame, so switching
between a ground vehicle and helicopter updates the ranges without rebuilding
captures. `FarView` forwards the same sprite threshold to the day and window
passes. The same 2600 m window-light fade is retained across both views.

V2 adjusts the capture switch using the projected group size, hysteresis and
a conservative group bounding sphere. Near and captured windows share
`renderer_v2/shaders/opening.glsl`. Preserve the 0.18–0.36 pane mask and local contrast check for material 17, including the lite shader path. Captures encode the opening seed and
fixture together with coverage for filtered emission. `FarView` keeps footprint
meshes resident, including merged 3×3 tiles. It selects a parent or its
children to avoid double drawing. These roots also supply probe and shadow geometry.
On supported Windows contexts, `renderer_v2/submission.py` culls those ranges
in compute and submits indirect draws. `forest.py` shares a single instance
stream across forest tiles. Each site stores position, half-width, height, atlas origin, tint and yaw. Both tile sizes submit 12 vertices for the same crossed level-1 captures as the CPU fallback. Shrubs keep one camera-facing card. The shader fades out edge-on tree planes. Both paths use `treegen.pick` for stable variants. Set `SK242_INDIRECT=0` to exercise the CPU fallback.
V2 can pause a capture between faces and stage large material buffers in 512 KiB writes on Windows. Eviction cancels unfinished uploads. Publish only after all faces complete.

Ultra GLBs use painted vertex RGB and reserved V coordinates for opening IDs. `facade.glsl` restores the 0.88 paint scale directly and uses the fractional part of −V from `ultrabld._bake_file` (cache version 5) to distinguish glazing (0.25), ordinary surfaces (0.5) and painted aluminium (0.75). The integer part retains the light ID plus 4096. Clay-colored walls use brick, other painted walls use plaster, and slabs and sloping roofs have separate finishes. Near detail fades between 12 and 74 m and the far captures omit the detail atlas. V2 spaces capture batches by at least 28 ms. Keep the metadata out of the texture lookup and retain the authored pane tint.

`renderer_v2/streaming.py` selects each installed Ultra addition in material
17 by 3D distance to its box. Scale the 42, 96 and 168 m thresholds by
perspective focal length relative to 935 pixels (1080 height ceiling,
factor clamped to 0.65–1.7). Cross 8 m beyond each
threshold to reduce detail and 4 m inside to restore it. Selection starts
before upload when the camera is available. One worker prepares replacements
while the old model stays visible. After upload, keep the previous material 17
for 0.65 s. Sweep a 14 m feather across the changed bounds from the camera
position at publication, nearest first on upgrade and farthest first on
downgrade. The shared `gl3d.lod_band` mask also sweeps the existing tree
transition horizontally from the avatar. Both draws write opaque depth on
complementary pixels. `bake.Streamer.update` retires the outgoing models.
At native resolution with AA enabled, `Present.facade_offset` cycles through a
centred 4×4 grid. The main perspective detail pass (materials 17–19) shifts
only its projection and enables the existing motion attachment. `facade.glsl`
stores −2 minus eye depth in its blue channel, distinct from actor depth and
the −1 reset marker. `resolve.frag` checks visibility against current depth,
reprojects with the unshifted camera and blends up to 15/16 of the previous
colour at rest. This is a rolling estimate with one new sample per frame.
Motion reduces history weight and restores colour rejection. Reconstruction
keeps its own jitter. Missing motion or depth targets skip facade jitter.
Run `tools/test_renderer_v2.py` and `tools/test_v2_motion.py` for shader, sample
pattern, motion and pixel coverage checks.
`SK242_BUILDING_TIER` pins a diagnostic tier.
`tools/v2/cook.py` can prebuild corner lookups. `renderer_v2/pages.py` also
builds missing lookups from installed sources (`closest_budget` cooks only the requested
level). With an uncooked source the
first upload can retain full detail while the reduction runs separately.
The `bounded1` cache preserves collapsed triangles unless the retained
surface provably covers them within twice the grid spacing. Choose the
smallest eligible corner stream from that tier and finer reduced tiers.
`renderer_v2/upload.py` slices large Windows transfers (>=16,384 vertices) into 512 KiB writes
and keeps unfinished buffers private. Both `bake.Streamer._mesh_data` and
the skyline worker can use those reduced copies. Captures, stairs and physics use original spans.

`python tools/test_building_lod.py` runs a hidden real-OpenGL regression. It checks
multiple building spans/atlas rows, emission versus roof occlusion, prism/sprite
pixel agreement across four views (including axial and overhead rays), and
foreground occlusion by day and night. Review output is written to
`output/building_lod/day_night_prism_sprite.png`. This fixture does not replace a
flight through a rebuilt city when evaluating capture throughput or near/prism
silhouette changes.

### Frame submission and route checks

On the native path, `_frame.triangle_parts` welds exact float32 position bits and unions incident triangles. `_frame.part_sizes` measures each connected part and protects lit surfaces. Both loops release the GIL. The fallback uses NumPy and SciPy. A second skyline read overlaps the first read or upload. The virtual Ultra reader translates directly into each final position buffer. On a street ring refresh, prioritize chunks whose actual Ultra bounds contain the player with 12 m padding. This handles halls that span several grid cells. On the street, four workers can prepare at most four chunks while ground baking continues. A delayed terrain future keeps its render target while independent mesh uploads use spare time. Runoff placement uses a snapshot of ready tile keys because workers publish results while the render thread scans texture slots. Admit close upgrades and new chunks in the same distance order. Cancel an unfinished upgrade if the player reverses out of range. When promoting a lite chunk, keep its unchanged shells and matching material 17 tier. Transfer them to the new mesh set only when the replacement is complete. A broken prop forces a fresh read. Before starting those workers, `paving.prepare_clear` snapshots plaza, riverbank and vegetation exclusion geometry as WKB. Each worker builds its own GEOS objects, predicate caches and spatial index. Keep `tools/test_paving.py` parallel output identical to the serial path. `paving.clear` samples terrain and polygon membership once per distinct eligible XZ position, then clips rim triangles against nearby polygons. It triangulates each exterior separately and batches winding checks and attribute interpolation. Only the context thread uploads or retires meshes.

For nearby materials 17–19 with 98,304 to 16,777,216 corners, `_frame.static_nodes` prepares 32 leaves of up to 128 consecutive triangles per parent. `hierarchy.comp` classifies each parent, submits fully visible parents as one range and merges consecutive visible children of partial parents. This preserves triangle order within the chosen mesh. Tier changes still use the complementary sweep. Smaller and unsupported meshes draw directly. `gl3d.free_model` removes the hierarchy before a VAO name can be reused. Run `tools/test_cluster_tree.py` on Windows to compare real command buffers and framebuffers with direct rendering, including narrow occluder openings and the last partial group.

After the shared yard index is ready, two terrain workers look ahead up to four ground maps. Yardground._grid_noise computes the same value-noise lattice once per chunk and interpolates horizontally before expanding rows. Ground baking groups consecutive stages in a single render pass until reaching the frame deadline or waiting for terrain data. It closes the pass before yielding. The V2 resident path draws nearby opaque meshes before distant replacements and tree cards. Static sun and local light caches use the streamer's spatial shadow revision log, including tree and building replacements and evictions. Headlight reuse compares with the pose that last drew the static depth. FarView caches replacement ranges until the child plan, near ownership or replacement set changes. City.draw keeps independent GPU input buffers for the main camera and auxiliary shader programs. Reflection probes share one list of roots across six faces, checking sun direction and shadow strength when starting a cube. Forest vertex rejection bounds the most face-on point of a crossed card before applying the existing fragment cutoff.

Market counters use modelpool jobs. `marketart.row_bays` caches positions, board heights and headings per renderer. Both stock and `markets.crowd` use this cache. Two-sided rows store the negative side first. Actors query the moving ground point once and pass it to the frustum check. Run `tools/test_markets.py --city` for alignment and aisle clearance. Renderer.market_tick looks four ticks ahead and presents a recent common cached pose for both parties. The main thread still uploads models. Pedestrian neighbour lists are reusable within one grid build only. Only a non-null walker ID in actor slot 14 can select the live hero. A courtyard cook has a shorter tuple ending in an empty carried-item slot. An absent player in a vehicle must never match that empty slot. Test this case with tools/test_frame_caches.py.

For elapsed-time diagnostics use `python tools/perf_bench.py --routes --realtime --seg 7 --settle 4 --lean --tag clock01`. This replaces the benchmark's Sim.update time base only. The outer test loop still drives other systems on its test clock. The benchmark controller samples route input on fixed 60 Hz simulation ticks and advances up to eight ticks per render while retaining debt. This mode is a stress diagnostic. It cannot certify the live player loop. Keep the steering revision, density and warm-up comparable. Each sample has clock, camera and player position, with settling samples under transitions. Use `--trace-workers` on a separate run to count completed dispatches, simulated span, worker elapsed time and thread CPU, coasting loss and reply age. The older worker_ms.compute_ms field repeats the previous result on waiting frames. Keep separate instrumented and lean controls. Windows thread CPU samples can be coarse.

Pass `--camera-track logs/bench_clock01.json` on a second real-time run with the same route schedule to interpolate the recorded camera and streaming focus at the current simulation tick. The actors, effects and control inputs still run live. This cannot replace an immutable GPU replay or count as a driving result.

Add `--trace-skyline` to a real-time flight to record fine chunk IDs, Ultra sources, request and preparation times, publication, first main-view submission, eviction and cancellation. The near set comes from the exterior omission mask after subtracting the fine queue. It is unavailable without resident exteriors. Use `python tools/skyline_report.py logs/bench_A.json logs/bench_B.json` for ownership checks every 10 m on R7. Submission records do not measure final pixel coverage. The diagnostic `--preload-skyline logs/bench_A.json` prepares A's requested fine arrays before warm-up and leaves normal upload and admission active. Record cache misses and compare actor counts before interpreting differences. Both modes are excluded from acceptance.

Large immutable meshes use `renderer_v2/upload.py`. The Windows experiment `SK242_NATIVE_UPLOAD=1` enables `_frame.StreamUpload` on supported builds. It executes a bounded slice outside the interpreter lock on the graphics thread and retains all three input arrays until publication or cancellation. The default Python path uses the same block size and order. Run `tools/test_v2_submission.py` for expired and unbounded slices, cancellation and full GPU buffer readback. Rebuild and check the frame extension after editing the native kernel. Real-time benchmarks record the chosen path and count completed main-view actor passes. Missing, duplicated and unrecorded passes invalidate the run.

Use `python tools/route_report.py logs/bench_clock01.json` for validity flags and deadline misses. A pass requires separate display, gameplay and visual evidence. Use `--shots output/building_lod/routes/clock01` for a dedicated image run, then `python tools/route_visuals.py logs/bench_clock01.json` to export 1920 × 1080 JPEGs under the local redesign visuals folder. The gallery and the programme records in output/building_lod stay local. Keep their reference build and experiment labels.

Run `python tools/perf_bench.py --routes --hidden --gpu --mute --seg 7 --settle 4 --tag routes` for seven daytime stress routes. `--lean` omits pass wrappers, hardware polling and draw counters. The first six routes use scripted controls with fixed simulation steps. Wall-time windows can cover different distances at different frame rates. Check kmh, GTC inside_frames, walk_x, walk_z, visible images and pending_at_player. Start Star Aerodrom on the shopfront footway at (2071.7, 1049.1), heading east along the pavement. The former route at (3061, 807) resolved to 13 Noemvri and is a different scene. GPU timestamp spans include submission gaps. The seventh follows the westbound road from Novo Lisiče through the Bato junction to Tri Biseri. The real helicopter and chase camera use a scripted spline at 175 km/h over approximately 1,855 m, with a descending height profile. `--jane-flight` runs only this flight. Warm all eight street props with `ajvar.street.prepare` on the loading screen. First sight of a courtyard at around 1,555 m along the flight otherwise triggers synchronous procedural geometry and texture creation. In addition, `main.warm_street_cast` prepares all tiers for `ajvar.city.crew()` and both groundskeeper uniforms on a CPU worker alongside sky lighting. The cooks use hero data in the render process. Warming only the ordinary pedestrian pool in separate processes leaves six synchronous model loads on that frame. Run `tools/test_ajvar.py` for the whole cooking cycle.

`--shots PREFIX` saves two settling frames on each of the first six routes and five in-flight views with camera metadata on the seventh. Keep a separate timing run without screenshots. `--jane-flight --flight-qa --shots PREFIX` invokes `tools/flight_qa.py` during the live skyline pass. It copies the current colour and depth to a second framebuffer, draws original building runs there, and compares with the active skyline on the original framebuffer before sky, actors, HUD and display processing. Near geometry is shared. The union of pixels changed by either pass defines the error mask. The source draw and readbacks invalidate performance results for that run.
