"""Shared high-detail procedural GLB geometry kit and manifest writer for Skopje Central Square Ultra assets."""
import hashlib
import json
import math
from pathlib import Path
import struct
import sys

import mapbox_earcut
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
import geo  # noqa: E402

PROJ_LAT = 42.0
PROJ_LON = 21.43
PROJ_RAD = 6378137.0
COS_PROJ = math.cos(math.radians(PROJ_LAT))


def world_to_en(wx, wz):
    """Convert game world (X east, Z south) to Ultra manifest (east, north) metres."""
    lat = geo.LAT0 - wz / geo.M_LAT
    lon = geo.LON0 + wx / geo.M_LON
    north = math.radians(lat - PROJ_LAT) * PROJ_RAD
    east = math.radians(lon - PROJ_LON) * PROJ_RAD * COS_PROJ
    return float(east), float(north)


def true_to_world(pos, angle):
    """Local positions stretched by what the way through degrees takes away again (.7 % north to south: 1 m in 150)."""
    c, s = math.cos(angle), math.sin(angle)
    turn = np.array([[c, s], [s, -c]])                      # local x, z -> east, north
    grow = np.diag((PROJ_RAD * COS_PROJ * math.pi / 180 / geo.M_LON, PROJ_RAD * math.pi / 180 / geo.M_LAT))
    pos[:, ::2] = pos[:, ::2] @ (turn.T @ grow @ turn).T
    return pos


def srgb_to_linear(col):
    c = np.asarray(col, np.float32) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(np.float32)


def _unit(v):
    v = np.asarray(v, np.float64)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else np.array([0.0, 1.0, 0.0])


