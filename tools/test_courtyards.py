"""Run with the game Python. No world download or GL context needed."""
from pathlib import Path
import random
import sys
import tempfile
from types import SimpleNamespace
import zlib

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import courtyards as c


def test_tunnel_and_bridge_clearance():
    # A generated tree blocked the outer lane under Goce Delčev. The
    # surface tile can be empty, and both road endpoints outside the yard.
    area = sh.box(20, 20, 70, 90)
    roads = [dict(pts=[(-20, z), (140, z)], w=9.75, drive=True, **flags)
             for z, flags in [(30, dict(tunnel=True)), (80, dict(bridge=True))]]
    w = SimpleNamespace(roads=roads, chunk=120, chunks={(0, 0): dict(r=[(0, 0), (1, 0)])},
                        parked=[], road_surface_tiles={(3, 5): b'x'})
    for paths in (False, True):
        hard = c.obstacles(w, None, area, 3, paths=paths)
        for z in (30, 80):
            for offset in (3.82, -5.9):
                assert len(hard.query(sh.Point(45, z + offset), predicate='intersects'))
        assert not len(hard.query(sh.Point(45, 50), predicate='intersects'))


def test_startup_cache():
    from unittest.mock import patch
    key = (3, 5)
    arrays = (np.arange(9, dtype='f').reshape(3,3), np.ones((3,2), 'f'), np.full((3,4), 194, 'B'))
    with tempfile.TemporaryDirectory() as folder, patch.dict(c.os.environ, SK242_STARTCACHE='1'):
        path = Path(folder)/'world'
        path.mkdir()
        w = SimpleNamespace(path=path, chunks={key: dict(b=[0])}, chunk=120, road_surface_tiles={},
                            buildings=[dict(bb=(365, 605, 380, 620))], parked=[], trees=np.zeros((0, 4)),
                            tree_keep=np.zeros(0, bool))
        progress = []
        def report(done, total):
            progress.append((done, total))

        with patch.object(c, 'build', return_value=arrays) as generate:
            assert c.prepare(w, report) == 1
            assert progress == [(0, 1), (1, 1)]
            assert c.prepare(w, report) == 0
            assert all(np.array_equal(a,b) for a,b in zip(c.cached(w,key), arrays))
            page = c._path(w, key)
            page.write_bytes(page.read_bytes()[:-1])
            assert c.cached(w, key) is None
            page.unlink()
            assert c.cached(w, key) is None
            generate.assert_called_once_with(w,key)
            assert c.prepare(w, report) == 1
            w.manifest_sig = lambda: b'changed'
            assert c.prepare(w, report) == 0
            w.buildings[0]['h'] = 14
            generate.return_value = None
            assert c.prepare(w, report) == 1
            assert c.cached(w,key) is None and c.prepare(w, report) == 0
            assert generate.call_count == 3


def test_local_cache():
    from unittest.mock import patch
    import yardground as y
    keys = [(0, 0), (1, 0), (20, 0)]
    with tempfile.TemporaryDirectory() as folder, patch.dict(c.os.environ, SK242_STARTCACHE='1'):
        path = Path(folder)/'world'
        path.mkdir()
        def world(height=12):
            return SimpleNamespace(path=path, chunk=120, chunks={k: dict(b=[i]) for i, k in enumerate(keys)},
                buildings=[dict(bb=(120*x+1, 1, 120*x+15, 15), h=height if x == 0 else 12) for x, _ in keys],
                trees=np.empty((0, 4)), tree_keep=np.zeros(0, bool), parked=[],
                road_surface_tiles={(0, 0): zlib.compress(bytes(360000))})

        def layout(w, key):
            x = key[0]*120
            return [sh.box(x+3, 3, x+6, 6).wkb], [], [], []

        def run(w):
            return c.prepare(w, lambda *_: None)

        with patch.object(y, 'layout', side_effect=layout) as plans, patch.object(c, 'build', return_value=None), \
                patch.object(y, 'raster', wraps=y.raster) as raster:
            w = world()
            assert run(w) == 3 and raster.call_count == 3
            assert y.read(path/'start_yardtiles.pkl', {}) == w.road_surface_tiles
            path.rename(path.parent/'old')
            path.mkdir()
            plans.reset_mock()
            raster.reset_mock()
            fresh = world()
            assert run(fresh) == 0 and fresh.road_surface_tiles == w.road_surface_tiles
            assert not plans.called and not raster.called
            assert run(world(18)) == 2 and plans.call_count == 2 and not raster.called
            c._path(w, keys[-1]).unlink()
            assert run(world(18)) == 1 and plans.call_count == 2 and not raster.called


