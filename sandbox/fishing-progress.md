# 20 • Риболов • Implementation log

Normal fishing only. The first playable version is in a80dc421. The numbered groups refer to the player's review and retain its scope. **Open** means proposed. Record the change, how to observe the outcome, and failed checks as each item lands. A scripted check does not imply a human playtest.

## Acceptance rules

1. Preserve the location and the cast all the way to the photograph. A nearby building, bridge, passer-by or obstruction should mean something.
2. Each choice changes the simulation. Record what the player can observe, what they trade away, and how to recover. Avoid buttons that only swap labels.
3. Skopjani notice a rod and start needling the angler. Give remarks to people in the street. Let the situation provoke the line and let the player reply or ignore it. Leave long quiet gaps, especially without people.
4. Keep a peaceful baseline. The player can watch the city, turn down help, or leave without catching anything. No compulsory parade of interruptions.
5. Apply the Ajvar standard for rigged contact, sound, materials, neighbourhood life, mistakes, keepsakes and consequences.

## Delivery order

### 1 • Place, posture and street life

- [ ] 01A Enter from the player's actual feet and facing. Keep the opposite neighbourhood, bridge geometry, pedestrians, vehicles, moving shadows, weather and clock. Verify a turn by comparing the skyline on both sides.
- [ ] 01B Unfold a chair on solid ground, sit, stand at bridge rails, sit on concrete steps, crouch in reeds. Inspect hands, knees, shoes, bucket, unpacking, scratches and stretches. Reject impossible positions and casts.
- [ ] 01C Look around while fishing. Test the Stone Bridge, GTC, Aerodrom, Karpoš, a sheltered underpass and a lake. Each should have its own current, ambient life and visibility.
- [ ] 12A Local hecklers. Test walking past a quiet player, a missed bite, a brag, a landing and a release. One speaker at a time. Give silence a benefit and answering a cost.

### 2 • Water and fish

- [ ] 02 Keep individual fish alive before the cast. Schools scatter, larger fish hold behind piers, investigate bait, compete, spook and tire. Show bubbles, silver flashes, wakes and jumps. Test клен, мрена, крап, карас, сом, скобуст and bait thieves with distinct feeding depths and behaviour.
- [ ] 03 Use moving water, eddies, depth and refraction, underwater terrain, suspended sediment and visibility through polarised glasses. Test city reflections, overlapping rain rings, line displacement, shoreline algae, foam, mud clouds and drips. A silhouette must belong to a real fish the player can hook.

### 3 • Cast, bait and fight

- [ ] 05 Open the bail, trap line, swing, load, release and spool out. Account for direction, timing, wind, splash and hook position. Recover from trees, bushes, rails, overshoots, lost bait and crossed lines.
- [ ] 06 Tear and roll bread, wet it, open corn, thread worms, mix groundbait and throw portions. Check dissolution, durability, nibbling and overfeeding.
- [ ] 08 Directional runs, stamina, rod bend, drag setting, winding by wheel or handle, pumping, jumping, standing, chair tipping, final runs and line recoil. A fish running downstream should feel different from a snag.

### 4 • The Vardar brings something

- [ ] 04 Frequent moving debris with physical contact. Bags load the line, bottles fake bites, branches catch hooks, foam obscures sight, leaves collect, packets pass harmlessly, rinds attract fish. Add a lost ball and its owner, slippers, a chair, a basket and recoverable tackle. Lift, steer, reel, work loose or cut away. Avoid invisible random failures.

### 5 • Land the actual catch

- [ ] 09 Guide the tired fish head-first into a submerged net. Let water drain, prevent escapes, secure slippery fish, remove the hook, weigh, measure, return or keep. An open bucket is a choice with consequences.

### 6 • Neighbours and animals

- [ ] 10 An animated neighbourhood cat watches, paws at line, tries bait, waits for an unattended bucket, steals a small fish and returns. Feeding, petting, bucket position, closing the lid and repeated visits change trust.
- [ ] 11 Bread draws pigeons. Shadows and dives scatter shallow fish. Crows steal lures. Dogs splash and shake. Add mosquitoes at dusk, dragonflies, frogs and a surfacing turtle. Use proximity, sound and sight.
- [ ] 12B Pensioner, gear collector, filming teenager, bad adviser, grandparent and child, sleeping angler, curious onlooker and rival. Unpack, eat, cast, compete, ask for help and leave. Trade bait, lend tools, untangle lines. Aim for 100 contextual lines with cooldowns and remembered stories.

### 7 • Atmosphere, controls and idle choices

