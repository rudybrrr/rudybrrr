"""Ball physics for every section, one exact ten-second loop each: it starts empty and ends empty."""
import pymunk,math,random,json,os
from geo import *
HERE=os.path.dirname(os.path.abspath(__file__));SUB=54;dt=1/FPS/SUB
def emit(i):
    r=random.Random(7+i);g=r.gauss;out=[]
    def many(t0,t1,n,f,lay=(0,1,2)):
        for k in range(n):t=t0+(t1-t0)*k/n;x,y,vx,vy=f(t);out.append((t+r.uniform(0,.03),r.choice(lay),x,y,vx,vy))
    if i==0:
        sweep=lambda t:(min(9.4,max(.6,5+3.9*math.sin(t*2.1-1.3)+g(0,.4))),-.7-r.random()*.5,g(0,.4),2)
        many(.1,3.2,190,sweep,(0,1));many(.1,4.6,150,sweep,(2,))
    if i==1:many(0,4.3,135,lambda t:(7.5+g(0,.2),.1,g(0,.2),2))
    if i==2:many(.2,1.3,5,lambda t:(3+g(0,.15),.1,0,2));many(1.7,3.2,75,lambda t:(3+g(0,.25),.1,g(0,.2),2));many(5.0,6.4,70,lambda t:(3+g(0,.25),.1,g(0,.2),2))
    if i==3:
        def fire(t):
            a=r.choice([-2.75,-2.1,-1.57,-1.04,-.39])+g(0,.05);v=r.uniform(5,8);return 6.8+2.6*math.cos(a),3.45+2.6*math.sin(a),-v*math.cos(a),-v*math.sin(a)-1.2
        many(0,6.7,200,fire)
    if i==4:many(0,8.2,75,lambda t:(9.1+g(0,.15),4.2,g(0,.2),1.5))
    if i==5:many(0,6.6,250,lambda t:(min(9.3,max(.7,5+3.9*math.sin(t*1.9+.8)+g(0,.3))),.75,g(0,.3),1.5))
    return sorted(out)
def run(i):
    s=S[i];em=emit(i);sp=[]
    for L in range(3):
        q=pymunk.Space();q.gravity=(0,11);q.iterations=12;d={};arms=[]
        def seg(k,a,b,r=.05,body=None,e=.4):
            z=pymunk.Segment(body or q.static_body,a,b,r);z.elasticity=e;z.friction=.2;d.setdefault(k,[]).append(z);return z
        for c in filter(None,(s['cav'],s.get('cav2'))):
            p=list(c.exterior.coords)
            for a,b in zip(p,p[1:]):
                n=max(1,int(math.dist(a,b)/.1))
                for j in range(n):
                    u=[a[k]+(b[k]-a[k])*j/n for k in(0,1)];v=[a[k]+(b[k]-a[k])*(j+1)/n for k in(0,1)]
                    if not any(g.contains(Point((u[0]+v[0])/2,(u[1]+v[1])/2)) for g in s['gates']):seg('W',u,v,.02)
        for f in s.get('floor',[]):seg('W',f[:2],f[2:],.03,e=.2)
        for f in s['rails']:seg('W',f[:2],f[2:],.055,e=.2)
        for j,f in enumerate(s.get('pops',[])):seg(f'pop{j}',f[:2],f[2:4],.1)
        if 'letters' in s and L<2:
            for c,cs in s['letters'][0]:
                for p in cs:
                    for j in range(len(p)):seg('L',p[j],p[(j+1)%len(p)],.012)
        if 'core' in s:z=pymunk.Circle(q.static_body,s['core'][2],s['core'][:2]);z.elasticity=.8;d['W'].append(z)
        for pv,pl,fn,m in s.get('arms',[]):
            b=pymunk.Body(body_type=pymunk.Body.KINEMATIC);b.position=pv;q.add(b);arms.append((b,fn))
            for l in pl:
                for u,v in zip(l,l[1:]):seg('W',u,v,.06,b,.65 if 'core' in s else .3)
        sp.append((q,d,arms,set()))
    balls=[];k=0;frames=[]
    def alive(key,t):
        if key=='L':return t<s['letters'][1]+.1
        if key.startswith('pop'):p=s['pops'][int(key[3:])];return p[4]+.1<t<p[5]+.1
        return True
    for f in range(N):
        frames.append([[o,round(b.position.x,3),round(b.position.y,3)] for b,l,o in balls])
        for u in range(SUB):
            t=f/FPS+u*dt
            while k<len(em) and em[k][0]<=t:
                _,l,x,y,vx,vy=em[k];b=pymunk.Body(1,pymunk.moment_for_circle(1,0,BR));b.position=x,y;b.velocity=vx,vy;c=pymunk.Circle(b,BR);c.elasticity=.45;c.friction=.2;sp[l][0].add(b,c);balls.append((b,l,k));k+=1
            for q,d,arms,on in sp:
                for key in d:
                    al=alive(key,t)
                    if al and key not in on:q.add(*d[key]);on.add(key)
                    if not al and key in on:q.remove(*d[key]);on.discard(key)
                for b,fn in arms:b.angle=fn(t);b.angular_velocity=(fn(t+dt)-fn(t))/dt
                q.step(dt)
        for e in balls[:]:
            y=e[0].position.y
            if y>s['h']+(1.2 if i==5 else .3):sp[e[1]][0].remove(e[0],*e[0].shapes);balls.remove(e)
    return dict(frames=frames,layer=[e[1] for e in em],left=len(balls))