def test_city_index():
    from unittest.mock import patch
    import yardground as y
    with tempfile.TemporaryDirectory() as folder, patch.dict(c.os.environ, SK242_STARTCACHE='1'):
        path = Path(folder)/'world'
        path.mkdir()
        def run(version):
            w = SimpleNamespace(path=path, ultra_key=version, chunk=120, chunks={(0, 0): dict(b=[0])},
                buildings=[dict(bb=(1, 1, 15, 15), h=12)], parked=[], lamps=[], trees=np.empty((0, 4)),
                tree_keep=np.zeros(0, bool), road_surface_tiles={(0, 0): zlib.compress(bytes(360000))})
            y.prepare_city(w, lambda *_: None, None, None, None, print)
            return w
        layout = ([sh.box(3, 3, 6, 6).wkb], [], [], [])
        with patch.object(y, 'layout', return_value=layout), patch.object(c, 'build', return_value=None), \
                patch.object(c, '_inputs_by_chunk', wraps=c._inputs_by_chunk) as scan:
            first = run(1)
            second = run(1)
            assert scan.call_count == 1
            assert first._yard_keys == second._yard_keys and first.road_surface_tiles == second.road_surface_tiles
            run(2)
            assert scan.call_count == 2
            page = c._path(first, (0, 0))
            page.write_bytes(b'bad')
            assert c._read(run(2), (0, 0), check=True) and scan.call_count == 3


def test_gardens():
    """Two rows of blocks share a garden with a walk on both sides, and the pool workers receive it."""
    import inspect
    import yardground as y
    key = next((i*3+1, j*3+1) for i in range(9) for j in range(9) if y.gardened(i, j))
    x, z = key[0]*120+20, key[1]*120+20
    rows = [sh.box(x, z, x+70, z+12), sh.box(x, z+36, x+70, z+48)]
    buildings = [dict(ring=list(b.exterior.coords), h=15, area=b.area, bb=b.bounds) for b in rows]
    w = SimpleNamespace(road_surface_tiles={}, chunk=120, chunks={key: dict(b=[0, 1])}, buildings=buildings, roads=[], areas=[], rails=[],
                        parked=[], trees=np.zeros((0, 4)), tree_keep=np.zeros(0, bool))
    found = y.gardens(w, key)
    assert found and sum(kind != 'rim bench' for _, lots, _ in found for kind, *_ in lots) >= 2
    assert sum(len(trees) for *_, trees in found) >= 4
    for bed, lots, trees in found:
        assert all(bed.distance(b) > y.FRONT+y.WALK-.31 for b in rows)
        assert all(bed.contains(sh.Point(t[:2])) for t in trees)
    slabs, trees, furniture, beds = y.layout(w, key)
    paved = sh.union_all(sh.from_wkb(slabs))
    for b in rows:                                      # a footpath along each row
        side = z+12+y.FRONT+1 if b is rows[0] else z+36-y.FRONT-1
        assert paved.contains(sh.LineString([(x+15, side), (x+50, side)]))
    assert '_yard_beds' in inspect.getsource(c._generate)
    w.road_surface_tiles = {}
    w.trees, w.pgrid, w.cg, w.th = np.zeros((0, 4)), {}, 8, lambda *a: 0.
    y.apply(w, {key: (slabs, trees, furniture, beds)})
    mesh = c.Mesh()
    y.plant(w, key, mesh)
    seats = [lot for _, lots, _ in found for lot in lots if lot[0] == 'rim bench']
    assert seats and all(y._ahead(w, lot) for lot in seats)             # every bench on the rim looks at a path
    assert len(mesh.pos) > 1000 and np.isfinite(mesh.pos).all()


