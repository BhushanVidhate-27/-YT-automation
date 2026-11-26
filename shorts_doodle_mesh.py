"""Bounded software 3D meshes: perspective projection, depth ordering and lit faces.
No Blender, GPU, external assets or executable model-generated code required.
"""
import math
from functools import lru_cache
KINDS=("sphere","ellipsoid","cube","cone","cylinder","ring")
COLORS={"ink":(65,85,98),"orange":(221,100,48),"blue":(75,140,190),"teal":(62,151,142),"sand":(199,172,119)}
def validate(objects):
    if not isinstance(objects,list) or len(objects)>4:raise ValueError("3D object count")
    for o in objects:
        if set(o)!={"kind","center","scale","color","spin","move"}:raise ValueError("3D object keys")
        if o["kind"] not in KINDS or o["color"] not in COLORS:raise ValueError("3D asset kind/color")
        for k,lo,hi,n in (("center",-.65,.65,3),("scale",.08,.55,3),("spin",-2,2,2),("move",-.25,.25,3)):
            v=o[k]
            if not isinstance(v,list) or len(v)!=n or any(type(x) not in (float,int) or not math.isfinite(x) or not lo<=x<=hi for x in v):raise ValueError("3D "+k)
@lru_cache(maxsize=16)
def mesh(kind):
    if kind=="cube":
        v=[(x,y,z) for z in (-1,1) for y in (-1,1) for x in (-1,1)]
        return v,[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)]
    v=[];f=[];n=20
    if kind in ("sphere","ellipsoid","ring"):
        m=12
        for i in range(m+1):
            for j in range(n):
                a=j*2*math.pi/n
                if kind=="ring":
                    b=i*2*math.pi/m;r=.77+.23*math.cos(b)
                    v.append((r*math.cos(a),.23*math.sin(b),r*math.sin(a)))
                else:
                    b=math.pi*i/m
                    v.append((math.sin(b)*math.cos(a),math.cos(b),math.sin(b)*math.sin(a)))
        for i in range(m):
            for j in range(n):
                k=(j+1)%n;f.append((i*n+j,i*n+k,(i+1)*n+k,(i+1)*n+j))
    else:
        for y,r in ((-1,1),(1,0 if kind=="cone" else 1)):
            for j in range(n):
                a=j*2*math.pi/n;v.append((r*math.cos(a),y,r*math.sin(a)))
        for j in range(n):
            k=(j+1)%n;f.append((j,k,n+k,n+j))
        f.extend((tuple(reversed(range(n))),tuple(range(n,2*n))))
    return v,f
def rotate(v,a,b):
    x,y,z=v;c,s=math.cos(a),math.sin(a);x,z=x*c+z*s,-x*s+z*c
    c,s=math.cos(b),math.sin(b);return x,y*c-z*s,y*s+z*c
def draw(d,objects,t,duration):
    phase=min(1,max(0,t/max(duration,.1)));faces=[]
    for o in objects:
        verts,polys=mesh(o["kind"]);scale=o["scale"];center=o["center"];move=o["move"]
        v=[rotate(tuple(p[i]*scale[i] for i in range(3)),.45+t*o["spin"][0],.28+t*o["spin"][1]) for p in verts]
        v=[tuple(p[i]+center[i]+move[i]*phase for i in range(3)) for p in v]
        for poly in polys:
            pts=[v[i] for i in poly]
            a,b,c=pts[:3];u=[b[i]-a[i] for i in range(3)];w=[c[i]-a[i] for i in range(3)]
            normal=(u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]);length=math.sqrt(sum(x*x for x in normal))
            if length<1e-8:continue
            # Two-sided lighting to accommodate mesh winding and degenerate poles.
            light=.48+.52*abs((-.35*normal[0]+.65*normal[1]+.67*normal[2])/length)
            color=tuple(min(255,round(x*light+18)) for x in COLORS[o["color"]])
            projected=[(round(360+330*x*3.3/(3.3-z)),round(540-330*y*3.3/(3.3-z))) for x,y,z in pts]
            faces.append((sum(p[2] for p in pts)/len(pts),projected,color))
    for _,pts,color in sorted(faces,key=lambda f:f[0]):
        d.polygon(pts,fill=color)
