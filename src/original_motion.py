"""Hand paths in centimetres relative to forward reach. Riders keep one hand free."""
from typing import NamedTuple


class Gesture(NamedTuple):
    gesture: str
    name: str
    moves: str
    start: tuple
    peak: tuple
    end: tuple


HANDHELD = {"Chichko", "Student", "Navivach", "Dete", "Devojka", "Buregdzija",
            "Hipster", "Turist", "Dostavuvach", "Jogger", "Obezbeduvanje"}

GESTURES = {
    "Chichko": Gesture("paperScan", "foldNews", "read peer nod", (3,12,-12), (-9,16,-9), (11,-8,-17)),
    "Baba": Gesture("weighFruit", "knotBag", "inspect count shrug", (15,-14,-9), (10,5,0), (-2,-17,-20)),
    "Biznismen": Gesture("sealBid", "showMargin", "watch text nod", (-7,-12,-11), (14,-5,1), (11,13,-6)),
    "Student": Gesture("skimNotes", "markPage", "yawn think read", (5,7,-14), (-7,18,-9), (4,-14,-12)),
    "Navivach": Gesture("blowHorn", "rallyStand", "cheer fist wave", (18,-8,3), (-12,12,-15), (20,24,6)),
    "Dete": Gesture("catchWind", "spinToy", "look wave clap", (18,2,0), (15,21,-4), (-6,9,-10)),
    "Rabotnik": Gesture("pullTape", "markWall", "wipe inspect point", (6,-23,-18), (-14,-9,-9), (24,-7,1)),
    "Devojka": Gesture("frameSketch", "traceScene", "hair peer nod", (7,-17,-17), (19,-10,-10), (-8,-21,-16)),
    "Buregdzija": Gesture("liftSlice", "platePie", "wipe wave rub", (16,-18,-4), (9,2,-6), (-11,-12,3)),
    "Pandur": Gesture("stopLane", "clearLane", "salute look point", (-5,-8,-4), (16,15,3), (24,-4,-6)),
    "Parkingar": Gesture("readPlate", "tuckFine", "inspect watch shrug", (2,5,-11), (-12,-2,-5), (14,-18,3)),
    "Pop": Gesture("blessGuest", "swingCenser", "bow nod heart", (-15,10,-11), (11,-6,-10), (3,-20,2)),
    "Hipster": Gesture("sipBrew", "judgeRoast", "glasses peer nod", (11,-11,-8), (-14,11,-16), (19,1,-12)),
    "Influenser": Gesture("frameReel", "slideFilter", "selfie kiss wave", (17,20,2), (-9,16,0), (23,10,-5)),
    "Telefonash": Gesture("huntSignal", "muteCall", "phone screen sigh", (-7,9,-8), (18,27,1), (3,-9,-12)),
    "Penzioner": Gesture("palmCoins", "countChange", "watch rub nod", (1,-20,-10), (-12,-14,-19), (13,-6,-12)),
    "Kafana Chicko": Gesture("clinkGlass", "cueBand", "cheer sing wave", (-9,-1,-11), (14,11,-1), (20,18,-8)),
    "Turist": Gesture("unfoldMap", "alignMap", "peer point look", (9,-5,-8), (-8,12,-5), (19,6,-11)),
    "Gastarbajter": Gesture("liftCase", "greetHome", "wave watch shrug", (19,-25,-19), (11,-9,-16), (-4,-15,-10)),
    "Majka so Kolichka": Gesture("soothePram", "tuckBlanket", "nod wave sigh", (-4,-19,1), (6,-16,2), (-9,-22,-3)),
    "Partiski Aktivist": Gesture("raiseLeaflet", "canvasDoor", "point wave cheer", (-8,-9,-10), (16,19,1), (6,1,-1)),
    "Advokat": Gesture("citeClause", "restCase", "read glasses watch", (12,3,-8), (-10,9,-16), (13,-13,-14)),
    "Teretana Brat": Gesture("gripBar", "spotRep", "flex stretch wipe", (11,-22,-5), (12,12,-10), (17,-8,2)),
    "Kiosk Chika": Gesture("findIssue", "passComic", "count inspect nod", (17,-21,-13), (-8,-5,-11), (3,2,4)),
    "Ribar": Gesture("castLine", "windReel", "peer look scratch", (12,19,-14), (6,-6,3), (-8,-10,-8)),
    "Golabar": Gesture("offerGrain", "loftBird", "lookup wave peer", (-5,-17,-6), (17,0,3), (7,22,2)),
    "Komunalec": Gesture("sweepCurb", "liftLeaves", "wipe sigh look", (23,-21,-7), (-11,-17,-2), (9,-4,-11)),
    "Nevesta": Gesture("liftVeil", "cueOro", "hair wave dance", (19,-8,-17), (14,23,-12), (-8,18,-9)),
    "Dostavuvach": Gesture("scanParcel", "checkSlip", "inspect watch phone", (8,4,-14), (-12,-10,-3), (13,8,-8)),
    "Velosipedist": Gesture("signalTurn", "testBrake", "look point wave", (8,-12,0), (28,1,-8), (4,-14,-8)),
    "Dedo na Kolo": Gesture("steadyBasket", "checkPeach", "peer nod wave", (2,-14,1), (-10,-18,2), (-6,-6,-4)),
    "Moped Tomos": Gesture("revMoped", "tuneIdle", "wipe look nod", (9,-12,-3), (11,-17,-7), (14,-9,-3)),
    "Glovo Skuter": Gesture("confirmOrder", "signalDrop", "watch phone wave", (13,-10,-7), (-6,4,-10), (16,8,-4)),
    "Trotinet Dete": Gesture("ringBell", "showTrack", "wave look thumbs", (5,-11,0), (7,-7,1), (15,4,-2)),
    "E-Trotinet Hipster": Gesture("dimLamp", "testBeam", "glasses look screen", (11,-9,0), (-2,-14,-1), (4,-2,-5)),
    "Skejter": Gesture("carveBoard", "stickLanding", "cheer nod wave", (23,-14,-10), (26,12,-9), (15,-20,2)),
    "Rolerash": Gesture("slalomArm", "brakeArm", "stretch wipe nod", (14,-19,-4), (28,-4,-11), (20,10,-3)),
    "Kocija": Gesture("easeReins", "patMane", "wave nod look", (1,-16,-4), (-5,-10,-12), (4,-17,4)),
    "Jogger": Gesture("liftFlask", "paceRun", "stretch watch wipe", (14,-18,-16), (-12,9,-15), (17,-9,-8)),
    "Paramedik": Gesture("checkKit", "guideAid", "inspect wave nod", (-4,-22,-10), (12,-11,-9), (9,6,-2)),
    "Vojnik": Gesture("checkStrap", "directFile", "salute nod look", (19,-23,-16), (-4,-6,-18), (15,10,-3)),
    "Patar": Gesture("flagStop", "routeTraffic", "point wipe wave", (25,-15,-8), (17,18,-2), (-9,1,2)),
    "Obezbeduvanje": Gesture("callDesk", "waveThrough", "watch peer nod", (11,-16,-12), (-10,10,-12), (21,3,-8)),
}
