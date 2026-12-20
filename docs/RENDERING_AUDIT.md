# Skopje 242 graphics audit and renderer rebuild plan

Investigated on 20 December 2026 against main `29acaf37`, game 7.55. This is a design proposal. No runtime change or world rebuild was made.

**Target** — AAA visual quality at 4K60 on a 35 W RTX 4070 Laptop across overhead, third-person, cockpit and helicopter views. The tested build misses the frame pacing goal in all four tests. Start with the [visual comparisons](#visual-investigation), [Ultra mesh tiers](#ultra-as-the-city-master), [4K measurements](#four-camera-4k-baseline), [clean-sheet v2 design](#clean-sheet-v2-design), [camera budgets](#target-hardware-and-camera-specific-quality-plan) or [implementation sequence](#ordered-implementation-backlog).

## Decision

**Rebuild the way surfaces, light and image composition interact. Keep the game, city compiler, assets, simulation, cameras and streaming machinery running throughout.** Start on the existing OpenGL 3.3 shader path. A replacement engine would still have to solve how this game's particular data turns into pixels.

The strongest evidence is the journey of a wall. Its authored normal helps color it under a fixed sun before upload. Its color can then decide whether it is brick. The runtime reconstructs a normal from triangle positions, partly compensates for that original sun, adds relief and dynamic lighting, and later multiplies the image for time of day. Far windows compensate for that multiply in advance. A better wall model alone cannot make these operations agree.

The quickest visible wins are to verify edge coverage, diagnose broken-looking road paint, reduce competing light halos and give vehicles and people convincing contact with the street. The durable fix is to let geometry describe shape, materials describe surfaces and one lighting calculation describe the time of day.

**Proposed art direction** — a clear, slightly stylized Skopje. Keep recognizable silhouettes, local ads, vehicles, warm masonry, flower beds and colorful signs. At driving speed the eye should find the next crossing, the signal state and the vehicle ahead first. Cracks, mortar, leaves and flake should reward getting closer. At night preserve separation between unlit asphalt, the underside of a car and its shadow. Keep the colored lens visible inside its glow. Review this direction with actual gameplay before committing to it.

## Visual investigation

**Start with the same building in both city systems.** Both frames look down on Vangel Todorovski 5 from the same world pose. Look at the central roof, the wall facing the car and the whole group behind it. Click any image for the full frame. All photographs below are game framebuffer captures. Tests marked **probe** change rendering temporarily in the test process. None is a shipped fix. Diagrams describe proposals.

| Generated city · current fallback | Ultra · current GLB replacement |
|---|---|
| [![Generated city · current fallback](rendering/generated.png)](rendering/generated.png) | [![Ultra · current GLB replacement](rendering/ultra.png)](rendering/ultra.png) |

The fallback is a different building. The dark green roof, yellow bands, projecting gray slabs and surrounding towers become a cream roof, red and cream bays, balconies and a different skyline. The matching LOD record's upper Y goes from 23.59 to 30.82 metres in world coordinates. Swapping those representations at a distance would visibly change the neighborhood. **Build all four tiers from the Ultra source. Keep the existing generator for uncovered addresses and for comparisons.**

### What was tested

Additional runtime instrumentation used the normal game renderer at 1280×720. I held the camera pose, hid the UI for inspection, cycled the clock between 13 and 23 and forced weather to clear or to cloud 1, rain 0.85 and wetness 1. The city still streamed, vehicles moved and rotor and rain animation continued. Comparisons isolate major visual changes, not identical-pixel replays. The street survey re-aimed the chase camera across the junction. The flight run held the real helicopter view. The block cameras are inspection views with the target above street level. A separate pair uses the original chase direction. Do not infer a normal camera collision or rain distribution from a manually placed camera.

### 1. Recover Ultra glass and separate it from paint

| Current · panes read as flat gray panels | Probe · force response from window IDs |
|---|---|
| [![Current · panes read as flat gray panels](rendering/pane.png)](rendering/pane.png) | [![Probe · force response from window IDs](rendering/glass.png)](rendering/glass.png) |

**Confirmed path.** `ultrabld._bake_file` places ordinary Ultra U in 0.65–0.7496 and fixture U in 0.85–0.9496. Both are on the paint half of `gl3d`'s glaz texture, near 0.88. `BUILD_FS` computes glass from the sampled atlas brightness, fading it out completely above 0.30. An ordinary numbered pane on that paint swatch therefore gets no glazing response even if its vertex color is dark. The night shader deliberately samples the other half. This explains why adding a high-quality model can leave dull opaque-looking windows by day while the same windows light at night.

**Probe.** I forced a glass weight of 0.88 on upright numbered non-fixture openings in the shader. The panes immediately reflected the sky. Some became nearly white, especially storefronts. This is a useful failure. A constant high glass weight loses angle and room variation. The test branch also reduced glow, rain streaks and night window depth offset. Those changes do not account for the daytime facade-wide glass selection.

**Change → effect → check.** Import explicit surface class per primitive plus independent pane identity. Use the existing ID as a legacy hint and distinguish doors, painted panels and fixtures. Blend sky, local reflection and a darker interior with view angle and roughness. The red exterior should stay matte while reflected brightness changes smoothly as the car passes. Check a ground-floor storefront, an overhung balcony, a shaded side wall and a roof fixture in all four tiers.

### 2. Fix night windows at the surface

| Ultra night · very bright solid openings | Rejected probe · much smaller depth pull |
|---|---|
| [![Ultra night · very bright solid openings](rendering/lit.png)](rendering/lit.png) | [![Rejected probe · much smaller depth pull](rendering/bias.png)](rendering/bias.png) |

`lightmap.WIN_VS` moves emission forward by 0.0003 in normalized device depth. `render.py` separately pulls detail materials 17–19 with polygon offset. The two layers can disagree. For a perspective view with near 0.5 m and far 1,000 m, the window offset alone moves apparent depth at 50 m to about 49.26 m, at 100 m to 97.09 m and at 200 m to 188.68 m. These are calculated equivalents, not measured physical movement. That is enough to compete with sills and balconies. Both standard and sampleable depth attachments queried as 24 bits on this machine.

I reduced the window shift to 0.000002 in the combined probe. In the fixed facade rectangle x 410–769, y 160–469, pixels with mean RGB above 200 fell from 16,417 to zero. The room lights effectively disappeared. Do not ship that smaller constant. The precise split between overlapping mesh layers and depth state still needs a depth/owner trace. Draw the pane once with emission in its owning material, retain geometric occlusion, vary interior luminance and apply the same atmosphere to emission at every distance. Check that a balcony railing remains dark across a lit room and that the room survives a camera move.

| Generated geometry at the same fixed low pose | Generated night · glowing cracks and horizontal bands |
|---|---|
| [![Generated geometry at the same fixed low pose](rendering/inside.png)](rendering/inside.png) | [![Generated night · glowing cracks and horizontal bands](rendering/leak.png)](rendering/leak.png) |

The equivalent low camera is enclosed by another generated structure. These two frames are a useful material close-up, not a matched exterior comparison. Follow the glowing zigzag beside the center windows and the horizontal ledge. `gl3d.py` draws cracks and weathering into diffuse textures. `lightmap.WIN_FS` identifies non-Ultra glass by darkness and local contrast against mip 3. It cannot reliably distinguish a pane from wear. The occupancy cell also uses x+z, constant along some diagonal walls. Generate a second mask while drawing the actual window rectangles. Store facade-local bay and floor IDs before adding weathering. Cracks, mortar, roof trim and blank walls must never produce window emission. Compare the mask directly with the texture under every texture pack.

### 3. Fix the distant city before extending draw distance

| Helicopter · normal daylight and focus | Same pose · depth of field disabled |
|---|---|
| [![Helicopter · normal daylight and focus](rendering/flight.png)](rendering/flight.png) | [![Same pose · depth of field disabled](rendering/sharp.png)](rendering/sharp.png) |

**Look beyond the rotor.** The second image exposes roof edges, yet pale silhouettes and plain building masses remain. In the horizontal band x 150–1069, y 205–309 the standard deviation of per-pixel mean RGB was 21.2 with focus and 22.1 without. That small change rules out focus as a complete explanation for this frame. It is not a perceptual quality score.

| Clear night · dense near lights and dark outer blocks | Rainy night · bright streaks cover the city |
|---|---|
| [![Clear night · dense near lights and dark outer blocks](rendering/skyline.png)](rendering/skyline.png) | [![Rainy night · bright streaks cover the city](rendering/downpour.png)](rendering/downpour.png) |

**Why the skyline changes.** `farview._mesh` can extrude the original footprint, assign wall and roof colors by coordinate hash and repeat a generic bay every three metres. `ultrabld.apply` updates heights and near spans, but this fallback has no way to recover the authored wall from height alone. `buildinglod.Captures` instead uses five 64×64 faces, with border space leaving about 48 samples across the longest dimension. For the measured 63 m block that is roughly 1.31 m per texel at best along that dimension. Oblique balconies, setbacks, narrow panes and corner occlusion cannot be represented faithfully by one bounding box. The sprite threshold changes the carrier. Both carriers still intersect that box.

| Instrumented call site | At frame 145 | At frame 265 | How to interpret |
|---|---:|---:|---|
| Locked street survey | 7 of 54 returned true | 14 of 77 | Far items change with time and camera demand. |
| Locked flight | 5 of 212 returned true | 14 of 212 | Most requests did not draw a building capture in these early frames. |

These are `Captures.draw` return counts, **not** building counts, missing buildings or pixel coverage. False includes keys without records and groups still waiting. `farview.draw` can use the fallback if available. The capture scheduler deliberately spreads work over frames. Record false reasons, per-screen coverage and time-to-ready before changing its budget. Prebuild the distant parent from the same Ultra source, including actual roof outline, facade color and window coverage. Guarantee a ready parent before a child can disappear. Loading should add detail without changing the address.

### 4. Separate weather from visibility

| Clear day · circular clouds and dark facade | Rain · bright pools and conspicuous cloud bases |
|---|---|
| [![Clear day · circular clouds and dark facade](rendering/day.png)](rendering/day.png) | [![Rain · bright pools and conspicuous cloud bases](rendering/rain.png)](rendering/rain.png) |

| Flight in rain · distant contrast collapses | Night probe · lighter streaks still mask roofs |
|---|---|
| [![Flight in rain · distant contrast collapses](rendering/mist.png)](rendering/mist.png) | [![Night probe · lighter streaks still mask roofs](rendering/lightRain.png)](rendering/lightRain.png) |

The second pair illustrates different conditions. Compare the right image to the rainy night immediately above for the test. The daytime skyline band fell to 11.3 standard deviation in rain. `rainHaze` mixes ordinary air, optional smog and rain sequentially. At 500 m, height at or below 10 m, midday, rain 0.85, smog off, the air term retains about 41% of scene contrast and the capped rain mix retains 28% of that, roughly **12% combined** before display grading. Far windows are added after `farLight`, so they bypass part of that attenuation. The helicopter and other special shaders also need the same atmospheric contract.

`weather.draw_rain3d` selects a volume using eye-to-target distance and uses target Y minus one for its floor. Length increases with that distance, with a branch at 60 m. A long look vector can select overhead behavior even in a perspective inspection shot. `selfie.sky` draws cloud discs and connecting bases. Their outlines become conspicuous in overcast conditions.

**Change → effect → check.** Integrate air, rain and smog into one bounded transmittance model. Feed one cloud field to sky, ambient light, wet surfaces and shadows. Drive rain coverage by physical view type, eye position, movement and shelter, with a cap on projected streak length. Separate droplet opacity from wetness. Check the same road, river bend and roofline in every condition. In flight, rain should impart depth without creating a foreground curtain. At a covered entrance the rain outside should remain visible.

### 5. Separate halos, illumination and wet reflections

| Dry night · the red halo already covers the pavement | Rainy night · signal color overwhelms nearby surfaces |
|---|---|
| [![Dry night · the red halo already covers the pavement](rendering/night.png)](rendering/night.png) | [![Rainy night · signal color overwhelms nearby surfaces](rendering/storm.png)](rendering/storm.png) |

| Probe · empty glow queue, wet surfaces retained | Probe · wetness zero, glow queue restored |
|---|---|
| [![Probe · empty glow queue, wet surfaces retained](rendering/noglow.png)](rendering/noglow.png) | [![Probe · wetness zero, glow queue restored](rendering/dryroad.png)](rendering/dryroad.png) |

| Separate chase view · bloom, focus and FXAA off | Survey probe · reduced glow radius, gain and streaks |
|---|---|
| [![Separate chase view · bloom, focus and FXAA off](rendering/raw.png)](rendering/raw.png) | [![Survey probe · reduced glow radius, gain and streaks](rendering/small.png)](rendering/small.png) |

These controls answer different questions. In the fixed rainy street view, count pixels with red above 150 and red minus green above 75 in x 50–469, y 375–709. There were **88,447** in the normal frame, **zero** with the glow queue emptied, and **85,172** with wetness forced to zero and glows restored. A temporary variant with glow radius ×0.32 and input alpha ×0.55 produced **3,040**. The variant also reduced rain drawing input to 18%, changed window bias and enabled the pane test. The glow-only intervention is the stronger evidence. The separate chase image shows bright halos surviving without bloom. Disabling glows entirely also loses useful signal cues.

Use one emissive lens, localized lighting on actual receivers and limited lens scatter based on projected emitter size. Test from both directions behind a pole. A red light should stay red with a visible housing and separate unlit lenses. It should not create a circular wash through unrelated geometry. Inspect billboards, emergency lights and brake lights separately before sharing parameters.

| Ultra in rain · bright panes, blue pavement and streaks | Street in rain · inspect the center of the asphalt |
|---|---|
| [![Ultra in rain · bright panes, blue pavement and streaks](rendering/wetblock.png)](rendering/wetblock.png) | [![Street in rain · inspect the center of the asphalt](rendering/storm.png)](rendering/storm.png) |

`gl3d.wetSheen` combines real lamp glints with procedural sky and a spatial noise term that picks orange, blue or red even without a corresponding emitter. `puddleField` uses multiscale noise and bias, not actual drainage. The straight boundary on the dark blue patch remains a candidate for a receiver, light or geometry discontinuity. Identify it with separate wetness, receiver and light buffers before assigning blame. `rainRippleN` calls smoothstep with descending boundaries, an undefined case under [GLSL smoothstep semantics](https://docs.gl/sl4/smoothstep). Use one minus an ascending smoothstep and compare across two drivers.

Derive puddle tendency from local slope, curbs, drainage and shelter. Modulate that field with restrained noise. Use actual light positions and local environment probes with screen-space hits for prominent reflections. Turn a signal off in the replay. Its colored reflection must disappear while the sky reflection remains. Rotate the camera under an overpass and check that open sky is not mirrored under the deck.

### 6. Untangle shadows and road edges

| Chase · normal sun state | Probe · shared shadow parameters zeroed |
|---|---|
| [![Chase · normal sun state](rendering/sun.png)](rendering/sun.png) | [![Probe · shared shadow parameters zeroed](rendering/uniform.png)](rendering/uniform.png) |

The crossing and road change brightness while the building brightens in places. This test disables several effects at once. `gl3d.relight` uses shadow strength as a sun-light factor, and `BUILD_FS` scales its attempted correction for the original baked sun by that same strength. `sunshadow.update` reduces strength by 92% at full cloud. Consequently a weather or quality change can alter relief, specular highlights and the compensation for baked shading, even away from any occluder. Treat baked source color, sun irradiance and local shadow visibility as three independent inputs. Test the same unoccluded wall with shadow resolution changed. It should retain its hue and brightness. Retain the actor's small contact shadow when the sun disappears.

| Vertex color replay · blank solid shapes persist | Material IDs · green identifies shared solid material 3 |
|---|---|
| [![Vertex color replay · blank solid shapes persist](rendering/colors.png)](rendering/colors.png) | [![Material IDs · green identifies shared solid material 3](rendering/ids.png)](rendering/ids.png) |

| Paint fragments only · occluders removed | Normal gameplay · inspect the far crossing |
|---|---|
| [![Paint fragments only · occluders removed](rendering/paint.png)](rendering/paint.png) | [![Normal gameplay · inspect the far crossing](rendering/chase.png)](rendering/chase.png) |

The broad gray panel and projecting rectangle exist in the solid mesh. Replacing a facade diffuse texture alone cannot remove them. Material 3 covers unrelated things, so this still does not identify which producer made the rectangle. Add an object-ID view and inspect the solid generator, backing and orientation before deleting anything. The paint-only replay shows the crossing geometry is present and the local stripes are substantially continuous. The one-pixel edges and farther thin lines still break up. This pass discards non-paint fragments and omits terrain and actors. It does not exclude occlusion in the original scene. Compare an owner/depth capture to true multisampling and a supersampled reference before changing road heights. Check white paint on both decks, the stop line and the curb.


## Ultra as the city master


### Asset intake findings

I passed every local building through `ultrabld._geometry` using its manifest. Of 576 GLBs, **561 supplied a window channel, three supplied a fixture channel and 12 failed at the missing mesh extras field**. The Ultra-enabled launch log independently recorded 12 skips. Across the accepted geometry, 1,598,904 triangles had positive window IDs and 312 had positive fixture IDs. No tested triangle mixed IDs between its vertices. Successful parsing does not prove a baked shell matched or that every model was rendered.

The 12 skipped OSM suffixes are `1112336213, 1115010647, 1115010659, 1451078841, 1451081683, 1451081684, 1545139497, 284742322, 284742327, 647029284, 660789862, 670943012`. Examples include an unfinished church, garages, a construction frame and two addressed buildings. Distinguish intentional unlit geometry from a damaged export. Give approved unlit surfaces explicit zero emission. Report ambiguous files for repair. Never infer windows for a garage from dark paint. Keep an acceptance ledger per address from discovery through parse, match, upload, first visible tier and fallback reason.

```mermaid
flowchart LR
    A["Ultra GLB and placement"] --> B["Validate shape, materials and light IDs"]
    G["Generated city where Ultra is absent"] --> B
    B --> C["Canonical building and feature IDs"]
    C --> P["Fixed physical shell, roof and portals"]
    C --> U["Ultra · authored mesh"]
    C --> H["High · simplified geometry"]
    C --> M["Medium · baked relief"]
    C --> L["Low · silhouette and surface masks"]
    U --> D["Shared light and weather model"]
    H --> D
    M --> D
    L --> D
    C --> F["Distant block proxy with roof and occupancy"]
    F --> D
```

### How to build four meshes that read as one address

`tools/build_world.py:_bld_job` starts from terrain, footprint, height, style and repeatable choices. It adds fitted or procedural walls, kit geometry from `src/archkit.py`, roof structures, boxes, graffiti and rooftop clutter. The current Ultra overlay finds spatial matches and replaces spans. V2 should resolve ownership once at cook time. Store a validated many-to-one mapping for buildings assembled from several OSM parts. Keep the generator for uncovered sites and let it emit the same surface classes, lighting masks and roof data. When an Ultra model arrives, regenerate that address and its dependent block and probe pages. Avoid mixing a generated near shell with an unrelated distant replacement.

**Production rule** — world mesh quality chooses the best permitted representation. Distance chooses the cheapest representation that passes that camera's error test within the chosen ceiling. They are separate decisions. A nearby building on Low still needs coherent windows, shadows and identity. The diagrams below are simplification instructions, not screenshots of nonexistent lower tiers. Existing reference frames are linked in every row.

| Master reference | Tier and proposed geometry | Effect and rejection condition |
|---|---|---|
| [![Ultra facade](rendering/pane.png)](rendering/pane.png) | **Ultra** keeps indexed panels, recesses, setbacks, continuous railings, shopfronts and roof outline. Split paint, frame, glass, opaque opening and light fixture. | At street level the balcony actually occludes its pane. Reject hidden duplicate shells and shimmer between coincident trim. |
| [![Balcony detail](rendering/glass.png)](rendering/glass.png) | **High** keeps recess depth, floor slabs, corner returns, large rails, entrances and parapets. Replace tiny screw, frame bevel and non-silhouette detail with baked normals. Instance repeated modules. | A passing car sees the same repeating rhythm and shadow pattern. Reject flattened corner balconies or a shifted opening. |
| [![Oblique roof reference](rendering/ultra.png)](rendering/ultra.png) | **Medium** retains the stepped envelope, major balconies, canopy and roof breaks. Bake secondary trim, rails and AC detail to facade-local sheets with separate roughness, normal, coverage and opening data. | Recesses still read in oblique flight. Reject baked directional sun, painted-over glass and changes to floor count. |
| [![Distant roof reference](rendering/sharp.png)](rendering/sharp.png) | **Low** preserves footprint, courtyard holes, roof planes, wings, dominant balconies and actual facade palette. Use low-cost wall and roof materials with filtered pane coverage. | The building remains identifiable from above and at street distance. Reject a generic box, fake extra storey or disappearance of an entrance. |
| [![Night skyline](rendering/skyline.png)](rendering/skyline.png) | **Beyond individual detail** combine compatible roofs and walls into block pages. Preserve silhouette landmarks and an aggregate map of occupied window area. | The city stays lit while streaming. Reject an empty skyline, black ring or switch to unrelated wall colors. |

**Worked example.** The Vangel Todorovski GLB has 61,198 triangles, 122,418 source position entries and 183,594 indices. 6,408 triangles have positive IDs spanning 534 distinct nonzero window identities. The world-aligned extents are about 63 × 36 × 35 m. Use it as the first reduction fixture. A first experiment could try 30k, 10k and 2k triangles for High, Medium and Low. These are comparison candidates, not mandated ratios. Reject a cheaper mesh when it changes the silhouette, normalized window coverage or roofline. A smaller asset may need no reduction at all.

1. **Mark protected boundaries** on the [master facade](rendering/pane.png). Weld only identical position and attribute tuples. Split at hard normals, dissimilar materials, mirrored UVs, opening edges, articulated parts and roof seams. Preserve integer IDs without interpolation. Do not feed a room number into a continuous simplification cost.
2. **Reduce from the master** using an attribute-aware simplifier such as [meshoptimizer](https://github.com/zeux/meshoptimizer). Its seam constraints matter on disconnected architectural panels. Where collapse stalls, rebuild planar strips and bake detail from the original. Compare [oblique silhouettes](rendering/ultra.png). Do not repeatedly simplify the previous tier and accumulate errors.
3. **Bake unlit appearance and lighting separately**. Store exact IDs in an unfiltered integer layer or feature table near the viewer. Use area-weighted coverage and luminance for distant mips. Never average raw IDs. Preserve the same seeded occupancy schedule for the [night facade](rendering/lit.png). Aggregate distant windows by projected energy so individual lamps do not turn into bright continuous bands.
4. **Build independent shadow proxies** from the same envelope. Keep openings large enough to project a visible shadow, simplify small rails and exclude hidden interiors. Sample the [street](rendering/sun.png) at low and high sun. Compare projected silhouette and receiver coverage across tiers. Shadow LOD follows light-space error, independent of the camera's mesh choice.
5. **Keep one physical world**. Persist ground contacts, stairs, landings, bridge elevations, drive and walk surfaces, doors and roof access from the canonical representation. The [generated versus Ultra comparison](rendering/generated.png) demonstrates why a menu change must never select different collision data. Verify the same player path, landing and line of sight on every setting.
6. **Stream atomically**. Load a low parent before any fine page. Switch only after its textures, IDs and shadow representation are usable. Use a short overlap with complementary coverage only where shapes align. For dissimilar silhouettes retain the parent until a better switch distance. In [flight](rendering/flight.png), measure exposed holes and time spent on generic fallbacks, including a fast 180° turn.

### Quality gates for an Ultra city

| Visual fixture | What to compare | Proposed acceptance test |
|---|---|---|
| [Street windows](rendering/pane.png) | Eight view angles, three elevations, daylight, sunset and rain. Compare against the master projected into the same camera. | Begin with 1 px projected boundary error for High, 2 px Medium and 4 px Low at intended transition distance. Inspect landmarks separately. |
| [Night openings](rendering/lit.png) | Exact IDs at close range, integrated emission per wall farther out. | Zero lost or invented IDs for individually represented panes. Target less than 5% change in integrated wall emission through a transition at locked exposure. |
| [Aerial roof](rendering/ultra.png) | Compare depth, courtyard voids, ridge lines and roof color before and after each switch. | No sealed courtyard or missing wing. Reject a visible silhouette jump even if average image error is small. |
| [Road junction](rendering/paint.png) | Hold road shape, marking coverage and light pole position constant through all settings. | Identical collision queries and controls. Retest the complete RoadNet rulebook before adapting road algorithms. |
| [Block streaming](rendering/skyline.png) | Replay a turn, teleport and landing with cold and warm caches. Record bytes per tier, ready time and actual proxy reason by key. | No uncovered key and no interval in which the same building is brightly lit twice. Keep all four camera budgets. |

The migration is complete when a quality change removes small geometry while preserving the address. It fails if the building becomes another design, the glass becomes paint, the lights choose different rooms or the roof moves.


## Evidence and limits

I traced the production path from geometry producers through upload, draw submission, shaders, auxiliary cameras and presentation. I inspected the local building pack, queried an actual render target and for timing ran five 720p and four 4K-scene hidden game sessions. The table reports frame times in milliseconds, lower is better.

| Camera and hour | Median | p95 | Worst | Active cars | What stands out in the frame |
|---|---:|---:|---:|---:|---|
| Car chase 13 | 18.32 | 34.84 | 88.92 | 117–128 | Stair steps on the white stripes and car outline. Distant crossing looks fragmented. Large blank gray shapes beside richly textured windows on the left. |
| Car chase 23 | 19.26 | 33.04 | 81.80 | 79–102 | Red and green halos overlap adjacent areas. Headlight hotspot almost erases the curb. Dark vegetation loses shape. |
| Foot 17 | 14.94 | 20.95 | 44.80 | 144–167 | Dense black asphalt grain, repeating rounded green clumps and strong vertical streaks on the median face compete with the character. |
| Top 17 | 6.83 | 14.01 | 44.49 | 63–86 | Street layout reads well. Several outlined labels and the start message occupy the central driving area. |
| Helicopter 17 | 22.21 | 41.75 | 99.20 | 174–197 | Strong near roof shapes give way to a pale city. The sky has obvious circles joined by a strip. Control text collides at the left edge. |

### How to reproduce

- Windows, RTX 4070 Laptop GPU, project Python, raylib 6.2.0.0 binding, local default world, 1280×720, AA index 2 (FXAA), detail 2, smog off, DoF setting on at 0.418, traffic 3, pedestrians 4. Audio and VSync off. One run per row, 300 frames including 120 warm-up, 180 measured. All reported complete.
- Example from the repo root in PowerShell. Change hour to 23 for night. Use hour 17 with car/top, foot/chase and car/heli for the others. Record effective settings because the tool uses the local configuration.

~~~powershell
& (Get-Content .runtime/python.txt) tools/perf.py --mode car --view chase --hour 13 --size 1280x720 --frames 300 --warm 120 --windowed --background --tag review13
~~~

- For this audit a temporary copy of the profiler also called `rl.take_screenshot` immediately before swap at ready + 100. Local evidence is in `tmp/auditgraphicsAudit{13,23,foot,top,heli}.png` and `logs/perf_graphicsAudit*.json`. These generated files are outside version control. Selected visual evidence is preserved under docs/rendering. The ordinary command reproduces the scenario and timings workflow without the readback. The initial profiler screenshots include startup UI and some still show map loading. Recapture after queues settle before treating a blank surface as a missing asset.
- These are short exploratory runs. Different populations, streaming, cache warmth and routes prevent attributing elapsed differences to a single feature. Single images cannot establish flicker, ghosting or popping. Mall and multiplayer risks come from source inspection. The weather tests above used separate instrumented runs. No cross-GPU certification or claim of exhaustive asset review.
- The helicopter averaged about 682 profiler-counted draws versus 347 in day chase. One 99.2 ms helicopter frame included 73.8 ms in generation-one garbage collection. A night hitch included 51.8 ms in Night.draw. Timings nest and driver stalls can surface at a later call. Neither example isolates GPU cost. Use `--trace` and a separate `--gpu` run because timestamp instrumentation adds flushes.

### Four-camera 4K baseline

Same project runtime and basic profiler setup as above, hour 13, 3840×2160 scene and UI targets. The window was fitted to a smaller desktop framebuffer (1920×1140 observed). The final presentation shader therefore did less output work than a true 4K display. This is a **4K internal scene test**, not validation of native 4K delivery at 35 W.

| View | Mean FPS | Median ms | p95 ms | Worst ms | Mean counted draws | Active cars |
|---|---:|---:|---:|---:|---:|---:|
| Top | 78.7 | 10.77 | 22.24 | 55.60 | 75 | 62–79 |
| Third-person car | 41.4 | 17.25 | 42.66 | 548.76 | 351 | 92–103 |
| In car | 51.4 | 17.95 | 27.66 | 49.68 | 365 | 109–116 |
| Helicopter | 31.9 | 19.57 | 67.35 | 87.74 | 634 | 130 |

All four completed with empty profiler error maps. Use the same command with the new size and view. For the cockpit set SK242_TEST_COCKPIT to front in the test process and use chase. The screenshot confirms the Yugo interior. Chase used the unmodified profiler. The other three used the warm-up screenshot hook. Logs are local under logs/perf_graphicsAudit4k*.json. Approximately half-second nvidia-smi sampling across launch and playback recorded peaks of 38.61 W for chase, 39.18 W for cockpit, 31.27 W for flight and 38.08 W for overhead. These are device samples without frame synchronization. They cannot establish sustained 35 W operation.

**Interpretation.** Only overhead cleared 60 FPS on average. Its 95th percentile still missed the frame budget. Chase frame 11 spent 530.8 ms in simulation out of 548.8 ms. One overhead hitch included 12.4 ms loading meshes. The flight run had nearly twice the counted draws of chase. Investigate simulation stalls, upload bursts and flight submission before increasing shader cost. Different populations and a short run rule out a clean resolution-scaling inference. In particular, similar chase medians at 720p and 4K do not prove GPU headroom.

## Where the image actually comes from

Source references are relative to the repository root. Line numbers describe the investigated revision.

### 1. City, assets and transfer to the GPU

1. `tools/build_world.py:2829–2846,2970–3025` calls `tools/roads3d.py:1566` with candidate inputs and crossing controls. The designer path can replace the generic zebra loop. The builder writes per-chunk material spans and a mesh blob also consumed by collision processing. A failed 3D build can fall back to painted ground. Check the actual world flag before debugging either branch.
2. `src/world.py:318–386` maps that blob. A span of N vertices stores 12N position bytes, 8N texture coordinate bytes and 4N color bytes in separate runs. Billboard filtering and virtual Ultra offsets can change what comes back. `src/gl3d.py:25–55` uploads triangle lists, drops CPU pointers and manages proxy and surface-pack references on free. This common upload has no dedicated normal or material-ID stream.
3. **Local inventory** — scanning GLB JSON headers under `assets/buildings/*/*.glb` found 576 files, 1,048 primitives, all with POSITION, NORMAL, COLOR_0 and TEXCOORD_0. There were zero image records. 1,033 primitives listed _WINDOW_ID and three listed _FIXTURE_ID. Those two names alone do not describe every primitive. Verify each mesh's declared nightLighting attribute. The inventory says nothing about which files were resident in the photographed scene or whether UVs are suitable for texturing.
4. `src/ultrabld.py:_geometry, _place, _bake_file` reads indexed geometry, color, normals and the lighting attribute. It rotates normals for a fixed directional shade, converts linear color to display space, scales by shade and paint base, clamps to bytes and replaces authored UVs with paint selection and encoded IDs below −4096. This is an intentional compact representation with irreversible losses. Reimport source for an unlit reference. Do not try to undo clamping by dividing the cached colors.
5. `src/bake.py:bake_steps, Streamer._mesh_data, _load_meshes, _tree_models, update, _evict` splits ground painting, background array work and GPU upload. Stairs, breakage, beds, shadow proxies and flowers can change chunk content. A lite set omits some geometry and skips detailed shader assignment. The full set replaces the old models when ready. A material can therefore change even where its silhouette does not.
6. Dynamic models take a separate route. `src/carmesh.py:_load` reads body groups, wheel hubs, normals and lens data. `src/gl3d.py:_mesh_arrays, CAR_VS, CAR_FS` supports packed smooth normals, lamp UVs, wear and coat. `src/modelpool.py` prepares data while `src/render.py` caches and uploads models. Preserve wheel pivots, doors, trailers, deformation, lights and graceful fallback when the detailed model is pending.

### 2. Camera, visibility and submission

- `src/main.py:3095–3249` computes camera and streaming demand, near plane, far keys, sun map, light preparation, gloss and weather inputs. Street range is 850 m or 1,000 m above darkness 0.15, flight 1,750 m. Sprite thresholds are 420 and 680 m respectively. Changing time can also change workload. Keep time scrubbing in the regression suite.
- `src/render.py:1037–1231` sets clip planes, disables backface culling for the scene, tests ground spheres, fills gaps with the overview, intersects chunk bounds and frustum spheres, excludes nearby keys from distant drawing and groups meshes by material. Grouping still issues individual mesh draws. Detail can use polygon offset. Graffiti disables depth writes. Grass, persistent marks, navigation, actors, shots, signals and trains have distinct submission paths. Check winding before enabling culling selectively.
- `src/farview.py:prepare, draw` and `src/buildinglod.py:_capture, prepare, draw` use a coarse fallback and building captures. Facade and roof appearance plus window emission feed prisms and then sprites with reconstructed fragment depth. The shader divides emission by city tint before the later multiply. Keep occlusion and stable window identities. A change to light response requires capture invalidation and a matching distant shader.
- `src/render.py:Batch.add/flush, _actors, _draw_vehicle_models, _draw_ped_models` mixes direct, cached, instanced and immediate drawing. The simple instance shader uses vertex color and tint. Audit eligibility before adding richer materials. Pedestrian tiers depend on projected height and adaptive quality. Hands and props use the frame actually shown. `src/main.py:3472–3487` also adjusts population and quality, which can disguise regressions.
- `src/cockpit.py:mirror_pass` reuses the renderer with a different camera, hidden car, restricted features and separate target. `src/mall.py:build, draw` takes the indoor early return with actors and shots. `src/main.py` prepares multiplayer faces outside the scene target. These paths make global camera uniforms, clip planes and framebuffer state especially sensitive to order.

### 3. Shading, atmosphere and light

| Surface or effect | Current behavior and consequence | First discriminating test |
|---|---|---|
| Asphalt, pavement, grass, shared solid props | `gl3d.SOLID_FS` uses grayness, brightness, green dominance and slope to choose treatments. A color adjustment can trigger a different shader treatment. `bake._mesh_data` selects paint by RGB 236/233/216 and lifts it 7.5 cm to cope with differing triangulations. | Output class colors and surface IDs. Inspect paint alone, depth difference to its own deck, then a supersampled reference. Separate missing triangles, intersections and sampling loss. |
| Buildings<br>[![Buildings](rendering/pane.png)](rendering/pane.png) | `BUILD_FS` derives a face normal with screen derivatives. Clay ratios can trigger bricks. Some wall detail uses x+z, which collapses along a wall running in direction (1,0,−1). Other sampling already uses a wall tangent. | Rotate identical panels through 45° increments. Compare unlit, fixed shade, generated surface and final images. Identify blank rectangles by owning mesh and texture before changing the loader. |
| Surface packs | `surfacepack.py` builds trilinear atlases and uses padded cells and explicit gradients. Shader family values can arrive through specular color fields. | Display mip and family IDs with packs off and on. Check coarse mip bleed and oblique filtering before increasing texture sizes. |
| Vehicles<br>[![Vehicles](rendering/chase.png)](rendering/chase.png) | `CAR_FS` supports smooth normals with a facet fallback, procedural cloud and ground reflections, Fresnel, flakes and highlights. These reflections have no knowledge of the actual neighboring facade. | Park the same car in open sky and beside a tall wall. Visualize smooth-normal coverage and isolate coat, glass, reflection and shadow terms. |
| People, animals, pickups, furniture | Different detail, proxy, batch and pose paths can produce a different light response from the ground. `billboards.py:draw` batches faces and can retain the previous artwork while loading. | Freeze mid-stride with an item, compare tiers and mirror, then break a sign. Check skin, feet, grip, text orientation and removal of the old shadow. |
| Trees and planting | `treegen.place`, `bake._tree_models`, `gl3d.TREE_FS` and `grass.py` mix solid crowns, cutout cards, animated blades and flowers. Leaf and grass cutoffs are 0.45 and 0.42. | Move slowly across each tier at fixed wind. Measure coverage against the sky. Inspect top-down flower beds independently of upright grass. |
| Sun and contact | `sunshadow.py` packs depth into color, 3,072 samples across 300 m, about 9.8 cm per texel, 0.35 m bias constant, staged updates over eight frames. Trees and furniture use proxies. `render._proj_shadow/_shadow_batch` add projected actor shadows and simpler shapes. | Show raw map, receiver factor and actor coverage separately. Scrub sun and cross a ramp. Look for detached tires, double darkness, stale casters and abrupt swaps. |
| Night | `night.py:prepare, draw, _glow` combines up to 16 shader spots, screen multiply, depth-tested glow billboards and additional white signal cores. `lightmap.py` adds ground/deck lighting and window redraws. Bloom can expand the result again. | Capture lens only, bulb/glow only, light pools only, bloom off and full frame. Check opposite sides of a wall and both levels of a bridge. |
| Water, weather and sky | `gl3d.DETAIL_FS` uses wave gradients and sky reflection. Wet shading, air scattering and smog coexist with `selfie.py:sky` projected disc clouds, `weather.py` rain, rainbow and flashes. `fx.py` draws particle groups with alpha or additive blending and depth writes off. | Compare river horizon, wet road and car reflection at the same hour. Test rain under cover, smoke against headlights, helicopter roll and high-altitude cloud silhouettes. |

### 4. Composition, display and saved images

`main.py:3250–3424` schedules focus, night, beams, particles, atmosphere, player effects, markers, cockpit, HUD, presentation and capture. `present.py` owns offscreen buffers, resize, window scaling and pointer coordinates.

- **HDR storage is present. Linear lighting is incomplete.** `_hdr_target` tries RGBA16F and falls back to 8-bit. The bloom extractor and `_filmic` raise scene RGB to 2.2 after earlier modulation and blending. Two additive contributions of 0.25 become 0.218 when decoded after addition, versus 0.095 when decoded separately and then summed. This illustrates sensitivity, not a measured pixel. The final curve also suppresses excess green, boosts exposure by darkness, splits tones, encodes output and applies a vignette. Changing only that curve leaves the earlier interactions intact.
- **Verify the AA menu first.** `main.py:817,3408` requests window MSAA for indices 1 and 3 and enables FXAA for 2 and 3. In a hidden 320×180 project-runtime probe with the 4× hint, GL_SAMPLES returned 0 on both the window and bound `present._hdr_target`. This proves the probe received no multisampling. Even a multisampled window cannot recover geometry coverage lost in a single-sample world pass. The five 720p gameplay captures used FXAA.
- **Focus.** Chase can replace the depth attachment with a sampleable depth texture. At 1920×1080 and above the half-resolution gather uses an ordinary render texture before full-resolution combination. The 720p runs exercise the other path. Compare bright bokeh across that boundary for clipping and halos. Check depth attachment ownership through resize. Cockpit deliberately keeps the road sharp.
- **UI and photos.** The switch to a premultiplied UI target happens early with focus or effects, otherwise later before the HUD. Some world labels can take different color paths. `main.py:3422` passes the scene texture to `selfie.take`, which flips, converts to bytes and styles a JPEG. It bypasses the final display shader. Define a graded world capture before polaroid styling and keep private overlays out.

## How far raylib can take this game

**Stay on raylib. Build the high-end renderer inside the existing game.** Keep raylib for the window, input, audio, font and sprite drawing, resource helpers and simple views. Take explicit control of render targets, vertex formats, light data, GPU passes and resolves through rlgl and a small native GL boundary. Keep asset processing in Python and Blender. Prototype with the current bindings before adding compiled code.

### Measured feasibility

The project runtime created OpenGL 3.3, GLSL 3.30 on the RTX 4070 Laptop. Reported limits were eight simultaneous draw buffers, eight color attachments, 32 fragment texture units and 2,048 array layers. Python exposes compute-related names, but compute is outside the guaranteed 3.3 feature set. Test the actual context, extensions and shader compilation. Do not select a path by GPU name.

I used `raylib.rlGetProcAddress` through the project binding, following the pattern in `render._gl`, to attach **RGBA16F, RGBA8, RG16F and depth24** renderbuffers to a raylib-created framebuffer. With three draw buffers active, single-sample and explicit 4× both returned GL_FRAMEBUFFER_COMPLETE (0x8CD5), with GL_SAMPLES of 0 and 4 respectively. This verifies a practical route to richer buffers and real geometry AA in this installation. It tested allocation at 320×180 only. Shader output, resolving, performance and other GPUs still need validation. Use sampleable textures for downstream reads.

The [raylib graphics layer](https://github.com/raysan5/raylib/blob/master/src/rlgl.h) and [Khronos framebuffer specification notes](https://wikis.khronos.org/opengl/Framebuffer) inform the integration. Flush raylib before custom work. Set framebuffer, draw buffers, viewport, masks, blend, cull, polygon offset, active textures and depth state explicitly. Restore the caller's state including on exceptions. Test nesting with faces, mirrors, shadow updates and DoF. Give attachments a single owner and verify destruction on resize and shutdown.

### What the assets justify

| Local inputs | Measured content | Consequence |
|---|---|---|
| City | `src/geo.py` and `data/osm/box.json` give 12×8 km, local east and south in metres. `tools/build_world.py` uses 120 m chunks. Local `data/cache/world/meshes.bin` is 5,624,881,056 bytes. | Preserve streaming. A 2 m surface mask is too coarse to locate paint edges. Keep exact triangles and road metadata. Never assume the entire blob should be resident. |
| Ultra buildings | 576 GLBs, 17,111,017 triangle equivalents, middle sorted file 24,114, maximum 168,696. Material records include 457 Masonry, 455 Office glazing, 15 Painted aluminium and 119 unnamed. | Read actual primitive material indices before guessing by hue. Retain the unresolved fallback. Preserve indices where possible. Expanding all these triangles to the old 24-byte layout alone would cost about 1.15 GiB. |
| Standard vehicles | 95 GLBs, 506,264 triangle equivalents, middle file 5,397. Normals on 592 of 964 primitives, UVs on 302. | Strong basis for traffic. Precompute missing normals by surface and crease, and validate lens mapping separately. |
| Ultra vehicles | 94 GLBs, 1,932,643 triangle equivalents, middle file 20,816. Normals on 591 of 963 primitives, UVs on 301. | Enough geometry to make light response the first priority. Keep a standard fallback per key. A blanket texture replacement would fail on UV-less groups. |

Counts use accessor counts divided by three per primitive, once per mesh definition, excluding scene instancing. Material counts are records, not guaranteed visible assignments. The two car catalogs are alternatives. The building pack is local and covers a subset of the city. Test a normal generated neighborhood as carefully as the showcase block.

## What to borrow from other engines

Release references checked for [Unreal Engine 5.9](https://www.unrealengine.com/news/unreal-engine-5-9-is-now-available?lang=en) and [Unity 6.7 LTS](https://unity.com/blog/unity-6.7-lts-is-now-available). The linked technical manuals describe design precedents across versions. No port or engine-to-engine benchmark was performed.

### Unreal Engine 5

- [Lumen](https://dev.epicgames.com/documentation/en-us/unreal-engine/lumen-technical-details-in-unreal-engine) separates screen-visible information from an offscreen scene representation. Its software tracing guidance emphasizes modular meshes, wall thickness and bounded nearby coverage. Our merged material chunks, thin facade shells and 1,750 m flight range make a literal copy a poor first investment. Borrow the split between nearby indirect light and a cheaper distant solution. Use actual occluders for covered streets.
- [Nanite content guidance](https://dev.epicgames.com/documentation/unreal-engine/working-with-naniteenabled-content) highlights difficult aggregate geometry. Dense window railings and leaf cards have different reduction and overdraw problems from solid walls. Preserve indexed meshes, simplify by projected error and cluster repeated opaque props. Keep separate leaf coverage LODs. A virtualized triangle rasterizer is low priority until profiling proves triangle processing dominates.
- [World Partition](https://dev.epicgames.com/documentation/en-us/unreal-engine/world-partition-in-unreal-engine) and [virtual shadow map invalidation](https://dev.epicgames.com/documentation/en-us/unreal-engine/virtual-shadow-maps-in-unreal-engine) suggest streaming by source and updating only dirty regions. Add camera velocity and mirror demand to existing priorities. Separate waving foliage and moving cars from static shadow caches. Keep coarse city captures through fast turns.
- [Clear coat](https://dev.epicgames.com/documentation/unreal-engine/material-inputs-in-unreal-engine) is especially relevant to the car library. Use a dielectric top lobe over tinted paint and reduce underlying energy accordingly. A UE port would still need custom importers and runtime integration. [Epic's Python support](https://dev.epicgames.com/documentation/en-us/unreal-engine/scripting-the-unreal-editor-using-python) is editor-side, a major mismatch for this Python simulation.

### Unity

- Borrow [HDRP's separation of masks and surface detail](https://docs.unity3d.com/Packages/com.unity.render-pipelines.high-definition%4017.0/manual/Mask-Map-and-Detail-Map.html). Adopt one internal convention, for instance occlusion, roughness and metallic in RGB. Convert Unity smoothness to roughness explicitly. Keep detail masks and authored color independent. Do not assume identical channel order across tools.
- Adapt [probe-based indirect lighting](https://docs.unity3d.com/ja/6000.0/Manual/urp/use-built-in-shader-methods-indirect-lighting.html) and [box-projected reflections](https://docs.unity3d.com/ja/current/ScriptReference/ReflectionProbe-boxProjection.html) to city cells. Fit separate probe regions to streets, underpasses, bridge decks and mall interiors. Avoid interpolation through walls.
- Use [decal receiver layers](https://docs.unity3d.com/kr/Packages/com.unity.render-pipelines.universal%4015.0/manual/features/rendering-layers.html) as a model for restricting markings to their own asphalt. Borrow [GPU-resident instancing](https://docs.unity3d.com/cn/6000.0/Manual/urp/gpu-resident-drawer.html) for lamp poles, signs and repeated vegetation. A Unity runtime would require a C# or native integration boundary and conversion of streaming, shaders and UI. These techniques can be tested independently here.


### Blender as the reference and asset workshop

[![Match the roof edges, street junction and balcony rows before comparing light in Blender.](rendering/ultra.png)](rendering/ultra.png)

*Match the roof edges, street junction and balcony rows before comparing light in Blender.*

1. Build a repeatable comparison scene from the exact game triangles for a street corner. Import a verified Ultra address, standard building, detailed car with wheels, sidewalk, crossing, tree and character. Store the game-to-Blender basis once. For game (east, up, south) use (east, −south, up) in Blender after accounting for the importer's own conversion. Use metres, a local origin, camera transform, vertical field of view and aspect from the captured game. Verify three landmarks and a wheelbase before making lighting comparisons.
2. First render unlit IDs and flat base color. Inspect UV distortion, overlapping islands, split normals, flipped faces, missing backs, coincident panes, wheel pivots and vertex shade. Then use Cycles for neutral daylight, low sun, overcast, streetlamp and wet-night references. Save linear EXR plus the same display transform as the game. Compare shadow penumbra, bounce under balconies, reflection direction and highlight width. A different Blender display transform can make identical lighting look different.
3. Use [Cycles baking](https://docs.blender.org/manual/en/latest/render/cycles/baking.html) for selected high-to-low details, tangent-space normals and local cavity. Bake bevels into trim sheets for repetitive edges. Keep silhouette geometry for balconies, tires and curbs. Keep sun, wetness, headlight color and global shadow out of albedo. Author a small calibrated library of tileable materials with physical scale and weather masks before commissioning unique maps per building.
4. Validate [glTF export](https://docs.blender.org/manual/de/latest/addons/scene_gltf2.html) on copies. Preserve custom underscore attributes, extras, opening and fixture identities, node names, wheel centers and manifest scale. The current loader assumes specific streams and rejects node transforms. Compare reconstructed positions, bounds, per-face IDs and primitive indices after round trip. If a custom field changes, transfer maps through a separate manifest and leave geometry intact. Do not overwrite the source GLBs.

## Proposed high-end raylib renderer

### Frame architecture

```mermaid
flowchart LR
   S["One scene snapshot"] --> L["Shadow and probe updates"]
   L --> A["Mirrors and faces"]
   L --> B["Depth, normals and motion"]
   B --> O["Surface light and contact"]
   O --> C["Scene copy for reflections"]
   C --> T["Glass, air and weather"]
   T --> P["Resolve, focus, bloom and grade"]
   P --> I["Clean photo"]
   P --> U["4K UI and cockpit"]
   A --> U
```

Follow a window through this diagram. Its glass and light share one depth test. Its reflection reads a completed scene. Fog attenuates both, then the lens sees a single result. A mirror owns a separate camera and the UI stays sharp.

Use forward lighting with a compact auxiliary buffer for high quality. It accommodates cutouts, car paint, glass, mirrors and a modest fallback path. Evaluate a deferred opaque pass only if dense lights dominate measured cost. Avoid a dependency on compute shaders in the default build.

| Order | Output | Required behavior |
|---|---|---|
| 1. Prepare | Immutable time, weather, visible objects and light lists | Each view owns eye, projection, near/far, viewport and history. Budget uploads and publish only complete sets. |
| 2. Shadow and probe updates | Static and dynamic visibility, nearby reflections | Bound work per frame. Keep the last complete generation during updates. |
| 3. Auxiliary views | Mirrors, faces and other offscreen products | No recursive mirrors, shared simulation time, independent clip and light state. |
| 4. Optional depth and normal prepass | Sampleable depth, octahedral normals, roughness, receiver class | Match cutout, displacement and LOD rules exactly. Skip on the basic path. Use this stage when AO must be ready before lighting. |
| 5. Opaque lighting | Linear RGBA16F and optional RG16F velocity | Same surface model for terrain, buildings, actors, low-detail proxies and lights. Apply road paint in material evaluation or a constrained separate layer. |
| 6. Reflection and sky | Opaque scene copy, reflection confidence, uncovered sky | Avoid reading the active draw target. Combine probe and screen hits by replacing the corresponding specular term. |
| 7. Weather and translucency | Fogged scene, water, glass, particles, rain | Fog each contribution once. Sort blended surfaces, depth-test and disable depth writes where appropriate. |
| 8. Reconstruction and lens | Resolved HDR, optional temporal reconstruction, focus and bloom | Resolve multisample inputs before single-sample reads. Select nearest visible surface for depth-dependent effects. Keep HDR through blur. |
| 9. Presentation | Tone mapping, output transfer, optional spatial AA, graded capture, UI | Keep labels and cockpit sharp, UI out of exposure and masks, one transform for mouse and letterboxing. |

At 1080p an RGBA16F buffer is 15.8 MiB. RGBA8, RG16F and four-byte depth add about 7.9 MiB each. All four together at 4× cost about 158 MiB before resolves, history, bloom, mirrors, shadows and city meshes. At 4K that becomes about 633 MiB. **Choose AA paths deliberately.** Use explicit MSAA with a simpler forward path or single-sample auxiliary buffers with temporal reconstruction. Never assume every buffer needs four samples. Allocate debug targets on demand.

### Lighting and material implementation

| Reference | Proposed operation | Effect visible in the reference scene |
|---|---|---|
| [Paint and facade](rendering/pane.png) | Separate normal, albedo, masks, glazing and feature ID. Calibrate GGX and exposure in linear light. | Plaster stays diffuse beside reflective glass even when paint hue changes. |
| [Signal cluster](rendering/storm.png) | Tile local lights by receiver, prioritize relevant lights, separate emitter size from bloom. | The nearest signal retains its lens and does not bleach a whole median. |
| [Curb and pole](rendering/sun.png) | Stabilize cascades, isolate caster coverage, filter contact only in indirect light. | A pole stays anchored as shadow texels change and wheels keep contact in shade. |
| [Street canyon](rendering/day.png) | Bake sky visibility and interpolate only compatible probe regions. | Recesses get soft reflected color while covered passages remain dim. |
| [Wet intersection](rendering/rain.png) | Use local cubemaps plus confidence-weighted screen rays and physical surface roughness. | Road highlights follow actual sources without a hard screen-edge cutoff. |
| [Roofs and sky](rendering/mist.png) | Share atmosphere and reduce frequency of costly distant updates. | The skyline retains depth without visible switches between unrelated palettes. |


- **Surface data.** Introduce a versioned optional sidecar keyed by chunk, source digest, span and vertex count. Leave collision offsets unchanged. Supply normals, true UVs, linear base color, surface class, mask data and integer feature identity. Keep hard edges, flat planes and UV splits. Decode legacy flags once. Invalidate Ultra, LOD and material caches by importer and schema revision. On mismatch use the old representation for that chunk and record it.
- **Direct light.** Implement shared GLSL functions for diffuse, GGX specular, Fresnel, visibility and roughness following [Filament's rendering reference](https://google.github.io/filament/main/filament.html). Use a neutral reference sphere and ramp. Decode color textures at input, keep masks and normals linear, shade and blend in linear units, apply display transfer once. Remove both late 2.2 input conversions together with the old scene convention. Hold exposure fixed per hour while calibrating. Restore restrained grading last.
- **Local lights.** Project bounded light volumes into a coarse screen tile grid. Build compact offsets and indices in vectorized CPU code or native code and upload via integer textures. Cull by view, range and cone. Prioritize player lights and visible signals, stabilize ties by ID, log overflows. Keep emission separate from illumination. Start with one shadowed player beam pair and budget nearby lights. Never run one Python loop per pixel or per light per mesh.
- **Shadows.** Measure ground bias and caster coverage first. Try two or three texel-snapped cascades with overlap and filtered depth comparison as described by [Microsoft](https://learn.microsoft.com/en-us/windows/desktop/DxTechArts/cascaded-shadow-maps). Start around 0–35, 35–130 and 130–400 m for street views, retune for flight. Fit caster depth bounds, scale bias by slope and texel size, cache static layers, update near dynamic casters every frame. Fade projected actor shadows out as equivalent geometric shadows become available.
- **Contact.** Prototype half-resolution horizon-based ambient occlusion from linearized depth with edge-aware upsampling. [XeGTAO](https://github.com/GameTechDev/XeGTAO) is a reference for depth filtering and denoising. Implement fragment passes for GL 3.3. Apply to indirect diffuse, with separate specular occlusion. Inspect shoes, tires, window recesses, foliage against the sky and under bridges. Reject outlines and double-darkened cavities.
- **Indirect light.** First precompute low-order directional sky visibility and diffuse bounce for static geometry in occupied cells. Sample more densely at entrances and vertically separate decks. Store visibility or region membership alongside coefficients. Interpolate only compatible neighbors and use a sky fallback as cells stream. Blend time-of-day lighting against precomputed transfer. Add localized lamp bounce only after testing. [Research on visibility-aware irradiance probes](https://research.nvidia.com/publication/2019-05_dynamic-diffuse-global-illumination-ray-traced-irradiance-fields) explains why naive interpolation leaks through walls. Full ray-traced dynamic GI would require a new tracing system.
- **Reflections.** Start with a prefiltered sky cubemap, roughness mip chain and integrated BRDF lookup. Add a bounded cache of box-projected local captures with the hero excluded. Update one face at a time and publish only complete filtered sets. Add reduced-resolution screen-space rays for wet asphalt, river, glass and car paint using a depth pyramid, thickness tests and edge confidence. Fall back smoothly to probes for missing geometry. [AMD's reflection design](https://gpuopen.com/manuals/fidelityfx_sdk/techniques/stochastic-screen-space-reflections/) informs this technique. Its compute implementation is not a drop-in GL 3.3 pass.


### What should actually look different

| Area | Art and implementation changes | Visual acceptance shot |
|---|---|---|
| Roads<br>[![Roads](rendering/rain.png)](rendering/rain.png) | Use exact deck identity, longitudinal coordinates, fine aggregate, broad resurfacing patches, restrained wheel paths and roughness variation. Paint retains a slight surface response and independent wear. Wetness collects in plausible low areas. | Low grazing view at noon and in headlights. Paint stays attached on hills. Rain reflects bright shapes selectively without turning every road into a mirror. |
| Buildings<br>[![Buildings](rendering/pane.png)](rendering/pane.png) | Distinguish plaster, brick, glazing, metal and roof membranes. Use facade-local UVs and calibrated trim. Add recessed shading, subtle glass variation, interior cards with stable per-window lighting and selective parallax. | Pan from a ground-floor shop to a distant apartment block. Brick scale survives orientation changes, glass reflects the street, and lit rooms retain identity. |
| Vehicles<br>[![Vehicles](rendering/chase.png)](rendering/chase.png) | Separate clear coat, base paint, textured rubber, brushed metal, tinted glass and lens emission. Preserve wheel movement, damage, doors and shadows. Add local dirt and wetness by panel height. | Drive from sky into shade and park by a bright facade. Reflections follow the environment, tire contact persists and brake lights keep their shape. |
| People and props<br>[![People and props](rendering/foot.png)](rendering/foot.png) | Separate skin, hair, cloth, leather, reflective safety trim and metal. Add restrained wrap lighting for skin, cloth roughness and pose-aware contact. Keep billboards and signs legible and color-managed. | Walk past a lamp and shopfront holding an item. Check face tone, grip, foot placement, text clarity and transitions between tiers. |
| Vegetation<br>[![Vegetation](rendering/top.png)](rendering/top.png) | Preserve cutout coverage across mip levels, vary leaf orientation and color by plant, add backlighting and coherent wind. Break up repeated ground clumps with lower-contrast soil, height variation and gaps. | Slow drive past the median then overhead view. No noisy edges, white flashes on breakage or repeated bright rows. |
| Sky, river and weather<br>[![Sky, river and weather](rendering/mist.png)](rendering/mist.png) | Share sky, sun and cloud parameters across air, water and reflections. Begin with layered noise and height fog. For Ultra evaluate low-resolution ray-marched clouds with early termination and history, following [real-time cloud research](https://advances.realtimerendering.com/s2015/The%20Real-time%20Volumetric%20Cloudscapes%20of%20Horizon%20-%20Zero%20Dawn%20-%20ARTR.pdf). Add cloud shadows, depth-aware river absorption, shore transition and rain ripples. | Roll the helicopter over the river at sunset. No string of cloud discs, horizon discontinuity or fog applied twice. Test rain entering a tunnel. |
| Night and image<br>[![Night and image](rendering/small.png)](rendering/small.png) | Local pools, controlled penumbra, emissive lenses, restrained bloom, smoothly limited exposure and optional subtle shafts only in humid or dusty air. | Cross a dark intersection with emergency traffic. Read the red and green lenses individually, see pedestrians in shade and retain detail outside headlights. |

## Ordered implementation backlog

Each milestone should be independently reversible. A coherent whole-view switch protects comparison while changing color conventions. Do not mix display-space fallback contributions into linear HDR without conversion.

### M0 — Establish a trustworthy comparison

[![Start with an owner view. The solid green pass shows why a material number alone cannot identify an object.](rendering/ids.png)](rendering/ids.png)

*Start with an owner view. The solid green pass shows why a material number alone cannot identify an object.*

Extend `tools/perf.py` with recorded poses and a separate capture run. Freeze clock, weather, seeds, traffic snapshot, wind, quality and exposure. Record world revision, asset hashes, GPU, driver, target formats and sample counts. Save raw world, graded world and UI separately. Include cold streaming and settled runs. Start debug views with owner ID, material, depth and unlit color. Add normal, mip, shadow visibility, light components, velocity and overdraw as needed.

**Exit** — repeat the same pose twice and explain pixel differences. Capture a slow pan and a fast turn with unchanged populations and zero subsystem errors.

### M1 — Correct visible defects

[![Preserve the visible paint mask while improving edge coverage and depth ordering.](rendering/paint.png)](rendering/paint.png)

*Preserve the visible paint mask while improving edge coverage and depth ordering.*

1. Query samples on the bound game targets under all menu choices. Render a slanted edge and leaf cutout. Build an explicit multisample resolve or accurately label unsupported options. Compare FXAA alone, true 4× and a 2×-per-axis offline reference.
2. Trace the crossing from producer to triangle IDs. Compare wireframe, paint-only, depth and final coverage on flat ground, slopes and bridges. If source coverage is missing, fix the producer. If triangles intersect, conform to the corresponding asphalt triangles or use a deck-constrained mask. If it vanishes only at distance, filter coverage. Avoid another global height increase.
3. Apply the [RoadNet rulebook](../RoadNet%20rulebook/RoadNet%20rulebook.txt) in full before any road build or algorithm adaptation. Verify surface order, raised heights and traversal, transitions and slip lanes, crossing connectivity, gantry placement, poles and vehicle behavior. A shader must never move collision surfaces. This audit changed no roads and certifies no geometry.
4. Disable bloom with `SK242_BLOOM=0`, then isolate white signal cores and colored sprites. Compare at 10, 30 and 60 m. Fix helicopter control wrapping. Trace the blank wall after loading by owner, UVs and ad fallback.

**Exit** — each anomaly has a reproduced cause, an approved intentional explanation or a tracked open test. Signals remain identifiable, paint visible and controls readable at minimum supported size.

### M2 — Deliver the first dramatic comparison

[![Compare this temporary pane test with the calibrated street. Retain the reflected color while controlling storefront brightness.](rendering/glass.png)](rendering/glass.png)

*Compare this temporary pane test with the calibrated street. Retain the reflected color while controlling storefront brightness.*

Use the photographed Partizanski intersection plus a verified Ultra address. Include both building types, one curved car, one walker, ad, tree, median and glazing. Use the same geometry in both paths. Make a Blender reference. Implement the view boundary in `main.py` and `render.py`, alternate uploads in `gl3d.py` and `ultrabld.py`, and a linear scene path in `present.py`. Start with a moving sun, soft contact, sky fill, local reflections, clear coat and road materials. Compare at noon, sunset and wet night.

**Exit** — paint hue cannot change material class. Walls follow the rotating sun. Panels retain smooth highlights. The calibration ramp sees one output transfer. UI colors match. Review blind stills and driving clips before city-wide conversion. If the street still looks poor, inspect the identified mesh, texture scale and composition directly.

### M3 — Complete lighting and atmosphere

[![Reference for constraining halos and rain. Check that unlit surfaces retain texture.](rendering/small.png)](rendering/small.png)

*Reference for constraining halos and rain. Check that unlit surfaces retain texture.*

Convert lamp, signal, headlight and window families one by one in `night.py` and `lightmap.py`. Retire corresponding overlay contributions for converted views. Remove inverse-tint compensation together with the city multiply. Add cascades, probe streaming, weather and sky. Test light-list overflow, lamp breakage, shadows at low sun, covered roads, overpasses, river and wet night.

**Exit** — no opposing baked sun, duplicate lamp pool, floating tires, moving shadow seam or washed-out core in the fixture sequence. Compare the same light from road, sidewalk, mirror and above.

### M4 — Scale to the city and restore every view

[![Hold this roof and river composition through streaming, rotation and a descent.](rendering/sharp.png)](rendering/sharp.png)

*Hold this roof and river composition through streaming, rotation and a descent.*

Convert remaining materials and distant captures. Give lite meshes the same base light model with lower detail. Keep stable transitions, hysteresis and ready fallback. Test 420/680 m handoffs, high terrain, time jumps, teleport, breakage and texture-pack changes. Add anisotropic filtering for receding surfaces where supported. Fade micro-normal variance into roughness. Test crowd tiers, wheel movement and held items.

Verify mirror orientation, tunnel sun suppression, mall entry/exit, overhead pixel snapping, minimap, loading screen, multiplayer faces, saved photos, pause, resize and fullscreen. Check resource teardown and repeated view switches.

**Exit** — no empty transition frames, stale windows, persistent memory growth on a repeated route or loss of camera features. Run the existing street-detail tests when geometry changes.

### M5 — Maximum quality and optimization

[![Stress temporal rejection with rain, moving blades and high-contrast windows.](rendering/downpour.png)](rendering/downpour.png)

*Stress temporal rejection with rain, moving blades and high-contrast windows.*

Pair delayed GPU queries with CPU spans. Separate chunk preparation, model waits, uploads, visibility, submission, shadow refresh, captures, weather, post and UI. Investigate the observed collection spike with allocation traces. Reuse arrays only where measured. Avoid reducing pedestrians to claim a rendering win.

If motion still shimmers, prototype previous transforms, camera jitter, velocities and disocclusion rejection using [temporal diagnostics](https://dev.epicgames.com/documentation/en-us/unreal-engine/temporal-upscalers-in-unreal-engine). Include foliage, wheels, pose swaps and sprites. Reset histories on cuts, teleport, resizing and view changes. Keep mirrors and HUD out of main history. Reject ghosting around brake lights, wires and hands. Profile advanced reflections, clouds and fog independently before combining.

| Proposed profile | Features |
|---|---|
| Compatibility | Shared calibrated materials, simple forward lighting, sky reflection, one cached shadow map, spatial AA and inexpensive atmosphere |
| High | Local probes, cascades, contact occlusion, tiled lights, true MSAA or validated temporal AA, improved glass and wetness |
| Ultra | Denser probes, selective screen reflections, dynamic near shadows, volumetric clouds and shafts, temporal stabilization when validated |

**Exit** — collect at least three matched runs per profile with 1,200 measured frames each. Report median, p95, p99, frames over 50 ms, memory high-water mark, cold load and fallback count. Compare integrated and discrete GPUs at 720p and 1080p plus high resolution on capable hardware. Test packaged Windows and Python builds.

## Release decision

- **Correctness** — zero new exceptions, missing visible chunks, stale capture generations, invalid framebuffer states or broken labels. Confirm equal scene contents.
- **Quality** — score road readability, vehicle contact, wall scale, character separation, night signals and skyline continuity separately. Compare against supersampled coverage and measure temporal differences on reprojected static regions. Require improvement in the targeted area with no loss of driving readability.
- **Cost** — proposed compatibility gate within 5% of matched legacy median and p95 with no increase in long hitches. For High pursue 16.67 ms on a named reference profile. Current chase and flight medians already exceed that budget. Evaluate Ultra separately at native and reduced internal resolution. Preserve HUD resolution and simulation density. No frame-rate promise follows from the framebuffer probe.
- **Rollback** — retain legacy cache readers, a startup renderer choice and automatic fallback on unsupported targets. Test failed shader compilation and allocation. Remove the old path only after feature parity and repeatable measurements.

**Start with M0 through M2.** The first review should show a moving car whose paint reflects the actual street, warm bounce under balconies, tires grounded on readable asphalt and a wet-night crossing lit by individual sources. That is a much stronger test of the investment than a polished still of an isolated model.


## Clean-sheet v2 design

**I would build a new visual runtime alongside v1 inside the same raylib game.** Start with a replay viewer that consumes recorded game state. Once it draws one block convincingly and cheaply, plug it into the live frame loop. Keep the simulation, authored art, GIS projection, deterministic generation, input, audio, saves and networking. Replace the render-facing data model, asset compiler output, visibility scheduling, shading and presentation. Use the incremental milestones above to compare and ship the new path. Avoid maintaining two complete sets of gameplay logic.

### Decisions I would make on day one

```mermaid
flowchart LR
   A["Find an incorrect pixel"] --> B["Object and source ID"]
   B --> C["Mesh tier and resident page"]
   C --> D["Material, depth and light list"]
   D --> E["Probe, shadow and post passes"]
   E --> F["Reproduce the same frame and compare"]
```

The [gray rectangle in this shot](rendering/colors.png) is the example. With this trace the developer could distinguish a sign backing from a wall panel and inspect its exact producer without guessing from its color.

| Lesson from v1 | Clean-sheet decision | What that buys us |
|---|---|---|
| A material span merges many unrelated objects. A wall, lamp or paint stripe can be hard to identify from a pixel. | Preserve source object and primitive identity through import, optimization, LOD and draw submission. Keep a compact lookup from draw ID to source. | Click a wrong pixel and see its source, material, geometry revision, light list, depth and LOD. Fix the producer once. |
| Some render inputs also determine collisions, steps and roof access. | Compile visual and physical products from one immutable spatial description. Give each a schema, stable IDs and shared validation points. | A visual LOD or missing texture cannot change wheel contact or pedestrian access. |
| Material and shader decisions depend on conventions scattered between producers and consumers. | Define a short material schema with units, valid ranges, channel meaning, color space and defaults. Generate the CPU packing and GLSL field definitions together. | Editing a color cannot turn plaster into masonry or asphalt into a different surface class. |
| The camera changes which drawing code runs and which uniforms remain set. | Render every view through one scheduled sequence with explicit inputs, outputs and feature masks. | A mirror can omit grass and expensive reflections while retaining the same time, sun, material response and traffic state. |
| Rendering visits mutable simulation objects and can trigger preparation. | Extract contiguous typed arrays once per simulation tick. Separate visibility and submission from resource requests. | Consistent multi-view animation, cheap playback, testable CPU work and fewer allocations. |
| A city can become expensive even without adding triangles. | Track pixels, transparent layers, upload bytes, overdraw, triangle count, active lights and CPU submissions by view. | Spend time on what limits the current shot. Lowering resolution cannot fix a Python or streaming stall. |
| Lighting, screen tint, decals, particles and bloom each affect brightness. | One physical scene-light domain, explicit emissive surfaces, one display transform. All special looks are named, switchable passes. | Night can be retuned without hand-compensating every object and distant window. |

### Compile once, assemble many views

The following records are proposed contracts for v2. They are intentionally independent of live raylib object pointers.

~~~text
SourceObject    stable ID, geographic anchor, transform, physical reference, revision
MeshPage        local bounds, vertex format, indices, submesh ranges, LOD error
Surface         class, base color, roughness, metallic, normal scale, coat, emission, maps
Instance        stable ID, mesh handle, surface overrides, pose, previous pose, flags
RoadPatch       deck ID, exact surface triangles, lane coordinates, receiver mask, edge links
Light           stable ID, transform, color, intensity, cone/range, priority, shadow eligibility
Cell            bounds, page references, instances, coarse proxy, probes, dependency hashes
RenderSnapshot  tick, environment, instance arrays, light arrays, event deltas
View            camera, previous camera, render size, output size, feature set, history key
~~~

- **Import** in metres with one canonical local coordinate system. Validate winding, zero-area faces, normal lengths, UV seams, tangent signs, bounds, custom IDs and dependencies. Keep a deterministic report for rejects and every fallback. Store meshes once and reference them from multiple cells. Retain the original source path and conversion recipe.
- **Cook** indexed geometry in object or cell-local space. Preserve discontinuities at UV, normal and material seams. Quantize only after comparing silhouettes and seam error. A 16-bit coordinate over 120 m has a step near 1.83 mm. Shared road boundaries need a common quantization grid or explicit seam vertices. Preserve full precision for thin or sensitive surfaces. Compute a measured simplification error for each LOD. Keep landmarks, intersection silhouettes and readable signs as constraints.
- **Page** visual data separately from gameplay. Keep the existing 120 m grid as a starting index, subdivide unusually heavy pages and aggregate sparse blocks into distant groups. Never duplicate a large object in every overlapping cell. Reference its bounds from neighbors, assign one owner and deduplicate visible IDs. Generate coarse roof and facade proxies offline with separate albedo and emission masks. Build optional local assets incrementally by content hash.
- **Stream** through absent → requested → CPU ready → GPU ready → retired. Worker threads/processes decode and prepare arrays. The graphics thread polls a bounded upload queue. Include a generation in every handle so stale work cannot replace a newer object. Keep a coarse parent until all required children are ready. Pin the current frame's references until the final mirror and main draw finish. Release by byte pressure and time since use, with separate quotas for geometry, reflection data and textures.
- **Update** broken props, changing lights, dirt, tire marks and construction through ID-addressed deltas. A fallen billboard updates its transform, shadow and collision reference once. Do not rebake a district to change one sign. Invalidate affected cached lighting at a controlled rate.
- **Submit** one contiguous packet per compatible pipeline, mesh and material group. Use instancing for repeats and indexed page ranges for static geometry. Start with NumPy and existing C bindings. Move only measured bottlenecks such as sorting, culling or command submission to a small native library. No per-triangle Python work in the live frame.

### A frame from scratch

~~~text
simulate fixed tick → extract current and previous state → interpolate display pose
                    → build main and auxiliary views from one snapshot
                    → test cell bounds, then objects, then choose projected-error LOD
                    → request missing pages, consume ready uploads within budget
                    → lock resources and build draw lists for all views
                    → update dirty shadow and reflection regions
                    → draw auxiliary views, main scene, reconstruction and display
                    → draw native-resolution UI once, retire pages, collect delayed timings
~~~

Use projected error in pixels approximately equal to world error × focal length in pixels / positive view depth for perspective, and world error × pixels per metre overhead. Use a conservative near bound and hysteresis. Base LOD on a stable reference resolution so dynamic scaling does not make geometry pulse. Use previous-frame occlusion conservatively only after frustum culling works. Disable it for abrupt rotations, teleports and newly exposed regions. Never wait synchronously for a visibility query.

A first vertical test should be a car moving past a lit bus shelter under a bridge. The deck anchors paint and curbs. The vehicle's previous pose supplies velocity. The shelter glass samples a resolved scene copy. The deck blocks the lamp from leaking to the wrong elevation. The rear mirror consumes the same bus pose. The far proxy stays until the street is ready. Save this short replay as a regression fixture with annotated image regions.


## Target hardware and camera-specific quality plan

**Release target for v2 — AAA visual quality at 3840×2160 and 60 real frames per second on an RTX 4070 Laptop GPU operating at 35 W.** This supersedes the generic High target above. All four cameras must pass independently. It is an engineering target, not a prediction. A median of 60 FPS with visible hitches fails. Score native and reconstructed 4K separately. Do not claim native success from a reconstructed frame or count generated frames toward the simulation and render target.

### What 35 W changes

The local driver reported 8,188 MiB and a 35 W default power limit. The current limit query returned unavailable. At 60 FPS the sustained GPU energy allowance is about 0.583 joules per frame. Native 4K means 8.29 million visible pixels per frame before overdraw. Reading and writing one RGBA16F surface once at that rate represents about 7.96 GB/s of logical traffic, before additional taps, depth, cache effects or compression. Treat full-screen passes as expensive. Fuse related operations, eliminate redundant copies, avoid full-resolution blurs and budget transparent foliage.

The following numbers are **proposed ceilings** for a first performance build. They describe overlapping CPU and GPU timelines. Measure end-to-end frame pacing too. Moving work to the CPU is only beneficial if it has spare time and does not starve the GPU under the laptop's shared thermal budget.

| GPU work, milliseconds | Top | Third person | In car | Helicopter |
|---|---:|---:|---:|---:|
| Visibility, depth, opaque base and material shading | 4.0 | 4.4 | 4.1 | 5.3 |
| Sun, local shadow updates and local illumination | 2.2 | 2.6 | 2.3 | 1.8 |
| Indirect shading, contact and reflections | 1.3 | 2.0 | 1.5 | 1.1 |
| Foliage, glass, sky, fog, water and particles | 1.8 | 1.8 | 1.6 | 2.5 |
| Mirrors or amortized city and probe updates | 0.5 | 0.6 | 1.8 | 0.9 |
| AA or reconstruction, grade, UI and presentation | 2.5 | 2.6 | 2.7 | 2.4 |
| **Total allocated** | **12.3** | **14.0** | **14.0** | **14.0** |

Aim for a CPU critical path under 12 ms including simulation and traffic synchronization 4 ms, extraction and culling 1.5 ms, preparation and uploads 1 ms, submission 3 ms, UI and audio 1.5 ms and 1 ms reserve. Profile GPU stages separately from submission. Use delayed query results and a frame ID so a driver stall is attributed to the correct work. Start with a 5.5 GiB application residency ceiling, including targets and transient staging. Check actual free headroom under desktop load. Evict high mips or unpinned far detail before exceeding a device-specific watermark.

### Four cameras, four visual priorities

#### Top — an animated architectural view

[![Inspect island shapes, roof shadows, the car outline and label overlap.](rendering/top.png)](rendering/top.png)

*Inspect island shapes, roof shadows, the car outline and label overlap.*

Keep native 4K as the first choice. Use orthographic pixel footprint to choose texture mips, roof details and shadow width. Spend detail on legible roofs, terrace furniture, planted beds, crisp arrowheads, medians, traffic and silhouettes. Collapse dense grass to overhead coverage and replace side-only relief, distant reflections and invisible vertical geometry with cheaper variants. Preserve real wall coverage where visible. Use a stabilized sun footprint and retain the existing subpixel camera correction. UI remains independent of scene filtering.

**Test** — pan diagonally at minimum speed, zoom through every ground transition, rotate a vehicle under a gantry and cross a bridge. Road stripes stay coherent. Roof edges and markers do not crawl. Flowers remain visible and moving shadows anchor actors without obscuring arrows.

#### Third person — the vehicle and its surroundings

[![At walking height, inspect the character outline, median face, road grain and repetitive planting.](rendering/foot.png)](rendering/foot.png)

*At walking height, inspect the character outline, median face, road grain and repetitive planting.*

Allocate the best contact, car clear coat, wheel normals, wet reflections and shadow resolution to the player and immediate street. Use wall-aware local probes and an anisotropic road texture. Keep brake lights, lane direction and the next crossing clear in motion. Choose traffic detail by screen coverage with priority for imminent overtakes. On foot transfer the near budget to faces, hands, shoes, cloth and pedestrian shadows. Use mild focus only when it does not erase driving cues.

**Test** — drive toward sunset, turn 180°, accelerate past a bus in rain, brake at a crowded crossing and exit on foot. Inspect disocclusion around the roofline, tire contact over slopes, hair edges, doors, held items, headlights and sign legibility.

#### In car — a stable road through a detailed cockpit

[![Compare dashboard detail against the hands, soft mirror, windshield edges and housing of the distant signals.](rendering/cockpit.png)](rendering/cockpit.png)

*Compare dashboard detail against the hands, soft mirror, windshield edges and housing of the distant signals.*

Keep the authored dashboard and instruments at output resolution. The captured Yugo has detailed interior art beside very dark simple hands, visibly separate circular smoke puffs, strong facade texture and a softer rear image. Match arm lighting to cabin light, add subtle contact at hands and wheel, and use soft depth-faded smoke. Separate glass and wiper masks from dashboard artwork. Keep eye adaptation driven by the road and sky. Avoid scene DoF on the driving view and avoid temporal history on moving dials.

The current rear target is 416×110 and `cockpit.py:mirror_pass` contains 1/8-second scheduling. Size mirrors from visible screen coverage with a cap. Prototype 30 Hz for the active mirror, lower for peripheral mirrors, with immediate updates on a head turn and a higher rate during reversing if affordable. Use the same light state, simplified draw lists, stable silhouettes and no recursive reflections. Take advantage of opaque dashboard coverage only after validating the exact artwork mask for each car.

**Test** — fast head turn, approaching headlights behind, reverse near a pedestrian, tunnel exit, rain and nighttime gauges. Inspect mirror latency separately from main FPS. A rear vehicle must never disappear because it is outside the forward frustum.

#### Helicopter — city form and atmospheric depth

[![Track the river into the horizon and compare the closest roofs with distant blocks.](rendering/flight.png)](rendering/flight.png)

*Track the river into the horizon and compare the closest roofs with distant blocks.*

Spend the budget on skyline, roof variety, river continuity, distant landmark silhouette, aerial perspective and moving traffic ribbons. Precompute block clusters with separate roof, facade and emissive channels. Use simplified solid roofs and directional facade captures before sprites. Preserve recognizable bridges and tallest landmarks beyond ordinary street-detail range. Select by projected size and oblique angle. Use coarser shadow footprints, reduced contact work, broad cloud shadows and depth-aware reduced-resolution haze. Reserve near detail for low flight and landing. A longer draw radius by itself cannot improve an overexposed skyline.

**Test** — take off behind a tall block, climb, yaw quickly across the river and dive toward a busy interchange. Check for empty blocks, incorrect sprite depth, white horizon bands, missing bridge traffic, roof swaps and a late burst of street uploads. Evaluate both panorama and near landing at 60 FPS.


### Native first, reconstructed 4K as a separate fallback

```mermaid
flowchart LR
   R["Replay identical route"] --> N["Native 3840 × 2160"]
   R --> D["3200 × 1800 or 2560 × 1440"]
   D --> V["Motion, depth and reactive masks"]
   V --> T["Reconstruct to 4K"]
   N --> H["Native UI and instruments"]
   T --> H
   H --> F["Compare 16.67 ms pacing, wires, text and rain"]
```

Compare [fine controls](rendering/cockpit.png), [wet-night edges](rendering/storm.png) and [roof edges](rendering/sharp.png). A sharper still that leaves trails in motion fails.

1. Measure the same replay at 3840×2160, 3200×1800, 2560×1440 and 1920×1080 with the output fixed at 4K. Record actual framebuffer and viewport sizes, CPU and GPU timelines and visible object counts. If GPU time barely changes, prioritize submission, simulation, streaming and shadow caches. If it scales with pixels, target overdraw, texture bandwidth and expensive full-screen shaders.
2. Keep the **native** profile at 3840×2160. First lower the resolution of fog, bloom, reflections and AO independently, cache far lighting, then reduce their refresh cost. Keep edge-aware upsampling. Preserve the visibility of signals, pedestrians, lanes and landmark silhouettes. If native still misses the target, record the miss.
3. For **reconstructed** output, give the world and presentation separate sizes in `present.py`. Start at 2560×1440, about 44% of native pixels, and test 3200×1800 for fine details. Keep interface, cockpit art, crosshairs and typography at 3840×2160. Correct mouse mapping and jitter units. Use slow recovery, fast reduction and hysteresis on delayed GPU timings. Freeze resolution during captures and avoid changing LOD at every scale adjustment.
4. Implement a spatial baseline first, taking guidance from [AMD spatial upscaling](https://gpuopen.com/manuals/fidelityfx_sdk/techniques/super-resolution-spatial/). For temporal reconstruction study [AMD's depth, velocity and reactive input requirements](https://gpuopen.com/manuals/fidelityfx_sdk/techniques/super-resolution-temporal/) and [NVIDIA Streamline](https://developer.nvidia.com/rtx/streamline). Treat SDK integration as a separate backend feasibility project. Do not promise DLSS or FSR SDK support in this GL 3.3 build. A custom fragment-based resolve needs history clipping, disocclusion tests, exposure compensation, reactive masks for lamps and water, and explicit handling of particles and foliage.
5. If the measured bottleneck persists, compare a native submission module using the same snapshot with the Python path. Consider a separate modern graphics backend while retaining raylib platform services only after measuring the remaining gap. A whole-game engine port is the last option.

### Acceptance protocol for 35 W

- Verify the laptop power profile, power telemetry under sustained load, thermal state, CPU behavior, clocks, adapter and display path. Use a confirmed 35 W configuration, a real 4K output and the packaged game with audio. Log both power and frame timestamps. Report average power over steady gameplay separately from peaks. Repeat after thermal equilibrium.
- Record a reproducible city route for each camera. Include dry noon, wet night, sunrise, high traffic, rapid turns and transitions. Run at least three repetitions after warm-up and a separate cold-load test. Use a 20-minute mixed-camera soak for heat and memory drift. Preserve population, weather, world revision, visual settings and simulation tick rate.
- Proposed steady-state gate per camera and condition is 60 real FPS or better uncapped, p95 at most 16.67 ms and p99 at most 20 ms, with every frame over 33.3 ms investigated. Verify paced delivery at 60 Hz separately. Report worst transitions and cold hitches alongside steady figures. Retest any driver reset, shader compilation, storage stall or page eviction spike.
- Art gate at native viewing size — compare fixed reference frames and moving sequences for silhouette stability, road and signal legibility, plausible material response, scale, atmospheric depth, contact and consistency across cameras. Include ordinary districts and low-detail assets. Reject gains that come from emptying traffic, blurring small text or hiding the skyline.
