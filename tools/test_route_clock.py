"""Exercise catch-up, zero-step display frames, stalls and traffic accounting."""
from collections import deque
from types import SimpleNamespace
import unittest

from route_clock import HZ, CameraTrack, DispatchTrace, RouteClock, boulevard
from route_report import audit


class TestClock(unittest.TestCase):
    def test_camera_track(self):
        def frame(i, seg, tick, x):
            return dict(frame_id=i, seg=seg, clock=dict(ticks=tick), camera=[x]*10, xy=[x,0.])
        track = CameraTrack(dict(transitions=[frame(0,0,1,1.),frame(3,1,6,500.)],
                                 samples=[frame(1,0,3,2.),frame(2,0,3,3.)]))
        self.assertEqual(track.at(0,2)[0], 2.)
        self.assertEqual(track.at(0,5)[0], 3.)
        self.assertEqual(track.at(1,5)[0], 500.)
        self.assertEqual(track.at(1,6)[-2:], [500.,0.])

    def test_false_positive_routes(self):
        with self.assertRaises(ValueError):
            audit({"realtime": False})
        log = dict(realtime=True, tag="planted", errors={"people and vehicles": 42},
                   shots=False, lean=True, trace_workers=False, hidden=False, muted=False,
                   refresh_hz=120, rt_size=[1920,1080], win_size=[1920,1080],
                   warm_population=[100,100,100,100], transitions=[], samples=[])
        for i in range(7):
            timing = dict(sim_s=i/60, ticks=i, debt_ticks=0, lag_ms=0., elapsed_s=i/60)
            log["samples"].append(dict(frame_id=i, seg=i, focused=True, frame=7.,
                                       clock=timing, xy=[3061.,807.], kmh=100., camera=[],
                                       cars=100, peds=100))
        flags = audit(log)["flags"]
        for issue in ("game guard errors", "wrong Star Aerodrom location", "camera samples missing",
                      "main actor pass missing, duplicated or unrecorded",
                      "GTC indoor state absent", "incomplete westbound flight"):
            self.assertIn(issue, flags)
        log["errors"] = {}
        for f in log["samples"]:
            f.update(main_actor_passes=1, camera=[0.]*10)
        self.assertNotIn("main actor pass missing, duplicated or unrecorded",audit(log)["flags"])
        log["samples"][2]["main_actor_passes"] = 0
        self.assertIn("main actor pass missing, duplicated or unrecorded",audit(log)["flags"])

    def test_driver_accounts_for_approaching_traffic(self):
        car = SimpleNamespace(x=0., y=-3.25, h=0., speed=29., steer=0.)
        slow = SimpleNamespace(x=40., y=-3.25, h=0., v=5.)
        fast = SimpleNamespace(x=-6., y=0., h=0., v=37.)
        lane, _, controls = boulevard(car, (0, 0, 0), [slow, fast], 1)
        self.assertEqual(lane, 2)
        self.assertLess(controls["steer"], 0.)
        self.assertEqual((car.x, car.y), (0., -3.25))
        blocked = [SimpleNamespace(x=10., y=y, h=0., v=0.) for y in (0., -3.25, -6.5)]
        _, _, controls = boulevard(car, (0, 0, 0), blocked, 1)
        self.assertLess(controls["throttle"], 0.)

    def test_equal_gameplay(self):
        for fps in (15, 20, 59, 60, 120, 144, 240):
            clock = RouteClock(0, 7)
            times = []
            for frame in range(1, fps * 5 + 1):
                timing = clock.advance(frame / fps, times.append)
                sample = clock.sample(timing, 7 + len(times) / HZ)
                self.assertAlmostEqual(sample["lag_ms"], 0)
                self.assertLess(sample["residual_s"], 1 / HZ + 1e-12)
            self.assertEqual(times, [i / HZ for i in range(5 * HZ)])

    def test_no_hidden_debt(self):
        clock = RouteClock(0, 0)
        times = []
        timing = clock.advance(.52229, times.append)
        self.assertEqual(timing["steps"], 8)
        self.assertEqual(timing["debt_ticks"], 23)
        self.assertGreater(clock.sample(timing, 8 / HZ)["lag_ms"], 380)
        for t in (.54, .56, .58, .60):
            timing = clock.advance(t, times.append)
        self.assertEqual(len(times), 36)
        self.assertEqual(timing["debt_ticks"], 0)
        self.assertGreater(clock.sample(timing, .55)["lag_ms"], 49)

    def test_dispatch_once(self):
        w = SimpleNamespace(bench_times=deque())
        tp = SimpleNamespace(sent_at=0., sent_dt=0., dt_acc=0., ok=True, pending=False, ws=[w])
        trace = DispatchTrace()

        def dispatch(tp, dt):
            tp.sent_at += .075
            tp.sent_dt = tp.dt_acc + dt
            tp.dt_acc = 0.
            tp.pending = True
            return True

        def coast(tp, dt):
            tp.dt_acc = min(.1, tp.dt_acc + dt)
            return True

        self.assertEqual(trace.step(tp, .02, .02, dispatch)[1]["dispatch"], 1)
        w.bench_times.append({"elapsed_ms": 51})
        for i in range(5):
            self.assertNotIn("completed", trace.step(tp, .02, .04 + .02*i, coast)[1])
        self.assertAlmostEqual(trace.step(tp, .02, .14, coast)[1]["dropped_ms"], 20.)
        event = trace.step(tp, .02, .16, dispatch)[1]
        self.assertEqual(event["completed"], 1)
        self.assertEqual(event["advanced_ms"], 20)
        self.assertAlmostEqual(event["span_ms"], 120)
        self.assertAlmostEqual(event["age_ms"], 140)
        self.assertEqual(event["workers"], [{"elapsed_ms": 51}])
        self.assertFalse(w.bench_times)


if __name__ == "__main__":
    unittest.main()
