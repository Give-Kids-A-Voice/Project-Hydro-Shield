
import os as _o, sys as _s
REPO = _o.path.abspath(_o.path.join(_o.path.dirname(_o.path.abspath(__file__)), '..', '..', '..'))
AER = _o.path.join(REPO, 'scripts', 'aerial')
if len(_s.argv) > 1 and _o.path.isdir(_s.argv[1]): _s.argv[1] = _o.path.abspath(_s.argv[1])  # model dir
WORK = _o.environ.get('HS_WORK', _o.path.expanduser('~/hs-aerial-work')); _o.makedirs(WORK, exist_ok=True)
import sys,json,random
sys.path.insert(0,AER)
import numpy as np, naip, run_region as R
from PIL import Image, ImageDraw
random.seed(1)
def chip(p,yr,h=0.0004):
    bb=(p[1]-h,p[0]-h,p[1]+h,p[0]+h)
    for a,tr,crs in R.mosaic(bb,yr,naip.items(bb,yr)):
        if (a[:3].max(0)==0).mean()<0.3:
            im=Image.fromarray(np.moveaxis(a[:3],0,-1)).resize((140,140)); d=ImageDraw.Draw(im); d.ellipse((62,62,78,78),outline=(255,0,0),width=2); return im
    return Image.new('RGB',(140,140),(60,60,60))
def sheet(pts,name,years):
    W=len(years); S=Image.new('RGB',(W*142*4+8,((len(pts)+3)//4)*160),'white'); d=ImageDraw.Draw(S)
    for i,p in enumerate(pts):
        x=(i%4)*(W*142+2); y=(i//4)*160
        for j,yr in enumerate(years): S.paste(chip(p,yr),(x+j*142,y))
        d.text((x+2,y+142),f'{i}: {p[0]:.5f},{p[1]:.5f} {"/".join(map(str,years))}',fill='black')
    S.save(name)
