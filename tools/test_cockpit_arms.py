"""Verify cockpit_arms per-hero meshes (all 24 heroes), 10-15s random stance switching, steering, smoke, and GPU rendering."""
import math
import random
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np
import pyray as rl

import characters
import cockpit_arms
import vehicles


def test_all_hero_meshes():
    n_heroes = len(characters.LIKOVI)
    assert n_heroes >= 20, f"Expected all playable heroes, got {n_heroes}"
    styles = {}
    for lik in range(n_heroes):
        rig = cockpit_arms.build_hero_arm_mesh(lik)
        old_triangles = {0:3780, 2:4760, 10:4760, 16:4580}
        assert len(rig["pos"]) // 3 >= 3 * old_triangles.get(lik, 3780), f"Hero {lik} mesh too small"
        assert len(rig["pos"]) % 3 == 0
        assert np.all(np.isfinite(rig["pos"]))
        assert np.all(np.isfinite(rig["nrm"]))
        assert np.any(rig["is_ember"]), f"Hero {lik} missing cigarette ember vertices"
        styles[rig["style"]["key"]] = rig["style"]

    assert styles["kumplung"]["glove"] is True
    assert styles["kumplung"]["nail_col"] is None
    assert styles["bilder"]["wide"] > 1.35
    assert styles["fitka"]["wristband"] is True
    assert styles["doktor"]["bare_fore"] is False
    for fkey in ("shmizla", "maca", "influenserka", "administratorka"):
        assert styles[fkey]["female"] is True and styles[fkey]["nail_col"] is not None
        assert styles[fkey]["bracelet"] is True
    print(f"[OK] Built and verified high-LOD arm/hand/finger/cigarette meshes for all {n_heroes} heroes.")


def test_stance_switching_10_to_15s():
    arms = cockpit_arms.CockpitArms(rng=random.Random(242))
    seen = {arms.stance}
    switches = 0
    since_switch = 0.0
    dt = 0.05
    prev = arms.stance
    for _ in range(int(180.0 / dt)):
        arms.step_stance(dt)
        since_switch += dt
        if arms.stance != prev:
            assert prev != arms.stance
            if switches > 0:
                # Hold time + transition time should be within [10.0, 15.0 + TRANSITION_S + dt]
                assert 10.0 - dt <= since_switch <= 15.0 + cockpit_arms.TRANSITION_S + 2 * dt, (
                    f"Unexpected switch interval: {since_switch:.2f}s"
                )
            switches += 1
            seen.add(arms.stance)
            prev = arms.stance
            since_switch = 0.0
    assert switches >= 10, f"Too few stance switches in 180s: {switches}"
    assert seen == {cockpit_arms.TWO_HANDS, cockpit_arms.LEFT_ONLY, cockpit_arms.WINDOW_CIG}, f"Missed stances: {seen}"
    print(f"[OK] Verified 10-15s random stance switching ({switches} switches, all 3 stances visited).")


def test_honk_reactions():
    arms = cockpit_arms.CockpitArms(rng=random.Random(242))
    car = SimpleNamespace(wheel=0.0, speed=10.0, braking=False, honk_t=0.0)
    seen = set()
    for _ in range(12):
        # Reset honk_t to 0, then trigger fresh honk rising edge (1.2)
        car.honk_t = 0.0
        arms.step_honk(car, 0.05)
        car.honk_t = 1.2
        arms.step_honk(car, 0.05)
        assert arms.honk_kind in (cockpit_arms.HONK_SLAM, cockpit_arms.HONK_BIRD)
        seen.add(arms.honk_kind)
        # Advance through completion
        t_left = arms.honk_dur
        while t_left > 0:
            car.honk_t = max(0.0, car.honk_t - 0.05)
            arms.step_honk(car, 0.05)
            t_left -= 0.05
        assert arms.honk_kind == cockpit_arms.HONK_NONE
    assert seen == {cockpit_arms.HONK_SLAM, cockpit_arms.HONK_BIRD}, f"Expected both honk animations, got {seen}"
    print("[OK] Verified random honk animation choice (horn slam & windshield bird flip) and completion.")


