# QA review 2026-12-01 checklist

Each entry mirrors a paragraph in the original review. Checked entries have a source-level change; targeted checks and visual or playtest verification may still be useful. Unchecked entries have not yet been assessed or completed.

1. [x] wasd vozi/odi space ... tips no need for these, remove from the UI top
2. [x] you should not be able to change hero, each game is one hero specific, that is what the progress is saved, you can have multiple games with the same hero but they will be all saved under different slot
3. [x] hitting a light pole should lay it in the right direction on the road, the direction that it was struck, now it seems random or all in the same direction (Fallen posts now use the impact direction and sync it in multiplayer.)
4. [x] driving on the sidewalk is toooo slow, it should be just as fast as normal, but acceleration is 30% slower, and each time you hit the curb the speed drops and the car slightly jumps, a bit more than what it does now simulating realistic suspension curb hits (Raised pavement keeps normal top speed with 30% less throttle acceleration; new curb contacts cause a speed loss and small hop.)
5. [x] traffic lights glow during daytime need to be 50% brighter
6. [x] cars should make u-turns at the nearest point in the intersection, not going to the middle and making a turn around an invisible central point (U-turns use a tight steerable arc from the approach edge and check the sampled vehicle path.)
7. [x] police car needs flashers on the roof as boxes not just light glows, also blue and red flashers at the base of the windshield (Added roof and windshield flashers to the police car and van meshes.)
8. [x] cars that get blocked by others should try to swerver a bit around the blocking car and move past (Traffic now attempts to pass same-direction stopped or much slower cars when the path is clear.)
9. [x] small hits of the signs or lights should also damage the car slightly (Low-speed impacts with signs and tall road fixtures cause a small amount of vehicle damage.)
10. [x] horn is too loud, reduce by 30%
11. [ ] people should not walk all the time on the medians, try to go on the sidewalks
12. [ ] dumpsters should be on the sidewalks, never on the asphalt, no one bit
13. [ ] cars that almost touch or touch slightly should not stop completely, they should try to swerver and move around eachother even if they slightly bump
14. [x] cars merging on the same lane immediately give right of way to eachother without stopping, one slows down, one speeds up and they merge quickly
15. [x] when you honk pedestrians run away or jump away
16. [ ] some cars collide with eachother and their models intersect, this should not happen
17. [x] the menu needs an fps counter to be enabled, by default on ant is the middle top
18. [x] the radio icon needs to be 50% bigger as with the widgets to change songs, as you walk or drive 1-2-3-4-5 change stations (hit the same number to turn the radio off, as a toggle) and < > change songs (Radio is car-only, hides its icon while off, and uses the enlarged controls and station keys.)
19. [ ] buildings need procedurally added footpaths that exit from main doors and side doors and connect to sidewalks or other footpaths in a natural way forming a dense foot network that is on top of the osm, this way empty areas will have some foot paths to guide pedestrians to walk through easily
20. [ ] the trees need to be a bit more transparent, we will achieve this by making the leaves textures for the sprites more sparse with less leaves, cut them down by 50%, the ones that are already quite see-through should be cut down by only 10% progressively
21. [ ] when issuing a road crew on a lane, immediately render the traffic lines duller and washed out (by setting them from white over a time window of 3s) then as the road crew is spraying, they become white again as they were before, so this is new behavior. The person putting cones in front should be closer to the truck.
22. [ ] the transparent sprites of the dumpster and car pollution become not 100% transparent as the light turns to night, something with the lighting interferes with how they render. I Need these sprites to still be rendered 100% transparent at dusk and night, check the lighting effects.
23. [ ] the textures of the same class should seamlessly cycle through the various versions of each texture so to not have uniform texture patches that are very large. the variations should happen randomly and procedurally and at variable scales throughout the screen. We want to achieve randomness at various scales that looks natural, the tiles sampling different materials should overlap by blending and it should look seamless.
24. [x] the tires screeching should be louder by 70%
25. [x] when turning, the sensitivity winds the steering in a natural way, thats great, the same happens when you release a turning key, but the release should happen a bit quicker, speed the release up by 35%
26. [ ] i cannot crawl under big vehicle, the hero just plays crawl animation at the edge of the vehicle, i guess the npcs cant too
27. [ ] the helicopter searchlight should search a bit more random and respect lines of sight, also when multiple helis search you their searchlights should not be at the same spot
28. [ ] also at night the heli searchlight doesn't look realistic
29. [ ] the police should try and make more effective roadblocks with spikes that pop tires and roadblocking barricades respective to the wanted level
30. [x] police and army shoots at you at a distance, but tries to run to arrest you if you get too close (half a screen distance triggers a chase regardless) (Officers and soldiers now sprint into close arrests within the near-screen band.)
31. [x] when you die you lose all weapons too
32. [x] when you get busted, the pause is greater, the background is bluer and it lists your crimes and states that you are released on bail (like кривична пријава:.... пуштен со кауција од (#Денари) до судење). Some of the heroes can be released with less bail and this is stated like (пријателот (random Macedonian name) гарантира за тебе, ова да ти е последен пат!)
33. [x] when you get wasted and die the screen becomes redder and it lists the reason you died like застрелан, прегазен, удавен, паднат or others that trigger this. (Death now fades to a red screen and names the cause.)
34. [x] the time passes 50% slower than it does now at the same setting
35. [x] the firemen drag their hose end point with them (middle of the current team position), now the endpoint is anchored at the burning vehicle and when they leave the firetruck it has a loop going to the vehicle and coming back, it also needs to be ribbed and slightly zig-zag textured for realism. also a bit thicker. (The thicker ribbed hose now splits at the live team midpoint and follows each firefighter.)
36. [x] The spinny circle indicating progress in all cases needs to indicate the actual progress, and not spin continuously.
37. [x] the medics also carry a defibrillator and zap the died person. They need to have a red uniform with white patches and a red cross. (Paramedics carry a marked AED, use it during treatment, and wear the requested red-and-white uniform.)
38. [x] the police needs to be more aggressive when driving towards you, avoiding traffic quickly and with efficiency, ramming you slightly. (Pursuit cars start direct pursuit sooner, pass traffic through a clear side gap, and lightly ram the player car.)
39. [x] bridge connections with the roads are very messed up in all places, it needs to seamlessly connect with the same style of road on land, merging lanes with taper widening or narrowing. (Bridge mouths now share OSM cross-sections and asphalt style; eligible one-way lane changes taper through the approach/deck mesh.)
40. [x] walking and driving uphill is too slow, it needs to be 60% of normal. (Walking keeps a 60% uphill pace floor and vehicle slope drag is capped to preserve roughly that pace.)
41. [ ] bridge lights should originate at the bridge deck, not the river. Bridge barriers should form seamless barrier at the outer edge of the sidewalks.
42. [ ] Bridge side barriers should never overlap with the asphalt, always at the edge of a sidewalk. Cars should never have to hit barriers that are on the or along the asphalt lanes.
43. [ ] goce delcev underpass should have a non drivable median of concrete, and not raised terrain as it does now. also pedestrians should not be walking that or similar medians. In 3rd person the camera should lower more to mimic the low viewpoint as in top view. In top view the lowering of the camera should happen earlier before the car enters the underpass so you can see where you are going, now it comes too late and the animation shows the top content while you are driving the underpass and can hit something.
44. [ ] the krste misirkov boulevard going northbound has missing asphalt before the crossing, probably rendered under the terrain. Also the north slip lanes have terrain poking through the asphalt.
45. [ ] Similar situation with kiro gliogorov north and south entry points of the overpass, missing asphalt lanes
46. [ ] Vardar quay needs a running and cycling lanes along the water as the real quay does in Skopje. Starting from obedineti nacii most until most bliznak i novo lisice.
47. [ ] bulevar Makedonija - koco racin overpass needs lots of work to connect the approaches from all directions over and under seamlessly.
48. [ ] the lighting at night seems to interact with terrain in a bad way, this needs to be fixed and not be cut or interrupted by terrain changes.
49. [ ] when driving in 3rd person, the zoom should be proportional to the length of the vehicle with the current zoom being ok for cars and vans, but more zoomed out for longer vehicles, also be able to lower the camera a bit more than now.
50. [ ] At night, occlusion hides the headlight glows, but it also hides the beams which is unrealistic. the beams are still there whether you look at the source or not. reversing activates rear white lights.
51. [ ] Rear lights of long twisty vehicles are not at the correct position when turning, like they are not attached to the body.
52. [ ] the undercar neon glow should appear as from a longer stripe under the door opposed to  point. It should also be rendered nicer, now its some alieased large pixels that look ugly, and also perhaps tone their brightness down by 30%.
53. [ ] I didn't see garbate crew picking up dumpsters, did we break this ?
54. [ ] We need public service POIs clearly indicated on the 3D building meshes as the police stations and army bases, add the designs for every signle one of them and they should be all in Cyrillic and visible. Like hospitals, schools, kindergardens, clinics also need fencing and gates with security personnel (new npcs that punch you if you try to enter without reason, you have to talk or pay).
55. [ ] all vehicles need a Macedonian licence plate, it needs to start with a random city in Macedonia initial, 50% of them should be SK and then some random 3 or 4 digit number followed by a random 2 letters, all in cyrilic, eu style
56. [ ] the medical heli has two headlihgs? what? at night it needs a searchlight that is drivable if you hold ctrl and the arrows. it is not as bright as the police one, maybe 70% of it
57. [ ] the heli rotors need to spin at a visible revolution that speeds up when you takeoff and slows down after you exit it.
58. [ ] at night the distant buildings are also lit up
59. [ ] the faraway models from the heli are all grayish brown, didn't we decide that they will use the same texture as the real ones from that angle, and then turn into sprites with the same texture? which should be colored and also lit at night
60. [ ] the railroad bridge abruptly ends in michurin and it only remains as a baked rail line, this should be fixed and turned into a seamless rail line that then hugs the ground on a slightly raised berm, no items should be placed on top of the rail lines as to allow train to travel.  all train tracks need to connect correctly and normally, and end in the station in a tunnel that turns into an underpass with walking platform that can be made walkable from the outside or from the train somehow, figure out a way. the train bridge at east gate all also needs to merge with the raised berm with a rendered train track, not just a baked texture on the ground. rework all other bridges where the rail intersects with roads. add more cargo trains, cisterns and passenger trains.
61. [ ] in heli and 3d view, never render the rear half of the world, it should render as you turn your view or freely look, this saves on compute.
62. [ ] put more parked cars on the sidewalks in the city center, densify by 50% also figure out which parts are used as mini parking lots that need more parked cars. the periphery of the city or very large parking lots dont need to have so many cars as to not overload the model in areas that are generally empty in osm. So generally more parked cars near buildings and on sidewalks. This will also need to trigger driving to smartly avoid idiots that parked blocking parts of a lane by swerving into the oncoming lane.
63. [ ] make the bushes made out of sprites the same way as trees, generate 5-10 bush models.
64. [ ] the 3d terrain needs to extend till the end of the map, even though we are not rendering objects on it
65. [ ] rework the millennium cross model by looking up the size and shape online. do the same with the parliament building and the vlada government building. also render the kale fortress walls by looking up how they look like online and estimate their height accurately. Model the old postal office accurately using the brutalist architecture look and try your best to achieve accurate render looking up online what it looks like. add more detail to soboren hram and katolicka crkva.
66. [ ] wanted level seems to immediately reappear after arrest, something is buggy.
67. [ ] a jump from a roof doesn't kill you?
68. [ ] when you fight kids on a playground they run away in all directions.
69. [ ] Some building textures are bit transparent at night?
70. [ ] When you are wanted, pedestrian nps run away from you shouting funny quotes explaining the situation, at least 10 more per npc type for this situation ranged on the level of wanted they are running from.
71. [x] vehicles wheels seem to be slightly intersecting with the surfaces and rendered a bit under the asphalt, like 10cm or so which makes it look uncanny. (Ride height now checks every imported wheel contact point against the current surface.)
72. [x] add more horn styles (Added distinct procedural vintage and dual-tone horns and assigned them to vehicle groups.)
73. [ ] cops models seem like they have white boobs, what is that? make their model better and slightly more menacing
74. [ ] the heli should be more vulnerable, single nice hit in a building makes you 10% health, wobbly, smoky and shaky cam. the heli spotlight can be max 500m long and tapering
75. [ ] firement hose ends should reach their arms, and they should hold a nozzle, make this a bit more realistic