def debug(sim,out):
    from PIL import Image,ImageDraw
    K=26;W=Image.new('RGB',(7*265,sum(int(s['h']*K)+8 for s in S)),'#000');y0=0
    for s,z in zip(S,sim):
        for j in range(7):
            f=int((j+.6)*N/7);t=f/FPS;im=Image.new('RGB',(260,int(s['h']*K)),'#333');d=ImageDraw.Draw(im);sc=lambda p:[(x*K,y*K) for x,y in p]
            for c in filter(None,(s['cav'],s.get('cav2'))):d.polygon(sc(c.exterior.coords),fill='#111')
            for r in s['rails']+s.get('floor',[]):d.line(sc([r[:2],r[2:]]),fill='#999',width=2)
            for p in s.get('pops',[]):
                if p[4]<t<p[5]:d.line(sc([p[:2],p[2:4]]),fill='#f50',width=4)
            for c,cs in s.get('letters',[[]])[0]:
                for p in cs:d.polygon(sc(p),outline='#ddd' if t<s['letters'][1] else '#555')
            for pv,pl,fn,m in s.get('arms',[]):
                a=fn(t)
                for l in pl:d.line(sc([(pv[0]+x*math.cos(a)-y*math.sin(a),pv[1]+x*math.sin(a)+y*math.cos(a)) for x,y in l]),fill='#f50' if m=='org' else '#fff',width=3)
            if 'core' in s:x,y,r=s['core'];d.ellipse(sc([(x-r,y-r),(x+r,y+r)]),fill='#f50')
            if 'pins' in s:x,y,r=s['pins'];d.rectangle(sc([(x,y),(x+r,y+r)]),fill='#264')
            for o,x,y in z['frames'][f]:d.ellipse(sc([(x-BR,y-BR),(x+BR,y+BR)]),fill=('#fff','#9bf','#fc9')[z['layer'][o]])
            for tx,sz,x,y,c,by in s['text']:
                w=outline(tx,sz,0,0,-.03 if sz>.4 else -.012)[1];x-=w if by=='r' else 0;d.rectangle(sc([(x,y-sz*.7),(x+w,y)]),outline='#8c8')
            W.paste(im,(j*265,y0))
        y0+=int(s['h']*K)+8
    W.save(out)
if __name__=='__main__':
    from multiprocessing import Pool
    with Pool(4) as p:r=p.map(run,range(len(S)),1)
    json.dump(r,open(HERE+'/.sim.json','w'));print('left at loop point',[a['left'] for a in r],'peak',[max(map(len,a['frames'])) for a in r])
    debug(r,HERE+'/.debug.png')