class MeshBuilder:
    """Accumulates triangles across 4 Ultra material buckets (0=Masonry/Stone, 1=Aluminium/Metal, 2=Glass, 3=Bronze)."""

    MAT_NAMES = ("Masonry", "Aluminium", "Glass", "Bronze")

    def __init__(self):
        self._pos = [[], [], [], []]
        self._nrm = [[], [], [], []]
        self._col = [[], [], [], []]
        self._lgt = [[], [], [], []]
        self._idx = [[], [], [], []]
        self._vcount = [0, 0, 0, 0]
        self.max_light = 0
        self.flags = []

    def flag(self, x, y, z, h):
        """The national flag, h high, on a pole at (x, z); y is the top of its hoist. The game draws the cloth (src/flagcloth.py)."""
        self.flags.append((x, y, z, h))

    def add_mesh(self, verts, tris, col, mat=0, light=0, normals=None):
        """Append indexed mesh (verts: (V,3), tris: (T,3)) with flat or provided per-vertex normals."""
        verts = np.asarray(verts, np.float32)
        tris = np.asarray(tris, np.uint32)
        if len(tris) == 0 or len(verts) == 0:
            return
        if normals is None:
            # Flat shading per triangle -> duplicate per-tri verts so sharp edges stay crisp
            v = verts[tris].reshape(-1, 3)
            e1 = v[1::3] - v[0::3]
            e2 = v[2::3] - v[0::3]
            n = np.cross(e1, e2)
            ln = np.linalg.norm(n, axis=1, keepdims=True)
            valid = (ln[:, 0] > 1e-9)
            if not valid.any():
                return
            if not valid.all():
                v = v.reshape(-1, 3, 3)[valid].reshape(-1, 3)
                n = n[valid]
                ln = ln[valid]
            n = np.repeat(n / ln, 3, axis=0).astype(np.float32)
            idx = np.arange(len(v), dtype=np.uint32)
        else:
            v = verts
            n = np.asarray(normals, np.float32)
            idx = tris.reshape(-1)
        lin = srgb_to_linear(col)
        c = np.broadcast_to(lin, (len(v), 3)).copy()
        l = np.full(len(v), float(light), np.float32)
        if light > self.max_light:
            self.max_light = int(light)
        base = self._vcount[mat]
        self._pos[mat].append(v)
        self._nrm[mat].append(n)
        self._col[mat].append(c)
        self._lgt[mat].append(l)
        self._idx[mat].append(idx + base)
        self._vcount[mat] += len(v)

    def quad(self, a, b, c, d, col, mat=0, light=0, double_sided=False):
        verts = np.array([a, b, c, d], np.float32)
        tris = np.array([[0, 1, 2], [0, 2, 3]], np.uint32)
        self.add_mesh(verts, tris, col, mat=mat, light=light)
        if double_sided:
            self.add_mesh(verts, np.array([[0, 2, 1], [0, 3, 2]], np.uint32), col, mat=mat, light=light)

    def tri(self, a, b, c, col, mat=0, light=0):
        self.add_mesh(np.array([a, b, c], np.float32), np.array([[0, 1, 2]], np.uint32), col, mat=mat, light=light)

    def box(self, cx, y0, cz, sx, sy, sz, col, yaw=0.0, mat=0, light=0):
        hx, hz = sx * 0.5, sz * 0.5
        y1 = y0 + sy
        ca, sa = math.cos(yaw), math.sin(yaw)
        corners = [(-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz)]
        w = [(cx + ca * lx - sa * lz, cz + sa * lx + ca * lz) for lx, lz in corners]
        v = np.array(
            [(x, y0, z) for x, z in w] + [(x, y1, z) for x, z in w],
            np.float32,
        )
        # Outward CCW winding
        tris = np.array([
            [0, 3, 2], [0, 2, 1],  # bottom (-Y)
            [4, 5, 6], [4, 6, 7],  # top (+Y)
            [0, 1, 5], [0, 5, 4],  # -Z
            [1, 2, 6], [1, 6, 5],  # +X
            [2, 3, 7], [2, 7, 6],  # +Z
            [3, 0, 4], [3, 4, 7],  # -X
        ], np.uint32)
        self.add_mesh(v, tris, col, mat=mat, light=light)

    def prism(self, ring_xz, y0, y1, col, mat=0, light=0, top=True, bottom=True):
        """Extrude a 2D polygon ring [(x, z), ...] from y0 to y1."""
        pts = np.asarray(ring_xz, np.float64)
        if len(pts) < 3:
            return
        if np.allclose(pts[0], pts[-1]):
            pts = pts[:-1]
        # Ensure CCW in XZ (positive signed area in X-Z means outward normals on sides)
        area = 0.5 * np.sum(pts[:, 0] * np.roll(pts[:, 1], -1) - pts[:, 1] * np.roll(pts[:, 0], -1))
        if area < 0:
            pts = pts[::-1]
        n = len(pts)
        v = np.vstack([
            np.column_stack([pts[:, 0], np.full(n, y0), pts[:, 1]]),
            np.column_stack([pts[:, 0], np.full(n, y1), pts[:, 1]]),
        ]).astype(np.float32)
        tris = []
        for i in range(n):
            j = (i + 1) % n
            tris.append([i, j, n + j])
            tris.append([i, n + j, n + i])
        if top or bottom:                                    # ears, not a fan from the centroid: outlines may be concave
            t = np.asarray(mapbox_earcut.triangulate_float64(pts, np.array([n], np.uint32)), np.int64).reshape(-1, 3)
            a, b, c = pts[t[:, 0]], pts[t[:, 1]], pts[t[:, 2]]
            flip = (b[:, 0]-a[:, 0])*(c[:, 1]-a[:, 1])-(b[:, 1]-a[:, 1])*(c[:, 0]-a[:, 0]) < 0
            t[flip] = t[flip][:, ::-1]
            if top:
                k = len(v)
                v = np.vstack([v, v[n:2*n]])
                tris += (t[:, ::-1]+k).tolist()
            if bottom:
                k = len(v)
                v = np.vstack([v, v[:n]])
                tris += (t+k).tolist()
        self.add_mesh(v, np.array(tris, np.uint32), col, mat=mat, light=light)

    def lathe(self, cx, cz, profile_ry, col, n=32, mat=0, light=0, cap_top=True, cap_bot=True, smooth=True,
              scale_x=1.0, scale_z=1.0, yaw=0.0):
        """Revolve a list of (radius, y) pairs around (cx, cz). Smooth normals optional."""
        prof = [(float(r), float(y)) for r, y in profile_ry]
        m = len(prof)
        if m < 2:
            return
        angles = np.linspace(0.0, math.tau, n, endpoint=False)
        ca, sa = np.cos(angles), np.sin(angles)
        cy, sy = math.cos(yaw), math.sin(yaw)

        verts = []
        nrms = []
        for k, (r, y) in enumerate(prof):
            # Tangent along profile for smooth normal
            r0, y0 = prof[max(0, k - 1)]
            r1, y1 = prof[min(m - 1, k + 1)]
            dr, dy = r1 - r0, y1 - y0
            nr, ny = dy, -dr
            ln = math.hypot(nr, ny) or 1.0
            nr, ny = nr / ln, ny / ln
            lx = r * scale_x * ca
            lz = r * scale_z * sa
            wx = cx + cy * lx - sy * lz
            wz = cz + sy * lx + cy * lz
            verts.append(np.column_stack([wx, np.full(n, y), wz]))
            nlx = nr * ca / max(scale_x, 1e-4)
            nlz = nr * sa / max(scale_z, 1e-4)
            nwx = cy * nlx - sy * nlz
            nwz = sy * nlx + cy * nlz
            nn = np.column_stack([nwx, np.full(n, ny), nwz])
            nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-6)
            nrms.append(nn)

        V = np.vstack(verts).astype(np.float32)
        N = np.vstack(nrms).astype(np.float32)
        tris = []
        for k in range(m - 1):
            r0 = k * n
            r1 = (k + 1) * n
            for i in range(n):
                j = (i + 1) % n
                tris.append([r0 + i, r0 + j, r1 + j])
                tris.append([r0 + i, r1 + j, r1 + i])
        self.add_mesh(V, np.array(tris, np.uint32), col, mat=mat, light=light, normals=N if smooth else None)

        if cap_top and prof[-1][0] > 1e-4:
            r, y = prof[-1]
            ring = np.column_stack([
                cx + cy * (r * scale_x * ca) - sy * (r * scale_z * sa),
                np.full(n, y),
                cz + sy * (r * scale_x * ca) + cy * (r * scale_z * sa),
            ]).astype(np.float32)
            ctr = np.array([[cx, y, cz]], np.float32)
            tv = np.vstack([ctr, ring])
            tt = np.array([[0, 1 + (i + 1) % n, 1 + i] for i in range(n)], np.uint32)
            self.add_mesh(tv, tt, col, mat=mat, light=light)

        if cap_bot and prof[0][0] > 1e-4:
            r, y = prof[0]
            ring = np.column_stack([
                cx + cy * (r * scale_x * ca) - sy * (r * scale_z * sa),
                np.full(n, y),
                cz + sy * (r * scale_x * ca) + cy * (r * scale_z * sa),
            ]).astype(np.float32)
            ctr = np.array([[cx, y, cz]], np.float32)
            bv = np.vstack([ctr, ring])
            bt = np.array([[0, 1 + i, 1 + (i + 1) % n] for i in range(n)], np.uint32)
            self.add_mesh(bv, bt, col, mat=mat, light=light)

    def tube(self, a, b, r0, r1, col, n=12, mat=0, light=0, cap0=True, cap1=True, smooth=True):
        """Smooth tapered cylinder from 3D point a to b."""
        a = np.asarray(a, np.float64)
        b = np.asarray(b, np.float64)
        d = b - a
        ln = np.linalg.norm(d)
        if ln < 1e-6:
            return
        ax = d / ln
        ref = np.array([0.0, 1.0, 0.0]) if abs(ax[1]) < 0.92 else np.array([1.0, 0.0, 0.0])
        u = _unit(np.cross(ax, ref))
        v = np.cross(ax, u)
        ang = np.linspace(0.0, math.tau, n, endpoint=False)
        ca, sa = np.cos(ang), np.sin(ang)
        dirs = ca[:, None] * u[None, :] + sa[:, None] * v[None, :]
        A = a[None, :] + r0 * dirs
        B = b[None, :] + r1 * dirs
        V = np.vstack([A, B]).astype(np.float32)
        # Slope-corrected normal
        slope = (r0 - r1) / ln
        N_dir = dirs + slope * ax[None, :]
        N_dir /= np.maximum(np.linalg.norm(N_dir, axis=1, keepdims=True), 1e-6)
        N = np.vstack([N_dir, N_dir]).astype(np.float32)
        tris = []
        for i in range(n):
            j = (i + 1) % n
            tris.append([i, j, n + j])
            tris.append([i, n + j, n + i])
        self.add_mesh(V, np.array(tris, np.uint32), col, mat=mat, light=light, normals=N if smooth else None)
        if cap0 and r0 > 1e-4:
            cv = np.vstack([a[None, :], A]).astype(np.float32)
            ct = np.array([[0, 1 + (i + 1) % n, 1 + i] for i in range(n)], np.uint32)
            self.add_mesh(cv, ct, col, mat=mat, light=light)
        if cap1 and r1 > 1e-4:
            cv = np.vstack([b[None, :], B]).astype(np.float32)
            ct = np.array([[0, 1 + i, 1 + (i + 1) % n] for i in range(n)], np.uint32)
            self.add_mesh(cv, ct, col, mat=mat, light=light)

    def ellipsoid(self, c, ax, rx, ry, rz, col, st=10, sl=16, mat=0, light=0, smooth=True):
        """High-resolution smooth ellipsoid centered at c, primary axis along ax."""
        c = np.asarray(c, np.float64)
        e1 = _unit(ax)
        ref = np.array([0.0, 1.0, 0.0]) if abs(e1[1]) < 0.92 else np.array([1.0, 0.0, 0.0])
        e3 = _unit(np.cross(e1, ref))
        e2 = np.cross(e3, e1)

        verts = []
        nrms = []
        for i in range(st + 1):
            th = math.pi * i / st
            ct, st_ = math.cos(th), math.sin(th)
            for j in range(sl):
                ph = math.tau * j / sl
                cp, sp = math.cos(ph), math.sin(ph)
                local = rx * ct * e1 + st_ * (ry * cp * e2 + rz * sp * e3)
                verts.append(c + local)
                nloc = (ct / max(rx, 1e-4)) * e1 + st_ * ((cp / max(ry, 1e-4)) * e2 + (sp / max(rz, 1e-4)) * e3)
                nrms.append(_unit(nloc))
        V = np.array(verts, np.float32)
        N = np.array(nrms, np.float32)
        tris = []
        for i in range(st):
            for j in range(sl):
                jn = (j + 1) % sl
                p00 = i * sl + j
                p01 = i * sl + jn
                p10 = (i + 1) * sl + j
                p11 = (i + 1) * sl + jn
                if i > 0:
                    tris.append([p00, p10, p01])
                if i < st - 1:
                    tris.append([p01, p10, p11])
        self.add_mesh(V, np.array(tris, np.uint32), col, mat=mat, light=light, normals=N if smooth else None)

    def sphere(self, c, r, col, st=8, sl=14, mat=0, light=0):
        self.ellipsoid(c, (0, 1, 0), r, r, r, col, st=st, sl=sl, mat=mat, light=light)

    def fluted_column(self, cx, y0, cz, r_bot, r_top, h, flutes=18, col=(226, 220, 206), mat=0):
        """Classical fluted column with moulded Attic base and capital."""
        # Base plinth + double torus
        self.box(cx, y0, cz, r_bot * 2.55, r_bot * 0.35, r_bot * 2.55, col, mat=mat)
        self.lathe(cx, cz, [
            (r_bot * 1.24, y0 + r_bot * 0.35),
            (r_bot * 1.32, y0 + r_bot * 0.50),
            (r_bot * 1.15, y0 + r_bot * 0.65),
            (r_bot * 1.20, y0 + r_bot * 0.80),
            (r_bot * 1.02, y0 + r_bot * 0.95),
        ], col, n=24, mat=mat, cap_bot=False, cap_top=False)
        # Fluted shaft
        y_s0 = y0 + r_bot * 0.95
        y_s1 = y0 + h - r_top * 1.25
        n_ring = flutes * 2
        ang = np.linspace(0.0, math.tau, n_ring, endpoint=False)
        flute_mod = np.where(np.arange(n_ring) % 2 == 0, 1.0, 0.92)
        rb = r_bot * flute_mod
        rt = r_top * flute_mod
        ca, sa = np.cos(ang), np.sin(ang)
        V = np.vstack([
            np.column_stack([cx + rb * ca, np.full(n_ring, y_s0), cz + rb * sa]),
            np.column_stack([cx + rt * ca, np.full(n_ring, y_s1), cz + rt * sa]),
        ]).astype(np.float32)
        tris = []
        for i in range(n_ring):
            j = (i + 1) % n_ring
            tris.append([i, j, n_ring + j])
            tris.append([i, n_ring + j, n_ring + i])
        self.add_mesh(V, np.array(tris, np.uint32), col, mat=mat)
        # Capital bell + abacus
        self.lathe(cx, cz, [
            (r_top * 1.00, y_s1),
            (r_top * 1.14, y_s1 + r_top * 0.25),
            (r_top * 1.38, y_s1 + r_top * 0.78),
            (r_top * 1.52, y_s1 + r_top * 0.98),
        ], col, n=24, mat=mat, cap_bot=False)
        self.box(cx, y_s1 + r_top * 0.98, cz, r_top * 2.85, r_top * 0.27, r_top * 2.85, col, mat=mat)

    def bollard_sphere(self, cx, y0, cz, stone=(176, 174, 168), dark=(132, 130, 126)):
        """Authentic Macedonia Square spherical stone bollard on stepped cylindrical base."""
        self.lathe(cx, cz, [
            (0.24, y0), (0.24, y0 + 0.14), (0.19, y0 + 0.18), (0.19, y0 + 0.34),
            (0.15, y0 + 0.36), (0.15, y0 + 0.42),
        ], dark, n=16, cap_bot=False)
        self.sphere((cx, y0 + 0.63, cz), 0.24, stone, st=8, sl=14)

    def streetlamp_3globe(self, cx, y0, cz, h=4.8, iron=(36, 40, 44), gold=(188, 152, 72),
                          globe=(255, 238, 182), light_id=1):
        """Authentic Skopje 2014 ornate 3-globe vintage cast-iron lamppost with gilded scroll arms & bright lanterns."""
        # Cast-iron fluted base & shaft
        self.lathe(cx, cz, [
            (0.28, y0), (0.25, y0 + 0.35), (0.18, y0 + 0.55), (0.145, y0 + 1.15),
            (0.095, y0 + 1.35), (0.075, y0 + h - 0.55), (0.115, y0 + h - 0.45), (0.065, y0 + h - 0.15),
        ], iron, n=14, mat=1, cap_bot=False)
        # Decorative gold collar bands
        for yh in (1.22, h - 0.50):
            self.lathe(cx, cz, [(0.115, y0 + yh), (0.13, y0 + yh + 0.08), (0.10, y0 + yh + 0.14)], gold, n=14, mat=1)
        # Central top lantern (outer glowing glass + bright inner core)
        self.lathe(cx, cz, [
            (0.08, y0 + h - 0.15), (0.19, y0 + h + 0.10), (0.21, y0 + h + 0.38), (0.15, y0 + h + 0.52),
        ], globe, n=12, mat=2, light=light_id)
        self.lathe(cx, cz, [
            (0.23, y0 + h + 0.52), (0.12, y0 + h + 0.66), (0.02, y0 + h + 0.82),
        ], iron, n=12, mat=1)
        # Two curved gilded side scroll arms + glowing lanterns
        for side in (-1, 1):
            p0 = (cx, y0 + h - 0.52, cz)
            p1 = (cx + side * 0.44, y0 + h - 0.46, cz)
            p2 = (cx + side * 0.62, y0 + h - 0.28, cz)
            self.tube(p0, p1, 0.034, 0.028, gold, n=8, mat=1)
            self.tube(p1, p2, 0.028, 0.024, gold, n=8, mat=1)
            self.lathe(cx + side * 0.62, cz, [
                (0.07, y0 + h - 0.28), (0.17, y0 + h - 0.04), (0.19, y0 + h + 0.22), (0.13, y0 + h + 0.34),
            ], globe, n=12, mat=2, light=light_id)
            self.lathe(cx + side * 0.62, cz, [
                (0.21, y0 + h + 0.34), (0.11, y0 + h + 0.46), (0.015, y0 + h + 0.58),
            ], iron, n=12, mat=1)

    def triangle_count(self):
        return sum(sum(len(a) for a in idxs) // 3 for idxs in self._idx)

    def encode_glb(self, night_attr="_FIXTURE_ID", angle=0.0):
        """Encode accumulated meshes into a valid glTF 2.0 binary compatible with src/ultrabld.py."""
        doc = {
            "asset": {"version": "2.0", "generator": "Skopje242 SquareKit"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0}],
            "materials": [{"name": n} for n in self.MAT_NAMES[:4 if self._idx[3] else 3]],
            "accessors": [],
            "bufferViews": [],
            "meshes": [{"primitives": []}],
        }
        blob = bytearray()

        def push(arr, is_index=False):
            a = np.asarray(arr, dtype="<u4" if is_index else "<f4")
            while len(blob) % 4:
                blob.append(0)
            off = len(blob)
            blob.extend(a.tobytes())
            bv = len(doc["bufferViews"])
            doc["bufferViews"].append({"buffer": 0, "byteOffset": off, "byteLength": a.nbytes})
            acc = {
                "bufferView": bv,
                "componentType": 5125 if is_index else 5126,
                "count": int(len(a)),
                "type": "SCALAR" if a.ndim == 1 else "VEC3",
                "min": np.atleast_1d(a.min(axis=0)).tolist(),
                "max": np.atleast_1d(a.max(axis=0)).tolist(),
            }
            doc["accessors"].append(acc)
            return len(doc["accessors"]) - 1

        use_lights = self.max_light > 0 and night_attr is not None
        total_tris = 0
        for mat_id in range(4):
            if not self._idx[mat_id]:
                continue
            pos = true_to_world(np.concatenate(self._pos[mat_id], axis=0), angle)
            nrm = np.concatenate(self._nrm[mat_id], axis=0)
            col = np.concatenate(self._col[mat_id], axis=0)
            idx = np.concatenate(self._idx[mat_id], axis=0)
            attrs = {
                "POSITION": push(pos),
                "NORMAL": push(nrm),
                "COLOR_0": push(col),
            }
            if use_lights:
                lgt = np.concatenate(self._lgt[mat_id], axis=0)
                attrs[night_attr] = push(lgt)
            prim = {"attributes": attrs, "indices": push(idx, is_index=True), "material": mat_id}
            doc["meshes"][0]["primitives"].append(prim)
            total_tris += len(idx) // 3

        if use_lights:
            doc["meshes"][0]["extras"] = {
                "nightLighting": {"version": 1, "attribute": night_attr, "count": int(self.max_light)}
            }
        while len(blob) % 4:
            blob.append(0)
        doc["buffers"] = [{"byteLength": len(blob)}]
        jbytes = json.dumps(doc, separators=(",", ":")).encode("utf-8")
        while len(jbytes) % 4:
            jbytes += b" "
        total_len = 12 + 8 + len(jbytes) + 8 + len(blob)
        header = struct.pack("<4sIII4s", b"glTF", 2, total_len, len(jbytes), b"JSON")
        bin_hdr = struct.pack("<I4s", len(blob), b"BIN\0")
        return header + jbytes + bin_hdr + bytes(blob), total_tris


