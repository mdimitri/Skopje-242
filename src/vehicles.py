import colorsys
import functools
import math
import random
from collections import namedtuple
"""Vehicle and pedestrian catalogue: names, sizes, collision circles, spawn weights. Pure data (sim + renderer)."""

# per style: (y0 body bottom, belt, roof) defaults
from texts import TXT
import cardoors
import carsketch
import sketchcars
_STYLE = {"hatch": (0.40, 0.95, 1.44), "sedan": (0.40, 0.98, 1.45), "taxi": (0.40, 0.98, 1.45), "mini": (0.38, 0.92, 1.36),
          "suv": (0.58, 1.10, 1.68), "van": (0.45, 1.00, 1.95), "pickup": (0.55, 1.10, 1.78), "bus": (0.50, 1.00, 3.10),
          "bike": (0.0, 0.55, 1.05), "heli": (0.55, 1.3, 3.4), "apc": (0.62, 1.55, 2.35), "wagon": (0.40, 0.97, 1.48), "limo": (0.40, 0.98, 1.40), "truck": (0.55, 1.15, 3.0), "tractor": (0.55, 1.00, 2.5)}
BLACK, WHITE_, SILVER = (30, 30, 34), (236, 236, 240), (190, 192, 198)
ARMY = (78, 92, 52)                                           # olive drab of the army's vehicles
DOUBLE_DECKER_LENGTH = 10.8

