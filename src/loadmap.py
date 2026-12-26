"""The map on the loading screen: the parts of the world, drawn from the data that was just read.

World hands over each part as it is read (areas and rivers, roads, buildings, trees and cars); its layers are painted on the reading
thread and wiped in one after the other on the window.  The painted layers are kept (data/cache/start_loadmap.bin) and used again as
long as the world is the same, so later starts only upload them."""
import collections
import hashlib
import os
import time

import numpy as np

import startcache

WIDTH = 2048
WIPE = 0.45                                                  # seconds a layer takes to come in
LAYERS = {"areas": ("areas", "water"), "roads": ("roads",), "buildings": ("buildings",), "props": ("trees", "parked", "props")}
# every layer is an image of indices into this list; 0 is see-through
COLORS = [(0, 0, 0, 0), (44, 47, 55, 255), (58, 52, 50, 255), (52, 54, 66, 255), (62, 64, 72, 255), (70, 74, 46, 255), (52, 96, 60, 255),
          (46, 108, 62, 255), (34, 84, 50, 255), (60, 130, 84, 255), (92, 90, 84, 255), (86, 146, 198, 255), (120, 112, 124, 255),
          (112, 114, 122, 255), (176, 178, 186, 255), (225, 225, 230, 255), (255, 244, 214, 255), (240, 200, 60, 255),
          (70, 160, 90, 150), (255, 140, 50, 255), (190, 120, 255, 255)]
AREA = {"residential": 1, "industrial": 2, "commercial": 3, "parking": 4, "farmland": 5, "grass": 6, "scrub": 6, "park": 7, "cemetery": 7,
        "wood": 8, "pitch": 9, "playground": 9, "plaza": 10, "water": 11}
WATER, RAIL, PATH, STREET, MAIN, HIGHWAY, HOUSE, TREE, CAR, PROP = range(11, 21)
ROAD = {"motorway": (HIGHWAY, 7), "trunk": (HIGHWAY, 7), "primary": (HIGHWAY, 6), "secondary": (HIGHWAY, 6), "tertiary": (MAIN, 5),
        "residential": (STREET, 2), "unclassified": (STREET, 2), "living_street": (STREET, 1), "service": (PATH, 1), "pedestrian": (PATH, 1)}
