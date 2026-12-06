"""Verify vehicle-specific suspension profiles, physics signs, curb/landing response, and player-only scope."""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import actors
import cockpit
import gl3d
import settings
import suspension
import vehicles


def _kind(name):
    return vehicles.IDS.index(name)


def test_profiles():
    for k in range(vehicles.N):
        for col in (0, -1):
            pr = suspension.profile(k, col)
            assert all(math.isfinite(x) for x in pr[:-1]), f"non-finite profile for {vehicles.IDS[k]}"
            assert pr.wn_z > 0 and pr.wn_p > 0 and pr.wn_r > 0
            assert pr.max_z_dn > 0 and pr.max_z_up > 0 and pr.max_p > 0 and pr.max_r > 0
            assert pr.lean_in == (k in vehicles.BIKES)

    yugo = suspension.profile(_kind("Zastava Yugo"), 0)
    two_cv = suspension.profile(_kind("Pachuvka 2CV"), 0)
    cupra = suspension.profile(_kind("Seat Leon Kupra"), 0)
    cupra_striped = suspension.profile(_kind("Seat Leon Kupra"), -1)
    g_class = suspension.profile(_kind("Mercedes G Politichar"), 0)
    bus = suspension.profile(_kind("JSP Dvokatnik"), 0)
    semi = suspension.profile(_kind("Tir Rinfuz"), 0)
    btr = suspension.profile(_kind("BTR-80"), 0)
    passat_roof = suspension.profile(_kind("Passat Dijaspora"), 0)
    passat_plain = suspension.profile(_kind("Passat B6 TDI"), 0)

    # Soft classics vs sporty / lowered
    assert two_cv.roll_gain > yugo.roll_gain > cupra.roll_gain > cupra_striped.roll_gain
    assert yugo.wn_r < cupra.wn_r < cupra_striped.wn_r

    # Tall SUV / double-decker bus sway more than sporty hatch
    assert g_class.roll_gain > cupra.roll_gain
    assert bus.roll_gain > cupra.roll_gain

    # Heavy vehicles oscillate slower than light compacts
    assert bus.wn_z < yugo.wn_z
    assert semi.wn_z < yugo.wn_z
    assert btr.wn_z < yugo.wn_z

    # Top-heavy roofload increases roll sway
    assert passat_roof.roll_gain > passat_plain.roll_gain


