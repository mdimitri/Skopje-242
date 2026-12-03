# Skopje 242 — Continuous Improvements Log

Baseline captured at `v5.06` (`Build 1543`, commit `28abd90`, RTX 4070 Laptop GPU, `1920x1080`, `data/cache/world`):
- **Chase Driving (`wave1_chase_base`)**: `32.36 ms` mean (`30.9 fps`), median `31.35 ms`, p95 `47.15 ms`, worst `100.15 ms` (hitch frame 68: `render._draw_vehicle_models 46.2 ms`), `startup_s: 31.91 s` (`Sim + pavement grid + emergency routing 15.37 s`), GPU `scene: 6.85 ms`, `before sun: 1.50 ms`, `stream: 1.34 ms`, `composite: 0.50 ms`.
- **Chase Foot (`wave1_foot_base`)**: `34.73 ms` mean (`28.8 fps`), median `32.01 ms`, p95 `50.04 ms`, worst `87.11 ms` (`render._draw_vehicle_models 44.6-48.8 ms`), `startup_s` includes `Sim + pavement grid + emergency routing 22.09 s`.
- **Multi-District Traffic Audit (`logs/traffic_wave1_base.jsonl`, 3 seeds × 3 districts)**:
  - `Центар`: `runover: 2` (seed 2), all other faults `0` across seeds 1–3.
  - `Карпош`: `jam: 5` (seed 1), `uturn: 6, 8, 11` (total `25`), `loop: 0, 1, 2` (total `3`).
  - `Аеродром`: `jam: 12, 11, 17` (total `40`), `tailgate: 1` (seed 1).

## Improvements

| ID | Target Ver | Category | Symptom & Root Cause | Fix & Files | Verification |
| --- | --- | --- | --- | --- | --- |
| `#00001` | `v5.07` | CPU Perf / Tooling | `tools/perf.py` took window focus during captures and skipped `gpu_choice.prepare()` on launch; `Selfie.tunnel` iterated every underpass polyline segment per frame (`0.382s / 240 frames`). | Added `--background` hidden/unfocused flags + `gpu_choice.prepare()` in `tools/perf.py`; cached `_camera_path` AABB `(x0, y0, x1, y1, P, roof, cum)` in `Selfie.tunnel` (`src/selfie.py`). | `perf.py --background --frames 360` completed cleanly on RTX 4070 without stealing focus (`32.36 ms` baseline). |
| `#00002` | `v5.08` | Visual/Model / Bug | Vehicles used generic bumper offsets for registration plates instead of GLB trim mounts, and `test_bellows_joins_both_sections_at_full_lock` checked raw triangle counts (`6825 < 6861` on `articulated_bus.glb`) instead of section spans. | Added `carmesh.plate_mounts` + `mounts=` in `gl3d.car_arrays` / `livery.plate_mesh`; updated `test_bellows_joins_both_sections_at_full_lock` (`tools/test_traffic_recovery.py`) to verify non-empty sections and `front` x-span > `rear` x-span. | `test_bellows_joins_both_sections_at_full_lock` + `test_all_car_indicator_mounts_stay_on_their_light_cluster_side` passed (`2/2` in `0.355s`); audited all 100 GLB models. |
| `#00003` | `v5.09` | Traffic | Turning traffic cars only triggered `_step_clear` swept-footprint checks on lane changes (`lcd > 0`) or articulated vehicles, risking side-swipe clips with lane-straddling buses (`vehicles.STYLE == "bus"`). | Built a 3×3 `bus_cells` spatial set around buses in `Traffic.update` (`src/actors.py`) so approaching/turning cars run `_step_clear` near buses. | `ArticulatedBusTest` passed (`11/11` in `0.115s`). |
| `#00004` | `v5.10` | Bug | `convo.allowed(tid, lang)` (`src/convo.py:18`) indexed `L.TREES[tid]` without checking `tid is None`, crashing `Peds.update` (`KeyError: None`) when a pedestrian approached without a pre-assigned story tree. | Guarded `tid in L.TREES` in `convo.allowed` (`src/convo.py`), checked `not p.convo_tree` in `Peds.update` (`src/actors.py`), and aligned `tools/test_ped_encounters.py` with `convo.opener`. | `test_ped_encounters.py` + `test_convo.py` passed (`2/2` + `5/5`). |
| `#00005` | `v5.11` | Bug | `actors.fly()` (`src/actors.py:601`) raised `AttributeError: 'Body' object has no attribute 'spot_yaw'` when piloting a helicopter constructed as a base `Body`. | Initialized `self.spot_yaw = 0.0` and `self.spot_pitch = 0.28` in `Body.__init__` (`src/actors.py`). | `test_road_network.py` passed (`42/42` tests in `2.306s`). |