PALETTE = np.array([[c * a // 255 for c in (r, g, b)] + [a] for r, g, b, a in COLORS], np.uint8)
# (colours multiplied by their alpha: a thin road keeps its brightness when the image is shrunk, instead of mixing with see-through black)


class LoadMap:
    def __init__(self, path):
        self.hx = self.hy = None
        self.key = self.saved = None
        self.made = {}
        self.todo = collections.deque()                      # (layer, RGBA) painted, not on the GPU yet
        self.shown = {}                                      # layer -> [texture, time its wipe starts]
        self.path = path

    def enqueue(self, layer, idx):
        self.made[layer] = idx
        self.todo.append((layer, PALETTE[idx]))

    # ---------------------------------------------------------------- on the thread that reads the world
    def part(self, name, d):
        try:
            if name == "meta":
                self.hx = float(d["hx"] if "hx" in d else d["half"])
                self.hy = float(d.get("hy", self.hx))
                with open(os.path.join(self.path, "manifest.json"), "rb") as f:
                    self.key = hashlib.sha1(f.read()).hexdigest(), startcache.source_key("loadmap")
                if self.saved is None:
                    self.saved = startcache.load_arrays("loadmap", self.key)
            for layer in LAYERS.get(name, ()):
                if layer in self.made:
                    continue
                idx = self.saved[layer] if self.saved and layer in self.saved else self._paint(layer, d)
                self.enqueue(layer, idx)
            if name == "props" and not self.saved:
                startcache.save_arrays("loadmap", self.key, self.made)
        except Exception as e:  # noqa: BLE001 - the picture must never stop the loading
            print(f"[loadmap] {name}: {e!r}")

    def _paint(self, layer, d):
        from PIL import Image, ImageDraw
        k = WIDTH / (2 * self.hx)
        img = Image.new("L", (WIDTH, round(2 * self.hy * k)))
        dr = ImageDraw.Draw(img)

        def px(pts):
            return ((np.array([p[:2] for p in pts], np.float64) + (self.hx, self.hy)) * k).ravel().tolist()

        def dots(pts, color):
            p = ((np.asarray(pts, np.float64).reshape(-1, 2) + (self.hx, self.hy)) * k).astype(int)
            a = np.array(img)
            p = p[(p[:, 0] >= 0) & (p[:, 0] < a.shape[1]) & (p[:, 1] >= 0) & (p[:, 1] < a.shape[0])]
            a[p[:, 1], p[:, 0]] = color
            return a
        if layer == "areas":                                 # the big ones first: a park stays visible inside its neighbourhood
            size = {id(a): np.ptp([p[0] for p in a["outer"]]) * np.ptp([p[1] for p in a["outer"]]) for a in d["areas"]}
            for a in sorted(d["areas"], key=lambda a: -size[id(a)]):
                if a["kind"] != "water":
                    dr.polygon(px(a["outer"]), AREA.get(a["kind"], 1))
        elif layer == "water":
            for a in d["areas"]:
                if a["kind"] == "water":
                    dr.polygon(px(a["outer"]), WATER)
                    for h in a.get("holes") or ():
                        dr.polygon(px(h), 0)
            for w in d["wlines"]:
                dr.line(px(w["pts"]), WATER, max(1, round(w.get("w", 4) * k)))
            for r in d["rails"]:
                dr.line(px(r["pts"]), RAIL, 1)
        elif layer == "roads":
            for r in sorted(d["roads"], key=lambda r: ROAD.get(r["cls"].replace("_link", ""), (0, 0))[1]):
                color, wide = ROAD.get(r["cls"].replace("_link", ""), (0, 0))
                if color and not r.get("tunnel"):            # (footpaths would hide everything at this size)
                    dr.line(px(r["pts"]), color, wide)
        elif layer == "buildings":
            for b in d["buildings"]:
                dr.polygon(px(b["ring"]), HOUSE, HOUSE)
        elif layer == "trees":
            return dots(np.asarray(d["trees"], np.float64).reshape(-1, 4)[:, :2], TREE)
        elif layer == "parked":
            return dots([p[:2] for p in d["parked"]], CAR)
        elif layer == "props":
            return dots([p[:2] for p in d.get("bus_stops", ())], PROP)
        return np.array(img)

    # ---------------------------------------------------------------- on the window thread
    def draw(self, rl, x, y, w, h, view):
        """Draw the layers into the screen rectangle; view: the part of the world it shows (x0, y0, x1, y1)."""
        now = time.perf_counter()
        if self.todo:                                        # one upload per frame
            layer, rgba = self.todo.popleft()
            img = rl.Image(rl.ffi.cast("void *", rl.ffi.from_buffer(rgba)), rgba.shape[1], rgba.shape[0], 1, rl.PIXELFORMAT_UNCOMPRESSED_R8G8B8A8)
            tex = rl.load_texture_from_image(img)
            rl.gen_texture_mipmaps(tex)
            rl.set_texture_filter(tex, rl.TEXTURE_FILTER_TRILINEAR)
            last = max((t for _, t in self.shown.values()), default=0.0)
            self.shown[layer] = tex, max(now, last + .08)
        for layer in sorted(self.shown, key=lambda k: k == "roads"):       # the roads stay on top of the buildings and trees
            tex, t = self.shown[layer]
            f = min(1.0, (now - t) / WIPE)
            if f <= 0.0:
                continue
            kx, ky = tex.width / (2 * self.hx), tex.height / (2 * self.hy)
            sw = (view[2] - view[0]) * kx
            rl.begin_blend_mode(rl.BLEND_ALPHA_PREMULTIPLY)
            rl.draw_texture_pro(tex, rl.Rectangle((view[0] + self.hx) * kx, (view[1] + self.hy) * ky, sw * f, (view[3] - view[1]) * ky),
                                rl.Rectangle(x, y, w * f, h), rl.Vector2(0, 0), 0.0, rl.WHITE)
            rl.end_blend_mode()
            if f < 1.0:
                rl.draw_rectangle_gradient_h(int(x + w * f) - 18, y, 18, h, rl.Color(255, 255, 255, 0), rl.Color(255, 255, 255, 150))

    def arrived(self, layer):
        s = self.shown.get(layer)
        return s is not None and time.perf_counter() > s[1]

    def close(self, rl):
        self.todo.clear()
        for tex, _ in self.shown.values():
            rl.unload_texture(tex)
        self.shown.clear()
