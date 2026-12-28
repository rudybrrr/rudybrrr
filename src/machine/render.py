"""python render.py SECTION WIDTH SPP OUTDIR first last step threads   (needs bpy 4.5, Python 3.11)
STILL=1 leaves the balls out and renders the whole slice; otherwise only the milled-out part is rendered,
because everything else never moves and comes from the still."""
import bpy,json,os,sys,time
import numpy as np
from mathutils import Vector
from geo import *
HERE=os.path.dirname(os.path.abspath(__file__));ID=sys.argv[1];W,SPP=map(int,sys.argv[2:4]);OUT=sys.argv[4];f0,f1,st,TH=map(int,sys.argv[5:9])
i=[s['id'] for s in S].index(ID);s=S[i];sim=json.load(open(HERE+'/.sim.json'))[i]
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;C=sc.collection
def mat(n,col,rough,metal=0,coat=0,emit=0,obj=False):
    m=bpy.data.materials.new(n);m.use_nodes=True;t=m.node_tree;b=t.nodes['Principled BSDF'];I=b.inputs
    I['Base Color'].default_value=(*col,1);I['Roughness'].default_value=rough;I['Metallic'].default_value=metal;I['Coat Weight'].default_value=coat;I['Coat Roughness'].default_value=.05
    if emit:I['Emission Color'].default_value=(*col,1);I['Emission Strength'].default_value=emit
    if obj:o=t.nodes.new('ShaderNodeObjectInfo');t.links.new(o.outputs['Color'],I['Base Color'])
    return m
PLATE=mat('plate',(.0035,.004,.005),.36);FLOOR=mat('floor',(.016,.0175,.021),.5);CER=mat('cer',(.93,.93,.91),.2,coat=.6);ALU=mat('alu',(.66,.67,.69),.24,1);CHR=mat('chr',(.95,.955,.97),.04,1)
ORG=mat('org',(1,.095,.008),.16,coat=1);TX=mat('tx',(1,1,1),.6,emit=.85);TX2=mat('tx2',(.5,.52,.55),.6,emit=.5);PIN=mat('pin',(1,1,1),.42,coat=.25,obj=True);M=dict(org=ORG,cer=CER)
def add(n,d,m):o=bpy.data.objects.new(n,d);d.materials.clear();d.materials.append(m);C.objects.link(o);return o
def shape(polys,depth,m,bev=0,n='s'):
    c=bpy.data.curves.new(n,'CURVE');c.dimensions='2D';c.fill_mode='BOTH' if depth else 'FRONT';c.extrude=max(0,depth/2-bev);c.bevel_depth=bev;c.bevel_resolution=3;c.offset=-bev
    for p in polys:
        q=c.splines.new('POLY');q.points.add(len(p)-1);q.use_cyclic_u=True
        for a,(x,y) in zip(q.points,p):a.co=(x,-y,0,1)
    o=add(n,c,m);o.rotation_euler=(math.pi/2,0,0);return o
def bev(o,w,m,sm=False):
    b=o.modifiers.new('b','BEVEL');b.width=w;b.segments=3;b.limit_method='ANGLE';o.data.materials.append(m)
    if sm:bpy.ops.object.shade_auto_smooth()
    return o
def rod(a,b,th,d,m,bw=.02):
    L=math.dist(a,b);bpy.ops.mesh.primitive_cube_add(size=1);o=bpy.context.object;o.scale=(L,d,th);bpy.ops.object.transform_apply(scale=True)
    o.location=((a[0]+b[0])/2,-d/2,-(a[1]+b[1])/2);o.rotation_euler=(0,math.atan2(b[1]-a[1],b[0]-a[0]),0);return bev(o,bw,m)
def cyl(x,y,r,d,m):
    bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=d,vertices=96);o=bpy.context.object;o.rotation_euler=(math.pi/2,0,0);o.location=(x,-d/2,-y);return bev(o,.05,m,True)
bpy.ops.mesh.primitive_plane_add(size=1);o=bpy.context.object;o.scale=(60,60,1);o.rotation_euler=(math.pi/2,0,0);o.location=(5,0,-s['h']/2);o.data.materials.append(FLOOR)
# the slab face, with the cavity milled out; it overshoots the frame so neighbouring slices meet on plain slab
lo,hi=(-9 if ID=='hero' else -6),(s['h']+9)
face=box(-6,lo,16,hi).difference(s['cav'])
if 'cav2' in s:face=face.difference(s['cav2'])
if ID=='footer':face=face.difference(box(.3,5,9.7,30))
if ID=='hero':face=face.difference(box(.3,-20,9.7,0))
for g in(face.geoms if hasattr(face,'geoms') else [face]):
    o=shape([list(r.coords)[:-1] for r in(g.exterior,*g.interiors)],DP,PLATE,.05,'plate');o.location.y=-DP/2
D=DP-.12;mv=[]
if 'letters' in s:
    for c,cs in s['letters'][0]:
        o=shape(cs,.72,CER,.028,c);o.location.y=-.37;mv.append((o,-.37,.70,s['letters'][1],s['letters'][2]))
for r in s['rails']+s.get('floor',[]):rod(r[:2],r[2:],.11,D,ALU)
for p in s.get('pops',[]):o=rod(p[:2],p[2:4],.24,D,ORG,.04);mv.append((o,o.location.y,D+.05,p[5],p[4]+T))
arms=[]
for pv,pl,fn,m in s.get('arms',[]):
    h=bpy.data.objects.new('arm',None);C.objects.link(h);h.location=(pv[0],0,-pv[1]);arms.append((h,fn))
    for l in pl:
        if len(l)>6:
            t=.075;R=math.hypot(*l[0]);p=[(x*(R+t)/R,y*(R+t)/R) for x,y in l]+[(x*(R-t)/R,y*(R-t)/R) for x,y in l[::-1]];o=shape([p],D,M[m],.025);o.location.y=-D/2;o.parent=h
        else:
            for a,b in zip(l,l[1:]):o=rod(a,b,.12,D,M[m]);o.parent=h
    if ID=='reroute':cyl(pv[0],pv[1],.17,D+.06,CER)
