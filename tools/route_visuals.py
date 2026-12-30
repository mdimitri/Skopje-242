"""Export original 1080p captures and render engineering plates from a measured route log."""
import argparse
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from route_report import audit, DEADLINE

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "redesign visuals"
BG, PANEL, INK, SOFT, LINE = "#0b121e", "#111f30", "#f0f7ff", "#9aaec3", "#29394c"
MINT, GOLD, CORAL, BLUE = "#51e0bf", "#ffcb79", "#ff8267", "#7bb4ff"
LABELS = ["Boulevard", "Helicopter", "The square", "Star Aerodrom", "Market", "GTC", "Westbound"]
FONTS = {}


def text(x, y, label, size=26, color=INK, face="segoeui", anchor="lt"):
    key = face, size
    if key not in FONTS:
        FONTS[key] = ImageFont.truetype(face + ".ttf", size)
    draw.text((x, y), label, font=FONTS[key], fill=color, anchor=anchor)


def line(x, y, x1, y1, color=LINE, width=2):
    draw.line((x, y, x1, y1), fill=color, width=width)


def header(num, title, note):
    global img, draw
    img = Image.new("RGB", (1920, 1080), BG)
    draw = ImageDraw.Draw(img)
    line(80, 57, 123, 57, MINT, 7)
    text(147, 47, "SKOPJE 242    /    ENGINE REDESIGN     +     PHASE 00", 23, MINT, "consolab")
    text(1840, 47, f"FIELD NOTES     /     {num:02d}", 23, SOFT, "consola", "rt")
    text(76, 110, title, 65, INK, "segoeuib")
    text(82, 206, note, 29, SOFT)
    line(80, 979, 1840, 979)
    text(80, 1008, f"{log['tag'].upper()}    /    CURRENT ENGINE    /    DIAGNOSTIC", 22, SOFT, "consola")
    text(1840, 1008, "1920 × 1080     •     RTX 4070 LAPTOP", 22, SOFT, "consola", "rt")


def export(name):
    img.save(OUT / (log["tag"] + "_" + name + ".jpg"), quality=96, subsampling=0)


def pace(rows):
    header(1, "The distance to 120 FPS", "Each bar shows the median frame interval. The dot marks the 99th percentile. Lower is better.")
    high = max(50, 25 * math.ceil(max(s["p99"] for s in rows.values()) / 25))
    px = lambda ms: 425 + ms / high * 980
    for i in range(6):
        x = px(i * high / 5)
        line(x, 315, x, 904)
        text(x, 281, f"{i*high/5:g} ms", 21, SOFT, "consola", "mt")
    for x, name in [(1560,"MEDIAN"), (1710,"P99"), (1840,"FPS")]:
        text(x, 281, name, 22, SOFT, "consola","rt")
    for i, (k, row) in enumerate(rows.items()):
        y = 353 + i*85
        text(80, y, k, 24, BLUE, "consolab", "lm")
        text(145, y, LABELS[i], 30, INK, "segoeuib", "lm")
        a, b = px(row["median"]), px(row["p99"])
        line(a,y,b,y,SOFT)
        draw.rounded_rectangle((425,y-10,a,y+10), 6, fill=BLUE)
        draw.ellipse((b-8,y-8,b+8,y+8), fill=GOLD)
        for x, field in [(1560,"median"), (1710,"p99"), (1840,"fps")]:
            text(x, y, f"{row[field]:.1f}", 31, GOLD if field=="p99" else INK, "consolab","rm")
    line(px(DEADLINE), 315, px(DEADLINE), 904, MINT, 4)
    text(425, 922, "8.33 ms  /  TARGET", 22, MINT,"consolab")
    export("01_pacing")


def route_map():
    header(2, "West over Jane Sandanski", "Flight path sampled from the live player position. Each dot is a rendered frame, colored by its interval.")
    frames = [f for f in log["samples"] if f["seg"] == 6]
    points = [f["xy"] for f in frames]
    x0,z0 = map(min, zip(*points))
    x1,z1 = map(max, zip(*points))
    scale = min(1490 / (x1-x0), 550 / (z1-z0))
    def xy(x,z):
        return 960 + (x-(x0+x1)/2)*scale, 604 + (z-(z0+z1)/2)*scale
    for i in range(18):
        x = 96 + i*100*scale
        if x < 1830:
            line(x, 290, x, 910, PANEL)
    for i in range(7):
        z = 300 + i*100*scale
        if z < 925:
            line(84,z,1834,z,PANEL)
    draw.line([xy(*p) for p in points], fill=SOFT, width=2)
    for f in frames:
        x,y = xy(*f["xy"])
        color = MINT if f["frame"]<=DEADLINE else BLUE if f["frame"]<50 else GOLD if f["frame"]<100 else CORAL
        draw.ellipse((x-5,y-5,x+5,y+5), fill=color)
    for i,(frac,label) in enumerate(((0,"Novo Lisiče"),(.32,"Bato"),(.55,"Jane Sandanski"),(.78,"Aerodrom"),(1,"Tri Biseri"))):
        f = min(frames,key=lambda f:abs(f["flight_m"]-1855*frac))
        x,y=xy(*f["xy"])
        side=1 if i%2 else -1
        draw.ellipse((x-12,y-12,x+12,y+12),outline=INK,width=3)
        line(x,y+side*14,x,y+side*66,SOFT)
        line(x,y+side*66,x-side*42,y+side*66,SOFT)
        text(x-side*54,y+side*66,label,27,INK,"segoeuib","rm" if side==1 else "lm")
    for i,(color,t) in enumerate([(MINT,"≤ 8.33 ms"),(BLUE,"to 50 ms"),(GOLD,"to 100 ms"),(CORAL,"100 ms +")]):
        x=91+185*i
        line(x,927,x+22,927,color,7)
        text(x+32,927,t,21,SOFT,"consola","lm")
    line(1700-250*scale,932,1700,932,INK,4)
    text(1720,932,"250 m",22,INK,"consola","lm")
    export("02_flight")


