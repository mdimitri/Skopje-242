"""Run a hidden, 3x traffic observation at Kliment Ohridski and Partizanski Odredi.

Pass a unique log suffix, then optional main.py arguments such as --seed 2.
Restart with the same seed after editing traffic code.
"""
import os
from pathlib import Path
import sys


def main():
    root = Path(__file__).resolve().parents[1]
    os.chdir(root)
    sys.path.insert(0, str(root / "src"))
    suffix, *extra = sys.argv[1:] or ["kliment_observe"]
    sys.argv[1:] = ["--test", "1800", "--mute", "--size", "1280x720",
                    "--world", "data/cache/world", "--start=-211,-93",
                    "--seed", "1", "--car", "--log-suffix", suffix, *extra]
    os.environ["SK242_TRAFFIC_PROC"] = "0"
    os.environ["SK242_PERF_KEEP_MODE"] = "1"

    import gpu_choice
    gpu_choice.prepare()
    import pyray as rl
    flags = rl.set_config_flags
    rl.set_config_flags = lambda f: flags((f & ~rl.FLAG_VSYNC_HINT) | rl.FLAG_WINDOW_HIDDEN
                                          | rl.FLAG_WINDOW_ALWAYS_RUN)

    import settings
    init = settings.Settings.__init__

    def windowed(cfg):
        init(cfg)
        cfg["fullscreen"] = False

    settings.Settings.__init__ = windowed

    import main as game
    from collections import Counter
    update = game.Sim.update
    frames = 0

    def observe(sim, dt, inp, steps):
        nonlocal frames
        if frames == 0:
            sim.car.x, sim.car.y = -211, -93
            if sim.car in sim.bodies:
                sim.bodies.remove(sim.car)
            sim.walker = None
            sim.traffic.audit_stops = {}
        # Keep the detached player car as the stationary camera anchor.
        for i in range(3):
            update(sim, dt, dict(inp, throttle=0.0, steer=0.0, handbrake=True), steps)
            if i < 2:
                sim.lights.update(dt)
        frames += 1
        if frames % 150 == 0:
            stops = Counter(reason for car, reason in sim.traffic.audit_stops.items()
                            if (car.x + 211) ** 2 + (car.y + 93) ** 2 < 85 ** 2)
            print(f"[junction] frame {frames}: {dict(stops)}", flush=True)

    game.Sim.update = observe
    game.main()


if __name__ == "__main__":
    main()
