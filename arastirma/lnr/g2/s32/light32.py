"""Light32, paired orthographic scene rays. Only generated assets. No external data."""
import ctypes
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import numpy as np

H,W,F = 64,96,24
GROUPS = dict(train=("kiln","silo","quay","piano","anvil","crossbeam","counter","cabinet"),
              dev=("clock","seat","pedestal","chandelier","bridge","forge","cart","scaffold"),
              exam=("chimes","lantern","tripod","bottle","turbine","rover","mill","fountain"))
VERSION = "light32-r1"
ROOT = Path(__file__).resolve().parent
NAMES = ("shadow","indirect","roughness","reflection","contact","micro")
# Objects are (shape, material, feature, center XYZ, half axes, linear reflectance).
# Distinct metal and stone constructions, expressed in world units.
def structure(i):
    def m(x,y,w,h,z=9): return (0,4,x,y,w,h,z)
    def s(x,y,w,h,z=6): return (0,5,x,y,w,h,z)
    def e(x,y,w,h,z=13): return (1,4,x,y,w,h,z)
    def rock(x,y,w,h,z=8): return (1,5,x,y,w,h,z)
    if i==0:return [s(0,10,13,16),s(4,-14,5,9),e(0,12,10,11),m(-3,-5,13,2)]
    if i==1:return [m(0,0,11,21),e(0,-20,11,6),s(-5,23,5,6),s(8,23,3,5)]
    if i==2:return [s(0,18,18,4),m(-10,4,3,16),m(12,-1,4,21),e(4,6,6,9)]
    if i==3:return [s(0,5,16,10),m(0,11,15,4)]+[m(x,0,1,h) for x,h in zip(range(-12,13,4),range(7,21,2))]
    if i==4:return [m(0,-4,16,5),m(0,8,5,9),rock(0,20,12,6),e(14,-4,6,5)]
    if i==5:return [m(-9,2,4,23),s(0,-19,17,3),e(11,-10,5,8),m(10,17,6,3)]
    if i==6:return [s(0,18,15,9),m(0,7,19,3),e(-8,-3,6,8),rock(4,2,7,6)]
    if i==7:return [s(0,0,14,23)]+[m(0,y,12,3,12) for y in (-15,-5,5,15)]
    if i==8:return [s(0,11,8,16),e(0,-9,14,14),m(0,-14,1,5,19),m(4,-9,4,1,19),e(0,18,4,6)]
    if i==9:return [m(0,4,14,3),s(0,-8,13,10),s(-10,15,3,11),s(10,15,3,11),e(0,1,12,4)]
    if i==10:return [s(0,12,5,13),s(0,24,12,3),m(0,-3,15,3),e(0,-13,9,9)]
    if i==11:return [m(0,-12,2,16),m(0,2,16,2)]+[e(x,y,4,7) for x,y in ((-13,7),(13,7),(0,14))]
    if i==12:return [s(0,9,18,4),m(-13,13,3,13),m(13,13,3,13),e(0,-1,14,7),s(0,-3,8,3,19)]
    if i==13:return [rock(0,18,16,11),m(-5,2,9,7),s(0,-9,16,5),m(12,-18,3,11)]
    if i==14:return [m(0,3,16,7),e(-10,17,7,7),e(10,17,7,7),s(-6,-8,6,5),s(7,-12,5,9)]
    if i==15:return [m(x,0,2,26) for x in (-12,0,12)]+[s(0,y,17,2,13) for y in (-17,2,17)]
    if i==16:return [s(0,-20,17,2)]+[m(x,h-17,2,h) for x,h in zip((-12,-6,1,7,12),(8,14,19,13,6))]
    if i==17:return [m(0,-14,11,3),s(0,-1,8,12),e(0,-1,6,11),m(0,12,11,3),m(0,21,2,8)]
    if i==18:return [e(0,-9,12,8),s(-10,11,2,12),s(10,11,2,12),m(0,13,3,16)]
    if i==19:return [e(0,10,12,17),m(0,-11,5,9),m(0,-21,7,2),rock(0,22,16,4)]
    if i==20:return [e(0,0,15,15),e(0,0,5,5,23),s(0,19,5,8),m(0,-16,2,11),m(13,0,8,2)]
    if i==21:return [m(0,5,16,5),e(-6,-7,7,8),m(10,-11,1,12)]+[rock(x,15,5,5) for x in (-12,0,12)]
    if i==22:return [s(0,7,10,18),m(0,-8,3,19,14),m(0,-8,18,3,14),e(0,-8,5,5,22)]
    if i==23:return [e(0,18,17,6),s(0,7,3,12),e(0,-2,10,4),m(0,-8,2,5),e(0,-13,5,3)]
    raise ValueError(i)