def test_physics_responses():
    dt = 1.0 / 60.0

    # 1. Acceleration squat -> nose up (p > 0)
    s = suspension.Suspension(_kind("Zastava Yugo"), 0, 0.0)
    for _ in range(30):
        s.step(dt, a_lon=7.5, a_lat=0.0, gz=0.0, road_pitch=0.0, vf=8.0)
    assert s.p > 0.03, f"expected nose-up squat on accel, got p={s.p}"

    # 2. Hard braking dive -> nose down (p < 0), then stop rebound -> brief nose up
    for _ in range(25):
        s.step(dt, a_lon=-28.0, a_lat=0.0, gz=0.0, road_pitch=0.0, vf=5.0)
    assert s.p < -0.05, f"expected nose-down dive on brake, got p={s.p}"
    peak_rebound = -1.0
    for _ in range(90):
        s.step(dt, a_lon=0.0, a_lat=0.0, gz=0.0, road_pitch=0.0, vf=0.0)
        peak_rebound = max(peak_rebound, s.p)
    assert peak_rebound > 0.005, f"expected soft rebound after stop, peak={peak_rebound}"
    assert abs(s.p) < 0.015, f"expected pitch to settle near 0, got p={s.p}"

    # 3. Right turn (a_lat > 0): 4-wheeler rolls left (r < 0), bike leans right (r > 0)
    suv = suspension.Suspension(_kind("Mercedes G Politichar"), 0, 0.0)
    bike = suspension.Suspension(_kind("Glovo Skuter"), 0, 0.0)
    for _ in range(35):
        suv.step(dt, a_lon=0.0, a_lat=10.0, gz=0.0, road_pitch=0.0, vf=12.0)
        bike.step(dt, a_lon=0.0, a_lat=8.0, gz=0.0, road_pitch=0.0, vf=10.0)
    assert -0.14 < suv.r < -0.055, f"expected toned-down SUV outward roll on right turn, got r={suv.r}"
    assert bike.r > 0.12, f"expected bike to lean inward (right, r>0) on right turn, got r={bike.r}"

    # 4. Curb climb on front-right corner: compresses heave, kicks nose up and leans left
    c = suspension.Suspension(_kind("Golf Dvojka"), 0, 0.0)
    c.step(dt, a_lon=0.0, a_lat=0.0, gz=0.14, road_pitch=0.0, vf=6.0, curb_hits=1, speed=6.0)
    assert c.z < -0.05, f"expected heave compression on curb climb, got z={c.z}"
    for _ in range(4):
        c.step(dt, a_lon=0.0, a_lat=0.0, gz=0.14, road_pitch=0.0, vf=6.0)
    assert c.p > 0.005, f"expected front curb hit to kick nose up, got p={c.p}"
    assert c.r < -0.005, f"expected right curb hit to roll body left, got r={c.r}"

    # 5. Steady uphill slope should not compress heave
    hill = suspension.Suspension(_kind("Mercedes 190"), 0, 0.0)
    slope = 0.12
    vf = 10.0
    gz = 0.0
    for _ in range(60):
        gz += vf * math.sin(slope) * dt
        hill.step(dt, a_lon=0.0, a_lat=0.0, gz=gz, road_pitch=slope, vf=vf)
    assert abs(hill.z) < 0.005, f"steady slope should not trigger heave bump, got z={hill.z}"

    # 6. Landing compression and rebound
    land = suspension.Suspension(_kind("Lada Niva"), 0, 0.0)
    land.step(dt, a_lon=0.0, a_lat=0.0, gz=0.0, road_pitch=0.0, vf=5.0, landing_imp=4.0)
    min_z = land.z
    for _ in range(20):
        land.step(dt, a_lon=0.0, a_lat=0.0, gz=0.0, road_pitch=0.0, vf=5.0)
        min_z = min(min_z, land.z)
    assert min_z < -0.06, f"expected landing compression, min_z={min_z}"


def test_player_only_scope():
    b1 = actors.Body(0.0, 0.0, 0.0, _kind("Zastava Yugo"), 0)
    b2 = actors.Body(10.0, 0.0, 0.0, _kind("Golf Dvojka"), 0)
    assert b1.susp is None and b2.susp is None

    # Minimal dummy Sim methods test for _board and exit_car lifecycle
    sim = object.__new__(actors.Sim)
    sim.walker = None
    sim.weapon = None
    sim.guns = {}
    sim.car = b1
    sim.mode = "car"
    sim.riding = None
    b1.susp = suspension.Suspension(b1.kind, b1.color, 0.0)

    # Boarding b2 clears b1.susp and leaves b2.susp fresh (None until stepped)
    sim._board(b2)
    assert b1.susp is None
    assert b2.susp is None
    assert sim.car is b2

    # Exiting clears b2.susp
    b2.susp = suspension.Suspension(b2.kind, b2.color, 0.0)
    sim.w = type("W", (), {"edges_near": lambda self, x, y, r: ()})()
    sim.exit_car()
    assert b2.susp is None
    assert sim.mode == "foot"


