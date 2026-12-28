"""python composite.py FRAMES [section...]: lays the moving parts over the sharp stills and writes ../../assets/*.webp"""
import glob,os,sys
import numpy as np
from multiprocessing import Pool
from PIL import Image,ImageFilter
from geo import S,N,FPS
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../assets')
SIZES={'':(1080,83),'-m':(680,76)}
def frames(s,src,step=1):
    st=[Image.open(f).convert('RGB') for f in sorted(glob.glob(f"{src}/{s['id']}-s*.png"))];W,H=st[0].size;ar=[np.asarray(a,np.float32) for a in st]
    for j in range(0,N,step):
        im=Image.open(f"{src}/{s['id']}-{(j+s['start'])%N:03d}.png").convert('RGBA');im=im.resize((W,H),Image.LANCZOS)
        a=np.asarray(im,np.float32);inside=a[...,3:]/255 if a[...,3].min()<250 else (a[...,:3].max(2,keepdims=True)>0).astype(np.float32);a=a[...,:3]
        d=np.stack([np.asarray(Image.fromarray(np.abs(a-b).max(2).clip(0,255).astype('uint8')).filter(ImageFilter.BoxBlur(3)),np.float32) for b in ar])
        k=d.argmin(0);best=np.take_along_axis(np.stack(ar),k[None,...,None],0)[0];m=np.clip((d.min(0)-5)/7,0,1)[...,None]
        yield Image.fromarray((best+(a-best)*m*inside).clip(0,255).astype('uint8'))
def job(a):
    i,src=a;s=S[i];big=list(frames(s,src));r=[]
    for suf,(w,q) in SIZES.items():
        h=round(w*big[0].height/big[0].width);fr=[b if b.width==w else b.resize((w,h),Image.LANCZOS) for b in big];p=f"{OUT}/{s['id']}{suf}.webp"
        fr[0].save(p,save_all=True,append_images=fr[1:],duration=round(1000/FPS),loop=0,quality=q,method=3,minimize_size=False,kmax=60,kmin=30);r.append((os.path.basename(p),fr[0].size,round(os.path.getsize(p)/1e6,2)))
        fr[0].save(p.replace('.webp','-still.webp'),quality=84)
    return r
if __name__=='__main__':
    os.makedirs(OUT,exist_ok=True);want=sys.argv[2:]
    with Pool(3) as p:
        for r in p.imap_unordered(job,[(i,sys.argv[1]) for i,s in enumerate(S) if not want or s['id'] in want]):print(*r,flush=True)
