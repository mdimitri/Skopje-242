"""Vehicle meshes built from blueprint sketches: "assets/cars from sketches/<file>[.ultra|.high|.medium].glb" (no suffix = MAX,
the full mesh), loose or inside a zip in its "packs" folder; the newest copy of a file is used.  A vehicle listed here uses
them while it has any; without them it keeps its assets/cars model.  A missing level uses the next lighter one there is,
or else the lightest.

In the files x is left, y up and z forward, in real metres; load() returns the game's frame (x forward, y up, z right), fitted to
the vehicle's own length.  Colours are linear.  Pure numpy.
"""
import json
import os
import struct
import threading
import time
import zipfile
from functools import lru_cache, wraps

import numpy as np

from sketchcars import ROWS

DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "cars from sketches")
PACKS = os.path.join(DIR, "packs")
LEVELS = ("max", "ultra", "high", "medium")
FILES = {
    "Zastava Yugo": "Zastava Yugo 45 Hatchback 1983",
    "Golf Dvojka": "001_golf2__volkswagen-golf-ii-hatchback-1983",
    "Kombi": "002_kombi__volkswagen-t1-samba-bus-1950",
    "Lada Niva": "003_niva__lada-niva-2121-suv-1977",
    "Mercedes 190": "004_mb190__mercedes-benz-w201-190-e-sedan-1982",
    "Taxi Zlatna Zolta": "004_mb190__mercedes-benz-w201-190-e-sedan-1982",
    "Fico": "007_fico__fiat-600-d-hatchback-1960",
    "Pikap Tovarnik": "008_pickup__toyota-hilux-4x4-pick-up",
    "Zastava 101 Skala": "009_zastava101__fiat-128-familiare-wagon-1971",
    "Zastava Koral": "Zastava Yugo 45 Hatchback 1983",
    "Lada Samara": "011_samara__lada-samara-2109-5-door-hatchback-1987",
    "Lada 1500": "012_lada1500__lada-riva-2106-sedan-1995",
    "Moskvich 412": "013_moskvich__azlk-moskvich-412-sedan-1967",
    "Trabant 601": "014_trabant__trabant-601-s-sedan-1960",
    "Wartburg 353": "015_wartburg__wartburg-13-sedan-1985",
    "Skoda Octavia Karavan": "016_octavia_combi__skoda-octavia-i-1-u-combi-wagon-2000",
    "Pachuvka 2CV": "017_2cv__citroen-2-cv-charleston-hatchback-1983",
    "Renault 4 Katrca": "018_r4__renault-4-gtl-wagon-1979",
    "Fiat 126 Peglica": "019_fiat126__fiat-126-hatchback-1973",
    "Fiat Punto": "020_punto__fiat-punto-3-door-hatchback-1993",
    "Fiat Uno": "021_uno__fiat-uno-60-hatchback-1983",
    "Opel Kadett": "022_kadett__opel-kadett-e-caravan-wagon-1984",
    "Opel Astra Karavan": "023_astra_caravan__opel-astra-caravan-gl-wagon-1994",
    "Audi 80 Bachok": "Audi 90 Quattro 20v Sedan 1989",
    "BMW E36 Bavarka": "025_bmw_e36__bmw-3-series-e36-sedan-1990",
    "BMW X5 Chorbadzija": "026_bmw_x5__bmw-x5-e53-suv-2000",
    "Mercedes 124 Taksist": "027_mb_w124__mercedes-benz-e-class-w124-sedan-1985",
    "Mercedes S Mafijash": "028_mb_sclass__mercedes-benz-w140-sedan-1994",
    "Mercedes G Politichar": "029_mb_gclass__mercedes-benz-g-wagen-lwd-suv-2005",
    "Sprinter Gastarbajter": "030_sprinter__dodge-sprinter-van-2006",
    "Passat Dijaspora": "031_passat__volkswagen-passat-v-b5-sedan-1996",
    "Golf Trojka Gastarbajter": "032_golf3__volkswagen-golf-iii-mk3-a3-1-h-gl-5-door-hatchback-1993",
    "Caddy Dostava": "033_caddy__volkswagen-caddy-van-2004",
    "Transporter Kombe": "034_transporter__volkswagen-transporter-van-2006",
    "Renault Clio": "035_clio__renault-clio-ii-5-door-hatchback-2004",
    "Toyota Corolla": "036_corolla__toyota-corolla-sedan-1992",
    "Land Cruiser Lovec": "037_landcruiser__toyota-land-cruiser-100-suv-1998",
    "Nissan Qashqai": "038_qashqai__nissan-qashqai-wagon-2007",
    "Dacia Duster": "039_duster__dacia-duster-suv-2011",
    "Dacia Logan": "040_logan__dacia-logan-sedan-2004",
    "Kia Picanto": "041_picanto__kia-picanto-hatchback-2005",
    "Tesla Elon": "042_tesla__tesla-model-x-2015",
    "Hummer Patriot": "043_hummer_h3__hummer-h3-suv-2006",
    "Smart Sitnichka": "044_smart__smart-fortwo-coupe-2007",
    "Cayenne od Germanija": "045_cayenne__porsche-955-cayenne-turbo-suv-2005",
    "Range Rover Ortak": "046_rangerover__land-rover-range-rover-suv-1991",
    "Policiska Skoda": "047_police_octavia__skoda-octavia-ii-1-z-sedan-2008",
    "Pozharna": "049_fire__mercedes-benz-atego-fire-truck",
    "Burek Dostava": "053_delivery_van__peugeot-boxer-van-1999",
    "Avtobus Skopje-Ohrid": "057_coach__neoplan-cityliner-1987",
    "Sladoled Kombe": "058_icecream__ford-anglia-307-e-ice-cream-van-1967",
    "Golf Petka TDI": "059_golf5__volkswagen-golf-v-mk5-a5-1-k-5-door-hatchback-2003",
    "Golf Shestka Uvezen": "060_golf6__volkswagen-golf-vi-mk6-a6-5-k-gti-5-door-hatchback-2009",
    "Passat B5 Karavan": "061_passat_b5_wagon__volkswagen-passat-v-b5-5-variant-wagon-2001",
    "Passat B6 TDI": "062_passat_b6__volkswagen-passat-vi-mk6-b6-sedan-2009",
    "Audi A4 Avant Shvajcarska": "063_audi_a4_avant__audi-a4-b6-typ-8-e-avant-wagon-2004",
    "Audi A6 Nemachka": "064_audi_a6__audi-a6-c5-sedan-1996",
    "BMW E46 Tjunirana": "065_bmw_e46__bmw-3-series-e46-sedan-1998",
    "BMW E39 520d": "066_bmw_e39__bmw-5-series-e39-sedan-1995",
    "Mercedes C Klasa W203": "067_mb_w203__mercedes-benz-c-class-w203-limousine-2001",
    "Mercedes E Klasa W211": "068_mb_w211__mercedes-benz-e-class-w211-sedan-2002",
    "Opel Astra G": "069_astra_h__opel-astra-5-door-hatchback-2004",
    "Opel Corsa C": "070_corsa_b__opel-corsa-b-hatchback-1994",
    "Opel Zafira Familijarna": "071_zafira__opel-zafira-minivan-2005",
    "Renault Megane Scenic": "072_scenic__renault-megane-scenic-minivan-1999",
    "Peugeot 206": "073_peugeot206__peugeot-206-3-door-hatchback-2006",
    "Peugeot 307 SW": "074_peugeot307sw__peugeot-307-sw-wagon-2008",
    "Citroen Berlingo": "075_berlingo__citroen-berlingo-multispace-minivan-2008",
    "Fiat Stilo": "076_stilo__fiat-stilo-5-door-hatchback-2001",
    "Fiat Multipla": "077_multipla__fiat-multipla-minivan-2004",
    "Skoda Fabia": "078_fabia__skoda-fabia-i-6-y-5-door-hatchback-2000",
    "Skoda Octavia Taksi": "079_octavia_sedan__skoda-octavia-i-1-u-hatchback-2000",
    "Seat Leon Kupra": "080_leon__seat-leon-hatchback-2000",
    "Hyundai Getz": "081_getz__hyundai-getz-hatchback-2008",
    "Toyota Yaris": "082_yaris__toyota-yaris-ii-3-door-hatchback-2006",
    "Ford Focus Karavan": "083_focus_wagon__ford-focus-ii-wagon-2006",
    "Ford Transit Shverc": "084_transit__ford-transit-bus-2005",
    "Volvo V70 Dedov": "085_volvo_v70__2006-volvo-v70-wagon",
    "Golf Chetvorka Bez Registracija": "086_golf4__volkswagen-golf-mk-iii-hatchback-1999",
    "Kamion Tovarnik": "094_cargo_truck__magirus-deutz-water-tanker-truck-1979",
    "Tir Rinfuz": "095_semi__mercedes-benz-actros-4x2-tractor-truck-2010",
    "Voen Hamer": "098_mil_hummer__hummer-humvee-open-pick-up-1984",
    "Voena Niva": "099_mil_niva__lada-niva-2121-suv-1977",
    "Voen Kamion": "100_mil_truck__ural-375-d-truck-1961",
    **{row[0]: row[0] for row in ROWS},
}
SUN = np.array([-0.45, 0.80, -0.40]) / np.linalg.norm([-0.45, 0.80, -0.40])        # gl3d's baked daylight
STRETCH = (0.94, 1.08)          # width and height follow the length this far; past it only the length is stretched
MATERIAL = {"paint": "paint", "glass": "glass", "headlight_lens": "headlight", "taillight_lens": "taillight", "indicator_lens": "indicator"}