def test_split_slab():
    from yardground import SLAB, apply, furnish
    key = (0, 0)
    w = SimpleNamespace(road_surface_tiles={}, chunk=120, chunks={key: dict(r=[(0, 0)])},
                        roads=[dict(cls="footway", walk=True, drive=False, bridge=False, w=2, pts=[(11,10),(14,10)])])
    pieces = sh.MultiPolygon([sh.box(10,10,12,12), sh.box(13,10,15,12)])
    apply(w, {key: ([pieces.wkb], [], [])})
    cells = np.frombuffer(zlib.decompress(w.road_surface_tiles[key]), 'B').reshape(600,600)
    assert tuple(cells[21,[21,25,27]]) == (SLAB, 0, SLAB)
    mesh = c.Mesh()
    furnish(w, key, mesh)
    assert len(mesh.pos) and np.isfinite(mesh.pos).all()
    # The ring around a garden, with no footpath near it.
    w.chunks[key], w.roads = {}, []
    mesh = c.Mesh()
    furnish(w, key, mesh)
    assert len(mesh.pos) and np.isfinite(mesh.pos).all()


def test_layout():
    b = dict(bb=(10, 10, 40, 30), area=600, h=18, ring=[(10,10),(40,10),(40,30),(10,30)])
    cells = np.zeros((600, 600), 'B')
    cells[:, 84:] = 6
    world = SimpleNamespace(buildings=[b], chunk=120, chunks={(0, 0): dict(b=[0], r=[(0, 0)])},
                            roads=[dict(cls='footway', walk=False, drive=False, pts=[(18, 30), (18, 39)], w=1.5, worn='door')],
                            parked=[], road_surface_tiles={(0, 0): zlib.compress(cells)},
                            th_v=lambda x, z: x*.01)
    arrays = c.build(world, (0, 0))
    p, uv, col = arrays
    assert len(p) == len(col) == len(uv) and len(p) % 3 == 0
    assert p[:, 0].max() <= 42 and uv.min() >= 0 and uv.max() < 64*32
    assert np.allclose(p, c.build(world, (0, 0))[0])
    h = p[:, 1] - p[:, 0]*.01
    assert np.isclose(h, .7).any() and np.isclose(h, .037).any()
    assert not ((abs(p[:, 0]-18) < 1.65) & (p[:, 2] > 30) & (h > .1)).any()
    with tempfile.TemporaryDirectory() as tmp:
        path = str(Path(tmp) / 'slab.bin')
        slab = sh.Polygon([(0,0),(30,0),(30,20),(14,20),(14,12),(0,12)])
        triangles = [t for t in sh.get_parts(sh.delaunay_triangles(slab)) if slab.covers(t)]
        pos = [(x,0,z) for t in triangles for x,z in list(t.exterior.coords)[:3]]
        np.array(pos, 'f').tofile(path)
        world.ultra_roofs = {0: (path, [0, len(pos)], 0, 18, 10, 10)}
        shape = c.footprint(world, 0)
        assert abs(shape.area-slab.area) < .1 and not shape.contains(sh.Point(15, 26))
        p = c.build(world, (0, 0))[0]
        assert np.any((p[:, 0] < 23) & np.isclose(p[:, 2], 23))


def test_canopy_entries():
    with tempfile.TemporaryDirectory() as tmp:
        path = str(Path(tmp) / 'hoods.bin')
        pos = [(x, y, z) for start, y in [(4, 2.7), (10, 2.7), (10, 5.7)]
               for t in sh.get_parts(sh.delaunay_triangles(sh.box(start, -1.5, start+3, 0)))
               for x, z in list(t.exterior.coords)[:3]]
        np.array(pos, 'f').tofile(path)
        asset = (path, [0, len(pos)], 0, 18, 0, 0)
        [(centre, normal, width)] = c.canopy_entries(asset, sh.box(0, 0, 20, 10))
        assert np.allclose(centre, [5.5, -.75]) and np.allclose(normal, [0, -1])
        assert width == 2.6


def test_perimeter():
    shell = sh.Polygon([(0,0), (26,0), (26,18), (18,18), (18,12), (0,12)])
    walk = shell.buffer(1, join_style=2)
    mesh = c.Mesh()
    lines = []
    mesh.border = lambda line, rng, fence: lines.append(line)
    c.perimeter(mesh, walk, sh.Polygon(), 2.5, random.Random(3))
    assert len(lines) == 1 and lines[0].is_ring
    assert sh.Polygon(lines[0]).contains(walk)
    lines.clear()
    entry = sh.box(6, 12, 9, 20)
    c.perimeter(mesh, walk, entry, 2.5, random.Random(3))
    assert len(lines) == 1 and not lines[0].is_ring and lines[0].distance(entry) > .21


