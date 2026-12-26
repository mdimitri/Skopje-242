"""Solo equipment pickups, interaction, ownership and mesh checks."""
from pathlib import Path
import math
import random
import sys
from types import SimpleNamespace as NS

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
import actors
import equipment
import fieldart
import fieldgear
import savegame


def game():
    w = NS(ground_y=lambda x,y:0., wet=lambda x,y,h:x>6, points_near=lambda x,y,r:[])
    return NS(kit=fieldgear.Kit([(1.,0.,"torch"),(20.,2.,"torch"),(6.,0.,"wrench")]), w=w,
              walker=actors.Walker(0.,0.,0.), mode="foot", bodies=[], peds=NS(list=[]), car=None, weapon="fist",
              jack=None, riding=None, train_ride=None, stats={}, clock=NS(day=0,hour=14.), gone=set(),
              money=0, pickups=[], sim_t=2., lang=1, aggro=1, rng=random.Random(12))


def test_inventory():
    sim = game()
    kit = sim.kit
    equipment.equip(sim,"torch")
    assert kit.key is None
    assert kit.update(sim,.01,False) and kit.owned == {"torch"}
    assert kit.sites == [(6.,0.,"wrench")]
    equipment.equip(sim,"torch")
    kit.update(sim,.01,True)
    assert kit.on
    kit.update(sim,1.,True)
    assert kit.on
    slot = savegame.capture(sim,{})
    assert savegame.valid(slot) and slot["gear"] == ["torch"]
    assert savegame.valid({k:v for k,v in slot.items() if k != "gear"})
    assert not savegame.valid(dict(slot,gear=[[]]))
    equipment.equip(sim,"fist")
    assert not kit.key and not kit.on
    savegame.restore(sim,{},slot)
    assert sim.kit.owned == {"torch"} and sim.kit.sites == [(6.,0.,"wrench")]
    savegame.restore(sim,{},dict(slot,gear=[]))
    assert not sim.kit.owned and len(sim.kit.sites) == 3


def test_sites():
    w = game().w
    w.edges = [dict(walk=True, len=20, y=i*70.) for i in range(150)]
    w.edge_point = lambda edge,d:(0.,edge["y"],0.)
    w.crossings = NS(core=lambda x,y:y==0)
    w.surface = lambda x,y:3 if y==70 else 0
    points = fieldgear.sites(w,(0.,0.))
    assert points == fieldgear.sites(w,(0.,0.))
    assert len(points) == 120 and min(y for x,y,k in points) > 70
    assert {k for x,y,k in points[:10]} == set(fieldgear.NAMES)


def test_targets():
    sim = game()
    kit = sim.kit
    kit.owned.update(fieldgear.NAMES)
    kit.sites = []
    b = actors.Body(3.,0.,0.)
    sim.bodies.append(b)
    b.set_health(60)
    b.flat_tires = 1
    kit.select("wrench")
    kit.use(sim)
    assert b.flat_tires == 0
    kit.use(sim)
    assert b.health == 72
    sim.walker.h = math.pi
    kit.use(sim)
    assert b.health == 72
    sim.walker.h = 0.
    b.vx = 2.
    kit.use(sim)
    assert b.health == 72
    b.vx = 0.
    sim.w.edges_near = lambda *args:[(.3,-2.,.3,2.)]
    kit.use(sim)
    assert b.health == 72
    sim.w.edges_near = lambda *args:[]
    kit.select("spray")
    old = b.color
    kit.use(sim)
    assert b.color != old and b.dirty
    kit.select("sponge")
    kit.use(sim)
    assert b.color == old
    sim.bodies.clear()
    sim.w.points_near = lambda *args:[(1.,0.,.2,0.,1.4)]
    kit.select("spray")
    kit.use(sim)
    assert len(kit.marks) == 1
    kit.select("sponge")
    kit.use(sim)
    assert not kit.marks
    events = []
    sim.ev = lambda kind,**data:events.append((kind,data))
    sim.peds.list.append(NS(mode="walk",x=2.,y=0.,arch=0,encounter=0.))
    kit.select("recorder")
    kit.use(sim)
    sim.peds.list.clear()
    kit.use(sim)
    assert events[0][1]["text"] == events[1][1]["text"]
    assert events[0][1]["who"] == events[1][1]["who"]


def test_cast():
    sim = game()
    kit = sim.kit
    kit.select("magnet")
    kit.collect("torch")
    kit.update(sim,.01,True)
    assert kit.cast == (6.,0.)
    kit.update(sim,1.,False)
    kit.update(sim,.01,True)
    assert "wrench" in kit.owned
    kit.select("rod")
    kit.update(sim,.01,True)
    kit.update(sim,kit.bite,False)
    kit.update(sim,.01,True)
    assert sim.stats["fish"] == 1
    kit.update(sim,1.,True)
    assert not kit.cast
    sim.walker.h = math.pi
    kit.update(sim,.1,False)
    kit.update(sim,.1,True)
    assert not kit.cast


def test_meshes():
    for key in fieldgear.NAMES:
        pos,rgba = fieldart.mesh(key)
        assert np.isfinite(pos).all() and len(pos) > 60 and rgba.shape == (len(pos),4)
        a,b,c = pos.reshape(-1,3,3).transpose(1,0,2)
        assert np.all(np.linalg.norm(np.cross(b-a,c-a),axis=1)>0)
        assert key in equipment.LINES and key in equipment.HELP


if __name__ == "__main__":
    test_sites()
    test_inventory()
    test_targets()
    test_cast()
    test_meshes()
    print("Field gear OK")