def export_shots():
    for shot in (ROOT / "output/building_lod/routes").glob(log["tag"]+"_*.png"):
        with Image.open(shot) as image:
            if image.size != (1920,1080):
                raise ValueError(f"{shot} is {image.size}. No rescaling.")
            image.convert("RGB").save(OUT/(shot.stem+".jpg"), quality=97, subsampling=0)


def traffic():
    raw = sorted(log["samples"] + log["transitions"], key=lambda f: f["frame_id"])
    batches = [e for f in raw for e in f.get("traffic_steps", ()) if "completed" in e]
    if not batches:
        return
    header(3, "Where traffic lost time", "Each point compares simulation time with the time sent to traffic workers. Includes all seven routes and transitions.")
    total = raw[-1]["clock"]["sim_s"]
    sent = lost = 0
    x = lambda t: 175 + 1190 * t / total
    y = lambda t: 885 - 515 * t / total
    for level in range(0, int(total) + 1, 20):
        line(175, y(level), 1365, y(level))
        text(150, y(level), f"{level} s", 22, SOFT, "consola", "rm")
    current = None
    series = []
    for f in raw:
        sim = f["clock"]["sim_s"]
        if current != f.get("seg"):
            current = f["seg"]
            line(x(sim), 351, x(sim), 885, LINE)
            text(x(sim) + 8, 309, f"R{current+1}", 23, SOFT, "consolab")
        for event in f.get("traffic_steps", ()):
            sent += event.get("span_ms", 0) / 1000
            lost += event.get("dropped_ms", 0) / 1000
        series.append((x(sim), y(sent)))
    draw.polygon([*series, (x(total),y(total)), (x(0), y(0))], fill="#392934")
    draw.line(series,fill=BLUE,width=5)
    line(175,885,1365,y(total),MINT,5)
    text(175,920,"ELAPSED SIMULATION TIME",22,SOFT,"consola")
    text(1365,920,f"{len(batches)} BATCHES RETURNED",22,SOFT,"consola","rt")
    line(1440,310,1440,920)
    for i, (t, value, color) in enumerate([("SIMULATED",total,MINT), ("DISPATCHED",sent,BLUE), ("DISCARDED",lost,CORAL)]):
        yy = 342 + 185*i
        text(1500,yy,t,23,SOFT,"consolab")
        text(1496,yy+43,f"{value:.2f} s",58,color,"segoeuib")
    text(1500,898,"Includes pending time",22,SOFT)
    text(1500,928,"at the run boundaries.",22,SOFT)
    export("03_traffic")


def architecture():
    header(4, "Who owns the frame?", "The proposed handoff moves deadlines into native jobs. Every transition needs a measured cost and a rollback path.")
    for i, (name, color, boxes) in enumerate((
        ("CURRENT   /   main.py", GOLD, [
            ("01", "Input + Sim.update", "Python coordinates each tick"),
            ("02", "Prepare city + actors", "Selection, geometry, poses"),
            ("03", "Draw + present", "Shared frame thread")]),
        ("PROPOSED   /   native host", MINT, [
            ("A", "Player + simulation", "Late input and parallel jobs"),
            ("B", "Immutable state", "Publish completed samples"),
            ("C", "GPU work lists", "Cull, shade and present")]),
    )):
        y = 287 + 345*i
        text(83,y,name,26,color,"consolab")
        for j,(tag,title,detail) in enumerate(boxes):
            x = 81 + 615*j
            draw.rounded_rectangle((x,y+54,x+522,y+254),16,fill=PANEL)
            text(x+30,y+81,tag,25,color,"consolab")
            text(x+30,y+126,title,35,INK,"segoeuib")
            text(x+30,y+190,detail,26,SOFT)
            if j < 2:
                line(x+541,y+154,x+590,y+154,color,3)
                draw.polygon([(x+595,y+154),(x+581,y+146),(x+581,y+162)],fill=color)
    text(83, 917,"Separate channel for purchases, damage and saves. A newer position can replace a sample. A payment must survive.",26,SOFT)
    export("04_architecture")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log",type=Path)
    log = json.loads(parser.parse_args().log.read_bytes())
    OUT.mkdir(exist_ok=True)
    stats=audit(log)
    if len(stats["routes"]) != 7:
        raise ValueError("all seven routes required")
    pace(stats["routes"])
    route_map()
    traffic()
    architecture()
    export_shots()
