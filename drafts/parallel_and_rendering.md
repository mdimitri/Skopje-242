# Parallel updates and mesh rendering: findings (build 1283, 2026-11-29)

Investigation only: no game source changed. Benchmarks and counters ran from outside the game.

## Today's setup
- Python 3.12.10 with the global interpreter lock; 20 logical CPUs; game uses about 1 core for the main loop.
- numpy 2.5.5 and cffi are installed. numba, Cython, mypyc, pybind11 are not. No C compiler (no Visual Studio, gcc, clang found).
- Vehicle AI already runs in its own process (src/trafficproc.py). The game spends about 1 ms per frame talking to it and waits 0.0-0.3 ms.
  The worker needs 18-22 ms per step at about 220-270 cars, so at 45-60 game fps it would answer less than once per frame and the cars coast in between.
- Pedestrians run on the main thread: Peds.update, 18 methods, about 870 lines, one person at a time; it reads and changes the world,
  the player, traffic, a shared random generator and raises game events.

## Frame budget (normal run, 4x/3x, Intel, last 30 s): 39 ms per frame, target 16.7
render 14.2, night 6.9, pedestrian update 3.6 (crowd thinned to 45%), transit 1.9, particles 1.6, HUD 1.4.

## Pedestrians in a second process: cost of moving their state (about 450-475 people)
| what is copied | cost per frame |
|---|---|
| all 53 fields: pack + unpack | 0.7 + 0.9 ms, one direction |
| 8 fields (position, heading, speed, height, animation, mode): pack + unpack | 0.25 ms |
A worker therefore has to own the full state and return only the slim part, as the traffic worker does. Expected gain at today's crowd:
about 3 ms of 39 (not measured; no prototype).

## Other routes past the lock
- Array form (numpy) for movement, neighbour search and ground height: single core but far less interpreter work; needs pedestrians stored as arrays.
- numba parallel loops: release the lock and use many cores, but need the array form first and a new dependency (download for every player).
- Own C extension: needs a prebuilt DLL shipped with the game.
- Free-threaded Python 3.13: not tested; support in the raylib bindings and other libraries not checked.
- Threads on the current object code: no gain, they would take turns on the lock.

## Drawing benchmark (hidden window, 200-triangle models, processor time to submit)
| method | 250 | 900 | 2000 | per model at 900 |
|---|---|---|---|---|
| one call per car, as the game draws bodies | 1.99 ms | 7.29 | 16.44 | 8.1 us |
| one call per person, as the game draws them | 0.59 | 2.19 | 4.93 | 2.4 us |
| game's Batch class (instanced, matrices one by one) | 1.03 | 3.46 | 7.62 | 3.8 us |
| array-built matrices, instanced (8 models) | 0.17 | 0.25 | 0.19 | 0.3 us |

## What is really on screen (chase view, s1, 4x/3x, 600 frames)
| | drawn per frame | different model+colour keys | different kinds |
|---|---|---|---|
| people | 96 | 94 | 83 |
| vehicles | 101 | 95 | 51 |
Top view: about 2 people and 13 vehicle models.

So instancing as the game is built now would merge almost nothing, and submitting those ~200 bodies costs only about 1 ms.
Instancing pays off only if colour and animation pose become per-instance data handled in the shader (shared base meshes).

## Suggested order
1. Night lights: build the light quads as arrays / instances (about 7 ms today).
2. Particles, ground marks, far shadows: same array approach.
3. Instancing for bodies with per-instance colour; later animation in the vertex shader. Matters more as the draw distance or crowd grows.
4. Pedestrians as arrays, then a worker process (or numba) for them.
None of these has been prototyped in the game, and 60 fps at 4x/3x is not assured.

## Scalable design (owner: think scalable, even if the gain today is small)
Judge each step by cost per extra 1000 people or vehicles, not only by today's frame time. Nothing here is prototyped.

1. One data layout. Vehicles and people as arrays (one array per field) instead of one Python object each. This is the base for every step below.
2. Shared memory. Put those arrays in multiprocessing.shared_memory with two buffers (workers write the next state, the game reads the last one).
   No packing or copying per frame, which removes the 0.7 + 0.9 ms per direction measured for full state.
3. Several workers. Split the map into regions; each worker updates the people and vehicles in its regions and reads a border strip of its neighbours.
   Rare, complex behaviour (events, player contact, fights) stays in the game process and is sent as small messages.
4. Compiled kernels over the arrays for neighbour search, ground height, movement and collision tests: numba (no lock, parallel loops) or an own
   C library shipped prebuilt. Decide after a prototype of one kernel.
5. Drawing from the same arrays: one instanced call per base mesh, with per-instance position, heading, colour and pose read on the graphics chip;
   animation in the vertex shader; levels of detail chosen in bulk.
6. Shadows, night lights, particles and road marks as instances from arrays too.

Proof of scaling for each step: run at 1x, 4x and a synthetic 10x crowd and report milliseconds per 1000 entities before and after.
First prototype suggested: instanced night lights (self-contained), then the pedestrian arrays with one compiled neighbour search.

## Night light detail by distance (owner, 2026-11-29: "cars have one beam at distance")
Today src/night.py Night._lights draws every lit car (not two-wheelers) with 2 beams, 2 headlight glows and 2 tail glows, at any distance,
limited to the nearest 110 traffic cars. Each beam is projected point by point in Python with three ground-height lookups.
Proposed: near the camera keep today's six pieces; beyond a distance threshold one wider beam, one headlight glow and one tail glow, all on the
centre line (half the pieces); farther still, glows only, no beam. Choose the threshold from the on-screen spacing of the two lamps, so the
change is not visible. The same rule belongs in Night._vehicle (tail light pools in the light map: one instead of two).
Not implemented or measured.