- [ ] 07 Coffee, sandwich, phone radio, crumbs, sunglasses, logbook, conversation, photos, cat and rod stand. Occupied hands delay a strike. A big bite can interrupt lunch.
- [ ] 13 Layer current, pillars, bank, transport, footsteps, animals, rain, wind and echoes. Rod strain, reel drag, splash size, jacket, breathing and chair creaks should carry information. Provide equivalent cues with sound muted.
- [ ] 14 Fog, dew, midday glare, wind, rain, high debris after showers, thunder, sunset, mosquitoes, headlamp, night float, car headlights, streetlight reflections and cold hands.
- [ ] 15 Aim and counter with mouse, hold/release left, strike with left, wheel reel, right give line, middle look, A/D lean, W/S lift/lower, E interact, Tab tackle, H help and P photograph. Keep feedback beside the action. Test optional trajectory, tension, net depth, hazards and bite hints with no fish health bar.

### 8 • Memories, rewards and repeat visits

- [ ] 16 Save species, exact location, date, bait, weather, weight, length, records, oddities, stolen catches and favourite spots. Capture a 2048-square Skopje 242 hero postcard at the real location plus candid mishaps. Keep diary data independent of image files.
- [ ] 17 Bicycle wheel trophy, matching sock, three cats, growing tall tale, all species, dawn shift, five more casts after announcing departure, coffee record, cleanup day, returned tackle, a shared snag and a blank sunset trip. Each needs a real trigger and a repeat test.

## Evidence and open issues

### Bait revision • 2026-12-29

The first twelve faces shared too much of the same round silhouette. Use a different construction for each food. Compare a rectangular block of white brined cheese with the taper of the corn kernel and the open spiral of the burek. The worm uses a continuous segmented tube with a moving tail. The thirteenth choice, Ќебапче, favours мрена, lasts 28 seconds in mild current before distance adjustments and offers 1.49 seconds to strike. There are now 390 lines. Check all 13 in a standalone render and verify each event has five lines.

Visual references for hand-built geometry only include [Бучен Козјак](https://makedonskonajdobro.mk/product/53), [Дестан](https://www.skopjedailytours.com/destan-barbecue-restaurant/), [OpenMoji](https://openmoji.org/library/emoji-1FAB1/) and [Twemoji](https://github.com/twitter/twemoji/blob/master/assets/72x72/1fab1.png).

### First pass • 2026-12-29

- **01A, 01B, 01C, partial.** In solo play U uses the walking position and the nearest open direction. Turn with A/D, look around with middle drag, and use C on a bank to trade a steadier seated cast (31 m) for reach (40 m). A bridge keeps you standing. The projected ring tests the landing point again at release. The world continues while the angler is at the water. Compare the angle and skyline with the approach. Practice still has three fixed scenes. Steps, reed crouches, unpacking and the tour of all districts remain open.
- **12A, first implementation.** Only nearby walkers on the same level can speak. There are 28 lines for seven situations. A retort with E delays a pending bite by three seconds and invites a callback. Silence leaves the waiting time alone. Repeat with no walker and with a child or rider. Check the pause between comments. The timed reassurance and teasing are text, with no voice recordings.
- **06, first implementation.** Twelve hook models with animated faces, 11,520 triangles per body before eyes and accessories. Selection, drying out, splashdown, bite, loss and catch each have a shuffled deck of five original lines. The independent dialogue generator leaves the fish draw alone. A bait changes species weights, wait, durability and strike window. Compare bread with corn at 35 m in rain. Change bait or shorten the cast after wash-off. Physical bait prep and groundbait are still open.
- **Shared rig.** The sampled arms went from 3,780 to 12,996 triangles for hero 0 and from 4,760 to 15,696 for hero 2. Compare finger folds and wrist contact under the same steering and jar grips. The 24-hero mesh and cockpit render checks passed. This measures geometry, not perceived quality. Wrist extremes and full-body poses need separate review.
- **Checks.** Six workshop and fishing tests cover the trays, timing, cast length, dialogue decks and reply cost. Hidden render checks exercised all buttons, strike, landing, release, JPEG and replay. A 40-frame final-screen sample averaged 6.55 ms on this machine. That is a practice screen measurement. A bridge view showed the city, hook and tray together. The first scripted bank attempt stayed in walking mode. Suppress scripted walking and retry the offer once available. The map-data probe accepted both bank and bridge, but a successful seated city view and live frame cost remain unverified. Keep future QC to isolated rendering unless the player requests a launch.
- **Next.** Continue with phases 2–8 above. Fish visible under silt, physical snags, debris, birds and the thieving cat remain open.