# name, style, L, W, roof (None = style default), traffic weight, fixed colour (None = random paint), extra
_V = [
    ("Zastava Yugo", "hatch", 3.85, 1.67, 1.38, 6, None, ""),
    ("Golf Dvojka", "hatch", 3.985, 1.665 / 0.93, 1.415, 7, None, ""),
    ("Kombi", "van", 4.50, 1.90, None, 3, None, ""),
    ("Lada Niva", "suv", 3.75, 1.83, 1.64, 3, None, ""),
    ("Mercedes 190", "sedan", 4.420, 1.678 / 0.93, 1.383, 5, None, ""),
    ("Taxi Zlatna Zolta", "taxi", 4.40, 1.85, None, 3, (238, 192, 28), ""),
    ("Gradski Avtobus", "bus", 9.60, 2.40, None, 1, (232, 232, 236), ""),
    ("Fico", "mini", 3.20, 1.75, 1.36, 3, None, ""),
    ("Pikap Tovarnik", "pickup", 5.00, 1.95, None, 2, None, ""),
    # ---- 50 more
    ("Zastava 101 Skala", "hatch", 3.99, 1.77, 1.4, 5, None, ""),
    ("Zastava Koral", "hatch", 3.70, 1.67, 1.38, 4, None, ""),
    ("Lada Samara", "hatch", 4.00, 1.77, 1.4, 4, None, ""),
    ("Lada 1500", "sedan", 4.10, 1.77, 1.4, 3, None, ""),
    ("Moskvich 412", "sedan", 4.10, 1.75, 1.45, 2, None, ""),
    ("Trabant 601", "mini", 3.55, 1.75, 1.45, 3, None, ""),
    ("Wartburg 353", "sedan", 4.20, 1.75, 1.47, 2, None, ""),
    ("Skoda Octavia Karavan", "wagon", 4.60, 1.90, 1.46, 4, None, ""),
    ("Pachuvka 2CV", "mini", 3.80, 1.75, 1.60, 2, None, ""),
    ("Renault 4 Katrca", "hatch", 3.70, 1.75, 1.55, 3, None, ""),
    ("Fiat 126 Peglica", "mini", 3.05, 1.75, 1.34, 3, None, ""),
    ("Fiat Punto", "hatch", 3.85, 1.81, 1.48, 4, None, ""),
    ("Fiat Uno", "hatch", 3.70, 1.75, 1.42, 3, None, ""),
    ("Opel Kadett", "hatch", 4.00, 1.80, 1.4, 4, None, ""),
    ("Opel Astra Karavan", "wagon", 4.50, 1.85, 1.5, 3, None, ""),
    ("Audi 80 Bachok", "sedan", 4.50, 1.85, 1.4, 3, None, ""),
    ("BMW E36 Bavarka", "sedan", 4.433, 1.698 / 0.93, 1.393, 3, BLACK, ""),
    ("BMW X5 Chorbadzija", "suv", 4.70, 2.00, 1.75, 2, BLACK, ""),
    ("Mercedes 124 Taksist", "sedan", 4.70, 1.90, None, 3, (222, 214, 190), ""),
    ("Mercedes S Mafijash", "sedan", 5.20, 2.00, 1.45, 1, BLACK, ""),
    ("Mercedes G Politichar", "suv", 4.40, 1.95, 1.95, 1, BLACK, ""),
    ("Sprinter Gastarbajter", "van", 5.90, 2.00, 2.55, 2, None, "roofload"),
    ("Passat Dijaspora", "sedan", 4.60, 1.89, 1.43, 4, None, "roofload"),
    ("Golf Trojka Gastarbajter", "hatch", 4.00, 1.85, 1.42, 4, None, "roofload"),
    ("Caddy Dostava", "van", 4.40, 1.85, 1.85, 2, WHITE_, "logo"),
    ("Transporter Kombe", "van", 4.90, 2.00, 2.00, 2, None, ""),
    ("Renault Clio", "hatch", 3.80, 1.81, 1.42, 4, None, ""),
    ("Toyota Corolla", "sedan", 4.40, 1.85, None, 4, None, ""),
    ("Land Cruiser Lovec", "suv", 4.80, 2.00, 1.85, 2, None, ""),
    ("Nissan Qashqai", "suv", 4.30, 1.95, 1.60, 3, None, ""),
    ("Dacia Duster", "suv", 4.30, 1.95, 1.68, 4, None, ""),
    ("Dacia Logan", "sedan", 4.35, 1.89, 1.53, 4, None, ""),
    ("Kia Picanto", "mini", 3.60, 1.75, 1.48, 3, None, ""),
    ("Tesla Elon", "sedan", 4.97, 2.00, 1.44, 1, WHITE_, ""),
    ("Hummer Patriot", "suv", 4.70, 2.00, 2.00, 1, (230, 190, 30), ""),
    ("Smart Sitnichka", "mini", 2.70, 1.75, 1.50, 2, None, ""),
    ("Cayenne od Germanija", "suv", 4.80, 2.00, 1.70, 1, SILVER, ""),
    ("Range Rover Ortak", "suv", 4.90, 2.00, 1.85, 1, (30, 56, 44), ""),
    ("Policiska Skoda", "sedan", 4.60, 1.90, None, 2, WHITE_, "police"),
    ("Brza Pomosh", "van", 5.60, 2.00, 2.55, 1, WHITE_, "ambulance"),
    ("Pozharna", "truck", 7.40, 2.40, 3.20, 1, (200, 30, 30), "fire"),
    ("Smetar Kamion", "truck", 7.20, 2.40, 3.20, 1, (40, 130, 70), "garbage"),
    ("Betonjerka", "truck", 7.50, 2.40, 3.40, 1, (230, 130, 30), "mixer"),
    ("Pajak Vlechna Sluzhba", "pickup", 5.60, 2.00, 1.90, 1, (240, 200, 30), "tow"),
    ("Burek Dostava", "van", 4.60, 1.95, 2.10, 2, (240, 200, 60), "burek"),
    ("Makedonska Posta", "van", 5.00, 2.00, 2.30, 1, (240, 200, 30), "post"),
    ("Traktor IMT", "tractor", 6.90, 1.95, 2.60, 1, (164, 39, 37), ""),   # with its manure trailer, see RIGS
    ("Svadbarska Limuzina", "limo", 6.60, 2.00, None, 1, WHITE_, "ribbons"),
    ("Avtobus Skopje-Ohrid", "bus", 12.0, 2.40, 3.40, 1, WHITE_, "coach"),
    ("Sladoled Kombe", "van", 4.30, 1.90, 2.10, 1, (240, 170, 200), "icecream"),
    # ---- round 7: second-hand imports from the west, 2000s-2010s, as Skopje knows them
    ("Golf Petka TDI", "hatch", 4.20, 1.91, None, 7, None, ""),
    ("Golf Shestka Uvezen", "hatch", 4.20, 1.93, None, 6, None, "spoiler"),
    ("Passat B5 Karavan", "wagon", 4.70, 1.89, None, 6, None, "roofload"),
    ("Passat B6 TDI", "sedan", 4.77, 1.97, None, 5, None, ""),
    ("Audi A4 Avant Shvajcarska", "wagon", 4.60, 1.92, None, 4, None, ""),
    ("Audi A6 Nemachka", "sedan", 4.92, 2.00, None, 3, BLACK, ""),
    ("BMW E46 Tjunirana", "sedan", 4.47, 1.89, 1.42, 4, BLACK, "spoiler"),
    ("BMW E39 520d", "sedan", 4.78, 1.95, None, 3, SILVER, ""),
    ("Mercedes C Klasa W203", "sedan", 4.53, 1.88, None, 4, SILVER, ""),
    ("Mercedes E Klasa W211", "sedan", 4.82, 1.97, None, 3, BLACK, ""),
    ("Opel Astra G", "hatch", 4.11, 1.86, None, 5, None, ""),
    ("Opel Corsa C", "hatch", 3.82, 1.80, None, 5, None, ""),
    ("Opel Zafira Familijarna", "van", 4.32, 1.89, 1.68, 4, None, ""),
    ("Renault Megane Scenic", "van", 4.26, 1.90, 1.65, 4, None, ""),
    ("Peugeot 206", "hatch", 3.84, 1.80, None, 5, None, ""),
    ("Peugeot 307 SW", "wagon", 4.42, 1.91, None, 3, None, ""),
    ("Citroen Berlingo", "van", 4.14, 1.87, 1.80, 4, None, ""),
    ("Fiat Stilo", "hatch", 4.18, 1.91, None, 3, None, ""),
    ("Fiat Multipla", "van", 4.00, 2.00, 1.67, 2, (120, 170, 120), ""),
    ("Skoda Fabia", "hatch", 3.97, 1.80, None, 6, None, ""),
    ("Skoda Octavia Taksi", "taxi", 4.57, 1.92, None, 4, (238, 192, 28), ""),
    ("Seat Leon Kupra", "hatch", 4.32, 1.92, None, 3, (200, 30, 30), "spoiler"),
    ("Hyundai Getz", "hatch", 3.81, 1.82, None, 4, None, ""),
    ("Toyota Yaris", "hatch", 3.75, 1.81, None, 4, None, ""),
    ("Ford Focus Karavan", "wagon", 4.47, 1.99, None, 4, None, ""),
    ("Ford Transit Shverc", "van", 5.20, 2.00, 2.30, 2, WHITE_, "roofload"),
    ("Volvo V70 Dedov", "wagon", 4.71, 1.95, None, 2, SILVER, ""),
    ("Golf Chetvorka Bez Registracija", "hatch", 4.15, 1.88, None, 5, None, ""),
    ("JSP Dvokatnik", "bus", DOUBLE_DECKER_LENGTH, 2.40, 4.30, 0, (200, 32, 36), "jsp"),
    ("JSP Zglobni", "bus", DOUBLE_DECKER_LENGTH * 1.5, 2.40, 3.10, 0, (200, 32, 36), "jsp"),
    # ---- two-wheelers: only ever got by knocking an NPC rider off (traffic weight 0)
    ("Velosiped", "bike", 1.75, 0.55, 1.05, 0, (200, 40, 40), "bike"),
    ("Moped Tomos", "bike", 1.80, 0.65, 1.10, 0, (210, 90, 30), "moped"),
    ("Glovo Skuter", "bike", 1.85, 0.70, 1.10, 0, (255, 208, 0), "scooter"),
    ("E-Trotinet", "bike", 1.20, 0.50, 1.05, 0, (30, 30, 34), "kick"),
    # ---- round 30: the police van and the heavy lorries (traffic weight 0: see HEAVY / Traffic.spawn, they only drive the big roads)
    ("Maritsa", "van", 6.60, 2.10, 2.75, 1, (20, 38, 104), "marica"),
    ("Kamion Tovarnik", "truck", 8.60, 2.45, 3.60, 0, None, "cargo"),
    ("Tir Rinfuz", "truck", 15.80, 2.55, 4.05, 0, None, "semi"),
    ("Cisterna Gorivo", "truck", 11.50, 2.50, 3.30, 0, None, "tanker"),
    # ---- medical helicopter: parked on hospital helipads (Sim._make_helis), never in traffic
    ("Helikopter Brza Pomosh", "heli", 11.0, 2.6, 3.4, 0, WHITE_, "medheli"),
    # ---- army barracks (compounds.py): parked inside the Касарни only, never in traffic
    ("Voen Hamer", "suv", 4.90, 2.20, 1.90, 0, ARMY, "army"),
    ("Voena Niva", "suv", 3.75, 1.83, 1.64, 0, ARMY, "army"),
    ("Voen Kamion", "truck", 7.40, 2.45, 3.25, 0, ARMY, "armytruck"),
    ("BTR-80", "apc", 7.65, 2.90, 2.35, 0, ARMY, "btr"),
    # ---- road crews (crews.py): never in traffic; the paint truck, the arrow-board truck and the cone truck of a working convoy,
    # and the traffic cone itself, which is only a small box the traffic AI drives round (never given a model: NO_MODEL)
    ("Kamion za Linii", "truck", 7.60, 2.40, 3.30, 0, (244, 196, 28), "linepaint"),
    ("Signalen Kamion", "truck", 6.90, 2.40, 3.30, 0, (244, 196, 28), "arrowboard"),
    ("Kamion za Konusi", "truck", 7.00, 2.40, 3.20, 0, (244, 196, 28), "conetruck"),
    ("Soobrakaen Konus", "mini", 0.45, 0.48, 0.70, 0, (240, 110, 30), "cone"),
    # ---- wanted level (wanted.py): the police helicopter that circles you from 3 stars up, never in traffic
    ("Helikopter Policija", "heli", 7.6, 2.0, 2.5, 0, (236, 238, 244), "polheli"),
]
FIRST_SKETCH = len(_V)                                       # from here on: vehicles that exist only as sketch models (sketchcars.py)
_V += [(name, style, length, width / 0.93, roof, 0, colour, role) for name, _mk, style, length, width, roof, colour, role in sketchcars.ROWS]
WASHER = len(_V)
_V.append(("Cisterna Voda", "truck", 7.20, 2.40, 3.20, 0, (33, 155, 185), "washer"))
N = len(_V)
IDS = [v[0] for v in _V]
STYLE = [v[1] for v in _V]
_BELT_HEIGHT = {"Golf Dvojka": 0.850, "Mercedes 190": 0.905, "BMW E36 Bavarka": 0.920}
DIMS = [(v[2], v[3] * 0.93, _STYLE[v[1]][0], _BELT_HEIGHT.get(v[0], _STYLE[v[1]][1]), v[4] or _STYLE[v[1]][2]) for v in _V]   # L, W, y0, belt, roof
FIXED = [v[6] for v in _V]
EXTRA = [v[7] for v in _V]
BUS = 6
ARTIC_BUS = IDS.index("JSP Zglobni")
ARTIC_LENGTH = DIMS[ARTIC_BUS][0]
ARTIC_HINGE = ARTIC_LENGTH * (0.5 - 1.0 / 1.7)              # rear section is 70% of the front, measured at the hinge
ARTIC_FRONT_AXLE = ARTIC_LENGTH / 2 - 2.45
ARTIC_MIDDLE_AXLE = ARTIC_HINGE + 1.8
ARTIC_REAR_AXLE = ARTIC_HINGE - 4.15
ARTIC_WB = ARTIC_FRONT_AXLE - ARTIC_MIDDLE_AXLE
ARTIC_JACK = 0.82
MARITSA = IDS.index("Maritsa")
SKETCHED = [i for i in range(FIRST_SKETCH, N) if carsketch.path(IDS[i])]                   # the ones whose model files are here
HEAVY = [*(IDS.index(n) for n in ("Kamion Tovarnik", "Tir Rinfuz", "Cisterna Gorivo")), *(i for i in SKETCHED if EXTRA[i] == "lorry")]      # lorries: big roads only, no tight turns
SEMI = IDS.index("Tir Rinfuz")
SEMI_TRACTOR_L = 6.4                                          # the tractor unit's own length; the rest of the 15.8 m rig is the hinged trailer
SEMI_SHIFT = DIMS[SEMI][0] / 2 - SEMI_TRACTOR_L / 2           # tractor model centre ahead of the rig centre
SEMI_HITCH = SEMI_SHIFT - 1.8                                 # fifth wheel / kingpin, ahead of the rig centre (m)
SEMI_TRAILER_L = DIMS[SEMI][0] / 2 + SEMI_HITCH               # kingpin to the trailer's tail
SEMI_AXLE = SEMI_TRAILER_L - 2.6                              # kingpin to the trailer's axle group
SEMI_REAR = SEMI_SHIFT - SEMI_TRACTOR_L * 0.29                # the tractor's rear tandem (its pivot), ahead of the rig centre (m)
SEMI_WB = SEMI_SHIFT + SEMI_TRACTOR_L * 0.36 - SEMI_REAR      # the tractor's own wheelbase, front axle to rear tandem (~4.2 m)
SEMI_JACK = 1.45                                              # articulation stop: the trailer's nose hits the cab at ~83 deg
# vehicles that pull a trailer.  x is along the rig from its centre (front +); the model of the pulling unit is drawn `shift`
# ahead of that centre; the trailer hangs at `hitch`, runs `length` back from it and rolls on axles `axle` behind it.
Rig = namedtuple("Rig", "shift body body_half hitch length axle contacts track clear box_mid box_half box_w rear wb jack "
                        "under shadow_h lamp")