def test_cockpit_motion_and_coverage():
    cp = cockpit.Cockpit(ROOT)
    car = actors.Body(0.0, 0.0, 0.0, cockpit.YUGO, 0)
    car.susp = suspension.Suspension(car.kind, car.color, 0.0)
    cp.select(car)
    sw, sh = 1920.0, 1080.0

    # At rest
    dx, dy, rot, zoom = cp._motion(sw, sh)
    assert dx == 0.0 and dy == 0.0 and rot == 0.0 and abs(zoom - 1.035) < 1e-6

    # Acceleration: zooms out slightly and shifts up
    car.susp.p, car.susp.r, car.susp.z = 0.08, 0.0, 0.0
    dx, dy, rot, zoom_acc = cp._motion(sw, sh)
    assert zoom_acc < 1.035 and dy < 0.0

    # Braking: zooms in slightly and shifts down
    car.susp.p, car.susp.r, car.susp.z = -0.09, 0.0, 0.0
    dx, dy, rot, zoom_brk = cp._motion(sw, sh)
    assert zoom_brk > 1.035 and dy > 0.0

    # Right turn (susp.r < 0): cabin tilts CCW (rot < 0) and shifts right (dx > 0)
    car.susp.p, car.susp.r, car.susp.z = 0.0, -0.09, 0.0
    dx, dy, rot, _ = cp._motion(sw, sh)
    assert rot < 0.0 and dx > 0.0

    # Worst-case viewport corner coverage across zoom levels: no screen corner ever falls outside the interior plate
    for z_slider in (0.5, 1.0, 1.5, 2.0):
        cp.zoom = z_slider
        lim = cp._max_yaw(sw / sh)
        for yaw in (-lim, lim):
            cp.yaw = yaw
            plate = cp._plate(sw, sh)
            for p_val in (-0.15, 0.15):
                for r_val in (-0.15, 0.15):
                    for z_val in (-0.15, 0.15):
                        car.susp.p, car.susp.r, car.susp.z = p_val, r_val, z_val
                        dx, dy, rot, zoom = cp._motion(sw, sh)
                        a = math.radians(-rot)
                        ca, sa = math.cos(a), math.sin(a)
                        for sx, sy in ((0.0, 0.0), (sw, 0.0), (0.0, sh), (sw, sh)):
                            vx = (sx - (sw * 0.5 + dx)) / zoom
                            vy = (sy - (sh * 0.5 + dy)) / zoom
                            wx = sw * 0.5 + vx * ca - vy * sa
                            wy = sh * 0.5 + vx * sa + vy * ca
                            assert plate.x <= wx <= plate.x + plate.width, (
                                f"horizontal edge exposed (zoom={z_slider}): wx={wx} not in [{plate.x}, {plate.x + plate.width}]"
                            )
                            assert plate.y <= wy <= plate.y + plate.height, (
                                f"vertical edge exposed (zoom={z_slider}): wy={wy} not in [{plate.y}, {plate.y + plate.height}]"
                            )

    # FOV 0.7x unzoom at 1.0x and 1:1 perspective pan match
    fov1 = cp.fov_for_zoom(1.0)
    assert abs(math.tan(math.radians(fov1) * 0.5) / math.tan(math.radians(48.0) * 0.5) - (1.0 / 0.7)) < 1e-6
    assert abs(cp.fov_for_zoom(1.0 / 0.7) - 48.0) < 1e-6
    assert settings.DEFAULTS["cockpit_zoom"] == 1.0

    # GPS rect stays finite and inside screen
    cp.zoom = 1.0
    cp.yaw = 0.0
    gps = cp.gps(sw, sh)
    assert 0 < gps.x < sw and 0 < gps.y < sh and gps.width > 0 and gps.height > 0


def test_door_leaf_excludes_plates():
    for name in ("Zastava Yugo", "Golf Dvojka", "Mercedes 190"):
        k = _kind(name)
        pos, _uv, _col = gl3d.car_arrays(k, 0, steer_wheels=True, door="leaf")
        assert len(pos) > 0
        hx, dl = vehicles.door_geom(k)
        # License plates sit at the extreme nose (+L/2) and tail (-L/2), far outside the driver's door span.
        assert float(pos[:, 0].min()) > hx - dl - 0.35, f"{name} door leaf leaked rear vertices: min_x={pos[:, 0].min()}"
        assert float(pos[:, 0].max()) < hx + 0.35, f"{name} door leaf leaked front vertices: max_x={pos[:, 0].max()}"


if __name__ == "__main__":
    test_profiles()
    test_physics_responses()
    test_player_only_scope()
    test_cockpit_motion_and_coverage()
    test_door_leaf_excludes_plates()
    print("OK: all suspension tests passed")