def write_ultra_asset(
    builder: MeshBuilder,
    folder_name: str,
    world_cx: float,
    world_cz: float,
    ring_world_xz,
    *,
    out_root: Path = ROOT / "assets" / "buildings",
    angle: float = 0.0,
    address: str = "",
    district: str = "Centar - Macedonia Square",
    status: str = "pass 01",
    freestanding: bool = True,
    elevation_mode: str = "terrain_mean",
    skirt: bool = False,
    hide_boxes=None,
    lamps=None,
    extra=None,
    night_attr: str = "_FIXTURE_ID",
    emission_linear=(1.0, 0.78, 0.45),
):
    """Write <out_root>/<folder_name>/<folder_name>.glb and manifest.json."""
    dest = Path(out_root) / folder_name
    dest.mkdir(parents=True, exist_ok=True)
    glb_name = f"{folder_name}.glb"
    raw, n_tris = builder.encode_glb(night_attr=night_attr, angle=angle)
    (dest / glb_name).write_bytes(raw)
    sha = hashlib.sha256(raw).hexdigest()

    east, north = world_to_en(world_cx, world_cz)
    ring_en = [list(world_to_en(x, z)) for x, z in ring_world_xz]
    if ring_en and ring_en[0] != ring_en[-1]:
        ring_en.append(ring_en[0])

    # Numeric hash ID for stable UV paint-seed
    site_id = str(int(hashlib.sha1(folder_name.encode()).hexdigest()[:8], 16))
    asset = {
        "name": glb_name,
        "triangles": n_tris,
        "bytes": len(raw),
        "osm": folder_name,
        "address": address or folder_name,
        "status": status,
        "site": {
            "stem": folder_name,
            "x": east,
            "north": north,
            "angle": angle,
            "ring": ring_en,
            "id": site_id,
            "name": address or folder_name,
            "mapped": [east, north, angle],
            "triangles": n_tris,
            "description": status,
        },
        "projection": {
            "originLat": PROJ_LAT,
            "originLon": PROJ_LON,
            "radius": PROJ_RAD,
            "axes": ["east", "north", "yawRadians"],
        },
        "sha256": sha,
        "units": "metres, Y up",
        "material": "Linear vertex colors. Read all material primitives and index accessor offsets.",
        "district": district,
    }
    if freestanding:
        asset["freestanding"] = True
        asset["elevationMode"] = elevation_mode
        asset["skirt"] = skirt
        if hide_boxes:
            asset["hideBoxes"] = [list(b) for b in hide_boxes]
        if lamps:
            asset["lamps"] = [list(lp) for lp in lamps]
    if builder.flags:
        asset["flags"] = [[round(x + world_cx, 3), round(z + world_cz, 3), round(y, 3), h] for x, y, z, h in builder.flags]
    if not freestanding:
        asset["noStairs"] = True                            # its fronts are modelled, src/firestairs.py keeps off them
    asset.update(extra or {})                               # hide, solids, dropPosts, deck, noStairs: see src/ultrabld.py
    if builder.max_light > 0 and night_attr:
        asset["nightLighting"] = {
            "version": 1,
            "attribute": night_attr,
            "count": int(builder.max_light),
            "windows": int(builder.max_light) if night_attr == "_WINDOW_ID" else 0,
            "fixtures": int(builder.max_light) if night_attr == "_FIXTURE_ID" else 0,
            "defaultOn": night_attr == "_FIXTURE_ID",
            "emissionLinear": list(emission_linear),
        }
    (dest / "manifest.json").write_text(json.dumps([asset], indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[square_kit] wrote {folder_name}: {n_tris:,} tris, {len(raw)/1024:.1f} KB, lights={builder.max_light}", flush=True)
    return dest / glb_name