TRACTOR = IDS.index("Traktor IMT")
TRACTOR_SHIFT = DIMS[TRACTOR][0] / 2 - 1.97                  # the tractor's model reaches 1.97 m ahead of its own middle
TRACTOR_TRAILER_L = 3.8
_TH = TRACTOR_SHIFT - 1.15                                    # drawbar eye, just behind the tractor
TANKER = IDS.index("Cisterna Gorivo")
TANKER_UNIT_L = 5.8                                           # the pulling unit (tankercab); the rest of the 11.5 m rig is the tank
TANKER_SHIFT = DIMS[TANKER][0] / 2 - TANKER_UNIT_L / 2
TANKER_HITCH = TANKER_SHIFT - 1.55                            # fifth wheel (tankercab.HITCH)
TANKER_TRAILER_L = DIMS[TANKER][0] / 2 + TANKER_HITCH         # kingpin to the tank's tail
TANKER_REAR = TANKER_SHIFT - 1.70                             # between the unit's rear pair
RIGS = {
    TANKER: Rig(TANKER_SHIFT, TANKER_SHIFT, TANKER_UNIT_L / 2, TANKER_HITCH, TANKER_TRAILER_L, TANKER_TRAILER_L - 1.9,
                (TANKER_TRAILER_L - 1.25, TANKER_TRAILER_L - 2.55), 1.02, 0.76, (TANKER_TRAILER_L - 0.7) / 2,
                (TANKER_TRAILER_L + 0.7) / 2, 2.45 * 0.93, TANKER_REAR, TANKER_SHIFT + 2.0 - TANKER_REAR, 1.45,
                TANKER_REAR - 0.8, 3.3, (TANKER_HITCH - TANKER_TRAILER_L - 0.01, 1.0, 0.9, 0.09, 0.07)),
    SEMI: Rig(SEMI_SHIFT, SEMI_SHIFT, SEMI_TRACTOR_L / 2, SEMI_HITCH, SEMI_TRAILER_L, SEMI_AXLE,
              (SEMI_TRAILER_L - 1.4, SEMI_TRAILER_L - 3.8), 1.1, 0.76, SEMI_TRAILER_L / 2 - 0.3, SEMI_TRAILER_L / 2, 2.55 * 0.93,
              SEMI_REAR, SEMI_WB, SEMI_JACK, SEMI_REAR - 0.8, 3.9,
              (SEMI_HITCH - SEMI_TRAILER_L + 0.096, 1.23, 1.135, 0.07, 0.064)),
    TRACTOR: Rig(TRACTOR_SHIFT, TRACTOR_SHIFT + 0.41, 1.54, _TH, TRACTOR_TRAILER_L, 2.6, (2.65, 2.55), 0.9, 0.35,
                 (0.8 + TRACTOR_TRAILER_L) / 2, (TRACTOR_TRAILER_L - 0.8) / 2, 1.9, TRACTOR_SHIFT - 0.31, 1.87, 1.35,
                 TRACTOR_SHIFT - 1.1, 1.8, (_TH - TRACTOR_TRAILER_L - 0.02, 0.86, 0.78, 0.09, 0.07)),
}
IFA = IDS.index(carsketch.IFA)
if IFA in SKETCHED:
    # The IFA sketch is in whole-rig coordinates. Kingpin x=.94, rear axle x=-2.744.
    RIGS[IFA] = Rig(0., 2.56, 2.63, .94, 6.13, 3.684, (3.684, 3.684), 1.084, .76,
                    2.61, 3.52, 2.47, .87, 3.147, 1.45, .07, 3.03, (-5.172, .827, .904, .073, .12))
ARTICULATED = frozenset(RIGS) | {ARTIC_BUS}                    # every vehicle with a joint in it
HEAVY_W = [5, 3, 2] + [1] * (len(HEAVY) - 3)                                                                       # share of the heavy traffic
LARGE = [d[0] >= 6.4 and v[1] != "tractor" for d, v in zip(DIMS, _V)]     # need a wide road (a tractor and trailer do not)
_SPEED = {"truck": 0.75, "tractor": 0.45, "bus": 0.8, "limo": 0.7}
SPEED = [_SPEED.get(s, 1.0) for s in STYLE]


def _circ(L, W):
    r = W / 2 + 0.05
    return (L / 2 - r + 0.1, r)


CIRC = {i: _circ(d[0], d[1]) for i, d in enumerate(DIMS)}
_DOOR_CAB = {"bus": (0.985, 0.0), "truck": (0.24, 0.38), "pickup": (0.36, 0.10), "tractor": (0.32, -0.12)}


def door_geom(kind):
    """(hinge x, door length) of the driver's door along the body (m, front +): where the door is drawn, where people get in and out."""
    import carbody
    L = DIMS[kind][0]
    own = cardoors.get(IDS[kind])
    if own:                                                  # a mesh vehicle: where its model carries the door
        return own[0] + (RIGS[kind].shift if kind in RIGS else 0.0), own[0] - own[1]
    if STYLE[kind] in carbody.LOFT_STYLES and carbody.has(IDS[kind]):
        lay = carbody.layout(IDS[kind], L)
        return lay["hinge"], lay["door"]
    cl_f, cx_f = _DOOR_CAB.get(STYLE[kind], (0.5, 0.0))
    cl, cx = L * cl_f, L * cx_f
    front, rear = cx + cl * 0.30, cx - cl * 0.20
    if STYLE[kind] in ("bus", "truck", "tractor", "pickup"):
        rear = front - min(1.0, cl * 0.5)
    return front, max(0.6, front - rear)


def rear_axle_x(kind):
    """x of the (driven) rear axle along the body (m, front +): where the tyres leave skid marks."""
    import carbody
    if kind in RIGS:
        return RIGS[kind].rear
    if kind == ARTIC_BUS:
        return ARTIC_MIDDLE_AXLE
    if STYLE[kind] in carbody.LOFT_STYLES and carbody.has(IDS[kind]):
        return carbody.layout(IDS[kind], DIMS[kind][0])["ax_r"]
    return -DIMS[kind][0] * (0.30 if STYLE[kind] == "bus" else 0.31)


HALF_L = [d[0] / 2 for d in DIMS]                              # the body itself, no padding: what fits physically may pass
HALF_W = [d[1] / 2 for d in DIMS]
# everyday cars (no service, work or novelty vehicles); spoiler-equipped sporty kinds have half the relative weight
CAR_KINDS = [i for i in range(N) if (_V[i][5] or i in SKETCHED) and STYLE[i] in ("hatch", "sedan", "mini", "suv", "wagon", "van", "pickup", "taxi")
             and EXTRA[i] in ("", "spoiler", "roofload", "logo")]
SPORTY_KINDS = frozenset(i for i in CAR_KINDS if EXTRA[i] == "spoiler")
_CAR_WEIGHT = sum(_V[i][5] for i in CAR_KINDS) / len(CAR_KINDS)      # so cars as a whole stay as common as before
_CAR_SPAWN_SCALE = len(CAR_KINDS) / (len(CAR_KINDS) - 0.5 * len(SPORTY_KINDS))
TRAFFIC_W = [_CAR_WEIGHT * _CAR_SPAWN_SCALE * (0.5 if i in SPORTY_KINDS else 1.0) if i in CAR_KINDS
             else 0.4 if i in SKETCHED and v[7] == "service" else v[5] for i, v in enumerate(_V)]
PARKED_KINDS = [i for i in CAR_KINDS if DIMS[i][0] <= 5.2]            # parking bays are laid out for cars up to this length


AREA, AREA_CARS = 600.0, 36       # each square of the city (m) has this many of the everyday cars; another square has others


@functools.lru_cache(maxsize=4096)
def _square_cars(i, j):
    if len(CAR_KINDS) <= AREA_CARS * 3:                      # few models: all of them everywhere
        return tuple(CAR_KINDS)
    return tuple(random.Random((i * 73856093 ^ j * 19349663) & 0xffffffff).sample(CAR_KINDS, AREA_CARS))