def test_gpu_render_and_smoke():
    rl.set_trace_log_level(rl.LOG_WARNING)
    rl.set_config_flags(rl.FLAG_WINDOW_HIDDEN)
    rl.init_window(640, 360, "test_cockpit_arms")
    try:
        arms = cockpit_arms.CockpitArms(rng=random.Random(7))
        car = SimpleNamespace(wheel=0.0, speed=12.0, braking=False, honk_t=0.0)
        plate = rl.Rectangle(-640 * 0.115, -0.06 * 360, 640 * 1.23, 360 * 1.12)

        for lik in (0, 2, 10, 16):  # kumplung, mile, doktor, bilder
            for st in (cockpit_arms.TWO_HANDS, cockpit_arms.LEFT_ONLY, cockpit_arms.WINDOW_CIG):
                arms.stance = st
                arms.prev_stance = st
                arms.blend = 1.0
                for step in range(4):
                    car.wheel = math.radians(-20 + step * 15)
                    car.braking = (step == 3)
                    t = step * 0.1
                    arms.render_pass(lik, car, t, 0.05, 0.15)
                    rl.begin_drawing()
                    rl.clear_background(rl.Color(40, 50, 60, 255))
                    arms.draw_overlay(plate, t, 0.15)
                    rl.end_drawing()
                assert len(arms.smoke) > 0, "Expected smoke particles to spawn"
                eu, ev = arms.ember_uv
                assert 0.0 <= eu <= 0.5 and 0.3 <= ev <= 0.95, f"Ember UV out of bounds for stance {st}: {arms.ember_uv}"

        # Also exercise both honk animations on GPU
        for h_kind in (cockpit_arms.HONK_SLAM, cockpit_arms.HONK_BIRD):
            arms.trigger_honk(h_kind)
            for step in range(6):
                arms.render_pass(2, car, step * 0.08, 0.08, 0.0)
                rl.begin_drawing()
                rl.clear_background(rl.Color(40, 50, 60, 255))
                arms.draw_overlay(plate, step * 0.08, 0.0)
                rl.end_drawing()

        # Also exercise helicopter in-cabin arms (right hand on joystick, left smoking & fidgeting)
        heli = SimpleNamespace(kind=vehicles.HELI, wheel=0.0, steer=0.5, pitch=-0.12, speed=25.0, braking=False, honk_t=0.0)
        arms.reset()
        saw_puff = False
        saw_flick = False
        for t in (0.2, 1.3, 2.2, 4.5, 6.45, 8.0):
            _, _, pk, fk = cockpit_arms._heli_left_smoke_fidget(t)
            saw_puff = saw_puff or pk > 0.9
            saw_flick = saw_flick or fk > 0.5
            heli.steer = math.sin(t)
            heli.pitch = -0.15 * math.cos(t)
            arms.render_pass(2, heli, t, 0.05, 0.1)
            rl.begin_drawing()
            rl.clear_background(rl.Color(40, 50, 60, 255))
            arms.draw_overlay(plate, t, 0.1)
            rl.end_drawing()
            eu, ev = arms.ember_uv
            assert 0.0 <= eu <= 0.5 and 0.25 <= ev <= 0.95, f"Heli ember UV out of bounds at t={t}: {arms.ember_uv}"
        assert saw_puff, "Expected helicopter left-hand smoking puff phase"
        assert saw_flick, "Expected helicopter left-hand ash-flick phase"
        w_l, _ = cockpit_arms._heli_stick_target(-0.8, 0.0, 0.0)
        w_r, _ = cockpit_arms._heli_stick_target(0.8, 0.0, 0.0)
        assert w_r[0] > w_l[0], "Expected right hand on heli joystick to track lateral steer"

        arms.close()
        print("[OK] Verified GPU render_pass, draw_overlay, hero switching, steering, honk animations, heli arms, and smoke.")
    finally:
        rl.close_window()


if __name__ == "__main__":
    test_all_hero_meshes()
    test_stance_switching_10_to_15s()
    test_honk_reactions()
    test_gpu_render_and_smoke()
