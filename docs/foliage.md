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

## Excluded from this budget

No per-leaf geometry, additional grass layers, larger atlases, longer distance rings, per-blade physics, extra shadow passes, real-time reflections or new per-pixel lighting work.