if 'core' in s:
    x,y,r=s['core'];cyl(x,y,r,D+.05,ORG)
pins=[]
if 'pins' in s:
    dream=np.load(HERE+'/.dream.npy');x0,y0,w=s['pins'];p=w/32
    bpy.ops.mesh.primitive_cube_add(size=1);o=bpy.context.object;o.scale=(p*.9,1.2,p*.9);bpy.ops.object.transform_apply(scale=True);me=o.data;bev(o,.014,PIN);bpy.context.view_layer.objects.active=o;bpy.ops.object.modifier_apply(modifier='b');bpy.data.objects.remove(o)
    for a in range(32):
        for b in range(32):o=bpy.data.objects.new('p',me);C.objects.link(o);o.location=(x0+(b+.5)*p,0,-(y0+(a+.5)*p));pins.append(o)
for t,sz,x,y,c,by in s['text']:
    o=shape([p for _,cs in outline(t,sz,x,y,-.03 if sz>.4 else -.012,by=by)[0] for p in cs],0,TX2 if c else TX,n='t');o.location.y=-DP-.004
bpy.ops.mesh.primitive_uv_sphere_add(segments=32,ring_count=16,radius=BR);b0=bpy.context.object;bpy.ops.object.shade_smooth();me=b0.data;me2=me.copy();bpy.data.objects.remove(b0);me.materials.append(CHR);me2.materials.append(ORG);balls=[]
for k in range(len(sim['layer'])):o=bpy.data.objects.new('b',me2 if k%6==0 else me);C.objects.link(o);balls.append(o)
def area(loc,tgt,sx,sy,e,col=(1,1,1)):
    l=bpy.data.lights.new('a','AREA');l.shape='RECTANGLE';l.size=sx;l.size_y=sy;l.energy=e;l.color=col;o=bpy.data.objects.new('a',l);o.location=loc;o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler();C.objects.link(o)
# light only from long vertical strips, so every slice of slab is lit alike and the seams disappear
m=-s['h']/2
area((-4.2,-6.5,m),(4.5,0,m),1.5,70,6800,(1,.965,.92));area((14.2,-4.2,m),(6,0,m),.8,70,2600,(.72,.83,1));area((5.6,-11,m),(5.6,0,m),.5,70,1500)
wd=bpy.data.worlds.new('w');sc.world=wd;wd.use_nodes=True;wd.node_tree.nodes['Background'].inputs[0].default_value=(.02,.022,.027,1)
cd=bpy.data.cameras.new('c');cd.type='ORTHO';cd.sensor_fit='HORIZONTAL';cd.ortho_scale=10;cd.clip_end=200;cam=bpy.data.objects.new('c',cd);C.objects.link(cam);sc.camera=cam
cam.location=(5,-DP-40*math.cos(A),m+40*math.sin(A));cam.rotation_euler=(math.pi/2-A,0,0)
r=sc.render;r.engine='CYCLES';r.resolution_x=W;r.resolution_y=round(W*s['h']*math.cos(A)/10);r.threads_mode='FIXED';r.threads=TH;r.use_persistent_data=True;r.image_settings.file_format='PNG'
cy=sc.cycles;cy.device='CPU';cy.samples=SPP;cy.use_denoising=True;cy.max_bounces=4;cy.use_adaptive_sampling=True;cy.adaptive_threshold=.05;cy.caustics_reflective=False
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - High Contrast';sc.view_settings.exposure=.45
os.makedirs(OUT,exist_ok=True);STILL=os.environ.get('STILL')
if not STILL:
    from geo import unary_union
    x0,y0,x1,y1=unary_union([c for c in(s['cav'],s.get('cav2')) if c]).bounds;q=.16;r.use_border=True;r.use_crop_to_border=False
    r.border_min_x,r.border_max_x=max(0,x0-q)/10,min(10,x1+q)/10;r.border_min_y,r.border_max_y=1-min(s['h'],y1+q)/s['h'],1-max(0,y0-q)/s['h']
for f in range(f0,f1,st):
    path=f"{OUT}/{ID}-{'s' if STILL else ''}{f:03d}.png"
    if os.path.exists(path):continue
    t=f/FPS
    for o,y,d,a,b in mv:
        out=ease((t-a)/.18)*(1-ease((t-b)/.45)) if b<=T else 1-(ease((t-(b-T))/.18)-ease((t-a)/.18))
        o.location.y=y+d*out
    for h,fn in arms:h.rotation_euler=(0,fn(t),0)
    P={k:(x,y) for k,x,y in sim['frames'][f]}
    for k,o in enumerate(balls):
        o.hide_render=bool(STILL) or k not in P
        if k in P:o.location=(P[k][0],-LAY[sim['layer'][k]],-P[k][1])
    if pins:
        im=dream[f].reshape(-1,3);lum=im@[.3,.59,.11]
        for o,c,l in zip(pins,im,lum):o.location.y=.6-(.14+.98*l**1.1);o.color=(*[float(v)**2.2*1.15 for v in c],1)
    sc.frame_set(f);r.filepath=path;a=time.time();bpy.ops.render.render(write_still=True);print('FR',ID,f,round(time.time()-a,1),file=sys.stderr,flush=True)