def recipes(split):
    names = sum(GROUPS.values(),())
    return [dict(split=split,family=name,index=names.index(name),variant=j,asset=f"{name}-{j}",
            seed=812300+37*names.index(name)+j,frames=F,height=H,width=W,version=VERSION,
            camera=f"orbit32-{name}-{j}",light=f"emitter32-{name}-{j}",projection="orthographic",
            color="linear Rec.709 SDR",jitter=0,sample="pixel center",hz=60,target="Tışık",
            source="original procedural scene",license="LicenseRef-LNR-Research-Generated")
            for name in GROUPS[split] for j in range(2 if split=="train" else 1)]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source():
    return {name:sha(ROOT/name) for name in ("light32.py","light32_rt.cpp")}


@lru_cache(None)
def _kernel():
    work = Path(os.environ.get("LIGHT32_TMP",".work/light32")).resolve()
    work.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=work) as d:
        lib = Path(d)/"rays.so"
        cmd = ["g++","-std=c++17","-O3","-fno-fast-math","-ffp-contract=off","-shared","-fPIC",
               str(ROOT/"light32_rt.cpp"),"-o",str(lib)]
        subprocess.run(cmd,env=dict(os.environ,TMPDIR=d),check=True)
        fn = ctypes.CDLL(str(lib)).light32_trace
        fn.argtypes = [ctypes.c_void_p,ctypes.c_int,ctypes.c_void_p,ctypes.c_int,ctypes.c_int,
                       ctypes.c_int,ctypes.c_void_p]
        fn.restype = ctypes.c_int
        return fn


def slide(k,spec):
    return -57.+5.15*k+.17*(spec["index"]%4)


def objects(spec,k):
    i = spec["index"]
    rng = np.random.default_rng(spec["seed"])
    out = []
    def add(shape,mat,part,x,y,z,a,b,c,rgb):
        out.append([shape,mat,part,x,y,z,a,b,c,*rgb])
    def ball(*args): add(1,*args)
    paint = np.roll([.83,.084,.035],spec["seed"]%3)
    add(0,0,10,slide(k,spec),0,40,5.5,42,2,paint)
    add(0,5,7,0,0,-2,100,74,2,rng.uniform(.22,.6,3))
    side = (-1,1)[spec["seed"]%2]
    shift = rng.uniform(-2,2)
    stone = rng.uniform(.26,.54,3)
    steel = rng.uniform(.55,.82,3)
    for kind,m,x,y,w,h,z in structure(i):
        add(kind,m,6 if m==4 else 7,x*side+shift,y,z,w,h,min(z-.1,max(1.,w*.4)),
            steel if m==4 else stone)
    face = -side*rng.uniform(26,31)
    top = rng.uniform(-8,-3)
    skin = np.array([.84,.47,.31])*rng.uniform(.42,1)
    hair = rng.uniform(.032,.15)*np.array([1.3,.8,.48])
    ball(3,5,face,top+20,10,12,12,7,rng.uniform(.14,.63,3))
    ball(1,1,face,top,12,8,11,6,skin)
    ball(1,1,face,top+.8,17.9,1.1,2,1.6,skin*.96)
    for a in (-1,1):
        ball(1,2,face+3*a,top-1.7,17.4,1.6,.85,.72,[.77,.73,.69])
        ball(1,2,face+3*a,top-1.7,18,.66,.68,.51,[.038,.03,.025])
        ball(2,4,face+7.5*a,top,13,1.65,10,3,hair)
    ball(1,3,face,top+4.4,17.6,2.5,.8,.5,skin*[.87,.46,.49])
    ball(2,4,face,top-8,14,9,4.8,5,hair)
    for x in (-6,-4,4,6):
        ball(2,4,face+x,top-6,17,.48,rng.uniform(2.3,4.7),1.5,hair*.66)
    stem = side*rng.uniform(27,33)
    add(0,6,8,stem,4,9,1,21,1,[.1,.28,.06])
    for b in range(7):
        x=stem+(-1)**b*rng.uniform(3,6)
        ball(6,8,x,19-6*b,rng.uniform(9,13),rng.uniform(5,8),rng.uniform(1.3,3.3),1.7,
             [.074,rng.uniform(.3,.66),.084])
    for p in range(3):
        add(0,2,9,side*(17+1.3*p),0,27,.34,31,.35,hair)
    return np.array(out,dtype="d")


