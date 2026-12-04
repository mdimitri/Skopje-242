# Traffic decision research

This note records practical rules considered for Skopje 242's ambient traffic. The implementation and rulebook remain authoritative.

## Observations at Kliment Ohridski

The current traffic system combines graph routes, lane selection, junction reservations, swept-footprint checks and recovery maneuvers. A previous 240-second diagnostic found four loop reports and one sustained stop for lane alignment on a short connector. Such counts are scenario-specific and are not citywide safety rates.

## Decision structure

1. **Plan before the junction.** Follow the marked movement when possible and look beyond short links so that the car is positioned for the next turn. Evaluate alternative routes if the planned lane or exit is unusable.
2. **Check the exit.** Hold before the junction if the destination does not have enough room for the vehicle to clear. Check across short internal links, and reassess if downstream vehicles stop.
3. **Resolve conflicts.** Compare actual intended paths and arrival times. Respect red signals, pedestrians and traffic already committed to the junction. Independent movements may proceed together.
4. **Follow at a safe gap.** Use the leader's speed, the gap and closing speed, and bound acceleration and braking. The Intelligent Driver Model is one practical reference. A model's parameters and timestep must be validated in this game.
5. **Use available space.** Try a modest steering alternative when a slow vehicle cannot follow its nominal curve. Check the vehicle footprint, other road users and road surface. Keep this recovery bounded so it does not turn into sustained off-road travel.
6. **Recover from blockage.** Look for a legal, clear exit before backing out or waiting. Track turns across a junction as a sequence rather than looking only at individual graph edges. Reject choices that complete an unintended reversal.
7. **Measure and retry.** Compare dense-flow samples after approaches fill, including stopped cars, time inside the junction, throughput, collisions, pedestrian conflicts, red-light crossings and unintended U-turns. Reset the scene and seed for each trial, then repeat with other seeds and network layouts.

## Applicable methods

- SUMO models movements through internal links, checks downstream storage before entry, and distinguishes vehicles with priority from conflicting movements. A no-block rule alone cannot resolve demand that persistently exceeds available capacity.
- MOBIL evaluates the benefit of a lane change and whether the target-lane follower would need excessive braking. This suggests checking the effect on both the moving car and its neighbors before accepting a gap.
- Autoware uses a decision sequence for intersection collision and stuck-vehicle detection. Its commitment point and decision hold time illustrate how to avoid repeatedly alternating between go and stop. A game needs its own collision and recovery rules.
- Monte Carlo tree search can explore interaction-aware choices, but its compute cost and uncertain predictions require careful bounds. The existing bounded graph search and small set of explicit recovery actions are a practical starting point for hundreds of simulated vehicles.

## Sources

- [SUMO intersection model and keep-clear rules](https://sumo.dlr.de/docs/Simulation/Intersections.html)
- [SUMO safety and simulation step length](https://sumo.dlr.de/docs/Simulation/Safety.html)
- [MOBIL lane-change model, Kesting, Treiber and Helbing](https://mtreiber.de/publications/MOBIL.pdf)
- [Intelligent Driver Model and IDM+, TU Delft paper](https://pure.tudelft.nl/ws/portalfiles/portal/72398801/FramewSimAV_vAuthorsFinal_corr.pdf)
- [Autoware intersection decision process](https://autowarefoundation.github.io/autoware_universe/latest/planning/behavior_velocity_planner/autoware_behavior_velocity_intersection_module/)
- [Monte Carlo tree search for driving behavior planning](https://arxiv.org/abs/2310.12075)
