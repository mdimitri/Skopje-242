# Renderer v2 · build recipe

**Implementation status • experimental.** [Launch the game](../run.bat) with V2 by default. Choose V1 or V2 in Дебаг → Рендерер and restart. [Force V2](../runV2.bat) for a single launch. The two paths share gameplay, scene submission, the shadow map, far capture machinery and much of the art pipeline. The independent viewer is a separate executable. Neither path passes the complete release gate. Sections 1–13 specify the end state. The [build record](#14-build-record) distinguishes code from proposals.

[Viewer and compiler](#1-draw-the-boundary-before-drawing-the-city) · [City tiers](#3-compile-a-city-that-keeps-its-identity) · [Survey and research](#4-field-evidence-and-modern-implementation-references) · [Graph](#5-frame-ownership-and-executable-contracts) · [Streaming](#6-visibility-submission-and-streaming) · [Lighting](#7-light-transport-from-facade-to-tire) · [Weather](#8-world-and-weather-production-recipes) · [Actors](#9-actors-props-and-action) · [Cameras](#10-cameras-and-display) · [Resolve](#11-reconstruction-and-color) · [Budgets](#12-performance-contract-for-the-35-w-laptop) · [Checklist](#13-implementation-checklist-and-release-proof)

**Build a new visual engine from an empty frame.** The first executable is a standalone city viewer. Its first real scene is Vangel Todorovski 5, with a second fixture at the Partizanski intersection. It must load assets, move the sun, draw a wet street, fly above it and save a frame without importing a v1 drawing module. Connect the game only after the viewer proves that path.

This document defines the implementation sequence. It supersedes the incremental renderer plan in the [v1 audit](RENDERING_AUDIT.md). The audit remains the source of the [visual evidence](RENDERING_AUDIT.md#visual-investigation) and [timing baselines](RENDERING_AUDIT.md#four-camera-4k-baseline). Checked against game 7.70, revision `348c0c4a`. File names and interfaces below are proposed unless identified as existing. Screenshots through section 13 are V1 evidence or explicitly labeled experiments.

| Building at street level | Same building from above |
|---|---|
| [![Facade](rendering/pane.png)](rendering/pane.png) | [![Roof](rendering/ultra.png)](rendering/ultra.png) |

**Definition of success.** Glass reflects the surrounding block, recessed balconies shade the correct windows, tires contact the actual deck, the skyline retains its identity during flight and night rain leaves signals readable. All four cameras must improve in paired motion tests. Target native 3840×2160 at 60 real FPS on the 35 W RTX 4070 Laptop. Report reconstructed 4K separately. The existing game missed the pacing goal in every camera. No architecture alone guarantees the target.

## 1. Draw the boundary before drawing the city

| Keep as an input or service | Build from scratch inside v2 |
|---|---|
| Raylib window, GL context, input, audio, swap and existing UI artwork | GPU resource ownership, shaders, frame targets, pass ordering, state restoration, scaling and capture |
| Python game simulation, multiplayer, saves, world coordinates, collision and camera behavior | Render snapshot, interpolation, culling, streaming, lighting, animation submission and camera history |
| Original GLBs, manifests, artwork, terrain and authoritative road surfaces | Indexed visual pages, four mesh tiers, material database, facade masks, block proxies and lighting data |
| Existing game as a separately launched baseline | An independent viewer, correctness tests, frame inspector and benchmark runner |

**Dependency test.** Run the viewer with imports of `render`, `gl3d`, `bake`, `present`, `night`, `lightmap`, `sunshadow`, `farview` and `buildinglod` blocked. Fail on any attempted import. Source readers may live in a separate offline process. No v1 model handles, color buffers, texture slots, encoded UV sentinels or baked directional light enter the new renderer. The game adapter is the only module that knows about live game objects.

~~~mermaid
flowchart LR
  A["Original artwork and city geometry"] --> B["Offline visual compiler"]
  B --> C["Versioned mesh, material and probe pages"]
  D["Recorded tick or live game adapter"] --> E["Immutable scene snapshot"]
  C --> F["V2 renderer"]
  E --> F
  F --> G["Graded world capture"]
  F --> H["Native UI and display"]
  I["V1 reference frames"] -. comparison only .-> J["Image and timing review"]
  G --> J
~~~

### Create the minimum project in this order

| Proposed location | Responsibility | First test |
|---|---|---|
| `tools/v2/viewer.py` | Open a raylib context, load a fixture, advance a fixed clock, request a frame and close. | A known triangle survives resize, minimize and reopen. |
| `src/renderer_v2/device.py` | Resolve GL entry points, own handles, validate targets, time passes and release resources. | Draw three attachments, read known values and verify depth occlusion. |
| `src/renderer_v2/frame.py` | Define camera, scene and per-view data. No raylib resources in serialized inputs. | Replay identical transforms twice, including a cut and a mirror. |
| `tools/v2/cook.py` and `src/renderer_v2/pages.py` | Compile the first block and load it with bounded residency. | Round-trip bounds, indices, source IDs, materials and roof elevation. |
| `src/renderer_v2/draw.py` and `shaders/` beneath the same package | Build visible lists and execute the passes below. Keep shader files separately inspectable. | Save unlit, depth, normal, ID and final images from one pose. |
| `tools/v2/compare.py` | Pair replay frames, masks, timing and memory reports. | Detect a deliberately missing window and a one-frame missing block. |
| `src/renderer_v2/game_adapter.py` | Extract game state and supply UI callbacks after the viewer works. | Recorded and live inputs produce the same static frame. |

Start with fixed functions in pass order. Add a general scheduling system only if actual dependencies demand one. Use the existing managed Python and GL 3.3 core as the first target. The audit established framebuffer allocation on this laptop. Actual sampling, resolve and transfer still need tests. Keep shader work in GLSL, bulk preparation in arrays and GL ownership on one thread. Measure before moving hot loops into a compiled extension.

## 2. Establish the first correct pixel

[![V1 material classification](rendering/ids.png)](rendering/ids.png)

The green region includes roads, panels and poles. V2 must answer which object owns a pixel even when different objects share a material.

1. Open a hidden 1280×720 viewer. Record GL version, limits, framebuffer encoding, physical output size, sample count and device. Clear a linear RGBA16F texture with a sampleable depth24 attachment. Draw a triangle and a partially occluded quad. Read the center, background and overlap pixels.
2. Adopt metres, X east, Y up, Z south. Use right-handed view matrices, vertical FOV, explicit aspect, GL clip Z from −1 to 1 and depth clear 1 with LESS for opaque work. Test a known point in front of the camera, near and far, and four corners. Record matrix layout in the test. Use orthographic projection only when requested by the recorded view.
3. Render a neutral gray ramp, matte sphere, polished sphere and thin fence. Decode tagged sRGB color once. Keep masks, roughness, normal, depth and IDs linear. Perform lighting and blending in linear HDR. Use one explicit output transfer to a known display target. Check 18% linear gray near byte 118 in the transfer-only test with grading disabled.
4. Add a debug-only unsigned integer owner attachment. Resolve a clicked pixel to source address, primitive, triangle range, material, page generation and LOD. Add independent views of geometric normal, shading normal, shadow visibility, light count, roughness, wetness, emission, velocity and history rejection as those systems appear.
5. Give each pass explicit framebuffer, viewport, draw buffers, program, texture bindings, depth, blend, culling and write masks. Flush pending raylib batches at the boundary. Restore state before UI and swap. Resize by validating a replacement target set before retiring the old one. Force a shader failure and verify the last valid pipeline survives.

**Gate A** — no scene-specific workaround until the coordinate, depth, transfer and resource tests pass. A screenshot saved before UI must match the graded world on screen.

## 3. Compile a city that keeps its identity

| Existing procedural site | Authored site |
|---|---|
| [![Generated roof](rendering/generated.png)](rendering/generated.png) | [![Ultra roof](rendering/ultra.png)](rendering/ultra.png) |

The two roof heights at this address differed by 7.23 m in the audit. Never use the image on the left as a lower tier of the building on the right.

### 3.1 Resolve sources once

1. Read the original GLB and placement manifest. Preserve primitive material indices, vertex normals, original UVs, colors and integer IDs before any legacy shading or flattening. Use the projection and placement semantics of existing `geo.py` and `ultrabld._place`. Apply the current `_matches` translation to the building, skirt, roof and all derived pages exactly once. Compare three surveyed points with the current physical world.
2. Keep the existing Ultra distribution protocol. A local scan of all 576 files with the current `_geometry` reader found 561 window channels, three fixture channels and 12 accepted zero-ID files. The audit's 12 metadata failures were historical. Loading a GLB does not guarantee a unique world match. Record parsed, matched, rejected and visible counts separately.
3. For an uncovered site, take footprint, holes, height, style, party walls and kit decisions from the generator before `tools/build_world.py:_bld_job` merges its output. Emit typed wall, opening, trim and roof records. Generate glass masks while creating the openings. Keep dirt, cracks and graffiti out of those masks. Use the same compiler and shaders for both source families.
4. Store one stable site ID, placement revision, physical reference, facade axes, local bounds, material slots, opening table and source digest. Freeze collision and walkable surfaces across quality settings. Reject ambiguous replacements and keep the last complete site. On asset update invalidate only dependent pages, neighboring proxies and affected probe cells.

### 3.2 Build the mesh and surface records

~~~text
Page header    schema, source digest, local origin, bounds, byte ranges, dependencies
Mesh range     first index, count, base vertex, surface slot, error in metres, owner ID
Vertex         local position, normal, UV0, linear color, optional tangent and feature ID
Surface        class, color, roughness, metallic, normal scale, coat, coverage, emission
Instance       stable ID, mesh handle and generation, current and previous transform, overrides
Opening        site ID, opening ID, fixture type, facade-local coordinates, occupancy seed
~~~

Use float32 positions first. Keep 16-bit indices within fitting ranges and split or use 32-bit elsewhere. Preserve seams. Store feature IDs as flat integers and split vertices at discontinuities. Reject mixed-ID triangles. Use UV gradients for continuous maps and unfiltered lookups for integer data. Build mip chains in the proper domain, preserve cutout coverage and prefilter normal variation into roughness. Keep diffuse illumination out of material textures.

### 3.3 Derive four real geometry tiers and a resident distant parent

| Representation | Geometry to keep | Bake or remove | Visual test |
|---|---|---|---|
| Ultra | Original indexed silhouette, recesses, rails, glazing, roof breaks and entrances | Remove verified duplicates only | [Look up through balconies](rendering/pane.png) |
| High | Slabs, window returns, major rails, canopy and parapets | Bake bevels, trim and subpixel fittings | [Reflections remain inside frames](rendering/glass.png) |
| Medium | Stepped envelope, dominant balconies, courtyard and roof planes | Bake secondary rails, reveals and equipment into facade-local maps | [Oblique roof and elevation](rendering/ultra.png) |
| Low | Same footprint, voids, wings, roof profile, color and opening rhythm | Replace small geometry with filtered materials and emission coverage | [District silhouette](rendering/sharp.png) |
| Distant block | Actual roof outlines, recognizable stepped masses, landmark exceptions and aggregate window energy | Merge compatible surfaces, omit hidden interior detail | [Night skyline](rendering/skyline.png) |

Derive each tier independently from Ultra. Start the 61,198-triangle Vangel fixture at 30k, 10k and 2k trial reductions. Permit more triangles when the silhouette fails. Keep all 534 nonzero window identities in the source table. Bake coverage and radiance for grouped distant windows, never an average ID. Build roof and facade reference renders in Blender from the same metres, pose and exposure. Compare depth, silhouette and unlit colors before judging lighting.

For a perspective view estimate pixel error as `errorMetres × referenceHeight / (2 × tan(verticalFov/2) × nearestPositiveDepth)`. For orthographic use `errorMetres × pixelsPerMetre`. Choose the coarsest ready mesh within the chosen quality ceiling and error budget. Start with one pixel at a normal transition. Refine above 1.2 px and coarsen below 0.8 px. Hold the reference height stable during dynamic scaling. Test long shallow views separately. A quality ceiling limits geometry, never window identity or weather behavior.

**Gate B** — render eight azimuths and three elevations at every tier. Reject a closed courtyard, shifted entrance, unrelated roof, newly glowing wall or changed collision sample. Measure integrated night light per facade at fixed exposure and target less than 5% change across a switch. Verify that a cold start has a ready parent before revealing the district.

### 3.4 What the compiler actually has to process

**Measured on this checkout.** Traverse sorted `assets/buildings/*/*.glb`, read the single manifest entry per directory, pass raw bytes through `src/ultrabld.py:_geometry`, count unique positive IDs separately in each returned light array and sum the returned position and index lengths. Read the GLB JSON chunk for primitive metadata. All 576 files parsed. 1,869,981,236 source bytes cover 1,048 primitives, 34,546,167 position records, 17,111,017 triangles and 133,268 per-file positive identities including fixtures. Median 24,033 triangles, p95 78,643.5 by linear interpolation, maximum 168,696. Every file has at least one UV-bearing and material-indexed primitive. Vangel's two primitives yield 122,418 position records and local extents 60.71 × 36.299 × 22.318 m. Local extent includes below-grade detail. Use placed roof elevation for gameplay.

This changes the storage decision. At 32 B per vertex plus uint32 indices, this sample alone would take **1,250 MiB** before other tiers, alignment or textures. V1's expanded 24 B per corner would take about 1,175 MiB with less information. Indexing alone promises no saving. Inspect UV range, winding, triangle area, normal length, duplicates, color domain and index reuse before choosing batches. `_geometry` keys shared streams without UV or material. Build a new tuple from **all** attribute accessor indices and split further when generating different tangent frames. `_bake_file` bakes a fixed shade and replaces UVs before writing expanded position, UV and color runs. Those bytes are unsuitable as canonical albedo. Validate the original GLB against the [glTF material and accessor contract](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html), including whether vertex color multiplies a material factor or an exporter already folded it in. Confirm with neutral swatches before applying twice.

**Proposed on-disk contract.** Little endian. One manifest per world revision maps stable keys to immutable content hashes. Each page starts with magic SKV2, u16 major/minor, u32 header bytes, u32 section count, u64 total bytes, 32-byte payload digest, float64 origin[3] and local float32 min/max. Each directory entry has u32 tag, codec, element count and stride, u64 offset, packed and unpacked length. Align sections to 16 B. Include required-tag flags in tag's high bit. Reject overflow, overlap, unknown required sections, out-of-bounds indices, broken dependency chains, inconsistent winding or invalid finite bounds before allocation. Include source, placement, generator, material library and compiler version in cache keys. Publish with a temporary file then atomic rename. Never put render pages into the save or network protocol.

| Section | Encoding at first production trial | Validation |
|---|---|---|
| Vertex | 32 B. xyz float32 at 0, oct normal snorm16×2 at 12, half2 UV at 16, linear RGBA8 at 20, u32 local feature at 24, packed tangent with handedness at 28 | Compare expanded reference. Split UV islands before half precision causes >¼ texel error, else use float UV layout. Keep HDR color factors separate. |
| Range | u32 index offset in elements, count, base, surface, owner, feature table base, float error, sphere and cone | One winding, layout and index type per draw group. Disable cone reject on two-sided, deformed or invalid groups. |
| Material | fixed 16-byte vectors for base/tint, ORM factors, IOR/coat, emission/color, UV transform, array layers, receiver flags and class | ORM means occlusion, perceptual roughness, metallic. Use integer views for flags. No gamma on data textures. |
| Feature | compact slot → site, facade, floor, bay, opening or fixture, parent, coverage, active-state reference | Keep reversible lookup even for HLOD. An ID is categorical. Never interpolate numerically. |
| Cell | stable owner list, child masks, bounds, neighbor edges, proxy references, visibility zones, light and probe dependencies | An item straddling a boundary has one owner and multiple lookup references. |

Use [meshoptimizer](https://meshoptimizer.org/) as an offline candidate. Weld exact matching tuples first, remove degenerates, partition by connected semantic surface, lock borders, portal edges, parapet corners and facade breaks. Run attribute-aware quadric edge collapses with normal, color and UV penalties. For plane p accumulate Q = Σ area·ppᵀ and minimize homogeneous vᵀQv per candidate. Reject flipped faces, new intersections, merged opening IDs, sliver coverage loss and nonmanifold edges. For rails that cannot collapse, rasterize a supersampled alpha/normal mask in facade coordinates, then remove the complete rail subassembly only when its projected parallax passes. Reorder for post-transform cache then vertex fetch. Use independent 64–128 triangle clusters only for dense ranges where finer culling pays. Refit bounds after quantization. Compare bidirectional sampled triangle distances plus silhouettes from grazing, rooftop and ground cameras. A sampled maximum is an estimate. Inflate it and manually lock failures.

### 3.5 The horizon is geometry

![V1 flight without focus blur](rendering/sharp.png)

**Conceptual cut through one district.** A parent covers its actual children. It does not draw beneath them as another opaque city.

~~~text
Look toward Vodno  →  balconies   stepped roof blocks    skyline     terrain
                     U H M L     ┌──────┐    ╱╲          ▄▆▃       ╱╲
resident root      [A][B][C][D]  │  gap └─┐ ╱  ╲   →   ▄███▄   __╱  ╲__
refine B only       A  b0 b1  C D└────────┘      preserve the gap
                       b2 b3
~~~

Begin with 64 m visual cells independent of world chunks, 2×2 parents through 256 m and 1,024 m district roots. Preserve through-streets, river cuts, stepped heights and landmark exceptions. Compute a constrained exterior shell union offline per group. Remove only faces proven internal, bake facade-local albedo, mean normal, roughness variance, ambient visibility and opening area into padded mipmapped charts. Bake both vertical and roof views. Give long towers their own range. Use joint edge coordinates for roads/terrain. A building spanning cells stays whole. Below the last viable mesh use depth-bearing octahedral impostors primarily for trees and isolated distant objects. Bake directions including zenith, depth relative to pivot, coverage, unlit color and normal. Reproject nearest two views into current camera, reject backwards depths, select nearest compatible surface, write actual fragment depth. Reject impostors for skyline landmarks, courtyards or views above the sampled elevation envelope. Compare overdraw and early-Z loss with a cheap mesh.

For clustered windows, store sums of area per occupancy bin (try eight stable hash bins), average visible radiance per bin and normal. Evaluate the same hour curve per bin, then area-weight. Blend from exact opening states over a projected-size interval. Keep a separate small list for distinct signs. At 2160 px, 60° vertical FOV, a 1 m feature spans 4.45 px at 420 m and 1.07 px at 1,750 m. A fixed ground distance cannot justify dropping every opening. Per-block sky visibility and low-frequency directional occlusion must remain valid in flight. Draw the geographic terrain to the world edge, then a depth-compatible mountain skirt from available surrounding elevation or a clearly authored distant backdrop. Never repeat the city beyond its footprint.

### 3.6 Real GPU control experiment

[![V1 day and night prism versus sprite in four views](rendering/v2/day_night_prism_sprite.png)](rendering/v2/day_night_prism_sprite.png)

Re-ran `tools/test_building_lod.py` with the managed Python. Rows are four camera positions, columns day prism, day sprite, night prism, night sprite. Mean absolute byte differences across the eight pairs ranged from 0.00082 to 0.02341, below the fixture limit of 0.15. The purple foreground remains in front. Both carriers sample the same box. Agreement says little about matching Ultra, and the fixture explicitly exercises a separate glow call unlike current combined far shading. Extend the test with the real Ultra mesh as column zero, a moving foreground bus, uncovered facade area and temporal owner masks. Run once with every child delayed. This distinguishes a carrier defect from a bad proxy and from a missing page.

## 4. Field evidence and modern implementation references

### 4.1 Paired city survey

**New V1 framebuffer captures, no retouching.** Click for original pixels. The two runs are on Boulevard Jane Sandanski. The left car was held on the handbrake. The right view uses the normal airborne chase at about 85 m. Read across for scale and down for the weather response.

| Condition | Street | Flight | What to keep in view |
|---|---|---|---|
| Clear 13:00 | [![Day street](rendering/v2/v2chase0.png)](rendering/v2/v2chase0.png) | [![Day flight](rendering/v2/v2heli0.png)](rendering/v2/v2heli0.png) | Lane rhythm and red car are legible. Tree masses have hard flat facets. Roof detail gives way to a pale horizon. |
| Sunset 20:00 | [![Sunset street](rendering/v2/v2chase1.png)](rendering/v2/v2chase1.png) | [![Sunset flight](rendering/v2/v2heli1.png)](rendering/v2/v2heli1.png) | Already deep blue around a sun just above the horizon. Bright green crowns and white window rows dominate. Check sky/direct light agreement during a continuous sweep. |
| Clear 23:00 | [![Night street](rendering/v2/v2chase2.png)](rendering/v2/v2chase2.png) | [![Night flight](rendering/v2/v2heli2.png)](rendering/v2/v2heli2.png) | Red extends beyond the lens, pavement is bright. Blocks lose most facade information behind white grids. |
| Rain 13:00 | [![Rain street](rendering/v2/v2chase3.png)](rendering/v2/v2chase3.png) | [![Rain flight](rendering/v2/v2heli3.png)](rendering/v2/v2heli3.png) | Long strokes cross the car, the flight horizon nearly vanishes. Cloud circles still read through gray. Check the dark minimap separately. |
| Rain 23:00 | [![Wet night street](rendering/v2/v2chase4.png)](rendering/v2/v2chase4.png) | [![Wet night flight](rendering/v2/v2heli4.png)](rendering/v2/v2heli4.png) | Right sidewalk approaches white. Streaks compete with distant lights. The central welcome message masks the route in both views. |

**Reproduction.** On `348c0c4a` use a temporary copy of `tools/perf.py` with tools on sys.path, managed Python, default world, `--mode car --view chase --hour 13 --size 1280x720 --frames 408 --warm 120 --windowed --background`, repeat with `--view heli`. AA 2, detail 2, scale 1, traffic 2, pedestrians 3, smog off, DoF on at 0.418. Count from the profiler's ready marker. Before simulation zero throttle and steer and set handbrake for ground car. After simulation assign clock.hour by phase. Override Weather.update in process with (cloud,rain,wetness) = (0,0,0) for the first three phases and (1,.85,1) for the last two. Use phase = clamp(floor((n−121)/55),0,4). Call rl.take_screenshot before swap at n = 173,228,283,338,393. Both runs reported empty error maps and zero stream errors. Moving traffic, camera settling, streaming and weather animation remain. The abrupt changes deliberately stress state. A dark minimap or bright patch needs a frame trace before assigning a cause. Readback stalls invalidate timing. A still cannot prove flicker.

**Measured diagnostic.** Average RGB bytes per pixel without linearization. In the flight rectangle [335,920) × [225,330) from top left, population standard deviation in row order is 22.2, 47.7, 44.6, 14.5, 51.2. Day rain loses 35% on this measure. Night rain actually raises it as bright lines enter the frame. In the street rectangle [585,695) × [470,570) the count at mean RGB ≥220 changes from 199 at clear night to 1,124 in night rain. These mixed regions include dynamic objects. Segment streaks, road, car and halo before tuning. Do not maximize raw contrast.

### 4.2 Read these implementations before writing the corresponding pass

Each link identifies the mechanism to study. Public UE and game talks describe architecture. No proprietary engine source access is assumed. The linked upstream branches are moving references. Record exact commits and licenses before importing any dependency. The recommendations below are adaptations. Cost letters refer to the shared budget in `12`.

| Evidence and visual reference | Transfer to Skopje | Cost and stopping rule |
|---|---|---|
| Epic [Nanite overview and visualization](https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-virtualized-geometry-in-unreal-engine) and [foliage](https://dev.epicgames.com/documentation/en-us/unreal-engine/nanite-foliage) | Stream hierarchical detail by projected error. Separate aggregate leaves from solid buildings. Model wind bounds. | G. Defer a software rasterizer and continuous cluster DAG until paged indexing demonstrably loses to microtriangles. |
| [Lumen performance guide](https://dev.epicgames.com/documentation/unreal-engine/lumen-performance-guide-for-unreal-engine) and [virtual shadow cache visualization](https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine) | Epic budgets 4 ms at 1080p for the 60 Hz console lighting group. Use offscreen proxies, bounded updates and invalidation displays. | L/I. That reference budget alone equals 24% of our entire frame on different hardware. Avoid full dynamic tracing and page churn from moving vegetation. |
| Unity Graphics [HDRP package](https://github.com/Unity-Technologies/Graphics/blob/master/Packages/com.unity.render-pipelines.high-definition/package.json) reported 17.7.0 on master. [LightLoop.hlsl](https://github.com/Unity-Technologies/Graphics/blob/master/Packages/com.unity.render-pipelines.high-definition/Runtime/Lighting/LightLoop/LightLoop.hlsl) calls GetCountAndStart by category and optionally scalarizes forward loops. [TemporalAntialiasing.hlsl](https://github.com/Unity-Technologies/Graphics/blob/master/Packages/com.unity.render-pipelines.high-definition/Runtime/PostProcessing/Shaders/TemporalAntialiasing.hlsl) separates history filters and variance bounds. | Pack contiguous light ranges by tile, use a small common light record. Implement a cheap bilinear history control before testing bicubic with variance clipping. | L/P. Wave operations are optional. Compare divergent tails and edge ghosts in rain. |
| Blender [Cycles shade_surface](https://github.com/blender/blender/blob/main/intern/cycles/kernel/integrator/shade_surface.h) schedules direct shadow work and indirect continuation. [EEVEE raytrace](https://github.com/blender/blender/blob/main/source/blender/draw/engines/eevee/eevee_raytrace.cc) separates tile classification and denoising. [Shadow tile pool](https://github.com/blender/blender/blob/main/source/blender/draw/engines/eevee/eevee_shadow.cc) handles orthographic and cube maps. | Use path tracing offline as a separate reference, target reflection work to active tiles and pool shadow allocations by light, with direct and indirect separately inspectable. | I/L. Skip screen rays on rough roofs. Validate raw and filtered radiance separately. |
| [Horizon placement](https://www.guerrilla-games.com/read/gpu-based-procedural-placement-in-horizon-zero-dawn), [Forbidden West cloud references](https://www.advances.realtimerendering.com/s2022/index.html), [Red Dead Redemption 2 sky presentation](https://advances.realtimerendering.com/s2019/) | Generate visual density from exclusion fields. Share cloud lighting across sky, surface and haze. Ground fog needs volume, distant cloud shape can use a shell. | A. Limit near blades, update distant sky slowly. No flight through arbitrary volumetric storm towers in the initial budget. |
| [Assassin's Creed Shadows lighting presentation](https://www.advances.realtimerendering.com/s2025/content/Advances%202025%20-%20Raytracing%20the%20world%20of%20Assassin%27s%20Creed%20Shadows.pdf) and [RTXGI irradiance lookup](https://github.com/NVIDIAGameWorks/RTXGI-DDGI/blob/main/rtxgi-sdk/shaders/ddgi/Irradiance.hlsl) | Separate expensive visibility from cached irradiance. Borrow validity and visibility weighting. Bake static visibility on CPU, allow dynamic local changes. | I. Dynamic per-pixel RT requires another backend and thermal evidence. |
| [Niagara drawcull](https://github.com/zeux/niagara/blob/master/src/shaders/drawcull.comp.glsl) projects spheres, uses a late visibility test and selects by distance-scaled error. [Filament standard shading](https://github.com/google/filament/blob/main/shaders/src/surface_shading_model_standard.fs) separates the coat normal and lobe. | Reverse Niagara's reverse-Z comparison for conventional depth. Use a smooth clear surface above flaked paint. | G/L. Keep CPU visibility oracle and energy tests. The Vulkan shader is a reference for data flow. |

**Offline art reference.** Recreate Vangel, a procedural party wall, one wet intersection, a Yugo and a moving character in Blender. Transform (x,y,z) → (x,−z,y) exactly once after importer conversion. Match vertical FOV, film fit, aspect, local origin, camera and sun. Check three marker projections to 0.5 px. Render ID, depth, normals, diffuse direct/indirect and glossy EXRs with fixed seeds. Start Cycles at 256 samples then double until the patch mean changes <1% across seeds. Retain raw alongside denoised. Render the same setup in EEVEE to diagnose screen-edge failures. Use V2's output transform on both. Compare linear values before grading. No Blender result is claimed here.
## 5. Frame ownership and executable contracts

**Conceptual timeline.** Do not hold the simulation lock while a GPU fence, disk operation or model job completes.

~~~text
tick k−1 ───── tick k ───── tick k+1      Python owns authoritative state
     └── frozen pair ──┘
                  interpolate → cull → submit N → CPU prepares N+1
workers  read → decode → ready queue ↑       GPU N → fence → recycle
history    last presented pose ──────┴── new pose only on successful frame
~~~

`src/main.py` sets `sim.shoot_rect` according to the current camera and updates streamer focus before rendering. Keep that gameplay decision outside the renderer. Preserve `world.ground_y`, deck sampling, camera collision, clock, game weather, FX event IDs, visibility rules used by police, multiplayer interpolation, audio listener and menu coordinates. In particular do not cull a simulation entity because its draw was rejected. In V1 sun preparation precedes wx.update. Extract a single post-update environment for every V2 pass and reflection. Avoid advancing time in a mirror.

~~~text
SceneDelta(worldRevision, tick, sequence, create[], modify[], remove[], event[])
FrameInput(tickA, tickB, alpha, time, dt, environment, views[], dynamicSoA, lights[], events[])
View(key, kind, eye64, rotation, projection, near, far, viewportPx, outputPx,
     cutEpoch, focusDistance, layerMask, excludedOwner, parentKey?)
DynamicSoA(id64[], generation[], mesh[], position64[], quaternion[], scale[],
           skeletonOffset[], appearance[], damage[], bounds[], flags[])
FrameResult(frameId, gradedWorld, display, pickTable?, counters, fence)
Renderer.open(context, caps, budget) → renderer
renderer.apply(delta) → revision or requestFullSnapshot
renderer.render(input, uiCommands, captureRequest) → FrameResult
renderer.resize(size, scale) / renderer.close()
~~~

Use immutable contiguous arrays, schema version and explicit byte strides. Keep Python references alive through synchronous consumption or copy into owned staging. Optional C++ boundary exposes open, upload, submit and destroy via C ABI with size/version, opaque handle and error code. Pass spans in bulk, release GIL for pure computation, retain no Python object on workers. Main thread owns context and all GL. Distinguish an asset handle (slot,generation) from persistent entity ID (namespace,spawn generation,serial). Skip stale updates, replace full state on a gap, deduplicate effects by event sequence. Replay serializes bytes and content hashes, never pointers.

Interpolate positions linearly and rotations by shortest-arc slerp using clamped display alpha between two simulation samples. Already smoothed network poses enter once. Use previous **rendered** transforms for velocity. On spawn, teleport, seat swap or missing bone history set previous=current and flag rejection. Keep absolute coordinates double on CPU, subtract a snapped 128 m origin before float conversion. Rebase previous pose against its own previous origin. Test a stationary pole across origin changes. Use column vectors, clip = P·V·M·p, column-major uploads with transpose false, forward along negative view Z, lower-left GL UV and one Y conversion at UI/readback.

### 5.1 Device tiers and state

Follow [rlgl batch behavior](https://github.com/raysan5/raylib/blob/master/src/rlgl.h). Open a raylib window on the selected adapter. At creation query version, extensions, procedure pointers, MRT/texture/array limits, timer support, maximum texture-buffer elements, multisample formats and uniform alignment. Compile, run and read back a tiny fixture for each advertised capability. Record a capability manifest in every benchmark. The audit's 3.3 context created MRT renderbuffers. This is insufficient to enable compute.

| Device path | Implementation | Parity test |
|---|---|---|
| GL 3.3 required viewer path | UBO for view, samplerBuffer for tables, VAO/VBO/EBO and glDrawElementsInstancedBaseVertex, divisor attributes for transforms or integer row ID. CPU light bins and frustum. Fragment fullscreen triangle for reductions. | Exactly match IDs, visibility, color and depth of one-draw-per-item oracle. |
| GL 4.3 trial with a compatible raylib build | Verify actual 4.3 context, SSBO, compute, indirect, limits and shader execution. Use [multi-draw indexed commands](https://github.com/KhronosGroup/OpenGL-Refpages/blob/main/gl4/glMultiDrawElementsIndirect.xml) per compatible group. | Fail closed to CPU path on missing capability or overflow. Compare winner masks over a turn. |
| Optional extensions | Persistent mapped storage if supported, shader draw parameters if available, zero-to-one clip control plus float reversed Z only as a complete tested permutation. | Force each feature off independently. Preserve depth signs in shadow, contact, reconstruction, pick and mirror shaders. |

Flush rlDrawRenderBatchActive at entry and before external target switches. Bind explicit VAO, active unit, samplers, UBOs, pack/unpack alignment, scissor, front face, viewport, color masks, polygon offset, framebuffer sRGB, depth and blend. Restore both GL and raylib's expected state in a finally guard. No nested end_texture_mode in a custom target. Assert FBO completeness, clear integer attachments with integer APIs and verify a raylib checker and glyph after a failed pass. Rebuild context-bound resources from CPU descriptions on loss. If unavailable, restart cleanly into V1 at launch.

Shader tree under `renderer_v2/shaders` uses shared frame, transforms, coverage, BRDF, atmosphere and velocity includes. Expand includes offline with line mappings and cycle checks. Cache by expanded source, defines, interface version and driver. Limit variants to pass, vertex layout, alpha mode and capability. Use material fields for rain, color, damage and time. Reflect uniform offsets and attribute locations in tests. Bind default white, flat-normal and black emission maps. Warm common variants during loading. Compile diagnostics with source lines. Keep last good program until replacement links and all layouts validate.

### 5.2 Depth and graph

At near 0.5 m, far 2600 m, the approximate D24 depth spacing at 1 km is z²(f−n)/(fn(2²⁴−1)) ≈ 12 cm. A tiny depth offset is not a robust road or pane model. Keep a tight per-view range, separate cockpit art from world depth and use a separate distant background projection if conventional depth fails. In split mode render mountains and far HLOD first, retain linear distance, then clear hardware depth for near geometry. Partition at a shared view-space plane with complementary clipping and compare linear depths when resolving the split. Carry a valid distance and velocity for both into post. Prefer one projection when possible.

~~~mermaid
flowchart TD
  A[Snapshot and residency] --> B[Visibility per view]
  B --> C[Shadow cache and sky updates]
  C --> M[Bounded mirrors]
  C --> D[Opaque depth and coverage]
  D --> H[Depth pyramid and clusters]
  H --> E[Forward opaque HDR and motion]
  E --> F[AO and reflection correction]
  F --> G[Air and sky]
  G --> W[Water glass fogged FX and rain]
  W --> T[Temporal resolve and exposure]
  T --> P[Optics grade and photo tap]
  M --> U[Cockpit and native UI]
  P --> U
  U --> S[Output transfer and swap]
~~~

**Proposed resource ledger.** R means internal render size, O output size. H means half dimensions, Q quarter. Store depth sampleable. Use two different textures when reading and writing the same logical resource. Never sample an attached depth texture in a draw to that framebuffer. Resolve through a detached target, a copy or independent linear-depth pyramid.

| Pass | Reads → writes | Ordering / failure control |
|---|---|---|
| Prepare | snapshot, page generations → commands, skin palettes, light bins, sky and shadow textures | Pin all referenced pages including secondary views. Use last complete far cache with its own matrix. |
| Visibility | stable opaque occluders → D24 R, min/max depth RG32F pyramid initially | Clear=1. Use identical jitter and alpha expressions if repeating a masked prepass. Profile prepass off in sparse aerial views. |
| Forward | depth, light lists, materials, probes → C0 RGBA16F, N RGBA8 oct normal/roughness/class, V RG16F, depth R | EQUAL for identical prepass, LESS and writes for the rest. Rebuild final depth pyramid if incomplete. Store emissive in C0. Owner R32UI only for diagnostics. |
| Indirect | C0, N, depth → AO and hit/confidence H, corrected C1 R | For exact replacement separate indirect diffuse and fallback specular weights. See `7.3. Disable correction if inputs absent. |
| Sky/air | C1, distance, atmosphere LUT → C2 R | Integrate once per opaque ray, use sky on clear depth. Preserve opaque copy for refraction. |
| Forward layers | opaque copy, depth, air → composited HDR, reactive R8 | Water before sorted glass where behind it. Depth-test translucent, no depth writes except designated opaque water. Use separate mask pass or supported independent blending. |
| Resolve | HDR, V, depth, reactive, old histories → new HDR O and linear-depth history | Separate jitter per view. No UI, bloom or lens dirt in history. Read old exposure before adapting next frame. |
| Display | resolved world → bloom pyramid, optional focus, grade → display-linear world → UI → sRGB | Capture world before private overlays. Reuse scratch on last read only. Apply display transfer once. |

Implement fixed pass descriptors (reads, writes, load/clear, format, size, state, timer). Validate no cycles, uninitialized reads, size mismatch, in-place feedback or alias across overlapping lifetimes. Shadow and mirror subviews finish before main work. Mirrors never spawn mirrors. Allocate histories by view key and cut epoch. Resize with a bounded peak, drain old frames if a second set cannot fit. Device failure must leave UI operable.

## 6. Visibility, submission and streaming

![Current distant masses and nearby street detail](rendering/flight.png)

V1 `main.ring_want` requests around 1.35 × 150 m in street mode. `main.py` assigns 420/680 m sprite thresholds, 850/1000 m day/night street range and 1750 m flight. `buildinglod.Captures` has 64² tiles, MAX_GROUPS 256 and a default 0.8 ms prepare budget with PACE 10. A newly requested block may fall back to `farview._mesh`. A loading schedule should never choose the architecture.

**Proposed traversal.**

~~~text
for each view in main, looked-at mirror, rear, shadow receivers:
    candidates = intersect(expandedFrustum, cellBVH)
    for root in candidates:
        walk(root, view)
walk(node, v):
    if outsideConservativeBounds(node,v): return
    desired = screenError(node,v) > hysteresisThreshold(node,v)
    if desired: request(children, predictedDeadline, projectedError, viewPriority)
    if desired and allRequiredChildrenComplete(node,v):
        for child in coveredChildren: walk(child,v)
    else: emitReadyParent(node,v)
~~~

Build a bounding volume hierarchy over placed 3D bounds including roofs, skirts, trees at maximum sway and animation extents. Frustum test plane distance(center)+dot(abs(normal),extents) < 0 for exclusion. Expand by jitter and one output pixel. Test shadows against receiver volume extruded toward the light, including off-camera casters. Keep orthographic and perspective math separate. For abrupt viewpoint changes expose ready roots immediately. Test a cold teleport to the opposite map corner. No history dependence for basic visibility.

For optional GPU occlusion, render last-visible **current** opaque solids to current depth first, excluding thin fences, blended leaves and invalid topology. Build a maximum reduction for standard LESS Z, including clear pixels and odd edge texels. Project the whole inflated candidate bound. Keep any near-plane crossing. Select a mip covering the rectangle with at most 2×2 texels, sample every overlapped texel using integer fetch. Reject only if nearest candidate depth exceeds the maximum plus conservative epsilon. Reverse both reduction and comparison for reversed Z. Submit newly visible objects in a late pass. Previous depth may prioritize, never veto a newly revealed street. On 3.3 begin with frustum only, then test conservative CPU rasterization of inscribed opaque proxies if necessary. Compare owner buffers to culling disabled, including looking back from a tunnel. Zero missing foreground pixels outside the defined subpixel edge tolerance.

Group by pass, pipeline, material array family, layout, index type and geometry arena. Sort opaque in coarse front-to-back buckets, group repeated lamps, seats, wheels and foliage; sort glass back-to-front per view. Merge compatible static ranges offline while preserving source IDs. Avoid one Python call per object. For indirect build 20-byte commands (count, instanceCount, firstIndex, signed baseVertex, baseInstance). Use a divisor-one integer ID stream addressed by baseInstance. gl_InstanceID alone excludes that offset. Without indirect-count support issue fixed capacity with unused counts explicitly zeroed. Bounds-check writes, mark overflow groups and draw a conservative CPU list instead. After compute use command, shader storage and vertex attribute barriers as appropriate, image and texture fetch barriers before sampling generated images. Never read a counter synchronously to size the current draw.

**Residency state machine.**

~~~text
known → requested → reading → validated → decoded → staging → fenced → resident
  ↑           └──── obsolete request drops by generation ──────┘       ↓
  └──────────── freed after last use fence ← retired ← unpinned ──────┘
~~~

1. Pin world roots, material fallbacks, current parent coverage, hero assets, gauges and the minimum shadow/sky set at startup. Budget roots before accepting a new cook. Pin both ends of a transition. A whole block switches only when required geometry, base mips, feature table and receiver masks share one revision.
2. Predict eye swept volume from velocity, angular speed and route for 0.5 and 2 s. Lead distance ≥ speed × measured p99(request→usable) + braking/turn margin. Rank missing coverage first, then deadline slack, projected error saved per byte and recency. Reserve a share for mirrors and imminent camera switches. Cancel stale tasks before decode. Bound queues by bytes and age.
3. Start with 256 KiB–1 MiB compressed pages, coalesced reads, two low-priority decode workers, 128 MiB queued decoded data, three 16 MiB upload segments. Admit up to 4 MiB per frame and 0.6 ms CPU, whichever is reached first. At 60 Hz this is 240 MiB/s theoretical admission. Split oversized pages. Track actual storage, decode and GPU copy time independently. Skip busy segments, never wait on a normal frame. On 3.3 use orphaned buffers/PBOs and sync objects.
4. Suballocate vertex/index arenas by layout. Track free ranges, high-water mark, largest hole and last read fence. Compact cold arenas only with slack and atomically swap handles at frame boundary. Use bucketed texture arrays, coarse base layers always available, finer independent pages with gutters or whole resident mip tails. Cap anisotropy to validated gutter reach. Page table changes are double buffered.
5. Evict high mips and invisible children by recency weighted by reload cost. Fall back only to a complete parent. For geometry with corresponding vertices geomorph with previous morph factor for motion. Otherwise use complementary world-stable coverage only on verified coincident surfaces, 8–12 frames, mark reactive and keep one shadow caster. If silhouettes differ, use a single atomic switch below error threshold. No double transparent towers. Recompute the same selection for owner debug.
6. Broken props, felled trees and opened doors use independent instance IDs or removable subranges even in parents. Apply destruction masks before first draw after late join. Invalidate old and new shadow bounds, probe cells and velocity. Drop stale worker output on revision mismatch. Test slow disk, missing file, old callback, one-byte corruption and repeated unload/revisit.

**Gate C.** Fly over the river, turn 180°, descend to the same facade and switch to cockpit while saturating the queue. Require zero uncovered parent regions, zero old-generation references and no render-thread disk reads. Log parent pixels, time at each error tier, discarded requests and frame cost. A permanently coarse city fails even with perfect frame time.

## 7. Light transport from facade to tire

| Day glass | Forced glass | Night room | Reduced offset |
|---|---|---|---|
| ![Flat panes](rendering/pane.png) | ![Forced bright reflection](rendering/glass.png) | ![Bright room](rendering/lit.png) | ![Lost light](rendering/bias.png) |

These are [audit experiments](RENDERING_AUDIT.md#visual-investigation). Forcing glass on numbered panes makes some too bright. Pulling `lightmap.WIN_VS` from 0.0003 toward 0.000002 loses lit rooms. `BUILD_FS` reads brightness from a paint swatch while `WIN_FS` also uses local contrast for procedural windows. A crack can acquire a light. Give each visible piece of glass one depth, one occupancy and one physically plausible response.

### 7.1 Shared material function

Use linear Rec.709/sRGB primaries with D65 white internally. Decode tagged base/emission images through sRGB sampling. Untagged vertex bytes need a recorded migration decision per producer. Test against a swatch, avoid historical baked sun, flag unrecoverable shading. Normals transform by inverse transpose. Orthonormalize the tangent, preserve handedness under negative determinant and correct winding. Use geometric normal for facing, bias and gross light leaks. Use shading normal for detail. Normalize after mip filtering and transfer lost normal length into roughness. Prefilter binary coverage against the same cutoff in shadow, color and depth.

~~~text
evaluate(surface, N, V, L, radiance):
    H = safeNormalize(V+L)
    nl,nv,nh,vh = saturate(dot(N,L)), saturate(dot(N,V)), saturate(dot(N,H)), saturate(dot(V,H))
    if nl*nv <= 0: return 0
    a = max(0.0025, perceptualRoughness²)
    F0 = mix(((ior−1)/(ior+1))², baseRGB, metal)
    F = F0 + (1−F0)(1−vh)^5
    D = a² / (π (nh² (a²−1)+1)²)
    Vis = 0.5 / max(ε, nl sqrt(nv²(1−a²)+a²) + nv sqrt(nl²(1−a²)+a²))
    return radiance * nl * ((1−F)(1−metal) baseRGB/π + D Vis F)
~~~

This is isotropic GGX with correlated Smith visibility and Schlick Fresnel. Validate finite grazing values, zero light behind opaque planes and a white furnace across roughness/metal bins. Measure energy loss at high roughness before adding preintegrated multiple-scattering compensation. For coat evaluate a second dielectric lobe with IOR 1.5 and a smoother normal. Attenuate the base by transmission through the coat on entry and exit. Use split-sum GGX prefiltered radiance and 2D integrated BRDF LUT for environment specular. Store diffuse probes as irradiance and divide by π once.

| Reference swatch | Starting inputs for calibration | Expected change and rejection |
|---|---|---|
| Dry asphalt, concrete, paint | nonmetal roughness .78/.68/.48, different normal scales and physical tiling | No pasted-on noise or chalk-white roads. Check tire-scale texture and oblique minification. |
| Glass, water, polished paint | IOR 1.50/1.333/1.50, roughness .10/.06/.16 | Normal reflectance about 4%/2%/4%, increasing toward grazing. Reject mirror walls at normal incidence. |
| Bare metal, painted trim, rubber | metal only on exposed metal, roughness .25/.38/.76 | Chrome responds to nearby buildings. Tire retains diffuse tread. Verify under neutral sky. |
| Cloth, skin, foliage | fabric sheen, controlled skin specular, leaf back transmission with thickness | Avoid plastic people and opaque black leaves. Inspect the same subject backlit. |

### 7.2 Direct light, local emitters and shadows

![Audit sunlight and street contact](rendering/sun.png)

Use one environment record for sun direction, unclamped elevation, moon phase/direction, sky radiance, cloud transmittance and weather. Keep `sunshadow.sun_at` geography and clock but separate its low-elevation shadow clamp from the visible disc. Calibrate with a white diffuse card. Set directional normal illuminance E and pixel response E·max(N·L,0)ρ/π. For isotropic luminous flux Φ, I=Φ/(4π) candela. For a uniform spot divide by 2π(1−cos θ) for half-angle θ. Normalize measured beam profiles numerically. Local intensity factor I·saturate(1−(d/R)^4)²/max(d²,rEmitter²). Multiply by cone profile, visibility and BRDF including N·L once. Use measured or artist-approved intensity ratios, cap influence by a threshold at darkest supported exposure. A visible lens uses area luminance independent of illumination radius. Keep all radiance in the same pre-exposure scale.

**Light lists.** Start 32×32 pixel tiles and 16 view-Z slices. Index perspective slices by floor(S·log(z/n)/log(f/n)) clamped to [0,S−1], linear in orthographic. At 4K that is 130,560 cells and ≈1 MiB of u32 offset/count pairs. Project conservative spheres/cones, handle near crossings and lights enclosing the eye. Count, prefix-sum, fill stable integer indices. Split global sun/moon out. On CPU bin large lights separately. On compute reduce tile depth for opaque, retain full lists for transparent. Start 48 lights per cell as a soft budget. Reserve player beams, signals and nearby emergency emitters. Send overflow to a bounded secondary list or exact additive scissored fallback. Display overflows and compare against an all-light fixture.

**Real lights before effects.** `night.py` has glows, car caps, separate player reach and beam paths. Use `carmesh.lamp_positions` and articulated trailer transforms. Share state with brake, reverse, indicators, strobes, siren, street crews, muzzle and underglow. Attach an asymmetric low-beam cookie, cut-off and optional high beam per lamp. Run a shadowed player pair and rank other shadow requests by projected receiver area × contribution × age with retention hysteresis. Dim beam scattering in clear air. A red glow should disappear behind a van, a red reflection may survive only along a valid light path. Distant lamps reduce to energy-filtered emissive lenses and sparse pools, still linked to signal phase.

**Directional shadow recipe.** V1's single 3072 map spans 300 m with 0.35 m bias, eight-frame jobs and proxy furniture. Begin with 2048² near, 2048² middle and 1024² far D24, split at trial 28/115/450 m for street. Fit light-space spheres around unjittered frustum slices. For flight fit to ground intersections and important roofs with a coarser outer extent around 1.5 km. For top use the orthographic visible footprint plus caster guard. Fit Z to extruded caster bounds. Snap XY center to world texel size, expand by filter support, overlap the final 10% and crossfade visibility. Start 3×3 PCF near, rotated four taps middle, hardware bilinear shadow far. Bias in light-space metres = texelWidth × (constant + slopeScale·clampedTanθ) with small geometric normal offset. Sweep constants using a slanted wall, thin gantry and wheels. Reject visible lift >1 output pixel on a close tire. Handle backfaces explicitly for single-sided roofs.

~~~text
static layer (sun matrix, snapped cell, revisions)  ─┐
dynamic cars, people, doors and nearby wind        ─┼→ min depth per tap → PCF
light-space dirty bounds = union(old,new) + gutter ─┘
~~~

Cache static depth separately. Redraw dynamic depth every visible frame with the same matrix. On movement invalidate affected rectangles, clear and resubmit all overlapping casters. Rebuild when sun drift exceeds half a texel at the receiver or cell changes. Update near first, double-buffer far with its old matrix until ready. In rapid time changes invalidate together and fall back to coarse directional visibility while rebuilding. Blend sun/moon intensities through dusk. Use a 2048² local atlas with guarded 512² player tiles and 128–256² prioritized spots. Point lights can require six faces. Prefer bounded cones and static occlusion. Contact shadows use short depth traces on wheels and feet only with geometric fallback at frame edges.

### 7.3 Indirect lighting, AO and reflection replacement

| Wet color | Halos suppressed in audit | V1 vehicle and surroundings |
|---|---|---|
| ![Wet street](rendering/storm.png) | ![Glow experiment](rendering/noglow.png) | ![Car](rendering/chase.png) |

**Diffuse.** Bake zone-labelled probes at 8 m spacing near streets, refine to 2 m near doors, underpasses, stairs and deck changes, coarsen to 32 m for roofs and beyond. Place in free space, offset from walls and trace stratified directions against static cooker geometry. Store nine real SH coefficients per color for diffuse response, sky visibility and directional distance mean/second moment. Bake unit overcast sky, static artificial light and several directional sun bins as separate irradiance fields. Scale sky by current diffuse level, interpolate sun bins by azimuth/elevation with direct sunlight excluded and scale artificial by schedule. Validate through sunset. At FP16 one nine-term RGB field is 54 B/probe before padding. A million probes and eight such fields cost 432 MB. Use active bricks and one blended field on GPU.

For eight neighbors compute trilinear × validity × facing × visibility. For receiver distance d beyond mean μ, visibility ≈ variance/(variance+(d−μ)²), variance = max(ε,m₂−μ²). Compare in probe-to-receiver direction, reject different sealed zones and renormalize. If all fail use valid same-zone ambient. Inject local changes only into a separate residual with expiry. A broken door invalidates connectivity and nearby probes. Check with an orange wall and neutral gray floor. The shadow should carry weak orange bounce without lighting a neighboring closed room.

**Near occlusion.** Following [XeGTAO's visual comparisons](https://github.com/GameTechDev/XeGTAO), reconstruct view positions from detached depth, sample horizons in three rotated slices with two steps per side at half resolution, start radius 0.8 m. Reject large depth differences, reduce thin-object occlusion, denoise with depth/normal weights, jointly upsample. Apply only to unresolved diffuse ambient. Avoid multiplying already baked crevices twice. Debug unoccluded, raw, filtered and final. Disable for distant flight before reducing silhouette quality.

**Specular.** Capture offline local boxes at street bends, garages and mall rooms without dynamic actors or baked bloom. Render day/night bases with separable sky, prefilter by roughness. For ray x+tR intersect the box exit, sample cubemap along normalize(hit−probeCenter). Weight up to two by zone, visibility and distance from box edge. Fall back to shared sky only where visible. Keep cycling signs out of probes. Bound updates to one dirty face per admitted interval, publish complete mip chains together. One 128² RGBA16F cube with mips is about 1 MiB.

~~~text
probe estimate S0 + direct and diffuse → C0
current depth hierarchy + C0 → screen hit S1 and confidence c
final = C0 + (AO−1)·indirectDiffuse + c·(S1−S0)
~~~

S0 and S1 include the same Fresnel, roughness and BRDF factors. Prototype with separate packed-float diffuse and fallback specular targets. For shipping precompute AO before forward from complete depth, apply there, and store only specular on classified tiles or skip SSR. Never subtract an estimated diffuse term from emissive windows.

Adapt [FidelityFX hierarchical intersection](https://github.com/GPUOpen-Effects/FidelityFX-SSSR/blob/master/sample/src/Shaders/Intersect.hlsl). Classify smooth wet, car and glass tiles. March reflected view ray against depth min/max in projected space at half resolution. Start outside source thickness, skip empty intervals at coarse levels, descend and refine crossing with three bisections. Reject backwards normals, excess thickness, border, source self-hit and offscreen. Begin 16 steps, roughness cutoff .45, fade by confidence and screen edge. Filter with hit depth, normal and velocity plus short history. Moving reflectors need hit motion or lower confidence. Sample unfogged C0, apply transport along reflection segment then camera air once. Disable recursive screen sampling. Track valid-hit fraction and time per reflective megapixel.

**Gate D.** Toggle a signal, rotate under a bridge and move a reflected bus offscreen. Require no lost rooms behind empty space, lit cracks, halos through blockers, black screen edges or bright sky leaking through the deck. Check illumination with bloom off.

## 8. World and weather production recipes

### 8.1 Buildings, streets and the ground beneath them

| Cracks lit as rooms | Paint isolated | Existing Vardar geography |
|---|---|---|
| ![Leak](rendering/leak.png) | ![Paint](rendering/paint.png) | ![River](screenshots/vardar.jpg) |

**Architecture (G/L/I).** Introduce facade axes from ordered edge endpoints and vertical height above local base. Preserve party-wall visibility and parapet thickness. Generate wall masks at opening construction before cracks, graffiti or paint. Ordinary opaque backed windows shade one surface with Fresnel reflection and a ray into a shallow virtual room box, stable curtains, sill and low-frequency interior light. Intersect in window coordinates, clamp to bay, use the same occupancy for window and local spill. Keep transparent storefronts with real interiors in a separate pass. Keep protruding slabs, service stairs, rooftop tanks, gutters, solar equipment and rail profiles while their parallax matters. Roof wetness uses actual slope. Confirm the same entrance, stair exit and roof landing on all tiers. Inspect `firestairs.py` after a replacement. Classify unexpectedly blank rectangles by object and original producer before modifying content.

**Road cross-section, conceptual.** Preserve [the complete rulebook](../RoadNet%20rulebook/RoadNet%20rulebook.txt). Renderer changes cannot move paths or collider heights.

~~~text
median 2h   ┌─────┐                          ┌───┐ island h      walk h ┌──
            │     │   paint coverage         │   │                      │
deck        ┘     └═══════▔▔▔════════════════┘   └══════════════════════┘
terrain    ...............................................................
~~~

`tools/roads3d.py` and `tools/build_world.py` supply deck geometry. `bake._mesh_data` detects paint by 236/233/216 and lifts it 7.5 cm to bridge different triangulations. Export deck, lane, curb, crossing and support IDs before merging material 3. Clip markings to their own deck triangles offline using edge half-spaces, store barycentric UV and signed edge distance, composite paint above asphalt inside the owning shader. Use fwidth for analytic coverage, anisotropic mips for lettering, independent roughness and retroreflection. Keep asphalt above terrain with receiver cutouts. Preserve ramp normals, shoulders and expansion joints. Separate tunnel ceiling, lane shell and deck underside from ground in depth, lighting, occlusion, rain and navigation. Verify under a bridge with ID and elevation views and a 4× linear supersample. Never push paint toward the camera globally.

**Road acceptance suite (G).** Run `tools/test_road_network.py` plus projected surface and route fixtures. For every generated tier check asphalt over ground, paint over asphalt, climbable sidewalk and island at h and median at 2h above asphalt, including slow rejection and fast traversal of median. Measure physical rise from the same deck, exclude decorative soil recess. Check rightmost slip departure and arrival, invariant left edge after peel, 25–50 m tapers with curb and median following. Require perpendicular gantries and zebras, crossings between walkable endpoints, sign and lamp bases clear of asphalt, gantries on every two-or-more-lane road and ≥50 m separation for the same regulated lane. Log traffic footprints against asphalt except permitted jam/avoidance excursions of at most 70% of body width onto sidewalk. Report violations by source location and distinguish inherited violations from changed output. Block a changed road cook on unresolved failures.

**Terrain (G/A).** Derive nested indexed grids from authoritative elevation, with shared even samples, crack stitching and morph in a one-ring boundary. Lock shoreline, road and foundation constraints. Preserve rock strata on steep slopes by triplanar weights proportional to |N|⁴. Use world-scale soil, grass and sediment masks from slope, elevation, moisture and land use. Mix nonrepeating macro albedo with close relief fading by footprint. Maintain separate wet-bank line and river depth. Compare ridge silhouettes against full DEM on a long descent, inspect shoreline from below a bridge and ensure no swimming texture after origin changes.

### 8.2 Atmosphere, storms and water

| Clear horizon | Rain | Wet facade |
|---|---|---|
| ![Clear](rendering/skyline.png) | ![Streaks](rendering/downpour.png) | ![Wet facade](rendering/wetblock.png) |

V1 combines sequential haze with special far lights, disc clouds and a target-height rain volume. Replace them with one transport function. Follow [Hillaire's atmosphere implementation](https://github.com/sebh/UnrealEngineSkyAtmosphere/blob/master/Application/Game.cpp) for the separation between slow transmittance and moving sky view. Fit Rayleigh, aerosol and absorption coefficients against a clear midday reference. Precompute transmittance by altitude and zenith (256×64), multiscattering (32²), sky radiance by sun-relative view (192×108). Update the latter on sun/weather displacement. Sample sun and moon discs analytically with angular antialiasing. Rotate stable celestial directions by clock, suppress stars by sky luminance and cloud opacity. Check that the brightest region, shadow direction and wet hood agree through twilight.

~~~text
eye → air slice 0 → local smog → rain shaft → distant tower
σt = molecular + aerosol + bounded local fog + precipitation
Tstep = exp(−σt·ds)
L += T · source · (1−Tstep)/max(σt,ε)     [limit source·ds at zero]
T *= Tstep
pixel = L + T · (direct + indirect + emitted)
~~~

Use a 3D grid of 16×16 pixel tiles and 48 logarithmic slices for near participating media on capable hardware. Integrate along rays, store scattering and transmission, reproject static air only and reject on lightning. On 3.3 use a half-resolution analytic height integral and bilateral composite. Avoid counting molecular extinction twice between LUT and local grid. Use the same distance response for distant windows. Model pollution as a shallow basin layer driven by existing smog controls. Tune using T at 50/200/500/1500 m, record visibility and disable one medium at a time.

Clouds (A) use a world-anchored weather map advected by wind, two altitude bands with shaped density, coarse noise and fine erosion, 8–16 jittered shell steps at quarter resolution, short sun transmittance lookup and a shared scrolling shadow map. Reproject with wind, reject across horizon/cuts and use filtered sky for probes. Low mode uses the same coverage on layered domes. Lightning lights clouds and surfaces from one timed event. Keep thunder scheduling in simulation. Smooth cover, wind, rain rate and fog independently. Retain the post-rain rainbow only opposite the sun with sky depth.

Rain (A) samples deterministic 3D world cells around each eye. Project velocity relative to camera over shutter time, clamp projected length initially to 1.5% of image height, fade near lens, depth-test and use roof/deck shelter queries per height. Top view sees impacts and rings. Flight reduces near-camera line coverage and shows moving rain shafts. Animate lens droplets separately, remove within the actual wiper sweep and never draw through the cabin. Test exiting a tunnel, looking out under shelter and rotating in place. No streak reset at the old 60 m camera-target boundary.

Water (I/A) uses river tangent flow and depth, two decorrelated advected normal maps, wave displacement on matching banks only and Beer transmission exp(−absorption·path). Clamp refracted UV at foreground depth discontinuities. Add depth-driven foam near obstacles and wakes from valid moving bodies. Trial one scissored mirrored planar view only for a broad visible river segment with stable plane, oblique clip and flipped winding. Otherwise use screen/probe hierarchy. Wet material uses an independent film above darker porous base. Integrate storage W'=clamp(W+dt(rain·exposure−drain−evaporation),0,capacity), with slope, curb and depression capacity, tire spray and decaying impact normals. Preserve `weather.puddle_at` gameplay decisions, anchor visible wet patches to its inputs. No colored noise as a light source. Verify dry→wet→dry and a stationary puddle after a camera cut.

## 9. Actors, props and action

| Vehicle library | Faces and clothes | Pedestrian scale |
|---|---|---|
| ![Vehicles](screenshots/hero_cars.jpg) | ![People](screenshots/showcase-characters.jpg) | ![Walking](rendering/foot.png) |

Treat these as existing game references. The following are proposed production tests, including risks that static images cannot establish.

**Vehicles (G/L/I).** `carmesh._load` already distinguishes body, scaled wheel pivots, optional normals and lamp UVs. There are 94 local GLBs under cars_ultra. Resolve the vehicle name and variant through the runtime index. Preserve scale, plate mounts, lamp textures, sockets, door cuts and independent wheels. Cook Ultra with an interior shell and seats. High retains door gaps and instruments visible through glass, Medium replaces inner cavities with dark depth-backed geometry, Low keeps wheel separation, paint silhouette, signals and brake lenses. Share paint, decals, dirt, dents and plate state through all. Bind wear in body-local UVs and mask material response to prevent rubber highlights. Blend clear coat over a filtered flake layer. Windows use Fresnel, tinted transmission and sorted inner surfaces. Render a dark seat proxy through distant windows. Verify wheelbase, number of axles and hinge position against simulation. Follow the same colored car around a junction under varied lights.

Compose wheel transform as chassis × suspension × steer × accumulated spin × mesh pivot. Interpolate unwrapped angles using actual wheel velocities including skid and reverse. Fade thin spokes into a preintegrated rotational profile when angular displacement aliases. Apply the same approach to helicopter rotor discs, preserve hub and moving shadow coverage. Use actual turret yaw, lift bed and articulated bus hinge transforms. Damage events write bounded local deformation weights plus normal/roughness decals, detached pieces become separate entities. Do not bend lights away from their mounts. Test an opened door, rear section in a turn, rollover, tire smoke and late join beside a damaged car.

**People and animals (G/A).** Start with `herobody.pose` rest transforms and preserve existing character, clothing, portrait and speech identities. Bake bone hierarchy, inverse bind, weighted vertex streams, sockets and conservative clip bounds. Convert rigid parts to single-weight bones. For skinned assets normalize four weights, evaluate parent-first matrices, upload current and previous palettes by instance to texture buffers. Use inverse transpose for nonuniform transforms. Blend locomotion by measured horizontal speed with phase continuity and hysteresis. Simulation supplies root movement. Remove clip root drift. Lock planted feet in world coordinates during stance, solve two-bone IK to the correct deck, limit pelvis correction and release on steps. Match seat, steering wheel, weapon, umbrella, leash and door grip sockets. Use gaze/blinks and authored phoneme cues if present, with subtle jaw motion only while speaking. No invented dialogue timing.

Close faces use calibrated melanin/tint, soft diffuse wrap or masked shallow diffusion, rough specular lips, cornea catchlight and eyelid occlusion. Cloth uses weave normal and grazing sheen. Hair uses directional card tangents, alpha coverage mips and stable scalp underlayer. High retains face and hand articulation, Medium merges accessories and simplifies finger bones, Low preserves posture and outfit blocks. Schedule hero at display rate, background poses at 30/15 Hz with interpolation, retain prior palette for velocity. Dogs use paw contact and spine motion, birds use phased flaps and banking. Reject sliding planted feet >3 cm, floating collars, elbow flips, missing remote weapons, double avatars at entry and visible pose jumps after culling.

| Median and street | Signals | Interior |
|---|---|---|
| ![Boulevard](screenshots/showcase-boulevard.jpg) | ![Lights](screenshots/showcase-signals.jpg) | ![GTC](screenshots/showcase-gtc.jpg) |

**Vegetation (G/A).** Replace abrupt faceted crowns with species-specific branch templates and layered leaf clusters. Use trunk and branches at Ultra, branch cards at High, coverage-matched volume clumps at Medium and depth impostors at Low. Preserve projected area and mean transmission in both overhead and side references. Use stable blue-noise root ordering from site seed. Respect `grass.build_chunk` road buffers, flowers, median beds, paved areas, footprints and kind-255 scrub. Generate blade arcs near the camera, blend to normal/coverage ground patches and overhead flower rosettes at distance. Drive grass, crown and leaf tip from the same wind evaluated at current and previous time with anchored roots and damped trunk. Add local bending from footsteps and tires as a decaying field. Reuse trunk ID for fall and remove the static shadow in the same frame. Track alpha overdraw, shadow updates and silhouette area. Reject sparse crown flashes and flowers on asphalt.

**Infrastructure (G/L).** Separate material 3 into named supports, gantry, bus shelter, glass, sign, backing, cables, cabinets and deck. Use true thickness, small bevels or baked edge normals, retroreflective sign faces and geometry-aligned luminous signal lenses tied to lane state. Keep thin cables as analytic screen-width ribbons with coverage attenuation below one pixel. Batch posters and `billboards` art by aspect and texture array, pad mips, retain lettering, frame and orientation. Resolve the current ad and phase across mirrors. Deduplicate poles with owner ID. A felled ad loses its static parent and shadow, retains its face until gameplay expiry. Validate both directions, deck height, distance legibility and unlit rear face. Keep kiosks, shops and GTC as separate zones with doorway visibility portals, interior light probes and stairs. Traverse portals with clipped frusta, fall back to drawing connected rooms when the camera intersects the portal. Keep outdoor sky visible only through actual openings.

**Action (A/L).** [Weapon reference](screenshots/weapons.jpg). Consume existing `fx.py` and projectile events into fixed-capacity pools indexed by tick and seed. Store initial transform, velocities, drag, lifetime, color ramp, atlas and owner. Analytic ballistic interpolation for sparks, fixed substeps for colliding debris. Spawn a brief local light and emissive muzzle at the same socket, tracers from simulation segments and impacts on the correct material. Fire uses rising emissive flipbooks with temperature decay, smoke premultiplied absorption, depth-softened intersections and coarse back-to-front bins. Render dense smoke at half size with conservative depth and bilateral upsampling. Use bounded distortion only behind the front surface. Keep blast core, hit feedback, emergency flash and visible hazards before optional embers. Project scorch, footprints and skids onto receiver triangles and retire by area budget. Pause and replay without duplicate flashes. Inspect explosion behind a wall and through a mirror. Measure blended pixels and dropped optional particles.

## 10. Cameras and display

| Top | Third person | Driver | Flight |
|---|---|---|---|
| ![Top](rendering/top.png) | ![Chase](rendering/chase.png) | ![Cabin](rendering/cockpit.png) | ![Air](rendering/flight.png) |

| View | Existing risk and implementation | Motion gate |
|---|---|---|
| Top | Labels obscure junctions. Preserve exact orthographic scale, pointer mapping, map rotation and aiming. Derive error from output pixels per metre. Prioritize roofs, crossings and median flowers, use analytic paint, short contact and minimal lens effects. | Slow diagonal pan across one-pixel lines, zoom over crossings and verify click-to-world within 0.5 px. |
| Third person | Backlit hair, car coat and foreground occluders fill much of frame. Keep actual vehicle-length and walking camera collision. Use near cascade, contact, filtered highlights and portal-aware cutaway for blockers only under existing gameplay rules. | Reverse into a wall, walk under trees, enter a bus, chase through underpass and recover from camera collision without temporal ghosts. |
| Cockpit | Road needs clarity and mirror motion. Exclude own external body only where cabin hides it. Preserve windshield cutout, grime, pillars and separate mirror histories. Keep DoF off. | Honk while looking left in rain. Verify oncoming side, center rear, signal state, analog needles, GPS and sweep at 16:9 and ultrawide. |
| Helicopter | Haze and streaming hide skyline. Bias residency toward horizon, stepped roofs, bridge spans and river. Use projected-size traffic, anisotropic street coverage, reduced contact, volumetric depth and rotor filtering. | Orbit, climb, yaw 180° and descend to Vangel. Require stable landmarks, no repeated blocks and continuous river. |

**Cockpit layering (M/P).** `cockpit.py` has a 416×110 rear target and 1/8 s cadence. Preserve `cockpit_art.py` vehicle-number mapping, six panels, bikes, bar ends, pilot views, BTR and digital cluster. Start center at 640×176 and active side 384×256, 30 Hz active/15 Hz background, increase with closing speed within budget. Reflect eye and axes in the physical plane, reverse front face, clip behind mirror, flip exactly once, exclude cabin and recursion. Late-update UV by rotational reprojection only within valid overscan. Redraw on translation or disocclusion. Share light lists by inputs but cull per view. Use same exposure and fog. Composite mirror behind frame and side-window mask, exterior through wet glass, dashboard, wheel, skinned hands, stalks and emissive instruments at output size. Preserve bike exceptions. Verify left/right with asymmetric text and approaching traffic. Upgrade to modeled cabin only for assets with surveyed geometry.

~~~text
HDR world → temporal → optics → grade → clean photo
                                   └→ glass / mirrors / authored cabin
                                         → instruments / GPS → HUD → menus
~~~

**Interface (P).** [Menu reference](screenshots/select.jpg). Use native pixel space after a single logical-to-physical viewport transform. Convert sRGB art to display-linear and premultiply once. Scissor map tiles and glyph runs; batch by atlas and layer. Retain DejaVu Cyrillic coverage, test Ѓ Ќ Ѕ Љ Њ Џ and long Macedonian labels. Use hinted grayscale small UI text, distance fields for scalable signs and larger type. Reserve corners for health, fuel and map. Project markers with unjittered view, depth-test only world labels, order by mission priority and collision-pack rectangles inside safe area. Suppress duplicate distant street names. Move welcome text out of road sightline. Minimap and loading map use separate persistent targets keyed by world/style, redraw geometry on dirty changes, rotate only symbols meant to rotate. Test black minimap after rain transition with FBO/state trace. Keep chat, lobby, mission portraits, radio, loading, paused menus and scoreboard out of world exposure. Selfie taps graded world before private overlays and applies its own framing once.

## 11. Reconstruction and color

| Existing focus | Focus disabled | Night with streaks |
|---|---|---|
| ![Focus](rendering/flight.png) | ![Sharp](rendering/sharp.png) | ![Storm](rendering/v2/v2heli4.png) |

`present._hdr_target` can store half floats but V1 also decodes after earlier blending. FXAA cannot restore lost subpixel coverage. Compare native no-AA, FXAA, explicit 4× offscreen MSAA reference, native temporal AA and temporal upscale with independent labels. Use [UE disocclusion views](https://dev.epicgames.com/documentation/unreal-engine/temporal-super-resolution-in-unreal-engine) and [FSR2 input definitions](https://gpuopen.com/manuals/fidelityfx_sdk/techniques/super-resolution-temporal/) as validation references. A vendor SDK requires a supported backend, explicit synchronization and measured copy cost. Do not advertise DLSS or FSR from the GPU name.

~~~text
j = centered Halton(2,3) / internalSize             # UV, 8–16 phases initially
velocity = previousUnjitteredUV − currentUnjitteredUV
for output center u:
    current = reconstruct(currentHDR, u + j)
    v, predictedOldZ = closestSurfaceMotion(u+j)
    h = u + v                                      # unjittered output history
    reject if cut, outside, invalid pose or abs(oldZ(h)−predictedOldZ)>tolerance
    old = history(h) * preExposureNow / preExposureOld
    bounds = intersect(neighborhoodMinMax, mean ± gamma*stddev) in YCoCg
    clipped = clipSegmentToBox(current, old, bounds)
    weight = valid * min(.94, age/(age+1)) * (1−reactive) * confidence
    output = mix(current, clipped, weight)
~~~

Projection convention above shifts geometry by +j. Store previous clip depth or reconstruct from previous pose, use absolute+relative tolerance initially 2 cm + 1% depth with slope guard. Dilate velocity from nearest of 3×3 taps, rotate sky by direction only. Include previous bone, wheel, morph, wind and origin. Build reactive mask for animated lights, rain, water, alpha, FX and LOD changes. Reset on projection/camera/teleport, clock jump, invalid resize and new owner. Reweight small scale changes using actual pixel footprints. Use edge-aware current reconstruction on rejected pixels, no black history. Test zero drift for stationary jitter and a known 10 px moving sign. Limit oversharpening by local contrast. Compare against an offline 8× jittered static reference and independent per-frame motion references. Count ghosts on newly exposed surfaces and track edge position through a slow pan.

Meter log luminance of the scene excluding UI, flash and sky outliers via mip reductions or a 64-bin histogram. Trim top/bottom 5%, target middle gray .18, constrain EV by calibrated day/night ranges. Smooth EV with 1−exp(−dt/τ), start 0.5 s bright and 1.5 s dark adaptation. Lock metering across comparison frames. Apply pre-exposure once for storage, undo before physical diagnostics. Soft-knee bloom from half/quarter/eighth HDR mips with normalized energy. DoF uses signed circle of confusion proportional to (z−focus)/z with separate near dilation and far gather. Keep driving sightlines sharp. Optional velocity blur excludes UI and cuts. Preserve Prism and pursuit effects in their own controlled stage. Tone-map with a monotonic luminance shoulder and gamut compression, calibrate neutral ramp and red/green/yellow traffic signals before a restrained creative LUT. Verify no change in neutral gray hue, no double gamma, no clipped broad light pools and byte parity between clean capture and pre-UI display.

## 12. Performance contract for the 35 W laptop

**Measured historical baseline, game V1.** The [audit](RENDERING_AUDIT.md#four-camera-4k-baseline) rendered 3840×2160 internally into a smaller desktop path. Top, chase, cockpit and flight median/p95 ms were 10.77/22.24, 17.25/42.66, 17.95/27.66 and 19.57/67.35 respectively. One 548.76 ms chase frame included 530.8 ms simulation. Do not extrapolate a GPU speedup from frame averages. On this survey nvidia-smi displayed 8188 MiB total, 3966 MiB occupied and a 40 W cap. Neither these captures nor the audit certify 35 W. A verified 35 W profile, thermal equilibrium and a physical 4K swap path are independent release requirements.

**Calculated.** 16.667 ms and 0.583 J GPU energy per frame at sustained 35 W/60 Hz. 497.66 million output pixels/s. One RGBA16F surface costs 63.28 MiB and one read plus write 7.96 GB/s at 60. A 20 B/pixel color, normal, velocity and depth write costs 9.95 GB/s before overdraw. Reading 8 B color, 4 B velocity, 4 B depth and 8 B history then writing 8 B color and 4 B depth adds 17.92 GB/s at native with ideal single fetches. Logical bytes ignore cache reuse, blending, compression and taps. Set a provisional 100 GB/s logical frame traffic goal (1.67 GB/frame), reserving 30 for geometry/materials, 18 for depth/light, 18 for layers/FX, 26 for resolve/display and 8 for uploads/other. Replace with measured pass counters and sustained copy/texture microbenchmarks at target power. No claim about physical bus utilization follows from this estimate.

**Proposed GPU ceilings in ms**, inclusive of the features tagged throughout. CPU overlaps GPU. Never sum their whole timelines.

| Group | Top | Third person | Cockpit | Flight |
|---|---:|---:|---:|---:|
| G visibility, depth, base materials and skinning | 4.0 | 4.4 | 4.1 | 5.3 |
| L direct and shadows | 2.2 | 2.6 | 2.3 | 1.8 |
| I indirect, AO and specular correction | 1.3 | 2.0 | 1.5 | 1.1 |
| A atmosphere, foliage, glass, water and FX | 1.8 | 1.8 | 1.6 | 2.5 |
| M secondary views, probe updates | .5 | .6 | 1.8 | .9 |
| P reconstruction, optics, UI, swap work | 2.5 | 2.6 | 2.7 | 2.4 |
| Total | 12.3 | 14.0 | 14.0 | 14.0 |

~~~text
60 Hz   0        4        8       12       16.67 ms
CPU N   [  sim   ][extract][submit/UI]   reserve
GPU N−1 [   G    ][  L I   ][ A M ][ P ] reserve
~~~

| CPU critical path target ms | Top | Third person | Cockpit | Flight |
|---|---:|---:|---:|---:|
| Sim, AI synchronization, network | 4 | 4 | 4 | 4 |
| Extraction, poses, cull and light bins | 1.2 | 1.6 | 1.6 | 2 |
| Upload and queue commit | .8 | .9 | .9 | 1 |
| Submission including mirrors | 2 | 3 | 3.2 | 3 |
| UI and audio | 1.5 | 1.5 | 1.8 | 1.5 |
| Total | 9.5 | 11 | 11.5 | 11.5 |

**GPU residency target**, 5632 MiB maximum application allocation when headroom permits. 1280 geometry, 1664 material mips, 512 pinned district/terrain, 384 probes/shadows, 960 frame targets/history, 256 dynamic actors, 192 UI/cabin, 128 staging and 256 allocator reserve. Track actual resident and committed bytes by pool and system budget. At observed occupancy even this cap is too high. Use min(cap, current app usage + available local budget − 768 MiB safety). Reduce streamed mips and high tiers before page faults. If roots, hero, output and minimum targets cannot fit, report unsupported quality. Example target check at 4K: two HDR colors, two HDR histories, two 4 B history depths, D24 padded to 4, N, V and R8 require 53 B/pixel or 419.2 MiB. Add pyramid levels, AO, SSR, bloom, auxiliary diffuse and specular, mirrors and temporary resize peak separately. A 4× multisampled 20 B set alone costs 633 MiB.

**Scaling order.** Try native 4K first, benchmark fixed 3200×1800 (69.4% pixels), 2880×1620 (56.25%), 2560×1440 (44.4%) with 4K temporal output. Keep HUD and instruments native. Use p90 delayed GPU cost over 30 frames, reduce one step after sustained >14.5 ms, increase after 180 frames below 12.5 ms. Change only at frame boundaries, log dwell and real internal size. Avoid scaling on CPU stalls. First freeze unimportant probe faces, trim offscreen shadows and reflection steps, reduce cloud updates and blade density. Protect gameplay emitters, silhouettes, road coverage and typography. Never quietly reduce population or count interpolated frames. If mandatory work misses, report best validated mode.

## 13. Implementation checklist and release proof

Each milestone ends in a runnable fixture, paired images, a timing ledger and a reversible switch. Sequence numbers are dependencies unless a narrower prerequisite is stated. Keep V1 selectable until the final gate.

- [ ] **0 Baseline.** Freeze source, asset digests, world, settings and camera tracks. Instrument end-of-frame capture separately from timing. Save power, adapter and framebuffer dimensions.
- [ ] **1 Device.** Implement viewer, resource ownership, shader loader, transfer tests and failure recovery. Pass A.
- [ ] **2 Cooker.** Import Vangel and one generated neighbor. Prove placement, feature lookup, simplification and parent coverage. Pass B. Expand to the full catalog only after those checks.
- [ ] **3 Scene.** Add immutable replay, arenas, frustum, instancing and bounded streaming. Pass C on an empty-cache flight. Enable GPU culling only after oracle parity.
- [ ] **4 Light.** Calibrate gray card, sky and direct materials. Add cascades, artificial lights, windows, probes, AO and reflections in that order. Pass D.
- [ ] **5 Environment.** Add deck receivers, terrain, river, shelter, trees, grass, air and storms. Run the entire road suite before accepting altered road output.
- [ ] **6 Motion.** Add articulated vehicles, characters, animals, props, destruction, FX and interior zones. Compare event counts, camera collision, actor transforms, shot visibility and network state with V1.
- [ ] **7 Resolve.** Verify motion on every moving class before accumulating history. Add grade, photo tap, mirrors, cabin and UI. Validate native and reconstructed modes separately.
- [ ] **8 Integration.** Select at startup, retain one context and existing updater. Extract at frame boundary. Only one renderer owns presentation. Keep a separate baseline process. Cycle all cameras, menus, pause, resize and reconnect.
- [ ] **9 Acceptance.** Run the matrix below, capture regressions, resolve each gate and publish per-mode limits before changing default.

**Harness.** Proposed `tools/v2/compare.py` pairs by scenario, camera, tick, pose hash, resolution, settings and content hash. Emit CSV/JSONL with frame, tick, adapter, CPU spans, GPU queries, present interval, dropped or repeated frame, triangles, commands, light counts, cull reason, resident bytes, upload latency, cache age, active actors, weather, EV and history validity. Use asynchronous timer queries read several frames later and fences for at most two frames in flight. Separate benchmark runs from image readback, forced flushes and debugger captures. Treat unavailable samples as missing. Check p50/95/99, worst frame, per-run mean FPS = frames/elapsed, time over budget and consecutive misses. Record time-aligned power, clocks, temperature and throttling. Integrate watts over timestamp intervals. Verify pacing with synchronized presentation separately.

**Visual matrix.** Four cameras × five survey conditions × cold/warm × native/reconstructed × three repeats = 240 runs per renderer when both modes exist. Add walking, free-look, rapid clock changes, tunnel, GTC, river, dense traffic, pursuit, destruction and remote passenger. Capture fixed and moving 10 s clips plus 120 s steady loops after 60 s warm-up and a 20-minute soak. Log actual populations. Repeat with audio and packaged launch. No capability substitution in a matched comparison. Existing `tools/test_ultrabld.py`, `test_building_lod.py`, `test_character_lod.py`, `test_tree_lod.py`, `test_cockpit_art.py`, `test_cockpit_arms.py`, `test_street_detail.py` and `test_sessions.py` guard inherited behavior. Add V2-specific oracle tests. They cannot certify each other.

**Inspector views.** Freeze tick and jitter, scrub one frame, lock sun and exposure, select owner, solo material, draw UV and mip heat, cluster/parent, wire, overdraw, depth by deck, shadow cascade age, light overflow, diffuse/specular split, reflection path, air transmission, history age and disocclusion. Annotate first differing pixel and save both camera records. For static masks measure intersection over union, boundary distance and integrated emission. For motion warp previous owner with ground-truth flow, exclude true disocclusions, plot residual versus camera speed. Use false-color differences and human review at output size. Require ≥.99 silhouette IoU on large approved building masks, ≤1 px p95 boundary error at switches, <5% emission change, no missing owner frames, no wrong signal colors and ≤2-frame visible trails after disocclusion. Review thin rails separately. These are proposed limits.

**Release gate.** At confirmed 35 W and physical 3840×2160 require each supported camera and weather combination ≥60 rendered FPS, p95 ≤16.67 ms, p99 ≤20 ms. Investigate every >33.3 ms interval, publish cold and transition failures separately. Reject memory growth after revisits, corrupted saves, simulation divergence, stale multiplayer visuals, broken UI or lost accessibility controls. State every unsupported path. Keep V1 available as a fallback.

## 14. Build record

**Initial integration through a55113f1.** See §§14.2–14.3 for subsequent changes. The default V2 game path is a partial integration. To make the changes visible with real actors, traffic and weather before the standalone city renderer is complete, the game path uses V1 scene inputs and submission. It cannot yet replace all V1 drawing modules. No production parity or 35 W claim follows from these images.

| V1 night rain | V2 game night rain |
|---|---|
| ![V1 street](rendering/v2/v2chase4.png) | ![V2 street](rendering/v2/finalchase4.png) |
| V1 flight rain | V2 game flight rain |
| ![V1 flight](rendering/v2/v2heli3.png) | ![V2 flight](rendering/v2/newheli3.png) |

These are separate in-game captures using the survey recipe. The V2 flight shot predates the circular map winding fix and banner layout change. The street shot verifies both. In V2, roof detail is more visible through the storm. The remaining bright pavement and simplified silhouettes are visible too. The V1 files with prefix `v2chase` and `v2heli` are the original survey names from design work.

| Independent V2 viewer | Feature-ID diagnostic |
|---|---|
| ![Vangel viewer](rendering/v2/ultra-0.png) | ![IDs](rendering/v2/ultra-5.png) |

### Run from the repository root

~~~powershell
$py = Get-Content .runtime/python.txt
& $py tools/test_renderer_v2.py
& $py tools/v2/cook.py --site "osm_1001530936*"
& $py tools/v2/viewer.py --tier ultra --capture
& $py tools/v2/compare.py
& $py tools/v2/compare.py --hour 23 --weather rain
$env:SK242_RENDERER = "v2"
& $py tools/perf.py --survey --background --view chase --size 1280x720 --frames 408 --warm 120 --tag street
Remove-Item Env:SK242_RENDERER
~~~

`runV2.bat` sets the switch only for the launch. The viewer takes arrows for orbit, N for night, R for wetness and D for diagnostics. With --capture it saves day, wet night, roof, base color, normals, opening hash and distance under output/v2. It currently inspects one local asset. The second intersection fixture, wet street in the independent viewer and city fly-through remain open. No GLB is bundled with the report.

| Source | Implemented behavior | Boundary |
|---|---|---|
| `renderer_v2/pages.py`, `tools/v2/cook.py` | Validated GLB arrays, per-primitive material split, original UV, normal and feature retention, independent grid reductions and stamped visual corner lookups. Local NPZ schema 1. | Trial clustering may lose seams or small geometry. No full QEM, certified visual error or block compilation. Vangel counts were 61,198 / 52,590 / 29,738 / 20,578. |
| `renderer_v2/device.py`, `tools/v2/viewer.py` | Direct indexed u16 batches, ≤21,845 triangles each. Raylib needs a non-null index pointer after upload. Preserving it fixed the missing second triangle of each pane in the first experiment. | Local model space. Simplified sky and direct light. No district shadows or interior reference. |
| `bake.Streamer._mesh_data` | Optional `SK242_BUILDING_TIER=high`, `medium` or `low` for cooked installed buildings. Missing corner data retains Ultra. Collision, placement, stairs and capture spans keep their original geometry. | Default Ultra. Visual ceiling only. No automatic projected-error switching in the live streamer. Cook a directory glob with --site before testing. |
| `gl3d.py` and `renderer_v2/shaders` | Near facade emission at the visible surface, GGX facade and car response, tree backlight, air transmission, wet Fresnel, reduced false wet colors. | Game albedo still arrives through baked bytes. Generated pane mask remains approximate. Probe GI, local scene reflections, complete linear HDR and shadow cascades remain open. |
| `selfie.py`, `weather.py`, `night.py`, `buildinglod.py` | Advected sky noise, clip-space streak length limit, reduced glow, attenuated far windows. | The original far atlas and city tint remain. Cloud volume, full shelter, dynamic light clusters and shared exact window occupancy across distances are pending. |
| `renderer_v2/resolve.py`, `present.py`, `main.py`, `render.py` | Actual current and previous GL transforms, two floating-point history targets, depth rejection, neighborhood clamp, local depth contact estimate, display curve and overlay separation. | Same-resolution camera reprojection. No jittered temporal super resolution, actor motion buffers, HDR display calibration or dynamic resolution. |
| `cockpit.py`, `hud.py` | Larger rear and side targets, 50 ms update eligibility, smaller high banner. Circular map winding corrected for both paths. | Existing art, animations and UI system. No wholesale menu, character, FX or interior replacement. |

`tools/v2/compare.py` alternates process order by view. The clear default and rainy 23:00 batches each exercise four camera choices. Read the underlying `logs/perf_compare_*.json` traces for complete timings. Force the cockpit using `SK242_TEST_COCKPIT=front` with chase. `tools/perf.py --survey` is only for visual evidence. Exclude its screenshot stalls. Compare one matching local settings profile and inspect error maps before accepting a run.

### 14.1 Local comparison

Each cell gives mean / 95th percentile in milliseconds per frame. Lower is better. One measured run per configuration, 120 warm-up frames then 180 recorded. Internal 3840 × 2160, windowed 1920 × 1140 presentation, background mode. The clear overhead pair was repeated after a clock interruption. The table uses the replacement pair.

| Camera | 13:00 clear V1 | 13:00 clear V2 | 23:00 rain V1 | 23:00 rain V2 |
|---|---:|---:|---:|---:|
| Overhead | 9.86 / 12.64 | 12.23 / 13.33 | 24.41 / 25.72 | 22.90 / 25.21 |
| Chase | 13.39 / 19.98 | 14.44 / 22.31 | 28.87 / 46.83 | 29.67 / 46.02 |
| Cockpit | 14.11 / 21.93 | 16.57 / 24.69 | 27.65 / 43.87 | 27.90 / 44.78 |
| Flight | 16.51 / 26.95 | 17.74 / 30.65 | 37.96 / 74.48 | 38.18 / 72.83 |

Only clear overhead met 16.67 ms at p95 in either build. A 398.4 ms V2 overhead hitch included 386.9 ms in transit simulation. Keep that event in the end-to-end measurement. Use GPU timestamps before attributing the difference to shading. The desktop had other activity during testing, including report preparation. Small differences require repeated matched trials. Neither sustained 35 W nor physical 4K output has been verified. The V2 default is a subsequent rollout decision. The performance gate remains open.

Reproduce with `tools/v2/compare.py --frames 180 --warm 120` and repeat with `--weather rain --hour 23`. Save each run directory before reusing a tag. Use `--repeat 3` for a new comparison with alternating order.

### 14.2 City lighting and streaming

This section records the integration at `fb0dd174`. See §14.3 for later changes. V2 remains the startup default. Дебаг → Рендерер changes the next launch. Native resolution remains the default. Временска реконструкција (V2) under Графика renders each world dimension at two thirds of output resolution. The HUD stays at output resolution. On an 8-bit fallback target the game skips temporal processing and jitter.

**Frame order.** During loading, `irradiance.py` traces eight horizon directions through terrain and footprints at 2, 12 and 36 m. `farview.py` builds permanent footprint batches and merged distant tiles. At runtime, `shadows.py` fits three light-space projections to 48, 195 and 660 m radii, extending the last to 1,750 m in flight. Three 2048² tiles and four 1024² lamp tiles share a 4096² depth atlas. Lamp projections refresh one at a time. Disabling maps retains direct illumination. The fine maps use streamed static casters. Contact rays and actor footprints supplement these maps.

`reflections.py` stages six world-space faces before publishing a probe. Surface rays sample the preceding completed RGB and depth image, then fall back to footprint geometry and sky. Camera cuts invalidate screen history. Offscreen moving actors are absent from the probe. `air.glsl` integrates height-dependent extinction with weather and sun angle. `indirect.frag` computes short-range occlusion, bounce and contact at half resolution. `motion.py` tracks rigid car and pedestrian transforms. Changed poses invalidate history. `resolve.py` combines the field with depth and clamped history before the interface is drawn.

**Building cost.** The first upload selects a separate tier for each installed addition with available bounds. The old model stays visible during later replacements. See [building LOD](../technicalContext/building-lod.md) for thresholds. The 620 local GLBs cooked with nested grids of 0, 6, 18 and 54 cm produced 17,695,137 / 15,903,861 / 9,657,907 / 5,552,211 triangles respectively. No building gained triangles when reducing detail. These are aggregate offline counts. They do not measure visible work, frame time or geometric error.

**Verification.** Run `tools/test_renderer_choice.py`, `tools/test_renderer_v2.py`, `tools/test_v2_lighting.py` and `tools/test_v2_motion.py` with the managed Python interpreter. They exercise restart selection, mixed tiers, shader compilation, projected shadows, screen and probe reflections, cuts, pose changes and resize. Short gameplay runs covered both renderers, 8-bit fallback and reconstruction. Hitches remain during initial streaming.

**Open at `fb0dd174`.** Gameplay still uses the shared simulation and draw modules. Immutable replay, GPU-driven city submission, measured simplification error, full directional indirect transport, volumetric weather, deforming geometry velocities, complete dynamic shadow coverage and display calibration remain open. The section 13 acceptance gates, including the 35 W target, remain unverified.

### 14.3 GPU submission and weather

V2 remains the default. Дебаг → Рендерер saves V1 or V2 for restart. Дебаг → Приказ на V2 selects a session-only view of depth, reconstructed normals, motion, indirect lighting, atmosphere, depth rejection or shadow maps. Diagnostics isolate temporal history and suppress reflection capture. Use the floating-point path for these views.

**City.** On supported Windows GL drivers, `farview.py` selects distance rings and excludes streamed owners. `renderer_v2/submission.py` sends resident ranges to `submit.comp`. It tests expanded boxes against six planes, writes zero counts for rejected ranges, then issues a barrier and a multi-draw indirect call. The same arena supplies probe and outer sun views. `forest.py` keeps one instance per site. Child and parent ranges share offsets and draw 24 or 8 triangles per crown. This world supplied 3,421 footprint ranges and 447,914 tree instances. The CPU still schedules captures, streamed near materials and actor draws. `SK242_INDIRECT=0` forces fallback.

Set `SK242_RECORD_CITY=1` for a short run. After normal exit, `python tools/v2/replay.py` reads the geometry digest, immutable ranges and up to 512 batches in `output/v2/replay` and compares GPU commands to a CPU visibility oracle. This records city submissions only. Keep recording off for timing.

**Light and motion.** The 4096² atlas contains three 2048² directional tiles, four 768² lamps and four 512² forward beams. A Windows GL cache restores packed depth and hardware Z before redrawing moving meshes on the two inner directional maps and active lamps. Beams redraw directly. The third directional tile covers static city silhouettes. The cache costs about 112 MiB assuming four bytes each for color and depth. Actor materials sample the sky visibility field, sun temperature, local lamps and beam visibility. Attachments follow the current root using the last resident pose. The silhouette can lag a pose change by a frame. Actors without a resident model can miss a shadow. Unshadowed lights beyond the tile budget still contribute direct light.

`motion.py` borrows the previous position buffer for compatible poses. Characters compare identity, tier, vertex count and UV layout. Vehicles retain the replaced body until its last draw and check kind, color, count and UV layout. Birds and dogs compare species or coat and ordered box colors. Mesh destruction revokes that generation. Invalid pairs reject history. Near wheels, articulated parts, held weapons and umbrellas carry their own transforms. The 8-bit path keeps caster transforms without writing motion. Distant instanced wheels, some tinted parts and effects lack independent velocity.

**Atmosphere.** `clouds.glsl` integrates ten strata through the 490–760 m cloud deck. Surface shadows share the advected density field. `volume.frag` integrates sixteen nonuniform steps over the first 195 m or to scene depth. It samples the middle sun map, lamp and beam maps, then packs scattering and transmission beside the contact field at quarter resolution per axis. The resolve combines them with the analytic air term. Sheltered and orthographic cameras skip this volume.

**Streaming.** The near ring leads motion by up to one chunk. Workers build terrain arrays, quay pixels and tree geometry. Grass reads use a pixel pack buffer and a polled fence on Windows. The streamer rejects results for replaced entries. Long captures yield between faces. For large prepared materials, tree parts and tier replacements on Windows the render thread checks its deadline between 512 KiB writes. It publishes only complete models. Buffer allocation, small uploads, texture mip generation and individual GL calls can still exceed the budget.

**Geometry.** `tools/v2/cook.py --bounds` checks displacement and protects collapsed faces. [Tier policy and cache](../technicalContext/building-lod.md) describe the selection rules. All 620 installed GLBs were checked again through runtime corner lookup. Every effective sequence was nonincreasing.

| Tier | Grid spacing | Conservative surface bound | Catalog triangles |
| --- | ---: | ---: | ---: |
| Ultra | Original | 0 m | 17,695,137 |
| High | 6 cm | 0.12 m | 16,958,352 |
| Medium | 18 cm | 0.36 m | 14,260,654 |
| Low | 54 cm | 1.08 m | 7,958,821 |

The new tiers retain more geometry than `fb0dd174` to protect long, thin features. These bounds describe surface positions. They do not bound silhouette, color or UV error in pixels.

**Reproduction and results.** Run the `14.2 GPU tests plus `tools/test_v2_submission.py`. The latter checks indirect command bytes and pixels, instance offsets, cancelled and resumed uploads and fenced grass readback. The flight replay checked 82,151 ranges across 512 recorded batches. All GPU commands matched the CPU oracle, with 24,893 visible. The lighting fixture detected a moving caster in both inner directional tiles (including 92 m), a lamp and a beam, and observed all four signals clear on removal.

`python tools/perf.py --mode car --view heli --hour 14 --stream-flight --size 1600x900 --frames 560 --warm 55 --windowed --background --tag flight -- --weather rain` exercises a 600 m outbound leg and return. The final local run on the RTX 4070 Laptop had 505 measured frames, no game or stream errors, and these elapsed times. The worst frame in the opening warmup reached 733 ms.

| Span | Median | p95 | Worst |
| --- | ---: | ---: | ---: |
| Stream update | 0.51 ms | 4.32 ms | 13.22 ms |
| Far preparation | 1.27 ms | 4.08 ms | 20.35 ms |
| Shadow update | 1.85 ms | 9.19 ms | 31.58 ms |
| Entire frame | 21.76 ms | 42.63 ms | 391.62 ms |

The worst measured frame spent 362.72 ms in `Transit.update`. Earlier development runs reached 30 ms in streaming under load. Timing varies with worker contention, cache state and the driver. This run establishes neither a frame-time guarantee nor a V1 speedup. Short 8-bit, CPU-submission night walks completed on both paths without game or streaming errors.

**Open acceptance work.** Section 13 remains the release checklist. The shared scene still includes CPU submissions and mutable simulation reads. Whole-scene replay and parity, zone-labelled directional indirect transport, complete velocity and shadow coverage, calibrated display output, cold-cache pacing, visual review and the 35 W gate remain open.

### 14.4 Daylight, weather and scene replay

**Light reference.** Horizontal outdoor illuminance spans roughly 50,000–100,000 lux in clear daylight and 10,000–20,000 lux under overcast skies ([Light and chronobiology, table 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC3553574/)). Sunrise and sunset are around 600 lux and the civil twilight boundary around 3.4 lux ([IALA G1038, p. 7](https://www.iala.int/product/g1038/?download=true#page=7)). These are scene references. A shadow’s brightness also depends on how much sky it sees, nearby surfaces, weather and camera exposure. There is no single correct ambient multiplier for a clock hour.

`sunshadow.sky_fill` interpolates the following exposure-compressed gains using actual solar elevation on both sides of noon, before separate night tinting. The overcast branch lifts the diffuse fraction as direct light weakens. These are artistic game values pending gray-card and display calibration.

| Solar elevation | Clear | Full cover |
| --- | ---: | ---: |
| −6° and below | .25 | .23 |
| −.25° near sunrise and sunset | .31 | .33 |
| 6° | .36 | .51 |
| 20° | .40 | .68 |
| 55° and above | .43 | .76 |

`irradiance.py` samples eight horizon directions over terrain and building footprints at 2, 12 and 36 m. The 800² grid stores second-order sky coefficients, ground and filtered static lamp influence. Receivers reconstruct directional sky and approximate warm bounce alongside the existing screen-space pass. Static lamp influence can outlive a broken lamp. Interior portals and transport through coloured surfaces remain open.

**Local light.** The 4096² atlas reserves the fourth quadrant for 16 lamps and 16 beams, with larger tiles for the first four of each. Static packed and hardware depth are restored before redrawing moving casters. Stopped beams can reuse their background. The outer sun ring remains static. Near and middle rings include resident people and vehicles within their caster limits (110 and 150 m respectively). The previous resident animated pose can trail the current root by a frame. Unselected lights, transparent effects and unavailable meshes have incomplete coverage.

**Materials.** The procedural pane luminances (.24–.28) were at the old mask’s upper cutoff. The shared near and capture shader now includes that range and uses local contrast. The lite path uses building shading. The 128-bay fixture lit 83 evening and 16 overnight windows at each tested pane value, with no bright trim lit. Grass receives light at the roots. A card read back 40, 87 and 180 red under night ambient, lamp and beam respectively. The sky uses wind-driven 2D layers again. Fog and beam scattering remain volumetric. Wet film uses a view-angle term and a sun highlight. Puddles have a stronger reflection floor at night and a smaller daytime increase.

**Character normals.** Tier changes previously substituted face normals and the object lighting path relied on triangle derivatives. V2 keeps skinned normals through the model worker, adds welded normals for legacy meshes and umbrella panels and interpolates them in the shader. V1 and V2 use distinct startup model caches. `tools/test_character_lod.py` checked 44 pedestrian types and 24 heroes at all three tiers on each renderer. `tools/test_v2_materials.py` interleaves flat and smooth draws of eight actors at 800×450. One run measured 0.016384/0.016384, 0.021504/0.021504 and 0.029184/0.029696 ms median GPU time by ascending tier. This isolates draw cost. Extra vertex storage and upload time remain.

**Replay.** Use the managed Python interpreter and a local [apitrace 14.0](https://github.com/apitrace/apitrace/releases/tag/14.0) extraction on Windows. The trace contains resources and UI. Keep it private in `output/v2/scenes`. Use a fresh name per recording.

```powershell
$py = Get-Content .runtime/python.txt
& $py tools/v2/scene.py record evening2 --bin tmp/apitrace-14.0-win64/bin
& $py tools/v2/scene.py verify evening2 --bin tmp/apitrace-14.0-win64/bin
```

This records all OpenGL commands including UI and compares the final 15 gameplay swaps between two headless replays. All 15 matched in the local 960×540 rainy 22:00 foot chase recording. A separate 115-frame V1 night smoke test and both V2 runs reported zero game and streaming errors. The trace is fixed-camera. It cannot change the weather, compare two shaders on the same simulation snapshot or replace the city submission oracle. Use separate live runs for timings.

**Pacing.** Transit indexes every sixth eligible route sample at load and checks nine cells per search. `tools/test_transit_index.py` verifies the original strict radii and ordered candidate IDs across 606 queries including empty routes and negative coordinates. Large building capture materials yield between 512 KiB writes. Figures below are CPU spans in ms from 1600×900 windowed rain with 55 warm-up frames excluded. Each cell gives p95 / max.

| Run | Measured frames | Streaming | Transit | Whole frame |
| --- | ---: | ---: | ---: | ---: |
| 14:00 helicopter out and back | 505 | 3.77 / 9.40 | .28 / 1.83 | 39.29 / 74.28 |
| 22:00 chase | 185 | .77 / 2.79 | .27 / 1.63 | 35.97 / 57.14 |

The worst flight frame included 32.2 ms in actor rendering. Shadow work reached 24.86 ms on another frame. Including warm-up, worst frames reached 757.1 ms in flight and 1,198.8 ms in chase. Startup, cache misses and frame tails still need work. These runs miss the section 13 frame-time target even at reduced resolution. Mutable scene inputs, remaining CPU submissions, complete deformation and material coverage, display calibration, visual acceptance and sustained 35 W validation remain open.

### 14.5 Light placement, wet surfaces and exposure

The graphics menu’s `HDR осветлување (V2)` is an optional exposure simulation, initially off. `exposure.frag` takes a centre-weighted 32×18 sample of resolved colour. Two 1×1 GPU buffers retain exposure between frames without CPU readback. The light and dark adaptation rates are 1.35 and 0.65 per second. The display curve and bloom use the result before HUD composition. Diagnostic views and the 8-bit path bypass metering. This produces SDR output. `tools/perf.py --hdr-adapt` enables it for a run without saving preferences.

`sunshadow.sky_palette` interpolates blue, violet, rose and amber by solar elevation. Sky and haze share this palette. The existing four cloud taps follow the moon at night. The flare test traverses building cells along the camera and on-foot head rays. The shadow atlas handles raised walkways when active, with the old planar player projection reserved for fallback. The lamp bulb, local light and grid use the lens at 6.5 m above terrain or deck. Player headlight sources follow the sprung body matrix and split left and right. Their beam masks and fog follow pitch. Reach samples are collected one frame earlier.

All 620 installed GLBs inspected had vertex colours and UVs with no embedded images. Live Ultra paint now uses the compiler’s 0.88 reference and world-space plaster or roof detail. Windows retain tint and ID-based emission. Rough wet surfaces use directional probe lookups. Puddles retain per-frame screen tracing with filtered colour. The fallback cube starts refreshing after 1.6 m of movement or a lighting change. One face is rendered per frame and completed probes blend over six frames. It contains static city geometry. Offscreen moving objects and sudden camera cuts can still expose reflection approximations.

The GPU fixture checks a wet wall, both reflection paths, the probe transition and shadow reception 18 cm above ground. A bright-to-dark test measured exposure gain falling from 1.00 to 0.81 and recovering through 0.84, 0.87 and 0.90. `tools/test_v2_sources.py` checks bridge and street bulbs, both sprung lenses, solar interpolation and occlusion by a thin wall.

Local HDR smoke runs at 1600×900 reported zero game and streaming errors. After 55 warm-up frames, the 07:00 clear walk measured 19.63 ms median and 26.78 ms p95 over 77 frames. The 22:00 rainy chase measured 26.61 ms median and 36.65 ms p95 over 115 frames. The latter peaked at 110.08 ms. An earlier traced night run reached 640.16 ms with 593.1 ms in bus simulation. Warm-up still had multi-second stalls. These are short, different scenarios without a controlled HDR cost comparison.

### Facade detail, twilight and 1080p chase timing

Ultra opening coordinates supply a site seed and a window ID. The nearby shader separates glazing and aluminium from painted surfaces. Clay-colored walls use brick and other walls use plaster, with detail fading over 12–74 m. The V2 ground shader mixes earth and vegetation using the same edge weight for tint and relief. Run `tools/review_v2_surfaces.py` with the local Ultra assets to inspect four buildings at three distances and eight terrain fixtures in `output/surfaces/HD`. Distant captures keep their original paint and window data. `tools/test_v2_materials.py` compares an opaque Ultra wall with the Expanded pack enabled and disabled at 6 m and 110 m.

The sky and cloud shadows share a moving 625 m layer with differential noise drift. The solar palette spans 1.4 times the previous angular range with up to 1.5 times the chroma. V2 delays the progression to neutral daylight by up to 8.5° between 6° and 49° of true solar elevation. The extra sky glow reaches zero at 08:12 and returns at 17:48. The warm city tint tapers to zero at 09:02 and resumes at 16:58. The solar shadow map uses a separate 0–8° strength ramp and retains the 7° projection floor. The sky, ambient tint and directional flare run independently of optional adaptive exposure. Clear air without local light sources uses eight integration samples. Fog, rain and local light shafts retain sixteen.

Short 16:00 clear chase runs on an RTX 4070 Laptop with adaptive HDR, DOF, AA 2, traffic 2 and pedestrians 3 measured 215 frames each after 55 warm-up frames. Native 1920×1080 averaged 47.8 FPS with 19.11 ms median and 31.36 ms p95. Reconstructed 1920×1080 averaged 44.5 FPS with 20.16 ms median and 37.60 ms p95. Both reported zero game and streaming errors. The 16.67 ms target remains open. Simulation spikes and actor submission time persist, and warm-up still includes stalls over one second. These short sequential runs cannot isolate the cost of reconstruction.
