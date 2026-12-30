"""Exercise the streaming diagnostic without a window or the city cache."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from skyline_trace import SkylineTrace, source
from skyline_report import checkpoints, compare

KEY = (1,2)


def fixture():
    scene = SimpleNamespace(ultra=set(), sites={KEY:([],123,[])}, selected={KEY}, ready={},
                            worker=SimpleNamespace(submit=lambda fn:fn()), queue=[],
                            exteriors=SimpleNamespace(ids={KEY:0},omit=set()))
    scene._read = lambda key: [(17,[SimpleNamespace(nbytes=72)],None)]
    scene.select = lambda keys:setattr(scene,"selected",keys)
    scene.advance = lambda:scene.ready.update({KEY:[]})
    scene.draw_all = lambda:None
    return scene


class TraceTest(unittest.TestCase):
    def test_submit_cancel_mirror_evict(self):
        scene = fixture()
        view = SimpleNamespace(_mirror=True)
        cur = {"clock":{"ticks":8}}
        trace = SkylineTrace(lambda:view, lambda:cur)
        trace.attach(scene)
        scene.worker.submit(scene._read,KEY)
        scene.select(set())
        scene.select({KEY})
        scene.worker.submit(scene._read,KEY)
        scene.advance()
        scene.queue = [KEY]
        scene.draw_all()
        cancelled,job = trace.data["jobs"]
        self.assertIn("cancel",cancelled)
        self.assertNotIn("first_submit",job)
        view._mirror = False
        scene.draw_all()
        scene.ready.clear()
        scene.select(set())
        self.assertEqual(cur["skyline_view"]["fine"],["1,2"])
        self.assertEqual(job["tick"],8)
        self.assertEqual(job["bytes"],72)
        self.assertLessEqual(job["publish"],job["first_submit"])
        self.assertLessEqual(job["first_submit"],job["evict"])

    def test_preload(self):
        scene = fixture()
        with TemporaryDirectory() as root:
            file = Path(root)/"trace.json"
            file.write_text(json.dumps(dict(errors={},skyline_trace=dict(
                jobs=[dict(id="1,2",tick=1)],sources={"1,2":source(scene,KEY)}))))
            trace = SkylineTrace(lambda:None,lambda:{},str(file))
            trace.attach(scene)
            def unexpected(key):
                self.fail("cache miss")
            scene.worker.submit(unexpected,KEY).pop()
            self.assertEqual(len(scene.worker.submit(unexpected,KEY)),1)
            scene.sites[KEY] = ([],124,[])
            with self.assertRaisesRegex(ValueError,"changed skyline"):
                SkylineTrace(lambda:None,lambda:{},str(file)).attach(scene)

    def test_station_ownership(self):
        def log():
            return dict(errors={}, skyline_trace=dict(sources={}), samples=[
                dict(seg=6,flight_m=m,skyline_view=dict(selected=["1,2"],fine=["1,2"],near=[],missing=[]))
                for m in range(10,1851,10)])
        a,b = log(),log()
        b["samples"][3]["skyline_view"]["fine"] = ["1,3"]
        self.assertEqual(compare(a,b)["mismatched_stations"]["fine"],1)
        b["samples"][3]["skyline_view"]["near"] = ["1,3"]
        with self.assertRaisesRegex(ValueError,"conflicting"):
            checkpoints(b)
        b["samples"].pop(3)
        with self.assertRaisesRegex(ValueError,"5 metres"):
            checkpoints(b)


if __name__=="__main__":
    unittest.main()
