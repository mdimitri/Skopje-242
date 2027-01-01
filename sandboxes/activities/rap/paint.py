"""Courtyard graffiti. Bake the floor and both wall panels when changing crews."""
import random
import pyray as r
from .battle import HERE

# The spray and drips have uneven margins. Cut in the transparent gutters.
SHEETS=(
    ('pieces-a.png',(0,414,840,1254),((413,837),(413,828),(413,821))),
    ('pieces-b.png',(0,418,836,1254),((418,836),(418,836),(418,817))),
    ('handstyles.png',(0,406,820,1254),((405,820),(403,810),(405,825))))
PANEL=418


def paint(hood,target):
    # The city footprint only needs the illustrated pavement. Each pair of
    # wings has a different combination, even on the return to a district.
    murals=[(hood//9,hood%9)]
    if target.texture.width>PANEL:
        murals.extend(((2,hood%9),(2,(hood+3+hood//9)%9)))
    pages={i:r.load_texture(str(HERE/SHEETS[i][0])) for i in {sheet for sheet,_ in murals}}
    r.begin_texture_mode(target)
    r.clear_background(r.BLANK)
    for slot,(sheet,index) in enumerate(murals):
        _,y,cuts=SHEETS[sheet]
        row,col=divmod(index,3)
        x=(0,*cuts[row],1254)
        src=(x[col]+2,y[row]+2,x[col+1]-x[col]-4,y[row+1]-y[row]-4)
        dst=(PANEL*slot+6,6,PANEL-12,PANEL-12)
        r.draw_texture_pro(pages[sheet],src,dst,(0,0),0,r.WHITE)
    r.end_texture_mode()
    for texture in pages.values():
        r.unload_texture(texture)
    r.gen_texture_mipmaps(r.ffi.addressof(target.texture))
    r.set_texture_filter(target.texture,r.TEXTURE_FILTER_TRILINEAR)
    r.set_texture_wrap(target.texture,r.TEXTURE_WRAP_CLAMP)


def backdrop(hood):
    """Dry overspray, angled cutbacks and runs behind the neighbourhood name."""
    rng=random.Random(hood+242)
    ink=(31,24,49,255)
    accent=((46,191,191),(231,63,131),(157,185,59),(58,145,219),(225,74,45),(153,80,219))[hood%6]
    for i in range(13):
        x=rng.randrange(1024)
        r.draw_line_ex((x-155,211),(x+123,39),rng.randrange(8,50),(*accent,114))
    for k in (-1,1):
        for i in range(570):
            x=512+k*rng.gauss(338,118)
            y=rng.gauss(138,58)
            r.draw_circle(int(x),int(y),rng.choice((1,2,3,7)),(*accent,rng.randrange(58,226)))
        for j in range(4):
            x=512+k*(180+85*j)
            y=55+rng.randrange(-40,42)
            path=[(x-k*116,y+112),(x+k*56,y),(x+k*31,y+68),(x+k*109,y+29)]
            for width,color in ((35,ink),(21,(*accent,255)),(4,(255,223,174,229))):
                for a,b in zip(path,path[1:]):
                    r.draw_line_ex(a,b,width,color)
    for _ in range(58):
        x,y=rng.randint(92,930),rng.randint(183,257)
        w=rng.randint(2,7)
        color=ink if rng.random()<.66 else (*accent,228)
        r.draw_rectangle(x,123,w,y-123,color)
        r.draw_circle(x+w//2,y,w*.66,color)
    return (*accent,255)
