"""Scalar, unquantized diagnostics of isolated mode-4 changes. No images or network."""
import argparse
import json
from math import cos, exp, floor, fsum, log, pi, sqrt
from build42 import D, VARIANTS, digest, require
from provenance import validate

METHODS=("spar", *VARIANTS)
OUTPUT=D/"study42.json"


def gate(method, donor, target, level):
    """Depth guide values are nonnegative nearness. Negative donor means no mass."""
    require(method in METHODS and target>=0 and level in range(1,7),"bad guide")
    if donor<0:
        return 0.
    if method=="gauss42":
        if min(target,donor)==0:
            return 1.
        z=log(donor/target)/(.03*level)
        return exp(-.5*z*z)
    r=abs(donor-target)/max(donor,target,1.e-7)
    t=min(1.,max(0.,(r-.05)/.15))
    return 1.-t*t*(3.-2.*t)


def axis(pos, size, pitch, spline):
    """The input is a position on the L6 index lattice, before subsampling."""
    u=pos/pitch
    j=floor(u+(.5 if spline else 0.))
    t=u-j
    if spline:
        weights=(.5*(.5-t)**2,.75-t*t,.5*(.5+t)**2)
        j-=1
    else:
        weights=(1.-t,t)
    for i,w in enumerate(weights):
        yield min(max(j+i,0),(size-1)//pitch)*pitch,w


def sample(method, grid, x, y, target, pitch=1, level=6):
    """Each cell contains unweighted increment, usable fraction and guide value."""
    require(method in METHODS,"bad variant")
    spline=method=="spline42" and level==6
    plain=mass=guided=support=weight=0.
    for j,b in axis(y,len(grid),pitch,spline):
        for i,a in axis(x,len(grid[j]),pitch,spline):
            v,s,d=grid[j][i]
            w=a*b
            plain+=w*s*v
            mass+=w*s
            if target is not None:
                g=w*gate(method,d,target,level)
                guided+=g*s*v
                support+=g*s
                weight+=g
    if target is None:
        return (plain,mass),(plain,mass)
    scale=min(4.,1./weight) if weight>1.e-4 else 0.
    return (guided*scale,support*scale),(plain,mass)


def top(method, grid, x, y, target=None):
    """Return the scalar L6 estimate and furthest sampled pitch for this slot."""
    (v,s),(raw,a)=sample(method,grid,x,y,target)
    if method!="expand42":
        if s<=1.e-4:
            v,s=raw,a
        return (v/s if s>1.e-4 else 0.),1
    # Blend wider levels backwards, independently of the GLSL accumulation order.
    levels=[]
    for pitch in (1,2,4):
        if pitch>1:
            (v,s),(raw,a)=sample(method,grid,x,y,target,pitch)
        if s>1.e-6:
            levels.append((v/s,min(16.*s,1.)))
            if levels[-1][1]==1.:
                break
    out=raw/a if a>1.e-6 and pitch==4 else 0.
    for value,confidence in reversed(levels):
        out+=confidence*(value-out)
    return out,pitch


def depth_experiment():
    # Symmetric position between one neutral (0) donor and one unit donor.
    rows=[]
    for level in range(1,7):
        for ratio in (1.,1.03,1.05,1.10,1.20,1.25,1.50):
            d=.5*ratio
            grid=[[(0.,1.,.5),(1.,1.,d)]]
            row=dict(level=level,ratio=ratio)
            for kind in ("spar","gauss42"):
                (v,s),_=sample(kind,grid,.5,0.,.5,level=level)
                one=sample(kind,[[(1.,1.,d)]],0.,0.,.5,level=level)[0]
                row[kind]=dict(gate=gate(kind,d,.5,level),signal=v/s,
                               error_split=abs(v/s),error_same=abs(.5-v/s),
                               uniform_before_top_division=one[1])
            rows.append(row)
    return rows


def rms(values):
    return sqrt(fsum(v*v for v in values)/len(values))


def differences(values):
    return [b-a for a,b in zip(values,values[1:])]


def spline_experiment():
    grid=[[((-1.)**i,1.,.5) for i in range(5)] for _ in range(5)]
    # Use central three cells, so neither method needs clamping at a border.
    xs=[(i+.5)/64.-.5 for i in range(64,256)]
    truth=[cos(pi*x) for x in xs]
    result={"pixels":len(xs)}
    for kind in ("spar","spline42"):
        out=[top(kind,grid,x,159.5/64.-.5)[0] for x in xs]
        first=differences(out)
        result[kind]=dict(noise_rmse=rms(out),cosine_rmse=rms([a-b for a,b in zip(out,truth)]),
                          peak=max(map(abs,out)),max_step=max(map(abs,first)),
                          max_bend=max(map(abs,differences(first))))
    return result


def reach_experiment():
    points=[(i+.5)/64.-.5 for i in range(8,320,16)]
    result={}
    for case in ("corners","weak_centre","thin_hole","empty"):
        def cell(i,j):
            if case=="thin_hole":
                return (1.,.625 if i==2 else 1.,.5)
            if case!="empty" and i in (0,4) and j in (0,4):
                return 1.,1.,.5
            if case=="weak_centre" and i==j==2:
                return -1.,.01,.5
            return 0.,0.,-1.
        grid=[[cell(i,j) for i in range(5)] for j in range(5)]
        entry=result[case]={}
        for kind in ("spar","spline42","expand42"):
            samples=[top(kind,grid,x,y) for y in points for x in points]
            values=[a for a,_ in samples]
            entry[kind]=dict(points=len(values),zero=values.count(0.),
                             furthest={str(s):sum(p==s for _,p in samples) for s in (1,2,4)},
                             mae_plus=fsum(abs(1.-v) for v in values)/len(values),
                             mae_minus=fsum(abs(-1.-v) for v in values)/len(values))
    return result


def study():
    return dict(sources=validate(),inputs={f:digest(D/f) for f in
                ("build.json","pairs42.json","provenance.py","study42.py")},
                unit="one signed increment, scalar FP64",depth=depth_experiment(),
                spline=spline_experiment(),reach=reach_experiment())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    evidence=study()
    text=json.dumps(evidence,indent=2,sort_keys=True,allow_nan=False)+"\n"
    if args.write:
        with OUTPUT.open("x") as out:
            out.write(text)
    require(OUTPUT.read_text()==text,"study changed")
    print(digest(OUTPUT),OUTPUT)
