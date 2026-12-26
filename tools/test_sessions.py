"""Session and update regressions, without player files or a graphics context."""
import json
import os
from collections import OrderedDict
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
import actors
import menu
import savegame
import settings
import vehicles
import update_files
import updater
import render
import modelpool


def session():
    car = actors.Body(0, 0, 0, 1, 0)
    return NS(car=car, mode="car", walker=None, bodies=[car], clock=NS(hour=7, day=0), stats={}, money=100,
              gone=set(), pickups=[], weapon="fist", guns={}, ev=lambda *a, **kw: None)


class Sessions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(savegame, "DIR", tmp.name))

    def test_ajvar_slot(self):
        from sandboxes.activities.ajvar import shelf
        sim = session()
        self.assertTrue(savegame.save(sim, {}, 1))
        sim.sandbox_data = {}
        jar = shelf.seal(sim.sandbox_data, ["Ајвар", "Ѓорѓи", 199, 2], 83, 242, 0, "Бисер")
        self.assertTrue(savegame.save(sim, {}, 2))
        savegame.restore(sim, {}, savegame.read(1), 1)
        self.assertEqual(sim.sandbox_data, {})
        savegame.restore(sim, {}, savegame.read(2), 2)
        self.assertEqual(sim.sandbox_data["jars"], [jar])

    def test_bus_and_failed_write(self):
        sim = session()
        self.assertTrue(savegame.save(sim, {}, 1))
        sim.riding = sim.car
        actors.Sim.exit_car(sim)
        self.assertTrue(savegame.save(sim, {}, 4))
        with patch("savegame.os.replace", side_effect=OSError):
            self.assertFalse(savegame.save(sim, {}, 1))
        self.assertEqual(sim.save_slot, 4)
        self.assertEqual(savegame.read(1)["mode"], "car")
        savegame.restore(sim, {}, savegame.read(4), 4)
        self.assertIsNone(sim.car)
        self.assertEqual(sim.mode, "foot")
        savegame.restore(sim, {}, savegame.read(1), 1)
        self.assertIn(sim.car, sim.bodies)

    def test_special_vehicles(self):
        sim = session()
        for cls, kind in ((actors.Apc, vehicles.BTR), (actors.Heli, vehicles.HELI), (actors.Body, 1)):
            source = session()
            source.car = cls(0, 0, 0, kind, 0)
            source.car.ammo = 17
            self.assertTrue(savegame.save(source, {}, 2))
            savegame.restore(sim, {}, savegame.read(2), 2)
            self.assertIs(type(sim.car), cls)
            self.assertEqual(sim.bodies, [sim.car])
            if cls is actors.Apc:
                actors.Sim._btr(sim, sim.car, {}, 0.016)
                self.assertEqual(sim.car.ammo, 17)

    def test_invalid_records(self):
        sim = session()
        data = savegame.capture(sim, {})
        data.update(car={}, money=99)
        (self.root / "slot1.json").write_text(json.dumps(data))
        self.assertIsNone(savegame.read(1))
        with self.assertRaises(ValueError):
            savegame.restore(sim, {}, data)
        self.assertEqual(sim.money, 100)
        bad = {k: 999 for k in ("resolution", "time_speed", "traffic", "peds", "detail")}
        path = self.root / "cfg.json"
        path.write_text(json.dumps(bad))
        with patch.object(settings, "PATH", str(path)):
            cfg = settings.Settings()
            for k in bad:
                self.assertEqual(cfg[k], settings.DEFAULTS[k])

    def test_update_interruption(self):
        stage = self.root / "stage"
        stage.mkdir()
        (self.root / "game").write_text("old")
        (stage / "game").write_text("new")
        version = self.root / ".version"
        replace = os.replace

        def interrupt(src, dst):
            if Path(dst) == version:
                raise KeyboardInterrupt
            replace(src, dst)

        with patch("os.replace", interrupt), self.assertRaises(KeyboardInterrupt):
            update_files.apply(str(self.root), stage, "new", self.root / ".music", version)
        update_files.rollback(str(self.root))
        self.assertEqual((self.root / "game").read_text(), "old")
        self.assertFalse((self.root / ".music").exists())
        (stage / "game").write_text("new")
        update_files.apply(str(self.root), stage, "new", self.root / ".music", version)
        self.assertEqual(version.read_text(), "new")
        self.assertEqual((self.root / "game").read_text(), "new")

    def test_conflict_backup(self):
        (self.root / "draft.local").write_text("older")
        (self.root / "draft").write_text("newer")
        replies = [(0, ""), (1, "would be overwritten\n\tdraft"), (1, ""), (0, "")]
        with patch.multiple(updater, ROOT=str(self.root), VERSION_FILE=self.root / ".version"), \
                patch.object(updater, "_git", side_effect=replies):
            updater.install_git("new", {})
        self.assertEqual((self.root / "draft.local").read_text(), "older")
        self.assertEqual((self.root / "draft.local.1").read_text(), "newer")

    def test_pending_damage(self):
        r = object.__new__(render.Renderer)
        r._driven = r._boarding = None
        r._body_level = {}
        r._ready_q = OrderedDict()
        r.mb = modelpool.Builder()
        b = session().car
        b.model, b.dirty = "old", True
        with patch.object(modelpool, "_EX", MagicMock()):
            r.car_model(b)
            b.exploded = b.dirty = True
            r.car_model(b)
            self.assertTrue(b.dirty)
            r.mb.jobs.clear()
            r._ready_q[("carbody", id(b))] = []
            r._collect_models(limit=1)
            self.assertEqual(b.model, "old")
            r.car_model(b)
            r.mb.jobs.clear()
            r._ready_q[("carbody", id(b))] = []
            for i in range(192):
                r._ready_q[("ped", i)] = []
            r._collect_models(limit=0)
            self.assertTrue(b.dirty)
            self.assertFalse(r._dirty_bodies)

    def test_traffic_pipe_decodes_before_publication(self):
        import trafficproc
        import threading
        conn = MagicMock()
        waiting, release = threading.Event(), threading.Event()

        def receive():
            waiting.set()
            release.wait(5)
            return ("ok", 1)

        conn.recv.side_effect = receive
        w = trafficproc._W(conn, None)
        w.tx.put({"dt": .03})
        try:
            self.assertTrue(waiting.wait(5))
            self.assertIsNone(w.stash)
            release.set()
            w.tx.join()
            self.assertEqual(w.stash, ("ok", 1))
            self.assertIsNone(w.tx_err)
        finally:
            release.set()
            w.tx.put(trafficproc._STOP)
            w.tx.join()
        conn.recv.assert_called_once()

    def test_late_traffic_reply(self):
        import trafficproc
        car = NS(uid=1, x=0., y=0., h=0., v=10., rev=0)
        stopped = NS(uid=2, x=0., y=0., h=0., v=0., rev=0)
        w = NS(stash=None, tx_err=None, conn=MagicMock())
        w.conn.poll.return_value = False
        p = NS(ok=True, pending=True, sent_at=0., wait_g=0., dt_acc=0., predicted=0.,
               reply_interval=0.2, reserve=0.05, tr=NS(cars=[car, stopped]), sim=NS(),
               ws=[w], n=1, dr={}, fleet=MagicMock(), crit=MagicMock(), pproxy={})
        with patch.object(trafficproc.time, "perf_counter", return_value=0.4):
            for _ in range(20):
                self.assertTrue(trafficproc.TrafficProc.step(p, .02, 0, 0, [], [], None))
        w.conn.recv.assert_not_called()
        self.assertAlmostEqual(car.x, 1.5)
        self.assertEqual(stopped.x, 0.)
        self.assertAlmostEqual(p.dt_acc, 0.1)
        self.assertAlmostEqual(sum(c.args[0] for c in p.fleet.coast.call_args_list), .1)

    def test_billboard_pole_visible_before_ad_loads(self):
        import billboards
        w = NS(cg=16, pgrid={})
        with patch.object(billboards.Billboards, "_load_cache", return_value=True):
            boards = billboards.Billboards(w)
        boards._ad_files = ["pending.png"]
        boards._catalogs = {"default": (0, 1)}
        boards._add(w, 1, 1, 0, 1, 0, 3.6, 1.8, 2.2, "road", False)
        with patch.object(boards, "_request_tex", return_value=None), patch.object(billboards, "RL"), \
                patch.object(billboards.rl, "draw_cylinder_ex") as draw:
            boards.draw((0, 0, 10, 10), 0, 0, 0)
            draw.assert_called_once()
        cy, radius = boards._static_geom(boards.items[0])[:2]
        self.assertLessEqual(cy - radius, 0)

    def test_felled_tree_does_not_hide_standing_lamp(self):
        import numpy as np
        from world import World
        w = object.__new__(World)
        w.broken = [(0, 0, 4.2, 15, "tree", 0, 1, 0)]
        w.broken_extra = []
        shaft = np.array([[1.91, 0, 0], [2.09, 0, 0], [2.09, 6.4, 0]])
        np.testing.assert_array_equal(w.hide_broken(shaft, None), shaft)
        w.broken.append((2, 0, .72, 7, "post", 0, 1, 0))
        self.assertFalse(w.hide_broken(shaft, None).any())

    def test_asphalt_cleanup(self):
        from world import World
        w = object.__new__(World)
        w.cg = 10
        w.th = lambda x, y: 0
        w._asphalt = lambda x, y: False
        w.road_surface_tiles = True
        w._road_surface_height = lambda x, y: 6 if x < 5 else 18
        w.broken, w.broken_extra, w.fallen, w.tree_state = [], [], [], {}
        w.broken_ver = 0
        w.solid_posts = {(2, 0)}
        w.pgrid = {(0, 0): [(x, 0, 1.5 if x == 4 else 0.22, 3 if x == 3 else -1, 2.4) for x in range(1, 6)]}
        w.break_point = MagicMock()
        _, _, dropped, _ = w._drop_signs()
        self.assertEqual([row[0] for row in dropped], [1, 4])
        self.assertEqual(w.break_point.call_count, 2)

    def test_voice_menu(self):
        peer = NS(voice=NS(peer_vol={}), state="playing", players={1: {"name": "Ana"}}, pid=0)
        with patch.dict(menu.MP, session=peer):
            rows = menu._rows(True, [""] * 5, False, dict(settings.DEFAULTS))
            self.assertIn("_vp1", [row.key for _, row in rows])


if __name__ == "__main__":
    unittest.main()
