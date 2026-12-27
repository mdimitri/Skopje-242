"""Bake the little pantry's plaster, tile grout, shelf occlusion and warm lamp falloff."""
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter
from PIL import Image

def bake():
    rng=np.random.default_rng(242)
    y,x=np.mgrid[0:1500,0:2400].astype('f')/3
    grain=rng.normal(size=x.shape).astype('f')
    mottled=gaussian_filter(grain,6)*17+gaussian_filter(grain,29)*69
    tiles=(y>285)
    tile=rng.uniform(.85,1.05,(8,13))[((y-285)//68).astype(int),(x//68).astype(int)]
    grout=np.minimum(x%68,(y-285)%68)
    surface=np.where(tiles,np.where(grout<1.6,.47,np.where(grout<3,1.15,tile)),1.)
    surface*=1+.04*grain+.07*mottled
    base=np.where(tiles[:,:,None],np.array([.56,.69,.59]),np.array([.88,.74,.52]))
    lighting=.37+1.23*np.exp(-((x-316)/298)**2-((y-38)/375)**2)
    for h in (112,270,427):
        lighting*=1-.62*np.exp(-np.abs(y-h)/31)
    for px in (40,761):
        lighting*=1-.73*np.exp(-np.abs(x-px)/46)
    color=base*(lighting*surface)[:,:,None]*[255,226,194]
    Image.fromarray(np.clip(color,0,255).astype('uint8')).save(
        Path(__file__).resolve().parents[1]/'assets/ajvar/pantry.webp',quality=90)

if __name__=="__main__":
    bake()