FACTS = {}                      # {(function, vehicle): what a `fact` function measured on the model}
_MEASURES = []
_FACT_FALLBACKS = {
    "axle_spots": (),
    "indicator_mounts": None,
    "lamp_positions": (None, None, None, None, None, None),
    "door": None,
}
_ZIPS = {}
_ZIP_LOCK = threading.Lock()


def fact(measure):
    """A small measurement of a vehicle's model, made once.  The model workers send theirs along (measured), so that a vehicle new
    to the streets does not have its model read in the middle of a frame."""
    key = measure.__name__
    _MEASURES.append(measure)

    @wraps(measure)
    def known(name, **options):
        if (key, name) not in FACTS:
            import modelpool
            if modelpool._EX is not None and key in _FACT_FALLBACKS:
                return _FACT_FALLBACKS[key]
            FACTS[key, name] = measure(name, **options)
        return FACTS[key, name]
    return known


def measured(name):
    """{key of FACTS: value} of every measurement of one vehicle."""
    return {(m.__name__, name): m(name) for m in _MEASURES}


@lru_cache(maxsize=None)
def _files():
    """{(stem, level): (zip or folder, file name)} of the newest copy of every model file."""
    found = {}

    def add(place, file, when):
        stem, level = file[:-4], "max"
        if stem.rpartition(".")[2] in LEVELS[1:]:
            stem, _, level = stem.rpartition(".")
        if when >= found.get((stem, level), ((),))[0]:
            found[stem, level] = when, (place, file)
    if os.path.isdir(PACKS):
        for pack in sorted(os.listdir(PACKS)):
            if not pack.endswith(".zip"):
                continue
            try:
                with zipfile.ZipFile(os.path.join(PACKS, pack)) as z:
                    for i in z.infolist():
                        if i.filename.endswith(".glb"):
                            add(os.path.join(PACKS, pack), i.filename, i.date_time)
            except (OSError, zipfile.BadZipFile) as e:        # a pack that is still being copied in
                print(f"[carsketch] {pack}: {e}")
    if os.path.isdir(DIR):
        for e in os.scandir(DIR):
            if e.name.endswith(".glb"):
                add(DIR, e.name, time.localtime(e.stat().st_mtime)[:6])
    return {k: file for k, (_when, file) in found.items()}