def camera(k,spec):
    scale=.89+(spec["seed"]%19)*.012
    a=np.interp(k,[0,2,6,9,12,15,22,23],[0,0,.018,.26,.26,0,0,-.15])*scale
    t=np.interp(k,[0,2,6,9,12,15,22,23],[0,0,1.65,4,4,0,0,-3])*scale
    return a,t,0.


def config(spec,k):
    i=spec["index"]
    p=spec["seed"]%59*.073
    a,x,y=camera(k,spec)
    light=(-.76+.08*np.sin(p),-.38-.37*np.cos(p),(.04,.11,.24,.28)[i%4])
    key=np.array([[1.,.99,.94],[.8,.93,1.],[1.,.72,.46],[1.,1.,1.]])[i%4]*1.5
    fill=np.array([[.13,.12,.16],[.12,.14,.28],[.09,.12,.23],[.22,.22,.22]])[(i//2)%4]
    if k>=16: light=(light[0],light[1]+.36*np.sin(k),light[2])
    if k==18:key*=[1.4,.35,.36]
    exposure=(.34,.93,1.2,1.52)[i%4]*({16:.1,17:3.5}.get(k,1.))
    return [a,x,y,*light,*key,*fill,.12+.045*np.sin(p),p,exposure]


def trace(spec,k,flags=63,width=W,height=H,pitch=1.,cx=0.,cy=0.):
    obj=objects(spec,k)
    cfg=np.array([*config(spec,k),cx-(width-1)*pitch*.5,cy-(height-1)*pitch*.5,pitch],"d")
    out=np.empty((height,width,24),"f")
    if _kernel()(obj.ctypes.data,len(obj),cfg.ctypes.data,flags,width,height,out.ctypes.data):
        raise ValueError("Uncovered primary ray")
    return out


def components(spec,frame=0):
    base=trace(spec,frame)
    result={"x":base[...,:3].copy(),"t":base[...,3:6].copy()}
    for j,name in enumerate(NAMES):
        a=trace(spec,frame,1<<j)
        if not np.array_equal(a[...,:3],result["x"]):
            raise ValueError("Changed primary")
        result[name]=a[...,3:6].copy()
    return result


def neutral():
    v,u=np.indices((H,W))
    values=np.array([0,.001,.009,.03,.12,.34,.6,.79,.94,1.])
    ramp=values[np.minimum(9,10*u//W)]
    x=[np.broadcast_to(z[...,None],(H,W,3)) for z in (
       ramp,np.where(u<43,.112,.81),np.where(u+v<80,.073,.68),.34+.09*((u+v)%2),
       np.full((H,W),.18),np.full((H,W),.82))]
    x.append(np.where((u>52)[...,None],[.71,.21,.053],[.047,.13,.78]))
    return np.array(x,dtype="f")

V,U=np.indices((H,W),dtype="f")
U-= (W-1)*.5
V-= (H-1)*.5


def _post(a,k,spec):
    hud=((abs(U)<4)&(V==.5))|((abs(V)<4)&(U==.5))
    hud|=(V<-26)&(V>-30)&(U<-14)&(U>-43)&((U%4)!=1.5)
    if k==23:hud|=(U>7)&(V<12)
    if k==19:
        a+=np.exp(-((U-19)**2+(V+11)**2)/141)[...,None]*np.tile([.9,.36,.02],4)
    if k==20:
        a[:]=.65*a+.35*a[:,np.maximum(np.arange(W)-1,0)]
    if k==21:
        mask=np.random.default_rng(spec["seed"]+9000).random((H,W))<.026
        a[mask]=a[mask]*.23+np.tile([.61,.4,.2],4)
    if k==22:
        fog=(.6*np.exp(-((U+3)**2+V**2)/400))[...,None]
        a[:]=a*(1-fog)+.59*fog
    np.clip(a,0,1,out=a)
    a[hud]=.945
    return hud


def _motion(spec,k,a,hud,prev,identity):
    fg=identity==1
    age=np.zeros((H,W),dtype="u1")
    old=np.zeros((H,W,3),"f")
    y=V+camera(k,spec)[2]
    position=a[...,16].copy()
    position[fg]-=slide(k,spec)
    uv=np.stack((position,y),-1)
    if k in (0,23):
        b=np.zeros_like(hud)
        z=np.zeros_like(uv)
        return dict(uv=uv,valid=b,mixed=hud,occluded=b,age=age,old=old,mv=z,mv0=z)
    theta,cx,cy=camera(k-1,spec)
    c,s=np.cos(theta),np.sin(theta)
    pv=y-cy
    position[fg]+=slide(k-1,spec)
    pu=(position-cx)*c-a[...,17]*s
    mv=np.stack((pu-U,pv-V),-1).astype("f")
    mv0=np.stack(((a[...,18]-cx)*c-a[...,19]*s-U,pv-V),-1).astype("f")
    u=U+(W-1)*.5+mv[...,0]
    v=V+(H-1)*.5+mv[...,1]
    valid=(u>=0)&(v>=0)&(u<=W-1)&(v<=H-1)
    # Previous orthographic ray intersects the moving prism between z=38 and z=42.
    px=cx+(pu+40*s)/c
    hidden=(abs(px-slide(k-1,spec))<=5.5+abs(2*s/c))&(abs(pv+cy)<=42)
    occ=valid&~fg&hidden&~hud
    u,v=u.clip(0,W-1),v.clip(0,H-1)
    j,i=np.rint(v).astype(int),np.rint(u).astype(int)
    last=prev["id"][j,i]
    mixed=((last==1)!=hidden)|hud|((last!=identity)&~occ)
    for jj in (np.floor(v).astype(int),np.ceil(v).astype(int)):
        for ii in (np.floor(u).astype(int),np.ceil(u).astype(int)):
            mixed|=(prev["id"][jj,ii]!=last)|prev["hud"][jj,ii]
    old[occ]=prev["x"][j,i][occ]
    ready=valid&~mixed&~prev["hud"][j,i]
    age[ready&occ]=1
    last_age=prev["age"][j,i]
    z,pz=a[...,14],prev["depth"][j,i]
    carry=ready&~occ&(last_age>0)&(last==identity)
    carry&=np.max(abs(prev["uv"][j,i]-uv),-1)<=.5001
    carry&=abs(z-pz)<=.06*np.maximum(z,pz)
    age[carry]=last_age[carry]+1
    return dict(uv=uv,valid=valid,mixed=mixed,occluded=occ,age=age,old=old,mv=mv,mv0=mv0)


def render(spec,repeat=False):
    frames=[]
    repeat_max=0.
    for k in range(F):
        a=trace(spec,k)
        hud=_post(a[...,:12],k,spec)
        if repeat:
            b=trace(spec,k)
            _post(b[...,:12],k,spec)
            repeat_max=max(repeat_max,float(np.max(abs(a-b))))
            if not np.all(np.isfinite(b)) or repeat_max>1.e-6:
                raise ValueError("Unstable paired trace")
        x,t,x0,t0=np.split(a[...,:12],4,axis=-1)
        identity=a[...,12].astype("u1")
        m=a[...,13].astype("u1")
        links=_motion(spec,k,a,hud,frames[-1] if frames else None,identity)
        changed=((x!=x0)|(t!=t0)).any(-1)&(identity!=1)
        frames.append(dict(x=x,t=t,x0=x0,t0=t0,id=identity,material=m,skin=(m==1)&~hud,
                    depth=a[...,14],depth0=a[...,15],changed=changed,hud=hud,
                    ambiguous=hud.copy(),cut=k in (0,23),flash=k==17,event=k>=16,time=k/60,
                    shadow=a[...,20]>.01,contact=a[...,21]>.001,roughness=a[...,22],
                    part=a[...,23].astype("u1"),camera=np.array(camera(k,spec)),**links))
    d={k:np.stack([row[k] for row in frames]) for k in frames[0]}
    if repeat:d["repeat_max"]=np.array(repeat_max)
    return d


def registration(d):
    for k in ("x","t","x0","t0"):
        a=d[k]
        if a.shape!=(F,H,W,3) or a.dtype!=np.float32 or a.min()<0 or a.max()>1:
            raise ValueError("RGB shape, type or range")
    if any(not np.isfinite(v).all() for v in d.values()):
        raise ValueError("Nonfinite pair")
    if np.any(d["depth"]<=0) or np.any(d["depth0"]<=0) or np.any(d["id"]==0):
        raise ValueError("Invalid depth")
    if not np.array_equal(d["cut"],np.isin(np.arange(F),[0,23])):
        raise ValueError("Cut mismatch")
    fg=d["id"]==1
    changed=((d["x"]!=d["x0"])|(d["t"]!=d["t0"])).any(-1)&~fg
    if (not np.array_equal(changed,d["changed"]) or not np.array_equal(fg,d["material"]==0)
        or not np.array_equal(d["x"][d["hud"]],d["t"][d["hud"]])):
        raise ValueError("Mismatch with twin or HUD")
    for k in range(1,7):
        if np.count_nonzero((d["material"]==k)&~d["hud"])<64:
            raise ValueError("Insufficient material support")
    if ("repeat_max" in d and float(d["repeat_max"])>1.e-6) or not np.array_equal(
            d["time"],np.arange(F,dtype=float)/60):
        raise ValueError("Repeat or timestamp mismatch")
    if np.any((d["age"]==1)&(~d["occluded"]|d["mixed"])):
        raise ValueError("Invalid age")
    return True


def _metadata(d):
    mask=~d["hud"]
    return dict(rgb_mae=float(abs(d["x"]-d["t"])[mask].mean()),repeat_max=float(d["repeat_max"]),
                material_n=[int(((d["material"]==k)&mask).sum()) for k in range(1,7)],
                shadow_n=int((mask&d["shadow"]).sum()),contact_n=int((mask&d["contact"]).sum()),
                age_n=[int((d["age"]==k).sum()) for k in (1,2,3)],
                age7p_n=int((d["age"]>=7).sum()),changed_n=int(d["changed"].sum()))


def verify(split,outdir):
    folder=Path(outdir)
    specs=recipes(split)
    manifest=json.loads((folder/"manifest.json").read_text())
    if (folder.is_symlink() or manifest["source"]!=source() or manifest["split"]!=split or
        len(specs)!=len(manifest["scenes"]) or len(list(folder.glob("*.npz")))!=len(specs)):
        raise ValueError("Mismatched producer or split")
    paths=[]
    for s,r in zip(specs,manifest["scenes"]):
        path=folder/(s["asset"]+".npz")
        if (any(r[k]!=v for k,v in s.items()) or r["repeat_max"]>1e-6 or
            path.is_symlink() or sha(path)!=r["sha256"]):
            raise ValueError("Invalid scene or modified file")
        paths.append(path)
    return sorted(paths)


def generate(split,outdir):
    folder=Path(outdir)
    if folder.is_symlink():
        raise ValueError("Invalid output directory")
    folder.mkdir(parents=True,exist_ok=True)
    manifest=folder/"manifest.json"
    if manifest.exists():
        return verify(split,folder)
    rows=[]
    for spec in recipes(split):
        path=folder/(spec["asset"]+".npz")
        record=path.with_suffix(".record")
        if record.exists():
            r=json.loads(record.read_text())
            if (record.is_symlink() or r["producer"]!=source() or path.is_symlink() or
                any(r[k]!=v for k,v in spec.items()) or sha(path)!=r["sha256"]):
                raise ValueError("Unsafe resume")
            rows.append(r)
            continue
        d=render(spec,repeat=True)
        registration(d)
        with path.open("xb") as f:np.savez_compressed(f,**d)
        rows.append(dict(**spec,producer=source(),sha256=sha(path),**_metadata(d)))
        with record.open("x") as f:json.dump(rows[-1],f,allow_nan=False)
        print(spec["asset"],rows[-1]["rgb_mae"],flush=True)
    with manifest.open("x") as f:
        json.dump(dict(split=split,source=source(),scenes=rows),f,indent=2,allow_nan=False)
    return verify(split,folder)
