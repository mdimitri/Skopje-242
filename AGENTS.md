# AGENTS.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

## Game technical context

- Never use „Лимка“ (including inflections, any capitalization or Latin transliteration) in game content, join codes or slang references. Rephrase in context. Run `python tools/check_text.py` after text changes.

- For each new game-related task or question, start with the [technical context index](technicalContext/README.md). Follow only the pages and sections relevant to the request. In the same chat, reuse context while current and reread affected sections if they changed or are no longer available.
- Answer from the technical context when it is sufficient. For edits, verify the target code or data and the interfaces the change relies on. If you need more evidence, follow the closest source pointers and widen the search only as needed. Current source takes precedence.
- Before finishing any game change, review the affected technical context and refresh its facts, source pointers, or durable design decisions in the same change when needed. Keep the index short and put detail in the relevant page. Changes that leave the context accurate need no documentation edit.
- Every push to `main` can trigger the launch-time update dialog for players on an older revision. Put at least one distinct, player-readable entry for that push under `## Тековно ажурирање` in `src/changelog_mk.txt`, in Macedonian using Cyrillic script, one change per line. Keep only the latest push's entry or entries in that section; copy them into the matching active-major history group and retain older entries in the archive. The updater diffs only the current-update section, then shows the grouped history.
- Group the active major release chronologically by sub-major band (`4.1` = versions `4.10`–`4.19`, `4.2` = `4.20`–`4.29`, and so on; apply the same pattern to later majors). The `.00`–`.09` versions belong to the `N.0` major archive. Keep the completed major-release archive at the end, oldest to newest, with entries such as `0`, `1.0`, `2.0`, `3.0`, `4.0`. When a new major starts, preserve the prior major's sub-major history under its archive entry before opening the new active-major groups.

## Ultra reference photography and revision cycle

All district workers follow this process for every building, including revisions.

1. Search broadly across accessible online sources in local languages and English, including public user submissions, listings, street views, historical photography, architectural portfolios, press, maps, aerials and plans. Respect access restrictions and permitted uses. Temporary storage does not change licence terms. Use photographs solely for visual guidance. Never ship them as textures or commit them.
2. Confirm identity from the location, neighbouring buildings and footprint. Seek every visible elevation, corners, roof, street approach, doorways, signs, street furniture, level changes, pavements, stairs, landings, railings and night views. For interiors also seek the entrance sequence, floor layouts, atriums, fixtures, counters, finishes and circulation between levels. Record source URLs, dates where known, observed dimensions, conflicts and inferred details. Keep private personal information out of records.
3. Keep permitted temporary copies in an isolated task folder outside the repo. Use a matched in-game camera for each reference angle where possible. Compare the captures against the sources for silhouette, proportions, bay count, levels, materials, lighting, access and nearby infrastructure. Correct discrepancies, regenerate, recheck collisions and capture again. Repeat until supported details agree or evidence runs out. Record unresolved differences and distinguish exterior-only and inferred interiors. An unreviewed first pass is not final.
4. After the last comparison remove the worker's temporary reference copies and derived contact sheets. Preserve user originals, source links, review notes and original in-game captures. Report any gaps to the integrating worker and do not claim a visual check that was not performed.

## Ultra surroundings and neighbourhood connections

Every worker owns the public space around each building as part of the same modelling and baking task. Follow real pedestrian and visual connections beyond the lot line to the next existing usable route or landmark, including features shared across neighbourhoods. Coordinate shared features by name, location and owner so the connection is built once, without gaps or duplicate scenery.

- Survey photos, plans, terrain and aerials for distinctive urban features of any kind. Include plazas, parks, pocket gardens, tree lines, planted medians, planters, courtyards, paths, sidewalks, crossings, steps, ramps, retaining walls, rails, fences, gates, bus stops, shelters, benches, bins, kiosks, signs, streetlights, public art, water features, pedestrian bridges, underpasses, overpasses, railway edges and other local landmarks. Preserve the small-house exclusions and avoid private grounds of skipped homes.
- Model the observed positions, materials, dimensions, grades, lighting and wear. Reuse shared trees, flags, breakable street furniture, existing road and rail systems where appropriate. Replace conflicting proxies and verify the resulting placement. Use loadable Ultra geometry, paving, collision and lighting metadata. Apply the RoadNet rulebook before any road-network or crossing change. Preserve traffic clearances, drainage, visibility and accessibility.
- Walk both ways from entrance to street and across every linking route, including stairs, ramps, bridge decks and lower paths. Inspect at foot and vehicle height, by day and night, with neighbouring chunks loaded and across LOD boundaries. Check surface continuity, railings, collision, buried or floating objects, overlapping pavement, tree placement and lighting. Capture the connected setting as well as the facade. Report uncovered or inferred elements and keep unfinished work on the progress map.