@lru_cache(maxsize=None)
def path(name, level="max"):
    """The file (as _files gives it) a vehicle uses at a detail level, or None if it has no sketch model."""
    i = LEVELS.index(level)
    for other in LEVELS[i:] + LEVELS[:i][::-1]:
        file = _files().get((FILES.get(name), other))
        if file:
            return file
    return None


def glb_header(f):
    """Read the scene description without decompressing the geometry chunk."""
    prefix = f.read(20)
    return json.loads(f.read(struct.unpack_from("<I", prefix, 12)[0]))


@lru_cache(maxsize=64)
def _read(file, header_only=False):
    """(gltf, binary chunk, [(node, x/y/z of its origin, name of the wheel or front-left door it belongs to, or "")])"""
    def chunks(f):
        if header_only:
            return glb_header(f), None
        data = f.read()
        size = struct.unpack_from("<I", data, 12)[0]
        return json.loads(data[20:20 + size]), data[28 + size:]

    place, name = file
    if place.endswith(".zip"):
        with _ZIP_LOCK:
            z = _ZIPS.get(place)
            if z is None:
                z = _ZIPS[place] = zipfile.ZipFile(place)
            with z.open(name) as f:
                gltf, blob = chunks(f)
    else:
        with open(os.path.join(place, name), "rb") as f:
            gltf, blob = chunks(f)
    nodes = gltf["nodes"]
    parent = {c: i for i, n in enumerate(nodes) for c in n.get("children", ())}
    out = []
    for i, node in enumerate(nodes):
        at, group, j = np.zeros(3), "", i
        while j is not None:
            at += nodes[j].get("translation", (0, 0, 0))
            if nodes[j]["name"].startswith("wheel") or nodes[j]["name"] == "door_FL":
                group = nodes[j]["name"]
            j = parent.get(j)
        out.append((node, at, group))
    return gltf, blob, out


