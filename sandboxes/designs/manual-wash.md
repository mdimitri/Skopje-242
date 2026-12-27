# Manual wash | implementation and playtest checklist

Drive slowly into a marked bay in solo and press **3**. Buy time with **1–3**. Hold right mouse for detergent and left for water. Circle with **A/D**. Escape leaves the wash. The city pauses during the session.

## What to check on entry

- [x] Read the active car at the moment of entry. Carry the vehicle kind, colour index, personal paint flag, dents and burn fraction into the mesh.
- [x] Use the driven detail level with wheels attached. Use the same triangle positions for drawing and picking.
- [x] Show the model name in the purchase view and beside the timer. Compare a personal Yugo with a borrowed Niva and then try two paint indices on the same make.
- [x] Leave enough colour visible through the road film to identify the car immediately. Keep more dirt on the lower doors, sills and rims.
- [x] Retain the three plans, affordability check, up-front payment and one-star reward at 90%. Expiry and cancellation give no reward.

## Lance and spray

- [x] Attach the grip to the animated hand. Separate the handle, brass coupling, metal shaft, nozzle collar and pressure hose.
- [x] Loop slack below the grip and lift the feed clear of the central aiming area as the operator walks.
- [x] Pick from the camera, then check the line from the grip. If the roof blocks a shot, redirect the impact and reticle.
- [x] Intersect missed shots with the bay envelope. A floor shot creates a puddle without cleaning the vehicle.
- [x] Use a narrow water core and a wider, slower fan for soap. Animate individual jet filaments and entrained beads.
- [x] Scatter droplets tangentially and out from the impact normal. Apply gravity and air drag to overspray, with stronger drag for foam.
- [x] Continue droplets already in flight when the trigger is released.

## Detergent and runoff

- [x] Store grime, soap and water independently across local 10 cm cells. Score exposed surfaces so concealed mechanical parts do not count.
- [x] Feather detergent deposition out from the centre of the jet. Repeated passes build thickness up to saturation.
- [x] Distribute particle anchors by mesh triangle area. Vary their size, shade and sag phase. Shaded round particles stand proud of the panels and stretch as they descend.
- [x] Carry mobile liquid down the surface and sideways off flat sections. Vary the rate along the panel to form fingers of foam.
- [x] Let water travel faster than soap. Leave a thin residual film and decay it gradually.
- [x] Accumulate runoff at edges until drops detach. Preserve the water and soap proportions when transferring them to the floor.
- [x] Rinse soaped cells at triple speed. Reveal wet paint, moving rivulets and lamp glints through the thinning foam.
- [x] Track floor water and suds in separate layers. Spread each impact to adjacent cells, move it toward the two channels and remove it at the metal grates.
- [x] Let rinse water break down detergent. Leave mottled suds at puddle edges and moving highlights on wet concrete.

## Lighting and bay fittings

- [x] Suspend paired light strips above the wash lanes. Add lit wall fixtures, a ceiling, tiled lower panels, protective uprights and alignment stripes.
- [x] Give the payment cabinets recessed faces, lit indicators, programme buttons, a slot and coiled lines.
- [x] Reflect the overhead banks in the paint using the view direction. Brighten the central work area and darken the perimeter.
- [x] Project the actual vehicle and operator silhouettes onto the floor each frame. Soften their edges and check the feet while walking.
- [x] Finish the shadow pass before the main offscreen display pass so the HUD and scene share the correct target.

## Sound checks

Eight generated Foley cuts live in [assets/carwash](../../assets/carwash). Five continuous layers crossfade separately. Three short cues play on trigger transitions.

- [x] **click** fires once on press. Changing modes while holding pressure does not retrigger it.
- [x] **pump** rises with pressure and winds down after release.
- [x] **jet** carries the bright hiss of the water fan.
- [x] **foam** replaces it with a softer, lower spray.
- [x] **splash** grows louder and higher on the bodywork. Sweep across the boundary with the trigger held.
- [x] **drain** follows accumulated flow through the grates and can outlast the spray.
- [x] **release** marks the pressure cutoff.
- [x] **drips** plays after release and stops when the next burst starts.
- [x] Pan the spray and impact with the aim point. Respect the game's master, effects and mute settings on entry. Release all sounds and streams on exit.

## Verification and limits

Run `tools/test_carwash.py` from the repository root with the game runtime. For visual QC, sweep across two doors, release, walk around, rinse only the lower half, then spray the floor. Check the paint, silhouettes, clinging foam, free drops, drainage and audio transitions separately.

This is a real-time surface and particle approximation. The coating travels between sampled cells, and the floor uses a shallow grid. Detached particles deposit on the floor without checking every intervening triangle. Shadows cover the floor under the car and operator. The bay uses its own lighting, so compare colour identity under equivalent light. Wash fluid and grime are session-local.