## Mall food courts

Include a walkable food court in every walk-in shopping centre. Check real tenant directories, photos and plans for its floor, access and layout. Mark inferred placements. Provide staffed counters with distinct working menus, shared seating, lighting, tray and table details, and clear circulation to stairs and exits. Register purchases through the existing shop and vendor systems only when the matching assets are installed. Test at the correct height, including insufficient funds, a successful order, payment and health changes, and leaving the counter. Check pedestrian loops, collision and nearby LOD in game.

## Private shops

Model private shops as exterior storefronts with closed collisions, including individual shops in malls. Only add an interior when it serves a critical gameplay function. Elektroelement qualifies because players can buy usable equipment that also spawns in the city. Test the actual interaction and its consequences. Keep public mall circulation and interactive food courts accessible. Use matching humorous aliases for individual shop signs and menus. Preserve mall names.

## Interior visual standard

For every new or revised building with an interior, including public buildings, shops, stations and malls, target a believable real place at walking height. Apply this standard to existing interiors whenever they are touched.

- Use verified exterior and interior photographs, plans and real dimensions where available. Record which rooms, finishes, lighting and circulation are inferred. Carry the exterior detailing through entrances, stairwells, landings, atriums and visible upper floors.
- Light the room from its actual fixtures, windows and skylights. Give luminaires visible housings and emitting surfaces, plausible colour temperature, falloff, diffuse bounce and a controlled response to daylight and weather. Keep night interiors legible. Block sunlight and rain beneath solid roofs. Check for light leaking through walls and floors.
- Ground people, furniture and architectural details with contact shadows and ambient occlusion. Show directional cast shadows where light is obstructed, with softness appropriate to the source. Use baked or dynamic lighting as appropriate. Uniform ambient fill alone is insufficient.
- Give glass, metals, painted surfaces, wood, textiles, stone and tiles distinct colour, scale, texture, normal detail, roughness and specular response. Reflect lights and surroundings on polished surfaces with angle-dependent strength and a stable fallback for off-screen reflections. Keep matte materials diffuse. Avoid flicker, swimming reflections and mirror-like floors without photographic evidence.
- Model seams, joints, edges, frames, recesses, hardware and small fixtures at true scale. Add plausible local wear and tear such as foot traffic, scuffs, chipped edges, dull patches, scratches, dust and grime around thresholds, corners and handrails. Match the site's age and maintenance. Avoid conspicuous repetition.
- Preserve entrance sightlines, working counters, clear stairs, railings, collision, camera limits and pedestrian routes. Keep all visible interior components detailed when the player is inside or approaching. Check the transition to distant LOD from both sides of each entrance.
- Before signing off, inspect actual in-game views in motion and at rest, in daylight and after dark, close to the floor, from eye level and at grazing angles. Check pedestrians and their shadows, reflections, exposure changes and transitions between rooms. Compare reduced settings and measure GPU cost against a matched baseline. Keep representative captures and test results outside the repository. Record and report remaining visual, access or performance gaps. A flat shader, a filter or a concept render alone does not pass.

## Live Ultra map

- List scheduled building IDs in `scheduled` for light pink footprints. When starting a site, move its OSM building ID and short label to `active` in `tools/ultra_progress.json`. Run `python tools/ultra_progress.py` immediately. During multi-site work use `python tools/ultra_progress.py --watch` to refresh the mosaic when the plan, catalog or world changes.
- For every Ultra world change, record the shell folder and its evidence in `evidence` using `photo` or `inferred` when known. Use inferred for a reconstructed primary facade or public interior. Remove the active entry only after integration and QC. Keep other workers' entries intact.
- After packing and before pushing, regenerate and inspect [the 8000 px map](ultra-progress.png), check any newly unmatched shells, and commit its changed PNG and plan with the change. The map uses the local world cache and the exact catalog manifests. If needed fetch the Ultra tag. Never commit the cache. Pink building fills are work overlays, not additional buildings.