@lru_cache(maxsize=None)
def _fit(name, header_only=False):
    """(scale, offset) from the file's metres, axes already turned, to the vehicle's: the same for every level."""
    import vehicles as V
    kind = V.IDS.index(name)
    gltf, _blob, nodes = _read(path(name, "medium"), header_only)
    lo, hi = np.inf, -np.inf
    for node, at, group in nodes:
        if "mesh" in node and not group.startswith("wheel"):
            for p in gltf["meshes"][node["mesh"]]["primitives"]:
                a = gltf["accessors"][p["attributes"]["POSITION"]]
                lo, hi = min(lo, at[2] + a["min"][2]), max(hi, at[2] + a["max"][2])
    k = (V.SEMI_TRACTOR_L if kind == V.SEMI else V.DIMS[kind][0]) / (hi - lo)
    side = float(np.clip(k, *STRETCH))
    return np.array((k, side, side), np.float32), np.array((-(lo + hi) / 2 * k, 0, 0), np.float32)


def _turn(v):
    return np.column_stack((v[:, 2], v[:, 1], -v[:, 0]))


IFA = "096_tanker__ifa-w50-tanker-truck-1973"


def _mesh_nodes(name, gltf, nodes, scale, offset, trailer):
    for node, at, group in nodes:
        if "mesh" not in node:
            continue
        if name == IFA:
            # Keep each fitting intact. Behind the tractor frame or above the
            # fifth wheel, the entire node travels with the tank at every LOD.
            bounds = [gltf["accessors"][p["attributes"]["POSITION"]]
                      for p in gltf["meshes"][node["mesh"]]["primitives"]]
            xmin = (min(a["min"][2] for a in bounds) + at[2])*scale[0] + offset[0]
            xmax = (max(a["max"][2] for a in bounds) + at[2])*scale[0] + offset[0]
            ymin = (min(a["min"][1] for a in bounds) + at[1])*scale[1]
            if (xmin < -0.15 or (xmax < 2 and ymin > 1.12)) != trailer:
                continue
        yield node, at, group


def wheel_hubs(name, file):
    """The same fitted wheel centres as load(), without reading vertex or index buffers."""
    gltf, _, nodes = _read(file, True)
    scale, offset = _fit(name, True)
    for node, at, group in _mesh_nodes(name, gltf, nodes, scale, offset, False):
        if group.startswith("wheel") and any(gltf["materials"][p["material"]]["name"] != "lens"
                                             for p in gltf["meshes"][node["mesh"]]["primitives"]):
            yield _turn(at[None])[0].astype(np.float32) * scale + offset