def test_sources():
    import hashlib
    atlas = c.atlas(Path(__file__).resolve().parents[1]/'assets'/'textures')
    seen = set()
    for i in range(c.SOURCES):
        x, y = (128*k for k in c.cell(i)[:2])
        tile = atlas[y+8:y+120,x+8:x+120]
        seen.add(hashlib.sha256(tile.tobytes()).digest())
    assert len(seen) == c.SOURCES and c.SOURCES >= 1024
    mesh = c.Mesh()
    for row in range(8):
        choices = set()
        for i in range(c.AMENITIES//16):
            mesh.palette[row] = row+16*i
            choices.add(mesh.amenity(row))
        assert len(choices) >= 40 and all(v%64//8 == row for v in choices)


def test_finishes():
    finishes = set()
    for material in range(c.SOURCES*10):
        uv = np.array(c.face_uv(((-2915.3, 0, 811.2), (-2912.9, 0, 811.2), (-2912.9, .7, 811.2), (-2915.3, .7, 811.2)), material))
        u, v, size, grain = c.cell(material)
        assert np.all(uv//64 == (u, v)) and np.all((uv%64 >= 1) & (uv%64 <= 63))
        if size and not grain and material % 16 != 11:
            assert np.allclose(np.ptp(uv, axis=0)*size, (2.4, .7), atol=1e-3)
        finishes.add((u, v, c.pigment(material, (255,)*3)))
    assert len(finishes) == c.SOURCES*10
    assert len({c.cell(i)[:2] for i in range(c.SOURCES)}) == c.SOURCES


def test_forecourts():
    cells = np.zeros((600, 600), 'B')
    cells[:, 40:44] = 21
    cells[:, 44:] = 6
    world = SimpleNamespace(chunk=120, chunks={}, parked=[], road_surface_tiles={(0, 0): zlib.compress(cells)})
    mesh = c.Mesh()
    mesh.edges.append((np.array([16.,3.]), np.array([16.,15.]), np.array([1.,0.]), 0))
    mesh.parcels = [sh.box(12,3,16.18,15), sh.box(17,7,18,8)]
    c.approaches(world, mesh, [])
    p = np.asarray(mesh.pos)
    paved = sh.union_all(sh.polygons(p[:,[0,2]].reshape(-1,3,2)))
    assert 20 < paved.bounds[2] <= 20.36
    visible = paved.difference(sh.box(20,0,22,300))
    assert visible.equals(sh.union_all([sh.box(16,3,20,6), sh.box(16,9,20,15)]))
    # A short returning hedge should only trim the affected corner.
    hedge = sh.box(16, 3, 17, 3.4)
    walk = sh.STRtree([sh.box(20, 0, 22, 300)])
    bays = list(c.forecourts(mesh.edges, walk, sh.STRtree([hedge]), 0))
    assert len(bays) == 4 and not bays[0].contains(sh.Point(16.7, 3.2))
    crossing = sh.STRtree([sh.box(17,7,24,8)])
    assert not list(c.forecourts(mesh.edges, crossing, sh.STRtree([]), 0))


def test_approaches():
    cells = np.zeros((600, 600), 'B')
    cells[:, 40:44] = 21
    cells[:, 44:] = 6
    world = SimpleNamespace(chunk=120, chunks={}, parked=[], road_surface_tiles={(0, 0): zlib.compress(cells)})
    mesh = c.Mesh()
    mesh.exits = [(np.array([8., 10.]), np.array([1., 0.]), 1.2)]
    c.approaches(world, mesh, [sh.box(0, 5, 7, 15), sh.box(9, 17, 18, 19)])
    p = np.array(mesh.pos)
    assert np.isclose(p[:, 0].max(), 20) and np.ptp(p[:, 2]) > 4
    assert np.isclose(p[:, 1], .06).any()
    outlines = [sh.Polygon(points) for points in c.PLAZAS]
    assert len({p.wkb for p in outlines}) == 10
    assert all(p.is_valid and p.contains(sh.Point(0,0)) for p in outlines)
    world.road_surface_tiles = {}
    mesh = c.Mesh()
    mesh.exits = [(np.array([8.,10.]), np.array([1.,0.]), 1.2),
                  (np.array([20.,12.]), np.array([-1.,0.]), 1.2)]
    c.approaches(world, mesh, [sh.box(0,5,7,15), sh.box(21,5,26,15)])
    assert not mesh.pos  # Two unserved exits cannot anchor one another.
    world.road_surface_tiles = {(0, 0): zlib.compress(cells)}
    for reachable in (True, False):
        mesh = c.Mesh()
        # A proposed gate on the east edge, with a walk inside the garden.
        mesh.border(sh.LineString([(8, 4), (8, 16)]), random.Random(1), False)
        assert len(mesh.gates) == 1
        origin, normal, width = mesh.exits[0]
        mesh.aprons[0] = sh.LineString([origin, origin-normal*2]).buffer(width/2, cap_style=2)
        if not reachable:
            mesh.parcels.append(sh.box(10, -20, 15, 40))
        c.approaches(world, mesh, [])
        p = np.asarray(mesh.pos)
        assert np.isclose(p[:,1], .052).any() == reachable
        assert np.isclose(p[:,0].max(), 20) == reachable
        if reachable:
            paved = p[np.isclose(p[:,1], .052) | np.isclose(p[:,1], .051)]
            surface = sh.union_all(sh.polygons(paved[:,[0,2]].reshape(-1,3,2)))
            assert any(a.covers(sh.Point(origin-normal)) and a.intersects(sh.box(20,0,22,300))
                       for a in c.parts(surface))
    barrier = sh.STRtree([sh.box(12, 0, 15, 20)])
    assert c.route(*mesh.exits[0][:2], np.array([20., 10.]), 1.2, barrier) is None


def test_models():
    for profiles in (c.yardart.WALLS, c.yardart.HEDGES):
        assert len({tuple(profile) for profile in profiles}) == 10
    for model, args in ((c.yardart.gate, ()), (c.yardart.seat, (0, 0)),
                        (c.yardart.plant, (0, 0, .35, .76, 4))):
        signatures = set()
        for style in range(10):
            mesh = c.Mesh()
            bay = c.Bay(mesh, (0, 0), (1, 0))
            extra = [(74, 79, 63)] if model == c.yardart.gate else []
            model(bay, *args, style, *extra)
            xyz = np.asarray(mesh.pos)
            assert np.isfinite(xyz).all() and len(xyz) == len(mesh.uv) == len(mesh.col)
            signatures.add(xyz.tobytes())
        assert len(signatures) == 10


def test_fronts():
    colors = ((215, 54, 51), (75, 120, 157), (221, 175, 51))
    for model, args in ((c.yardart.loft, (47,)), (c.yardart.transformer, (47,)),
                        (c.yardart.planters, ()), (c.yardart.pergola, ()),
                        (c.yardart.hoop_frame, ()), (c.yardart.sandbox, ()),
                        (c.yardart.landscape, (False,)), (c.yardart.landscape, (True,)),
                        (c.yardart.laundry, ((60, 75, 64),)), (c.yardart.activity, (False, colors)), (c.yardart.activity, (True, colors)),
                        (c.yardart.railing, (2.1, (74, 79, 63))), (c.yardart.awning, (3, 1, (255,)*3)), (c.yardart.display, (3, 'market')),
                        (c.yardart.roof, (0, 0, 3, 2, 2.4, 6))):
        signatures = set()
        for style in range(10):
            mesh = c.Mesh()
            model(c.Bay(mesh, (0, 0), (1, 0)), style, *args)
            xyz = np.asarray(mesh.pos)
            assert np.isfinite(xyz).all() and len(xyz) == len(mesh.uv) == len(mesh.col)
            signatures.add(xyz.tobytes())
        assert len(signatures) == 10


def test_common():
    for kind in ('bench', 'loft', 'transformer', 'green', 'play', 'steps', 'dogs', 'hoop',
                 'planters', 'sand', 'laundry', 'pergola'):
        mesh = c.Mesh()
        rng = random.Random(3)
        mesh.sample(rng, range(15))
        c.Bay(mesh, (0, 0), (1, 0)).common(kind, rng)
        assert len(mesh.pos) and len(mesh.pos) == len(mesh.col) == len(mesh.uv)
        assert np.isfinite(mesh.pos).all() and np.min(mesh.uv) >= 0 and np.max(mesh.uv) < 64*32


if __name__ == '__main__':
    test_tunnel_and_bridge_clearance()
    test_startup_cache()
    test_local_cache()
    test_city_index()
    test_split_slab()
    test_gardens()
    test_canopy_entries()
    test_perimeter()
    test_forecourts()
    test_approaches()
    test_models()
    test_fronts()
    test_common()
    test_sources()
    test_finishes()
    test_layout()
    print('Courtyard layout OK')