## Minigame development standard

- Give every minigame a little Skopje charm. Build it into believable local props, gestures, neighbourhood habits, affectionate teasing in natural Macedonian and small callbacks to what the player actually did. Keep the world photorealistic and let quiet moments breathe. Review one recognisably local detail and one reactive moment in play.
- Wire every gameplay choice to an observable consequence, trade-off or recovery. Document what changes, how the player can tell and how to test the alternative. Keep accessibility, help and camera preferences free of penalties.

- Target photorealistic 3D presentation in every minigame, including revisions to older games. Apply this to the setting, actors and working objects. Use real scale, contact and cast shadows, ambient and directional light, HDR lighting with a controlled display transform, detailed meshes, material textures, bump or normal detail, roughness and reflections. Show plausible wear, grime, decay and cleaning where appropriate. Drive particles, spray, wetness and residue from the action. Preserve legible controls and local feedback. Inspect actual gameplay captures in motion, in close-up, at awkward angles and under different lighting. Check frame cost and reduced settings. Record shortcomings and distinguish measured results from targets. A concept render or a post-processing filter alone does not pass visual QC.

- At the start of every new minigame, immediately after the technical context index and before design or implementation, read the full [minigame development standard](sandbox/minigame-standard.md), including the cross-genre notes and lessons from earlier minigames. Consult the [illustrated Word edition](sandbox/minigame-standard.docx) for visual examples.
- Use section 11 to brief the activity. Match the depth and polish of Ajvar across neighbourhood integration, goals, controls and UI feedback, animation, graphics, sound, pacing, help, mistakes and recovery, dialogue, surprises, keepsakes and consequences. Adapt the mechanics to the activity’s genre. Define and run relevant playtests from the guide.
- Before completing each minigame, update both editions of the guide in the same change with new lessons from development, player feedback and QC. Name the minigame, explain what worked or needed correction and why, show how the lesson applies to another style of play, and include a concrete test. Preserve earlier lessons and distinguish tested behaviour from proposals.

## Road network rulebook

For every road-network build or algorithm adaptation, read and apply the user constraints in [`RoadNet rulebook/RoadNet rulebook.txt`](RoadNet%20rulebook/RoadNet%20rulebook.txt). Treat them as acceptance limits for road surfaces, markings, raised pedestrian areas, medians, traffic furniture, gantries, crossings, and vehicle behavior. Check the generated or adapted result against every applicable rule. When a rule is violated, attempt to adjust the algorithm and recheck. If it remains unsatisfied after reasonable attempts, report the specific rule, what was attempted, and the remaining limitation to the user; do not silently accept or claim compliance. Keep the rulebook as the canonical wording and update this instruction if its location changes.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

## Repo sync workflow (Claude and Codex)

- Every code or asset change ends on remote `main`: `git pull --rebase`, then `git push origin main` (no PRs).
- Before every push to `main`, after rebasing, check `assets/buildings/` for `*/*.glb` or `*/manifest.json`. If either exists, run `python tools/pack_ultra.py` without waiting for a reminder. Skip only when there are no local building inputs. Resolve any packaging or upload failure and rerun before pushing.
- The packager publishes new or changed Ultra ZIPs under a separate Git tag. If `assets/ultra.json` changes, review and commit it with the Macedonian release notes before pushing `main`. Keep raw building files and ZIPs off `main`. Repeat the check after any further rebase.
- Never leave work uncommitted at the end of a task.
- Run `git status` before bumping the build number; "Build N" commits must not leave untracked source or assets behind.
- Start each task with `git fetch` and rebase onto `origin/main`.
- If `git status` shows changes, inspect every path and always try to preserve and integrate all repository changes (source, assets, documentation, and patches) with the requested work, then commit the combined changes to `main`. Do not stop solely because the working tree is dirty. Keep the explicitly excluded user and generated state out of commits. Never discard or overwrite existing work; if a conflict or unclear ownership prevents safe integration, explain the specific blocker and ask how to proceed.
- Never commit `settings.json`, `saves/`, `output/`, `tmp/` or built world data.
