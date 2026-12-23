"""Rebuild sky textures from the panorama and D3-Celestial XHIP catalogue."""
import json
from pathlib import Path
from urllib.request import urlopen

import numpy as np
from PIL import Image

SKY = Path(__file__).resolve().parents[1] / "assets" / "sky"
CATALOG = "https://raw.githubusercontent.com/ofrohn/d3-celestial/master/data/stars.6.json"


def bake(stars):
    # Old shader placed stars in 1.5% of 70 cells/radian in both directions.
    count = round(.015 * 70**2 * 2 * np.pi**2)
    width = 4096
    radius = width / (2*np.pi*140)
    pixels = np.zeros((width//2, width, 3), np.uint8)
    for star in sorted(stars, key=lambda s: s["properties"]["mag"])[:count]:
        ra, dec = star["geometry"]["coordinates"]
        x, y = ra/360*width-.5, (90-dec)/360*width-.5
        # Compensate for converging meridians so Polaris stays round.
        scale = np.cos(np.radians(dec))
        span = int(np.ceil(radius/scale))
        j, i = np.mgrid[max(0,int(y)-5):min(width//2,int(y)+7), int(x)-span:int(x)+span+2]
        t = np.clip(1-np.hypot((i-x)*scale,j-y)/radius, 0, 1)
        # Compress the magnitude range to keep the faintest stars visible.
        magnitude = star["properties"]["mag"]
        brightness = .10 + .90*np.clip((5.-magnitude)/6.5, 0., 1.)
        mask = brightness*t*t*(3-2*t)
        seed = int(star["id"])*2654435761
        # Keep twinkle and colour constant across the point, including its
        # bilinear sampling border. Premultiplication loses precision on dim stars.
        patch = pixels[j,i%width]
        intensity = (mask*255).round().astype(np.uint8)
        replace = (intensity > patch[:,:,0]) | (patch[:,:,0] == 0)
        patch[replace,0] = intensity[replace]
        patch[replace,1:] = (seed%256, (seed>>8)%256)
        pixels[j,i%width] = patch
    Image.fromarray(pixels).save(SKY/"stars.png")
    # Both panoramas have the same northern skyline along the solar path.
    alpha = np.asarray(Image.open(SKY/"skopje.png"))[:,:,3]
    rows = np.hstack([(strip[:,1:-1]>=128).argmax(0) for strip in np.split(alpha,8)[4:]])
    np.save(SKY/"ridge.npy", rows.astype(np.uint16))


if __name__ == "__main__":
    with urlopen(CATALOG) as source:
        bake(json.load(source)["features"])
