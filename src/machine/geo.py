"""The machine: one slab, six sections, ten units wide. y runs down. Neue Montreal is licensed, so it is
read from the portfolio repo and never copied here."""
import os,math
from shapely.geometry import Polygon,Point,box
from shapely.ops import unary_union
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import DecomposingRecordingPen
P=os.environ.get('PORTFOLIO') or os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../../portfolio-site')
F=TTFont(P+'/app/_fonts/neue-montreal/regular/index.ttf');GS=F.getGlyphSet();CM=F.getBestCmap();U=F['head'].unitsPerEm
def outline(txt,size,x,y,track=-.03,n=8,by='l'):
    """list of (char,[closed polylines]) in page units, y down, y=baseline"""
    k=size/U;w=sum(GS[CM[ord(c)]].width*k+track*size for c in txt)-track*size
    if by=='r':x-=w
    if by=='c':x-=w/2
    out=[]
    for c in txt:
        g=GS[CM[ord(c)]];p=DecomposingRecordingPen(GS);g.draw(p);cs=[];cur=[]
        for op,a in p.value:
            if op=='moveTo':cur=[a[0]]
            elif op=='lineTo':cur.append(a[0])
            elif op=='curveTo':
                p0=cur[-1];a1,a2,a3=a
                for i in range(1,n+1):
                    t=i/n;s=1-t;cur.append(tuple(s**3*p0[j]+3*s*s*t*a1[j]+3*s*t*t*a2[j]+t**3*a3[j] for j in(0,1)))
            elif op=='qCurveTo':
                pts=list(a)
                if pts[-1] is None:
                    pts=pts[:-1];m=tuple((pts[-1][j]+pts[0][j])/2 for j in(0,1));cur=[m];pts.append(m)
                while len(pts)>1:
                    c1=pts.pop(0);e=pts[0] if len(pts)==1 else tuple((c1[j]+pts[0][j])/2 for j in(0,1));p0=cur[-1]
                    for i in range(1,n+1):
                        t=i/n;s=1-t;cur.append(tuple(s*s*p0[j]+2*s*t*c1[j]+t*t*e[j] for j in(0,1)))
                    if len(pts)==1:break
            elif op in('closePath','endPath'):
                if cur and cur[0]==cur[-1]:cur=cur[:-1]
                cs.append([(x+px*k,y-py*k) for px,py in cur])
        out.append((c,cs));x+=g.width*k+track*size
    return out,w

FPS,T,BR,DP,A=15,10.,.13,1.3,math.radians(17)   # frames, loop, ball radius, slab depth, camera tilt
N=int(FPS*T);LAY=[.26,.6,.94]
ease=lambda t:0 if t<=0 else 1 if t>=1 else t*t*(3-2*t)
bump=lambda t,a,b,d=.3,e=.4:ease((t-a)/d)*(1-ease((t-b)/e))
def soft(p,r=.28):return p.buffer(-r).buffer(2*r).buffer(-r,quad_segs=10)
def arc(r,a0,a1,n=14):return [(r*math.cos(a0+(a1-a0)*i/n),r*math.sin(a0+(a1-a0)*i/n)) for i in range(n+1)]
NAME=outline('Rudhresh',2.42,.36,3.45,-.035)[0]
END=outline('rudhresh.com',1.6,5,3.15,-.04,by='c')[0]
# Each section: h, cavity, gates (holes in the cavity wall), rails (x0,y0,x1,y1,out,in: gone between those times),
# arms (pivot, polylines, angle(t), material), pops (rail that only exists between two times), text
SW=lambda t:.42*(1-2*ease((t-2.2)/.35)+2*ease((t-9.3)/.5))
BK=lambda t:2.2*(bump(t,3.4,4.5,.4,.5)+bump(t,6.6,7.9,.4,.6))
bucket=[[(-1.1,-.62),(-.82,.72),(.82,.72),(1.1,-.62)]]
S=[
 dict(id='hero',h=8.1,start=62,cav=Polygon([(.3,-4),(9.7,-4),(9.7,4.7),(8.25,5.35),(8.25,6.5),(6.75,6.5),(6.75,5.35),(.3,4.3)]),gates=[box(6.6,6.2,8.4,7)],
  letters=(NAME,4.3,8.9),rails=[],text=[('Full-Stack AI Engineer',.56,.42,6.35,0,'l'),('For teams where being wrong',.36,.44,6.98,1,'l'),('is expensive.',.36,.44,7.42,1,'l')]),
 dict(id='reroute',h=6.5,start=45,cav=unary_union([box(5.05,.55,9.7,5.95),box(.3,2.55,9.7,5.95)]),gates=[box(6.9,.2,8.1,.9),box(2.55,5.5,3.65,6.3)],
  floor=[(.3,5.45,2.6,5.8),(9.7,5.1,3.6,5.8)],
  rails=[(6.75,2.6,1.55,3.75),(9.62,3.0,8.6,3.35)],arms=[((7.5,2.0),[[(-1.15,0),(1.15,0)]],lambda t:-SW(t),'org')],pops=[(2.75,2.75,2.75,3.45,1.5,4.3)],
  text=[('ReRoute',.8,.4,1.05,0,'l'),('Replans connections',.36,.44,1.58,1,'l'),('when a vessel runs late.',.36,.44,2.02,1,'l')]),
 dict(id='restock',h=6.3,start=50,cav=unary_union([box(.3,.55,5.6,5.75)]),gates=[box(2.4,.2,3.7,.9),box(4.45,5.4,5.5,6.1)],
  floor=[(.3,4.7,4.5,5.6)],rails=[],arms=[((3.0,2.5),bucket,BK,'org')],
  text=[('ReStock',.8,9.6,2.5,0,'r'),('Changes the order',.36,9.58,3.03,1,'r'),('only when it matters.',.36,9.58,3.47,1,'r')]),
 dict(id='breach',h=7.0,start=40,cav=Point(6.8,3.5).buffer(2.8,quad_segs=24),gates=[box(6.2,5.9,7.4,7.2)],floor=[],r=0,rails=[],
  arms=[((6.8,3.4),[arc(1.45,a,a+1.45) for a in(0,2*math.pi/3,4*math.pi/3)],lambda t:2*math.pi*2/3*t/T*2,'cer')],core=(6.8,3.4,.5),
  text=[('Breach',.8,.4,3.1,0,'l'),('A cyber-defence game',.36,.44,3.63,1,'l'),('with a traitor inside.',.36,.44,4.07,1,'l')]),
 dict(id='gan',h=6.7,start=0,cav=unary_union([box(.3,.55,5.9,6.15),]),cav2=box(6.4,4.35,9.7,6.15),gates=[box(8.6,4.0,9.6,4.7),box(6.5,5.8,7.5,6.6)],floor=[(9.7,5.35,7.45,5.95)],rails=[],pins=(.42,.67,5.36),
  text=[('GAN vs VAE',.56,6.4,1.35,0,'l'),('A GAN I trained,',.36,6.42,1.9,1,'l'),('imagining things',.36,6.42,2.34,1,'l'),('that don’t exist.',.36,6.42,2.78,1,'l')]),
 dict(id='footer',h=5.0,start=40,cav=box(.3,.55,9.7,12),gates=[box(5.5,.2,8.6,.9)],letters=(END,7.3,9.3),rails=[],text=[]),
]
for s in S:
    if s.get('r',1):s['cav']=soft(s['cav'])
    if 'cav2' in s:s['cav2']=soft(s['cav2'])