def cars_at(x, y):
    """The everyday cars seen around a place, on the road and parked: hundreds of models in the city, few to draw at a time."""
    return _square_cars(int(x // AREA), int(y // AREA))


def cars_near(x, y, reach):
    """cars_at every place up to `reach` (m) away, the square of the place itself first."""
    squares = {(int((x + dx) // AREA), int((y + dy) // AREA)): 0 for dx, dy in
               ((0, 0), (reach, 0), (-reach, 0), (0, reach), (0, -reach), (reach, reach), (reach, -reach), (-reach, reach), (-reach, -reach))}
    return list(dict.fromkeys(kind for square in squares for kind in _square_cars(*square)))


def random_car_kind(rng, kinds=CAR_KINDS):
    return rng.choices(kinds, [0.5 if i in SPORTY_KINDS else 1.0 for i in kinds])[0]


def mix_parked(parked):
    """The built world's parked cars [(x, y, heading, colour, kind)] with everyday cars drawn from the weighted mix
    of their part of the city (a world is built with only a few); lorries and other work vehicles stay.  The same world always parks the same cars,
    whichever process loads it."""
    everyday, short = set(CAR_KINDS), set(PARKED_KINDS)
    out = []
    for q in parked:
        if q[4] in everyday:
            # A local map rebuild can insert or reorder spaces before this one.
            k = (round(q[0] * 10) * 2654435761 ^ round(q[1] * 10) * 2246822519) & 0xffffffff
            rng = random.Random(k)
            kind = random_car_kind(rng, [i for i in cars_at(q[0], q[1]) if i in short])
            q = (q[0], q[1], q[2], random_color(kind, rng), kind)
        out.append(q)
    return out
# a car's colour number: below TWO_TONE one paint, then paint with a white or black roof, then paint with racing stripes
# (the colours themselves: gl3d.paint_scheme); -1 is the player's own car
N_COLORS = 56
MP_COLORS = [(230, 60, 60), (60, 140, 235), (80, 200, 90), (240, 200, 60)]      # red blue green yellow
MP_PAINT = N_COLORS             # reserved codes 56–59 fit the six-bit vehicle palette
TWO_TONE, STRIPED = 40, 49
PEARL_RATE = 0.30
PEARL_COLORS = frozenset((0, 2, 4, 9, 13, 14, 15, 18, 20, 25, 27, 37, 40, 43, 47, 51, 54))
PEARL_CHOICES = tuple(sorted(PEARL_COLORS))
NON_PEARL_CHOICES = tuple(i for i in range(N_COLORS) if i not in PEARL_COLORS)
STRIPE_STYLES = ("hatch", "sedan", "mini", "suv", "wagon")
# private cars whose fixed colour is only their favourite: they wear it two times in five, else any colour
FAVOURITE = frozenset(("BMW E36 Bavarka", "BMW X5 Chorbadzija", "Mercedes S Mafijash", "Mercedes G Politichar", "Tesla Elon",
                       "Hummer Patriot", "Cayenne od Germanija", "Range Rover Ortak", "Audi A6 Nemachka", "BMW E46 Tjunirana",
                       "BMW E39 520d", "Mercedes C Klasa W203", "Mercedes E Klasa W211", "Fiat Multipla", "Seat Leon Kupra",
                       "Volvo V70 Dedov", "Caddy Dostava", "Ford Transit Shverc"))
PEARL_KINDS = frozenset(CAR_KINDS)
STRIPED_DROP = 0.07              # a car with racing stripes sits this much lower on its springs (m)
ENGINE_VOLUME = 1.5              # combustion gain before player headroom adjustment
STRIPED_VOLUME = 2.0             # striped cars use a power ratio
STRIPED_NIGHT_VOLUME = 3.0       # open exhaust after dark
NIGHT = 0.35                     # clock darkness from which striped cars light their underglow and open their exhausts


def headlights(body, automatic):
    override = getattr(body, "headlights", None)
    return automatic if override is None else override
# underglow colours: magenta, cyan, green, violet, blue, orange, red, yellow, pink, turquoise, ice white
NEON = ((255, 30, 200), (20, 230, 255), (60, 255, 70), (150, 60, 255), (30, 90, 255), (255, 110, 20), (255, 25, 25),
        (255, 225, 20), (255, 110, 150), (20, 255, 175), (215, 235, 255))
NEON_CYCLE = 0.12                # slow RGB cycles per second, on one striped car in four


def base_color(color):
    """The paint and livery code; negative is the player's special paint."""
    return int(color)


def is_pearlescent(kind, color):
    if color < 0 or kind % N not in PEARL_KINDS:
        return False
    import carpaint
    return carpaint.is_pearlescent(kind, color)


def random_color(kind, rng):
    return rng.randrange(N_COLORS)


def has_stripes(kind, color):
    """True for a car that wears racing stripes: the player's own (-1) and the striped colour numbers on car bodies."""
    kind %= N
    if color < 0:
        return True
    color = base_color(color)
    if color >= 60:
        return ((color - 60) // 600) in (2, 3) and STYLE[kind] in STRIPE_STYLES
    if FIXED[kind] is not None and (IDS[kind] not in FAVOURITE or color % 5 < 2):
        return False
    return STRIPED <= color < MP_PAINT and STYLE[kind] in STRIPE_STYLES


def underglow(kind, color, t=0.0):
    """The neon colour under a striped car at night and time t (s), or None (no stripes, or not a car).  One car in four
    runs through the rainbow."""
    kind %= N
    if STYLE[kind] not in STRIPE_STYLES or not has_stripes(kind, color):
        return None
    key = kind * 5 + max(0, base_color(color))
    if key % 4:
        return NEON[key % len(NEON)]
    hue = (t * NEON_CYCLE + key * 0.137) % 1.0
    return tuple(int(255 * c) for c in colorsys.hsv_to_rgb(hue, 0.85, 1.0))

# ---------------------------------------------------------------------------- road users (0-8 classic, 9 = you)
# name, speed multiplier, spawn weight, one-liners
# какво гледа играчот (внатрешните имена горе остануваат за табелите со перформанси)
MK_CAR = {
    "Velosiped": TXT("vehicles.0300"), "Moped Tomos": TXT("vehicles.0301"), "Glovo Skuter": TXT("vehicles.0302"), "E-Trotinet": TXT("vehicles.0303"),
    "Zastava Yugo": TXT("vehicles.0001"), "Golf Dvojka": TXT("vehicles.0002"), "Kombi": TXT("vehicles.0003"), "Lada Niva": TXT("vehicles.0004"), "Mercedes 190": TXT("vehicles.0005"),
    "Taxi Zlatna Zolta": TXT("vehicles.0006"), "Gradski Avtobus": TXT("vehicles.0007"), "Fico": TXT("vehicles.0008"), "Pikap Tovarnik": TXT("vehicles.0009"),
    "Zastava 101 Skala": TXT("vehicles.0010"), "Zastava Koral": TXT("vehicles.0011"), "Lada Samara": TXT("vehicles.0012"), "Lada 1500": TXT("vehicles.0013"),
    "Moskvich 412": TXT("vehicles.0014"), "Trabant 601": TXT("vehicles.0015"), "Wartburg 353": TXT("vehicles.0016"), "Skoda Octavia Karavan": TXT("vehicles.0017"),
    "Pachuvka 2CV": TXT("vehicles.0018"), "Renault 4 Katrca": TXT("vehicles.0019"), "Fiat 126 Peglica": TXT("vehicles.0020"), "Fiat Punto": TXT("vehicles.0021"),
    "Fiat Uno": TXT("vehicles.0022"), "Opel Kadett": TXT("vehicles.0023"), "Opel Astra Karavan": TXT("vehicles.0024"), "Audi 80 Bachok": TXT("vehicles.0025"),
    "BMW E36 Bavarka": TXT("vehicles.0026"), "BMW X5 Chorbadzija": TXT("vehicles.0027"), "Mercedes 124 Taksist": TXT("vehicles.0028"),
    "Mercedes S Mafijash": TXT("vehicles.0029"), "Mercedes G Politichar": TXT("vehicles.0030"), "Sprinter Gastarbajter": TXT("vehicles.0031"),
    "Passat Dijaspora": TXT("vehicles.0032"), "Golf Trojka Gastarbajter": TXT("vehicles.0033"), "Caddy Dostava": TXT("vehicles.0034"),
    "Transporter Kombe": TXT("vehicles.0035"), "Renault Clio": TXT("vehicles.0036"), "Toyota Corolla": TXT("vehicles.0037"), "Land Cruiser Lovec": TXT("vehicles.0038"),
    "Nissan Qashqai": TXT("vehicles.0039"), "Dacia Duster": TXT("vehicles.0040"), "Dacia Logan": TXT("vehicles.0041"), "Kia Picanto": TXT("vehicles.0042"),
    "Tesla Elon": TXT("vehicles.0043"), "Hummer Patriot": TXT("vehicles.0044"), "Smart Sitnichka": TXT("vehicles.0045"), "Cayenne od Germanija": TXT("vehicles.0046"),
    "Range Rover Ortak": TXT("vehicles.0047"), "Policiska Skoda": TXT("vehicles.0048"), "Brza Pomosh": TXT("vehicles.0049"), "Pozharna": TXT("vehicles.0050"),
    "Smetar Kamion": TXT("vehicles.0051"), "Betonjerka": TXT("vehicles.0052"), "Pajak Vlechna Sluzhba": TXT("vehicles.0053"), "Burek Dostava": TXT("vehicles.0054"),
    "Makedonska Posta": TXT("vehicles.0055"), "Traktor IMT": TXT("vehicles.0056"), "Svadbarska Limuzina": TXT("vehicles.0057"),
    "Avtobus Skopje-Ohrid": TXT("vehicles.0058"), "Sladoled Kombe": TXT("vehicles.0059"),
    "Golf Petka TDI": TXT("vehicles.0060"), "Golf Shestka Uvezen": TXT("vehicles.0061"),
    "Passat B5 Karavan": TXT("vehicles.0062"), "Passat B6 TDI": TXT("vehicles.0063"),
    "Audi A4 Avant Shvajcarska": TXT("vehicles.0064"), "Audi A6 Nemachka": TXT("vehicles.0065"),
    "BMW E46 Tjunirana": TXT("vehicles.0066"), "BMW E39 520d": TXT("vehicles.0067"),
    "Mercedes C Klasa W203": TXT("vehicles.0068"), "Mercedes E Klasa W211": TXT("vehicles.0069"),
    "Opel Astra G": TXT("vehicles.0070"), "Opel Corsa C": TXT("vehicles.0071"),
    "Opel Zafira Familijarna": TXT("vehicles.0072"), "Renault Megane Scenic": TXT("vehicles.0073"),
    "Peugeot 206": TXT("vehicles.0074"), "Peugeot 307 SW": TXT("vehicles.0075"),
    "Citroen Berlingo": TXT("vehicles.0076"), "Fiat Stilo": TXT("vehicles.0077"),
    "Fiat Multipla": TXT("vehicles.0078"), "Skoda Fabia": TXT("vehicles.0079"),
    "Skoda Octavia Taksi": TXT("vehicles.0080"), "Seat Leon Kupra": TXT("vehicles.0081"),
    "Hyundai Getz": TXT("vehicles.0082"), "Toyota Yaris": TXT("vehicles.0083"),
    "Ford Focus Karavan": TXT("vehicles.0084"), "Ford Transit Shverc": TXT("vehicles.0085"),
    "Volvo V70 Dedov": TXT("vehicles.0086"), "Golf Chetvorka Bez Registracija": TXT("vehicles.0087"),
    "JSP Dvokatnik": TXT("vehicles.0088"), "JSP Zglobni": TXT("vehicles.0089"),
    # round 30: not in text/ yet (the text folder is hand-edited): move these into text/02 when the editor is ready
    "Maritsa": "Марица", "Kamion Tovarnik": "Товарен камион", "Tir Rinfuz": "Шлепер", "Cisterna Gorivo": "Цистерна за гориво",
    "Helikopter Brza Pomosh": "Хеликоптер Брза помош",
    "Voen Hamer": "Воен Хамер", "Voena Niva": "Воена Лада Нива", "Voen Kamion": "Воен камион", "BTR-80": "БТР-80",
    "Kamion za Linii": "Камион за означување линии", "Signalen Kamion": "Камион со сигнална табла",
    "Kamion za Konusi": "Камион за конуси", "Soobrakaen Konus": "Сообраќаен конус",
    "Helikopter Policija": "Полициски хеликоптер",
    "Cisterna Voda": "Цистерна за миење улици",
    **{row[0]: row[1] for row in sketchcars.ROWS},
}
MK_PED = {
    "Chichko": TXT("vehicles.0090"), "Baba": TXT("vehicles.0091"), "Biznismen": TXT("vehicles.0092"), "Student": TXT("vehicles.0093"), "Navivach": TXT("vehicles.0094"), "Dete": TXT("vehicles.0095"), "Rabotnik": TXT("vehicles.0096"),
    "Devojka": TXT("vehicles.0097"), "Buregdzija": TXT("vehicles.0098"), "Ti": TXT("vehicles.0099"), "Pandur": TXT("vehicles.0100"), "Parkingar": TXT("vehicles.0101"), "Pop": TXT("vehicles.0102"), "Hipster": TXT("vehicles.0103"),
    "Influenser": TXT("vehicles.0104"), "Telefonash": TXT("vehicles.0105"), "Penzioner": TXT("vehicles.0106"), "Kafana Chicko": TXT("vehicles.0107"), "Turist": TXT("vehicles.0108"),
    "Gastarbajter": TXT("vehicles.0109"), "Majka so Kolichka": TXT("vehicles.0110"), "Partiski Aktivist": TXT("vehicles.0111"), "Advokat": TXT("vehicles.0112"),
    "Teretana Brat": TXT("vehicles.0113"), "Kiosk Chika": TXT("vehicles.0114"), "Ribar": TXT("vehicles.0115"), "Golabar": TXT("vehicles.0116"), "Komunalec": TXT("vehicles.0117"),
    "Nevesta": TXT("vehicles.0118"), "Dostavuvach": TXT("vehicles.0119"), "Velosipedist": TXT("vehicles.0120"), "Dedo na Kolo": TXT("vehicles.0121"), "Moped Tomos": TXT("vehicles.0122"),
    "Glovo Skuter": TXT("vehicles.0123"), "Trotinet Dete": TXT("vehicles.0124"), "E-Trotinet Hipster": TXT("vehicles.0125"), "Skejter": TXT("vehicles.0126"),
    "Rolerash": TXT("vehicles.0127"), "Kocija": TXT("vehicles.0128"), "Jogger": TXT("vehicles.0129"),
    "Vojnik": "Војник", "Paramedik": "Болничар", "Patar": "Патен работник", "Obezbeduvanje": "Обезбедување",
}
MK_LINES = {
    "Chichko": [TXT("vehicles.0130"), TXT("vehicles.0131")],
    "Baba": [TXT("vehicles.0132"), TXT("vehicles.0133"), TXT("vehicles.0134")],
    "Biznismen": [TXT("vehicles.0135"), TXT("vehicles.0136"), TXT("vehicles.0137")],
    "Student": [TXT("vehicles.0138"), TXT("vehicles.0139"), TXT("vehicles.0140")],
    "Navivach": [TXT("vehicles.0141"), TXT("vehicles.0142"), TXT("vehicles.0143")],
    "Dete": [TXT("vehicles.0144"), TXT("vehicles.0145"), TXT("vehicles.0146")],
    "Rabotnik": [TXT("vehicles.0147"), TXT("vehicles.0148"), TXT("vehicles.0149")],
    "Devojka": [TXT("vehicles.0150"), TXT("vehicles.0151"), TXT("vehicles.0152")],
    "Buregdzija": [TXT("vehicles.0153"), TXT("vehicles.0154"), TXT("vehicles.0155")],
    "Pandur": [TXT("vehicles.0156"), TXT("vehicles.0157"), TXT("vehicles.0158")],
    "Parkingar": [TXT("vehicles.0159"), TXT("vehicles.0160"), TXT("vehicles.0161")],
    "Pop": [TXT("vehicles.0162"), TXT("vehicles.0163"), TXT("vehicles.0164")],
    "Hipster": [TXT("vehicles.0165"), TXT("vehicles.0166"), TXT("vehicles.0167")],
    "Influenser": [TXT("vehicles.0168"), TXT("vehicles.0169"), TXT("vehicles.0170")],
    "Telefonash": [TXT("vehicles.0171"), TXT("vehicles.0172"), TXT("vehicles.0173")],
    "Penzioner": [TXT("vehicles.0174"), TXT("vehicles.0175"), TXT("vehicles.0176")],
    "Kafana Chicko": [TXT("vehicles.0177"), TXT("vehicles.0178"), TXT("vehicles.0179")],
    "Turist": [TXT("vehicles.0180"), TXT("vehicles.0181"), TXT("vehicles.0182")],
    "Gastarbajter": [TXT("vehicles.0183"), TXT("vehicles.0184"), TXT("vehicles.0185")],
    "Majka so Kolichka": [TXT("vehicles.0186"), TXT("vehicles.0187"), TXT("vehicles.0188")],
    "Partiski Aktivist": [TXT("vehicles.0189"), TXT("vehicles.0190"), TXT("vehicles.0191")],
    "Advokat": [TXT("vehicles.0192"), TXT("vehicles.0193"), TXT("vehicles.0194")],
    "Teretana Brat": [TXT("vehicles.0195"), TXT("vehicles.0196"), TXT("vehicles.0197")],
    "Kiosk Chika": [TXT("vehicles.0198"), TXT("vehicles.0199"), TXT("vehicles.0200")],
    "Ribar": [TXT("vehicles.0201"), TXT("vehicles.0202"), TXT("vehicles.0203")],
    "Golabar": [TXT("vehicles.0204"), TXT("vehicles.0205"), TXT("vehicles.0206")],
    "Komunalec": [TXT("vehicles.0207"), TXT("vehicles.0208"), TXT("vehicles.0209")],
    "Nevesta": [TXT("vehicles.0210"), TXT("vehicles.0211"), TXT("vehicles.0212")],
    "Dostavuvach": [TXT("vehicles.0213"), TXT("vehicles.0214"), TXT("vehicles.0215")],
    "Velosipedist": [TXT("vehicles.0216"), TXT("vehicles.0217"), TXT("vehicles.0218")],
    "Dedo na Kolo": [TXT("vehicles.0219"), TXT("vehicles.0220"), TXT("vehicles.0221")],
    "Moped Tomos": [TXT("vehicles.0222"), TXT("vehicles.0223"), TXT("vehicles.0224")],
    "Glovo Skuter": [TXT("vehicles.0225"), TXT("vehicles.0226"), TXT("vehicles.0227")],
    "Trotinet Dete": [TXT("vehicles.0228"), TXT("vehicles.0229"), TXT("vehicles.0230")],
    "E-Trotinet Hipster": [TXT("vehicles.0231"), TXT("vehicles.0232"), TXT("vehicles.0233")],
    "Skejter": [TXT("vehicles.0234"), TXT("vehicles.0235"), TXT("vehicles.0236")],
    "Rolerash": [TXT("vehicles.0237"), TXT("vehicles.0238"), TXT("vehicles.0239")],
    "Kocija": [TXT("vehicles.0240"), TXT("vehicles.0241"), TXT("vehicles.0242")],
    "Paramedik": ["Дишете, ќе бидете добро!", "Пациентот е стабилен.", "Внимателно со носилката!", "Останете со нас, не затворајте очи!"],
    "Jogger": [TXT("vehicles.0243"), TXT("vehicles.0244"), TXT("vehicles.0245")],
}


NAMES = [MK_CAR.get(v[0], v[0]) for v in _V]                          # what the player reads

_P = [
    ("Chichko", 1.0, 3, ["Eh, kafe bi mi dobro dojde.", "Pazar e skap, brate."]),
    ("Baba", 0.8, 3, ["Vnuk mi ne ja nosi kesata!", "Ne vo moe vreme, bre!", "Ajvarot ne se kupuva, se pravi!"]),
    ("Biznismen", 1.2, 3, ["Imam sostanok, bre!", "Vreme e pari.", "Kade mi e taksito?"]),
    ("Student", 1.1, 3, ["Imam ispit utre...", "Nema wifi, brate.", "Ajde na kafe pred predavanje."]),
    ("Navivach", 1.1, 3, ["VARDAR! VARDAR!", "Ajde Vardare!", "Sudijata e kupena!"]),
    ("Dete", 1.2, 2, ["Mamo, burek!", "Ajde da trcame!", "Gledaj, kola!"]),
    ("Rabotnik", 1.0, 3, ["Pauza e do deset.", "Ovaa dupka ja kopav juche.", "Ne mi smetaj, rabotam!"]),
    ("Devojka", 1.1, 3, ["Ajde bre, zakasnuvam.", "Kade e ova kafe?", "Sho si taka brz, bre!"]),
    ("Buregdzija", 1.0, 2, ["Burek vreli! Vreli burek!", "Imam i so sirenje, i so meso!", "Jogurt gratis do desette!"]),
    ("Ti", 1.0, 0, []),
    # ---- 30 more
    ("Pandur", 0.9, 1.5, ["Dokumenti, bre!", "Parkiranje zabraneto. Osven za mene.", "Nema kazna... ako ima burek."]),
    ("Parkingar", 1.0, 1.5, ["Daj 50 denari, bre!", "Ova e moe mesto, ortak.", "Ima mesto. Za 200."]),
    ("Pop", 0.9, 1, ["Bog da prosti. Daj donacija.", "Amin. Parkingot e greshen.", "Svetec ti pomaga, ne GPS."]),
    ("Hipster", 1.0, 1.5, ["Ova kafe e premnogu mainstream.", "Moram da imam wifi.", "Brate, ova e vintage."]),
    ("Influenser", 1.0, 1.5, ["Ajde lajkni bre!", "Segashen sted: Plostad! #blessed", "Ne gledaj, snimam!"]),
    ("Telefonash", 0.6, 2, ["Sekunda, pisham...", "Gledam, gledam... (ne gledam).", "Ae ne me tepaj, bre!"]),
    ("Penzioner", 0.6, 2, ["Vo moe vreme...", "Ova ne e Jugoslavija.", "Penzijata ne dostiga ni za kafe."]),
    ("Kafana Chicko", 0.8, 1.5, ["Ortak, sedni na kafe.", "Rakija pred rucek e zdravje.", "Sé vreme imame, bre."]),
    ("Turist", 0.9, 1.5, ["Where is Skopje 2014?!", "Is this a statue too?", "Why so many statues?"]),
    ("Gastarbajter", 0.8, 1.5, ["Vo Germanija e poinaku.", "Ovde sé e evtino!", "Mercedes ostana doma."]),
    ("Majka so Kolichka", 0.9, 1.5, ["Ne vozi brzo, ima bebe!", "Sporo, bre ludak!", "Trotoarot ne e patishte!"]),
    ("Partiski Aktivist", 1.0, 1, ["Glasaj za nas! Ima burek!", "Obecuvame sé. Sé!", "Mostot ke go gradime... pak."]),
    ("Advokat", 1.1, 1, ["Imam vrska.", "Ke te tozham, bre!", "Bez advokat ne zboruvam."]),
    ("Teretana Brat", 1.0, 1.5, ["Sila bre!", "Protein e zivot.", "Ne e debelo, e masa."]),
    ("Kiosk Chika", 0.9, 1.5, ["Cigari, vesti, loto!", "Dobitna kombinacija, samo kaj mene!", "Nema kusur, bre."]),
    ("Ribar", 0.8, 1, ["Ovde ima riba... tvrdi.", "Vardar e cista. Skoro.", "Ne mi gi plasi ribite!"]),
    ("Golabar", 0.7, 1, ["Gu-gu, mili moi.", "Golabite gi znaat site.", "Plostad e nivni."]),
    ("Komunalec", 1.0, 1, ["Kazna! 5000 denari.", "Imate li dozvola za ova disenje?", "Prijavi, ke gledame."]),
    ("Nevesta", 0.8, 0.8, ["Zdravo za mladozhenecot!", "Kade e kumot, bre?!", "Fotograf, brzo!"]),
    ("Dostavuvach", 1.6, 1.5, ["Dostava za 30 minuti, garantirano!", "Kade e ulazot? Pak.", "Burek studen, gresh moj."]),
    ("Velosipedist", 4.0, 1.2, ["Zvonche, bre! Zvonche!", "Ima li veloaleja? Nema.", "Ajde, lug, na trotoar!"]),
    ("Dedo na Kolo", 2.2, 1.2, ["Ova kolo e od 1974.", "Ne mi treba benzin, bre.", "Dzvonce nema, ima glas!"]),
    ("Moped Tomos", 5.0, 1.0, ["Bez kaciga, bez frka!", "Tomos zhivee veke!", "Brm brm, daj pat!"]),
    ("Glovo Skuter", 5.4, 1.2, ["Narachka na Plostad, brzo!", "Pet zvezdi ili nishto!", "Burek e topol... bilo."]),
    ("Trotinet Dete", 2.8, 1.0, ["Vozam brzo kako tatko!", "Mamo, gledaj, bez race!", "Ajde, trkaj me!"]),
    ("E-Trotinet Hipster", 4.5, 1.0, ["Eko-mobilnost, brate.", "Bez parkiranje, bez frka.", "Baterijata mi e 3%."]),
    ("Skejter", 2.8, 1.0, ["Kickflip! (skoro)", "Ova e park, ne trotoar.", "Pazi, padnuvam!"]),
    ("Rolerash", 3.6, 1.0, ["Ako gi imav kocnicite...", "Ae pazi se, nemam stop!", "Retro e kral."]),
    ("Kocija", 1.8, 0.6, ["Hajde, Sharo, ajde!", "Konj ne troshi gorivo.", "Sveze zelka, sveze!"]),
    ("Jogger", 3.2, 1.2, ["Petti krug, petti!", "Ne zboruvaj, trcam.", "Ovoj vozduh e ... zagaden."]),
    ("Paramedik", 1.0, 0, []),                                    # ambulance crew (services.py), never a street walker
    ("Vojnik", 1.0, 0, []),                                       # barracks guard (compounds.py), never a street walker
    ("Patar", 1.0, 0, []),                                        # road-crew worker (crews.py), never a street walker
    ("Obezbeduvanje", 1.0, 0, []),                                # school / hospital bouncer (compounds.py), never a street walker
]
from street_cast import ROLES
from street_dialogue import STORIES
_P.extend((key, role.speed, 2, []) for key, role in ROLES.items())
MK_LINES.update({key: [s.quote, s.aside, s.problem] for key, s in STORIES.items()})
MK_PED.update({key: role.name for key, role in ROLES.items()})
PED_IDS = [p[0] for p in _P]                                      # internal keys (models, fight table)
PED_NAMES = [MK_PED.get(p[0], p[0]) for p in _P]                    # what the player reads


def ped_who(p):
    """Speaker id of one pedestrian: its kind plus its own number, so each gets its own voice colour."""
    return PED_NAMES[p.arch] + "#" + str(getattr(p, "pid", 0))
PED_SPEED = [p[1] for p in _P]
WOMEN = {"Baba", "Devojka", "Majka so Kolichka", "Nevesta", *ROLES}
CHILDREN = {"Dete", "Trotinet Dete"}


def _balanced_weights(indices, weights):
    # Preserve the original child share and total adult weight. Keep relative
    # frequencies within each adult group, including zero-weight service roles.
    totals = [0., 0.]
    for i, w in zip(indices, weights):
        if PED_IDS[i] not in CHILDREN:
            totals[PED_IDS[i] in WOMEN] += w
    half = sum(w for i, w in zip(indices, weights) if PED_IDS[i] not in CHILDREN and PED_IDS[i] not in ROLES) / 2
    return [w if PED_IDS[i] in CHILDREN else w * half / totals[PED_IDS[i] in WOMEN]
            for i, w in zip(indices, weights)]


PED_W = _balanced_weights(range(len(_P)), [p[2] for p in _P])
PED_LINES = {i: MK_LINES.get(p[0], []) for i, p in enumerate(_P)}
PED_COUNT = len(_P)
PLAYER = 9
RIDERS = {"Velosipedist", "Dedo na Kolo", "Moped Tomos", "Glovo Skuter", "Trotinet Dete", "E-Trotinet Hipster", "Skejter",
          "Rolerash", "Kocija"}
# NPC riders you can knock off and ride away on: ped name -> two-wheeler vehicle name
JACK_BIKE = {"Velosipedist": "Velosiped", "Dedo na Kolo": "Velosiped", "Moped Tomos": "Moped Tomos", "Glovo Skuter": "Glovo Skuter",
             "E-Trotinet Hipster": "E-Trotinet"}
JACK_KIND = {i: IDS.index(JACK_BIKE[n]) for i, n in enumerate(PED_IDS) if n in JACK_BIKE}
BIKES = {i for i in range(N) if STYLE[i] == "bike"}
FLY = {i for i in range(N) if STYLE[i] == "heli"}                  # helicopters: Sim/actors.fly() flies them, no wheels
HELI = IDS.index("Helikopter Brza Pomosh")
POLHELI = IDS.index("Helikopter Policija")
BTR = IDS.index("BTR-80")
CREW_TRUCKS = [IDS.index(n) for n in ("Kamion za Linii", "Kamion za Konusi")]       # two trucks: the paint truck leads, the cone truck (with the arrow board on its tail) follows
CONE = IDS.index("Soobrakaen Konus")
NO_MODEL = {CONE}                                               # an obstacle for the traffic AI only: crews.py draws the cones itself
KAFANA_STYLES = ("taxi", "truck", "tractor")                 # work vehicles whose radio starts on the Кафански-лом station
KAFANA_IDS = ("Mercedes 124 Taksist", "Kombi", "Transporter Kombe", "Sprinter Gastarbajter", "Soobrakaen Konus")
KAFANA_NOT = ("Pozharna", "Voen Kamion")                      # fire engine and army truck keep the normal default
KAFANA_KINDS = frozenset(i for i, n in enumerate(IDS) if EXTRA[i] != "army" and (STYLE[i] in KAFANA_STYLES or n in KAFANA_IDS) and n not in KAFANA_NOT)


ARMY_CARS = [IDS.index(n) for n in ("Voen Hamer", "Voena Niva", "Voen Kamion")] + [i for i in SKETCHED if EXTRA[i] == "army"]
FUEL_MULT = {BTR: 6.0}                                          # the APC's tanks last this many times longer
PED_ARCH_N = PED_COUNT                                          # kept for compatibility
WALKERS = [i for i in range(PED_COUNT) if i != PLAYER and PED_IDS[i] not in RIDERS and PED_IDS[i] not in ("Vojnik", "Paramedik", "Patar", "Obezbeduvanje")]
_WALK_WEIGHTS = _balanced_weights(WALKERS, [1] * len(WALKERS))


# People emerging from parked cars can include off-duty staff. They have
# ordinary personal routines and never replace dispatched crew members.
PARKED_ADULTS = [i for i, key in enumerate(PED_IDS)
                 if i != PLAYER and key not in RIDERS and key not in CHILDREN]
_PARKED_WEIGHTS = _balanced_weights(PARKED_ADULTS, [1] * len(PARKED_ADULTS))


def random_walker(rng):
    return rng.choices(WALKERS, _WALK_WEIGHTS)[0]


PATAR = PED_IDS.index("Patar")
PARAMEDIC = PED_IDS.index("Paramedik")
SOLDIER = PED_IDS.index("Vojnik")
COP = PED_IDS.index("Pandur")
BOUNCER = PED_IDS.index("Obezbeduvanje")

# ---------------------------------------------------------------------------- handling: (top speed m/s, accel m/s2, steering, grip, mass)
MAX_ROAD_SPEED = 160.0 / 3.6
MAX_HELI_SPEED = 175.0 / 3.6
_PERF_STYLE = {"hatch": (35, 10.5, 0.68, 9.5, 1.0), "sedan": (40, 12.0, 0.62, 9.5, 1.1), "taxi": (38, 11.0, 0.62, 9.5, 1.1),
               "mini": (28, 8.0, 0.75, 9.0, 0.7), "suv": (36, 10.0, 0.56, 8.5, 1.5), "van": (31, 8.0, 0.62, 8.5, 1.6),
               "pickup": (33, 9.0, 0.60, 8.5, 1.5), "bus": (24, 4.5, 0.66, 8.0, 5.0), "wagon": (36, 10.5, 0.60, 9.5, 1.2),
               "limo": (34, 8.0, 0.58, 8.5, 1.8), "truck": (26, 5.5, 0.62, 8.0, 4.0), "tractor": (11, 3.0, 0.50, 7.5, 2.5), "bike": (9, 5.0, 0.95, 8.0, 0.2), "heli": (60, 14.0, 0.6, 8.0, 3.0),
               "apc": (21, 7.0, 0.55, 9.0, 24.0)}
_PERF_NAME = {
    "Zastava Yugo": (29, 7.5), "Golf Dvojka": (37, 11), "Mercedes 190": (44, 13), "Fico": (24, 6, 0.80), "Zastava 101 Skala": (32, 9),
    "Zastava Koral": (30, 8.5), "Lada Samara": (33, 9), "Lada 1500": (32, 8.5), "Moskvich 412": (29, 7), "Trabant 601": (25, 5.5),
    "Wartburg 353": (31, 7), "Pachuvka 2CV": (24, 4.5, 0.7), "Renault 4 Katrca": (27, 6), "Fiat 126 Peglica": (22, 4.5, 0.8),
    "Golf Trojka Gastarbajter": (41, 12.5), "Passat Dijaspora": (42, 12), "Audi 80 Bachok": (42, 12), "BMW E36 Bavarka": (50, 17, 0.70, 11),
    "BMW X5 Chorbadzija": (52, 15), "Mercedes 124 Taksist": (41, 11), "Mercedes S Mafijash": (52, 14), "Mercedes G Politichar": (40, 10, 0.5),
    "Tesla Elon": (58, 24, 0.66, 11), "Hummer Patriot": (38, 9, 0.45), "Cayenne od Germanija": (55, 18, 0.64, 11),
    "Range Rover Ortak": (46, 12), "Policiska Skoda": (48, 16, 0.66, 10.5), "Brza Pomosh": (40, 11), "Smart Sitnichka": (27, 7, 0.9),
    "Moped Tomos": (17, 7.5, 0.90, 8.5, 0.3), "Glovo Skuter": (21, 9, 0.90, 9.0, 0.35), "E-Trotinet": (11, 6, 0.95, 8.0, 0.2),
    "Lada Niva": (32, 9, 0.6, 10), "Land Cruiser Lovec": (40, 10), "Pajak Vlechna Sluzhba": (34, 9),
    "Maritsa": (38, 8.5, 0.54, 9.0, 2.0), "Voen Hamer": (40, 10, 0.5, 9.5, 2.2), "Voena Niva": (32, 9, 0.6, 10), "Tir Rinfuz": (24, 4.0, 0.62, 8.0, 7.0), "Cisterna Gorivo": (24, 4.5, 0.55, 8.0, 6.0),
}
PERF = []
for _i, _v in enumerate(_V):
    _b = list(_PERF_STYLE[_v[1]])
    _o = _PERF_NAME.get(_v[0])
    if _o:
        for _k, _x in enumerate(_o):
            _b[_k] = _x
    _b[0] *= 1.0                      # real top speeds (Martin 2026-11-16: no more ~110 km/h cap) ...
    _b[1] *= 0.76                     # ... but first-gear pull of a real car (~5 m/s2); the top-gear taper is in actors.drive
    PERF.append(tuple(_b))

# ---------------------------------------------------------------------------- fighting: (hit points, chance to fight back, punch damage)
_FIGHT_NAME = {"Chichko": (45, 0.45, 7), "Baba": (28, 0.2, 5), "Biznismen": (40, 0.3, 6), "Student": (38, 0.35, 6), "Navivach": (60, 0.9, 9),
               "Dete": (16, 0.0, 2), "Rabotnik": (60, 0.6, 9), "Devojka": (34, 0.3, 5), "Buregdzija": (50, 0.5, 7),
               "Pandur": (75, 0.85, 10), "Parkingar": (50, 0.6, 7), "Pop": (45, 0.15, 5), "Hipster": (35, 0.2, 5), "Influenser": (32, 0.1, 4),
               "Telefonash": (36, 0.1, 4), "Penzioner": (30, 0.5, 6), "Kafana Chicko": (55, 0.55, 8), "Turist": (38, 0.1, 4),
               "Gastarbajter": (52, 0.6, 8), "Majka so Kolichka": (36, 0.2, 5), "Partiski Aktivist": (42, 0.4, 6), "Advokat": (40, 0.15, 5),
               "Teretana Brat": (100, 0.95, 14), "Kiosk Chika": (38, 0.5, 6), "Ribar": (42, 0.4, 6), "Golabar": (26, 0.1, 4),
               "Komunalec": (46, 0.35, 6), "Nevesta": (32, 0.3, 5), "Dostavuvach": (40, 0.2, 5), "Jogger": (40, 0.2, 5),
               "Vojnik": (260, 1.0, 16), "Paramedik": (45, 0.1, 4), "Patar": (55, 0.5, 8), "Obezbeduvanje": (140, 1.0, 12)}
_FIGHT_NAME.update({key: (28 + role.temper * 6, role.temper * .16, 3 + role.temper)
                    for key, role in ROLES.items()})
FIGHT = [_FIGHT_NAME.get(n, (30, 0.0, 3)) for n in PED_IDS]       # riders and the player fall back to the default
KIOSK_MENU = [(TXT("vehicles.0246"), 120, 30), (TXT("vehicles.0247"), 45, 15), (TXT("vehicles.0248"), 220, 50), (TXT("vehicles.0249"), 110, 35)]


# ---------------------------------------------------------------- sound profiles (see audio.py)
_ENGINE = {}
for _i in (8, 30, 33, 34, 37, 48, 52, 53, 54, 58, MARITSA):
    _ENGINE[_i] = "engine_diesel"
for _i in (6, 57, 87, 88):
    _ENGINE[_i] = "engine_bus"
for _i in (59, 62, 66, 75, 84):
    _ENGINE[_i] = "engine_tdi"                                               # light turbodiesel cars and vans: tighter, harder knock than the big diesels
_ENGINE[89] = "engine_cycle"
_ENGINE[90] = "engine_moto"
_ENGINE[91] = "engine_scooter"
_ENGINE[92] = "engine_ev"
for _i in (49, 50, 51, 55, *HEAVY, BTR, ARMY_CARS[2]):
    _ENGINE[_i] = "engine_truck"
_ENGINE[ARMY_CARS[0]] = _ENGINE[ARMY_CARS[1]] = "engine_diesel"
for _i in (*CREW_TRUCKS, IDS.index("Signalen Kamion")):
    _ENGINE[_i] = "engine_truck"                                              # the crew's work trucks: loud heavy diesels
for _i in (25, 26, 28, 29, 43, 45, 46):
    _ENGINE[_i] = "engine_v8"
for _i in (0, 7, 9, 10, 14, 15, 17, 18, 19, 41, 44):
    _ENGINE[_i] = "engine_small"
_ENGINE[14] = "engine_two"                         # Trabant
_ENGINE[17] = _ENGINE[19] = "engine_twin"          # 2CV and Fiat 126
_ENGINE[42] = "engine_ev"
for _i in range(FIRST_SKETCH, N):
    _ENGINE[_i] = ("engine_truck" if STYLE[_i] == "truck" else "engine_diesel" if STYLE[_i] in ("van", "suv", "pickup")
                   else "engine_small" if DIMS[_i][0] < 3.65 else "engine_i4")
ENGINE_SOUND = ["engine_tractor" if STYLE[i] == "tractor" else _ENGINE.get(i, "engine_i4") for i in range(N)]
_HORN = {56: "horn_jingle", 58: "horn_jingle"}
for _i in (6, 49, 50, 51, 55, 57, 30, 34, *HEAVY):
    _HORN[_i] = "horn_truck"
for _i in (7, 14, 19, 41, 44, 0, 17):
    _HORN[_i] = "horn_small"
for _i in (11, 12, 13, 15, 18, 20, 21, 22):
    _HORN[_i] = "horn_vintage"
for _i in range(59, 87):
    _HORN.setdefault(_i, "horn_dual")
for _i in range(FIRST_SKETCH, N):
    _HORN[_i] = "horn_truck" if STYLE[_i] == "truck" else "horn_small" if DIMS[_i][0] < 3.65 else "horn_dual"
HORN_SOUND = [_HORN.get(i, "horn") for i in range(N)]
# Length sets engine and horn gain, and horn pitch. Engine pitch follows crank RPM.
SND_REF_LEN = 4.4          # m: a normal car plays at its old level
SND_DB_PER_DOUBLING = 5.0  # loudness change per doubling of length (3 dB = clearly louder)
SND_DB_MIN, SND_DB_MAX = -9.0, 3.0   # bikes/scooters at most 9 dB quieter, semis/buses at most 3 dB louder than a car (headroom, no clipping)
SND_PITCH_PER_DOUBLING = -0.10       # pitch factor change per doubling of length (bigger = deeper), clamped to 0.85..1.25


def sound_gain(kind):
    """Linear volume factor for a vehicle's engine and horn by its size."""
    db = SND_DB_PER_DOUBLING * math.log2(max(0.5, DIMS[kind][0]) / SND_REF_LEN)
    return 10.0 ** (max(SND_DB_MIN, min(SND_DB_MAX, db)) / 20.0)


def sound_pitch(kind):
    """Pitch factor for a vehicle's horn by its size (bikes higher, buses and semis deeper)."""
    return max(0.85, min(1.25, 2.0 ** (SND_PITCH_PER_DOUBLING * math.log2(max(0.5, DIMS[kind][0]) / SND_REF_LEN))))


SIREN_SOUND = {47: "siren_police", 48: "siren_amb", 49: "siren_fire", MARITSA: "siren_police"}