@lru_cache(maxsize=64)
def load(name, file, trailer=False):
    """(body, wheels, normals, door): the first three as carmesh.load gives them; door = whether each body entry is part of the
    driver's door."""
    gltf, blob, nodes = _read(file, False)
    scale, offset = _fit(name)

    def read(i, kind=np.float32, width=3):
        a, v = gltf["accessors"][i], gltf["bufferViews"][gltf["accessors"][i]["bufferView"]]
        return np.frombuffer(blob, kind, a["count"] * width, v.get("byteOffset", 0) + a.get("byteOffset", 0)).reshape(-1, width)

    groups, wheels = {}, []
    for node, at, group in _mesh_nodes(name, gltf, nodes, scale, offset, trailer):
        rim = []
        for p in gltf["meshes"][node["mesh"]]["primitives"]:
            m = gltf["materials"][p["material"]]
            if m["name"] == "lens":                       # the clear covers: the game draws lamps without a see-through pass
                continue
            index = read(p["indices"], {5123: np.uint16, 5125: np.uint32}[gltf["accessors"][p["indices"]]["componentType"]], 1)[:, 0]
            pos = _turn(read(p["attributes"]["POSITION"]))[index]
            normal = _turn(read(p["attributes"]["NORMAL"]))[index]
            rgb = np.array(m["pbrMetallicRoughness"]["baseColorFactor"][:3], np.float32) ** (1 / 2.2)
            if group.startswith("wheel"):                 # a wheel turns: light it the same all round, tread darker than the face
                rim.append((pos * scale[1], rgb * (0.72 + 0.28 * np.abs(normal[:, 2:3]))))
                continue
            normal = normal / scale
            normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
            shade = (0.52 + 0.55 * np.clip(normal @ SUN, 0, None)[:, None]).astype(np.float32)
            material = MATERIAL.get(m["name"], "trim")
            if "side" in node["name"] and material == "indicator":
                material = "trim"                         # the repeater on the wing is not the front indicator
            pos = (pos + _turn(at[None].astype(np.float32))) * scale + offset
            col = np.repeat(shade / 1.07, 3, axis=1) if material == "paint" else shade * rgb
            groups.setdefault((material, group == "door_FL"), []).append((pos, col, normal))
        if rim:
            hub = _turn(at[None])[0].astype(np.float32) * scale + offset
            wheels.append((hub, np.concatenate([r[0] for r in rim]), np.concatenate([r[1] for r in rim]).astype(np.float32)))
    body, normals = [], []
    for (material, _door), parts in groups.items():
        body.append((material, *(np.concatenate([q[i] for q in parts]).astype(np.float32) for i in (0, 1))))
        normals.append(np.concatenate([q[2] for q in parts]).astype(np.float32))
    return body, wheels, normals, [door for _material, door in groups]


@lru_cache(maxsize=None)
def plates(name):
    """{front/rear x sign: (x, y, z, width, height)} of the number plates, as carmesh.plate_mounts."""
    scale, offset = _fit(name)
    out = {}
    for node, at, _group in _read(path(name, "medium"), False)[2]:
        e = node.get("extras", {})
        if e.get("kind") == "plate":
            x, y, z = _turn(at[None])[0] * scale + offset
            out[1 if e["end"] == "front" else -1] = (float(x), float(y), float(z), e["width"] * float(scale[2]), e["height"] * float(scale[1]))
    return out


@fact
def door(name):
    """The driver's door as a row of cardoors.DOORS, or None."""
    if path(name) is None:
        return None
    body, _wheels, _normals, doors = load(name, path(name, "medium"))
    paint = [p for (m, p, _), d in zip(body, doors) if d and m == "paint"]
    glass = [p for (m, p, _), d in zip(body, doors) if d and m == "glass"]
    if not paint:
        return None
    pts = np.concatenate(paint)
    low, top = float(pts[:, 1].min()), float(pts[:, 1].max())
    belt = float(np.concatenate(glass)[:, 1].min()) if glass else low + (top - low) * 0.6
    front, rear = float(pts[:, 0].max()), float(pts[:, 0].min())
    upper = pts[pts[:, 1] > top - 0.12]
    return front, rear, low, belt, top + 0.05, float(upper[:, 0].max())


@lru_cache(maxsize=None)
def beacon(name):
    """Whether the model carries its own roof lights."""
    return path(name) is not None and any(m["name"] == "beacon" for m in _read(path(name, "medium"), False)[0]["materials"])
