"""Label art, taken from the same shelf data for curved proofs, pantry and print."""
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT/"assets"/"ajvar"
FONTS = [ROOT/"assets"/"fonts"/f for f in ("Oswald-SemiBold.ttf","DejaVuSans-Bold.ttf","DejaVuSans.ttf")]
FONTS += sorted((ASSETS/"fonts").glob("*.ttf"))
THEMES = ("ЈСП","Балкони","Водно","Бит Пазар","Камен мост","Фиќо","Чаршија","Бетон",
          "Ќумбе","Маалски кучиња","Бурек","Мали","Студент")
PALETTES = [
    ("#fff1c9","#922f18","#326647"), ("#3c5240","#ffda79","#fff4d2"),
    ("#8a2522","#fff0bc","#efbd68"), ("#172f43","#f0b857","#fff1d2"),
    ("#f0d093","#39221f","#9d3e2e"), ("#fff4dd","#b53228","#2d4662"),
    ("#301f31","#ffaa64","#fff3c9"), ("#efe5c3","#294a42","#b5792b"),
    ("#2c2523","#f6dfb4","#e75935"), ("#f1ae45","#712421","#35281a"),
]


@lru_cache(maxsize=3)
def sheet(n):
    path=ASSETS/"stickers"/f"{n:02}.webp"
    with Image.open(path) as im:
        return im.convert("RGB")


@lru_cache(maxsize=1)
def mark():
    with Image.open(ROOT/"assets"/"icon.ico") as im:
        stamp=im.convert("RGBA").resize((256,256))
    # Trace the crown, skyline and numerals on the existing game icon.
    mask=Image.new("L",stamp.size)
    ImageDraw.Draw(mask).polygon([
        (0,51),(14,56),(16,39),(23,49),(34,42),(33,58),(51,63),(57,55),(85,56),
        (91,48),(86,36),(96,35),(100,18),(114,27),(119,41),(145,43),(145,26),
        (162,36),(162,51),(185,62),(202,43),(222,62),(234,52),(240,69),(251,76),
        (243,95),(241,108),(216,117),(198,118),(197,133),(230,136),(209,147),
        (148,160),(135,177),(126,156),(64,169),(59,155),(82,126),(53,123),
        (22,131),(0,118)],fill=255)
    stamp.putalpha(mask)
    return stamp.crop(mask.getbbox())


def label(title, sub, logo, face, colour=0):
    paper,ink,trim=PALETTES[colour]
    im=Image.new("RGBA",(1024,640),paper)
    d=ImageDraw.Draw(im)
    d.rectangle((12,12,1012,628),outline=ink,width=8)
    d.rectangle((28,28,996,612),outline=trim,width=3)
    for x in range(62,980,36):
        for y in (54,587):
            d.polygon([(x-11,y),(x,y-8),(x+11,y),(x,y+8)],fill=trim)
    atlas=sheet(logo//16)
    x,y=logo%4,logo//4%4
    sticker=atlas.crop(tuple(round(a*b/4) for a,b in zip((x,y,x+1,y+1),atlas.size*2)))
    d.ellipse((185,82,462,359),fill="white",outline=ink,width=6)
    tile=sticker.resize((241,241),Image.Resampling.LANCZOS)
    cut=Image.new("L",tile.size)
    ImageDraw.Draw(cut).ellipse((0,0,240,240),fill=255)
    im.paste(tile,(203,100),cut)
    emblem=mark().resize((344,220),Image.Resampling.LANCZOS)
    im.alpha_composite(emblem,(476,109))
    for line,y,size,style,c in [(title,433,109,face,ink),(sub,536,48,2,trim)]:
        path=FONTS[style] if style<len(FONTS) else FONTS[0]
        f=ImageFont.truetype(str(path),size)
        if not line:
            continue
        l,t,r,b=f.getbbox(line)
        s=min(1.,785/max(1,r-l),size/max(1,b-t))
        f=ImageFont.truetype(str(path),max(9,int(size*s)))
        l,t,r,b=f.getbbox(line)
        d.text((512-(l+r)/2,y-(t+b)/2),line,fill=c,font=f)
    return im
