# Foliage work log

The target is improved street-level foliage within the existing frame budget. Use these IDs for follow-up commits. A check means implemented and checked in the scope below. Reopen an item on a visual or timing regression.

## Artwork

- [x] A01 Replace two palmate sprays with forked, open branches for plane and maple crowns.
- [x] A02 Replace two lobed sprays for oaks and thorn bushes.
- [x] A03 Replace two ovate sprays shared by linden and broadleaf shrubs.
- [x] A04 Keep two dense variants per changed family. Replacing all four opened excessive gaps.
- [x] A05 Compare narrow-leaf replacements. Reject the new sprays for hanging willows because they exposed the trunk and protruded beyond the curtain.
- [x] A06 Replace meadow slots 1 and 3 with finer upright blades.
- [x] A07 Replace seed-head slots 4 and 6 with flowering stalks.
- [x] A08 Replace straw slots 9 and 11 with dry summer clumps.
- [x] A09 Replace slots 12–15 with broad ground-hugging rosettes.
- [x] A10 Retain wider tufts in the other six slots after the first wide render showed excessive bare ground.

Slots are zero-based. The new artwork comes from two original generated transparent sheets. The game still uses the existing 256 px cells, edge treatment, derived material maps and mipmaps.

## Shape and placement

- [x] T01 Anchor the centre of folded spray bases on the parent branch in treegen.vfold_frond.
- [x] T02 Bias primary branch reach with the existing seeded asymmetry in _build_broadleaf.
- [x] T03 Rebuild assets/trees/lod.png with python tools/bake_tree_sprites.py. Check all 304 views for nonempty alpha.
- [x] B01 Lower spreading juniper and cotoneaster stem angles.
- [x] B02 Raise lilac, forsythia, dogwood and cherry laurel shoots.
- [x] B03 Vary spray lengths around each shrub and darken older interior growth in treegen.shrub.
- [x] B04 Reject curved shrub patch boundaries. The city trial triggered a full courtyard layout rebuild. Preserve treegen.pick because its bytecode contributes to the layout cache key.
- [x] G01 Break up straight dry bands using height and the existing flower drift in grass.grass_arrays.
- [x] G02 Group low broad leaves in colonies and bias straw towards dry patches.
- [x] G03 Vary height and width by growth habit. Keep seed heads above ordinary blades.
- [x] G04 Preserve root selection, mowing, exclusion masks and the four-slot variation groups.

## Verification

- [x] V01 Run python tools/test_foliage.py for deterministic grass, 3,600 and 7,200 roots on a full chunk, the disabled path, relative heights, folded stems, shrub triangle counts and distant views.
- [x] V02 Run python tools/test_mowing.py. All 13 tests passed.
- [x] V03 Compare unlit artwork, mixed variants and final shader renders. The flat test ground still shows gaps between clumps. Inspect these against the actual ground material before changing density.
- [x] V04 Alternate old and new draws in one GL context. No added draw passes, shader samples, instances or atlas space.
- [ ] V05 Full city validation remains open. Drive past a boulevard, walk a courtyard and approach riverside willows in both directions. Compare moving shadows, night lighting, reduced detail, LOD transitions and total frame times.

### Matched test scene

Baseline foliage from 42a06167. The scene uses fixed shrub seeds and bypasses patch selection. RTX 4070 Laptop GPU, 1280 × 720, 52 degree vertical field of view, daylight, animated wind, game tree and grass shaders. Four flat 120 m green chunks at high grass detail, three level-3 trees (plane, linden, willow) and three level-3 shrubs (privet, savin juniper, hawthorn). Camera positions (0, 2, 17) and (0, 0.82, 3.8). Local captures use old-wide, old-near, final-wide and final-near. The diagnostic scene omits buildings, traffic, terrain textures and the city shadow pass.

OpenGL elapsed time in ms per frame, 20 warm-up pairs then 80 alternating pairs of four frames. These are isolated GPU timings. They cannot establish city FPS or streaming cost.

| View | Baseline median | Final median | Baseline p95 | Final p95 |
| --- | ---: | ---: | ---: | ---: |
| Wide | 0.235 | 0.217 | 0.245 | 0.238 |
| Ground | 0.278 | 0.265 | 0.456 | 0.325 |

Two further runs used level-2 trees, grass detail 1 and night uniforms. Wide-view medians rose from 0.208 to 0.211 ms and 0.223 to 0.230 ms. Close medians moved from 0.209 to 0.211 ms and 0.224 to 0.221 ms. The largest increase was 0.0073 ms. Repeat in the city before drawing conclusions about reduced settings.

## Second visual review

- [x] G05 Spread roots across grass patches at 20% or greater coverage. Keep the existing random mask sampler on sparse verges. Apply road, building and slope exclusions after both samplers.
- [x] G06 Surround weeds and seed heads with shorter meadow blades. Vary height and root shade. Widen and lower distant grass as the extra instances fade out. Maintain the same maximum instance and root counts.
- [x] G07 Reject the alternative continuous grass texture. Its straight edges appeared as miniature hedges in the 17 m camera.
- [x] T04 Raise the lowest forks and vary branch tiers, shoot angles, spray size and the shade inside the crown. Darken the upper willow curtains. Rebuild the distant atlas.
- [x] T05 Check the four seeds of plane, linden, oak, maple and chestnut at levels 2–4. A low oak spray extended 41 cm below ground in the trial. All 60 revised meshes clear the ground at model scale.
- [x] B05 Stagger inner and outer shoot attachment along shrub stems and vary spray reach.
- [x] V06 Inspect matched wide, ground and walking views with the expanded materials and sun shadow atlas. Local image prefixes are first and lift. The scene uses a flat test lawn. Distant clumps, planar foliage and simplified shadow shapes remain visible.

A 120 m green test chunk at (0, 0) sampled every half metre had 4.6% of samples farther than 1 m from a root at high detail, down from 17.2%. At reduced detail this changed from 44.0% to 31.6%. This measures root spacing, not visible coverage. The grass regression test also checks margins, a building and a narrow verge.

Compared with 7b9fbd85 in the same isolated GPU test, now using 200 alternating pairs after warm-up. The timing scenes omit the ground material and shadow pass used in the visual review. Median time improved in three views. The reduced night close-up cost 0.010 ms more. All four p95 values rose slightly and the wide night run was noisy. City FPS remains unverified.

| View | Prior median | Revised median | Prior p95 | Revised p95 |
| --- | ---: | ---: | ---: | ---: |
| Day wide | 0.287 | 0.283 | 0.317 | 0.319 |
| Day close | 0.316 | 0.309 | 0.367 | 0.375 |
| Reduced night wide | 0.232 | 0.203 | 1.250 | 1.283 |
| Reduced night close | 0.178 | 0.188 | 0.244 | 0.260 |

## Excluded from this budget

No per-leaf geometry, additional grass layers, larger atlases, longer distance rings, per-blade physics, extra shadow passes, real-time reflections or new per-pixel lighting work.
