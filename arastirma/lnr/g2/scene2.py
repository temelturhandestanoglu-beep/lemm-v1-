"""ray2-1: orthographic height-field and shadow rays, paired linear Rec.709 SDR."""
import hashlib
import json
from pathlib import Path

import numpy as np

GROUPS = {"train": ["dome","pipe","ridge","bowl"], "dev": ["saddle","tent"],
          "exam": ["ring","stair","arch","prism","vault","fan","spiral","crater"]}
N, F = 48, 24
U, V = (np.indices((N,N), dtype=float)[::-1] - (N-1)*.5)
SPLITS = ("train","dev","exam")


def recipes(split):
    family_order = sum(GROUPS.values(), [])
    result = []
    for family in GROUPS[split]:
        i = family_order.index(family)
        for variant in range({"train":4,"dev":2,"exam":1}[split]):
            seed = 62000+10*i+variant
            result.append(dict(generator="ray2-1", split=split, family=family,
                        asset=f"{family}-{variant}", path=f"orbit-{seed}", index=i,
                        seed=seed, variant=variant, light=f"area-{split}-{seed}",
                        width=N, height=N, frames=F, hz=60, jitter=0, exposure=1,
                        color="linear Rec.709 SDR [0,1]", source="original procedural geometry",
                        rights="own render, no external assets"))
    return result


def geometry(name, x, y):
    """Height in world units. Each 16x24 panel uses its own object coordinates."""
    r, a = np.hypot(x,y), np.arctan2(y,x)
    if name == "dome": return np.sqrt(np.maximum(0.,1-r*r))
    if name == "pipe": return np.sqrt(np.maximum(0.,1-x*x))
    if name == "ridge": return .5+.5*np.cos(5*x+2*y)
    if name == "bowl": return np.minimum(1., r*r)
    if name == "saddle": return .5+.5*(x*x-y*y)
    if name == "tent": return 1.-np.maximum(abs(x),abs(y))
    if name == "ring": return np.exp(-44*(r-.63)**2)
    if name == "stair": return np.floor((1+y)*3)/6
    if name == "arch": return np.exp(-20*(y+.5-x*x)**2)
    if name == "prism": return 1.-abs(x)
    if name == "vault": return np.maximum(np.sqrt(1-x*x),np.sqrt(1-y*y))
    if name == "fan": return .5+.4*r*np.sin(6*a)
    if name == "spiral": return .5+.5*np.cos(12*r+2*a)
    if name == "crater": return np.exp(-12*(r-.83)**2)-.5*np.exp(-10*r*r)
    raise ValueError(name)


def panels(x,y,i):
    return 1+((np.floor((x+24)/16)+3*np.floor((y+24)/24)+i)%6).astype(int)


def wind(k):
    a = 1.2*np.sin(1.7*k) if 14 <= k < 23 else 0.
    return a*np.array([0.,0.,.4,.55,0.,0.,1.])


def surface(spec, phase, offset):
    # Precompute a subpixel atlas. Primary and secondary intersections sample the same relief.
    v, u = np.indices((241,241), dtype=float)/2.-60
    i = spec["index"]
    m = panels(u,v,i)
    x = (u+24)%16-8-offset[m]
    y = (v+24)%24-12
    relief = geometry(spec["family"], np.clip(x/9.3,-1,1), y/12)
    wire = np.sin(3.4*x+1.1*np.sin(.41*y)+phase) > .52
    folds = np.sin(.91*x+.15*y+phase)
    weave = np.sin(2.75*x)*np.cos(2.74*y)
    cracks = abs(np.sin(.26*x+.51*np.cos(.53*y+phase))) < .12
    leaf = abs(np.sin(.67*y+phase)-.125*x) < (.17+.34*np.cos(.78*x)**2)
    strands = np.where(wire,.15,0.)
    z = 2.3*relief + np.choose(m-1, [0.,strands,.42*folds+.03*weave,0.,-.32*cracks,.47*leaf])
    ny,nx = np.gradient(-z,.5)
    norm = np.stack((nx,ny,np.ones_like(nx)), -1)
    norm /= np.linalg.norm(norm, axis=-1,keepdims=True)
    return z,norm


def sample(a,x,y):
    u,v = (2*(x+60)).clip(0,239.99), (2*(y+60)).clip(0,239.99)
    i,j = u.astype(int),v.astype(int)
    s,t = u-i,v-j
    if a.ndim == 3:
        s,t = s[...,None],t[...,None]
    return ((1-s)*a[j,i]+s*a[j,i+1])*(1-t)+((1-s)*a[j+1,i]+s*a[j+1,i+1])*t


def materials(m,u,v,phase,spec):
    wire = np.sin(3.4*u+1.1*np.sin(.41*v)+phase) > .52
    weave = np.sin(2.75*u)*np.cos(2.74*v)
    crack = abs(np.sin(.26*u+.51*np.cos(.53*v+phase)))<.12
    leaf = abs(np.sin(.67*v+phase)-.125*u)<(.17+.34*np.cos(.78*u)**2)
    skin = np.array([.85,.43,.29])*(.37+.57*(spec["seed"]%7)/6)
    colors = np.array([skin,[.16,.082,.035],[.21,.34,.62],[.59,.54,.46],
                       [.34,.31,.30],[.075,.49,.073]])
    albedo = colors[m-1]
    albedo *= np.choose(m-1, [
        1+.026*np.sin(2.8*u-1.5*v), np.where(wire,.3,1.5+.78*np.sin(phase)),
        1+.27*weave, 1., np.where(crack,.25,1+.13*np.sin(u+2*v)), np.where(leaf,1.,.17)
    ])[...,None]
    eye = (abs(abs(u)-2.6)<1.42)&(abs(v+2.4)<.65)
    lip = (abs(v-3.7+.16*np.cos(u))<.58)&(abs(u)<2.6)
    albedo[(m==1)&eye] = [.06,.04,.027]
    albedo[(m==1)&lip] *= [.86,.53,.44]
    rough = np.choose(m-1, [.66,.45,.87,.31+.16*np.sin(.4*u+phase),.48+.28*np.cos(phase),.61])
    return albedo, rough


def pose(k,spec):
    # Pauses, exact subpixel pan, fast planar rotation, stop and reverse to the initial view.
    t = np.interp(k,[0,2,6,8,10,13,22,23],[0,0,2,5,5,0,0,-3])
    a = np.interp(k,[0,6,8,10,13,22,23],[0,0,1,1,0,0,-1])*(.29+.007*(spec["seed"]%17))
    offset = t if k<=6 else t*(.84+.009*(spec["seed"]%31))
    return np.cos(a),np.sin(a),offset


def blocker(x,y,k,spec):
    i = spec["index"]
    p,q = x+31-3.15*k,y-1.25*np.sin(.5*k)
    return (abs(p) < 4+.38*np.sin(.34*q+i)) & (abs(q) < 23.5-1.4*np.cos(.7*p+i))


def shading(spec,k,x,y,z,norm,atlas,base,rough,m):
    # Deterministic area emitter directions. X uses one contact ray. T integrates the emitter.
    angle = (.7,2.45,4.62)[SPLITS.index(spec["split"])] + .041*(spec["seed"]%11)
    if k>=14:
        angle += .31*(k-13)
    height = .84+.16*np.sin(.22*spec["seed"])
    color = np.array([[1.,.93,.84],[.86,.96,1.],[1.,.83,.74]])[SPLITS.index(spec["split"])]
    soft, soft0 = 0.,0.
    for j,(sx,sy) in enumerate([(0.,0.),(.19,.19),(-.19,.19),(.19,-.19),(-.19,-.19)]):
        dx,dy = np.cos(angle)+sx,np.sin(angle)+sy
        l = np.array([dx,dy,height])
        l /= np.linalg.norm(l)
        cosine = np.maximum(0.,norm@l)
        visible = np.ones_like(z,dtype=bool)
        for distance in (.55,1.1,2.05,3.45):
            visible &= sample(atlas,x+distance*dx,y+distance*dy) <= z+distance*height+.08
        dist = (7-z)/height
        hit = blocker(x+dist*dx,y+dist*dy,k,spec)
        light = visible*cosine
        if j==0:
            hard, hard0 = light*~hit, light
            h = l + np.array([0.,0.,1.])
            specular = np.maximum(0.,norm@(h/np.linalg.norm(h)))**(2/rough**2)
        soft += light*~hit/5
        soft0 += light/5
    # Coarse one-bounce gather from four neighboring points. Color bleed is deliberately local.
    ambient = np.zeros_like(base)
    for a,b in ((1,0),(-1,0),(0,1),(0,-1)):
        delta = sample(atlas,x+2*a,y+2*b)-z
        cos_in = (a*norm[...,0]+b*norm[...,1]+.5*delta*norm[...,2]).clip(0.,1.)
        response = np.roll(base*soft0[...,None],(-2*b,-2*a),axis=(0,1))
        interior = (abs(U+2*a)<24)&(abs(V+2*b)<24)
        ambient += response*(cos_in*interior*.07)[...,None]
    fresnel = np.choose(m-1,[.05,.10,.016,.49,.09,.075])
    sheen = specular*(fresnel/rough)
    window = np.exp(-((norm[...,0]-.38*np.sin(angle))/.16)**2)*(m==4)
    pairs = []
    for direct,area in ((hard,soft),(hard0,soft0)):
        xrgb = base*(.26+.66*direct[...,None]*color)+.038*direct[...,None]*specular[...,None]
        transmission = ((m==6)*.08+(m==1)*.028)*np.maximum(0.,-norm[...,1])
        fill = .135+.056*norm[...,2]+transmission
        trgb = base*(fill[...,None]+.89*area[...,None]*color+ambient)
        trgb += (area*sheen+.23*window)[...,None]*color
        pairs.append((xrgb,trgb))
    return pairs


def _previous(spec,k,m,x,y,dx,dy,foreground,prop,prev,hud):
    if k in (0,23):
        b = np.zeros_like(x,dtype=bool)
        return np.zeros((*x.shape,2)),np.zeros((*x.shape,2)),b,b,b,np.zeros((*x.shape,3))
    p = x + wind(k-1)[m]-wind(k)[m]
    c,s,t = pose(k-1,spec)
    px,py = c*(p-t)+s*y, -s*(p-t)+c*y
    mv0 = np.stack([px-U,py-V],-1)
    mv0[prop]=0.
    p[foreground] = (x-3.15)[foreground]
    q = np.where(foreground,y-1.25*(np.sin(.5*k)-np.sin(.5*(k-1))),y)
    px,py = c*(p-t)+s*q, -s*(p-t)+c*q
    mv = np.stack([px-U,py-V],-1)
    mv[prop]=0.
    coord = np.stack((U,V),-1)+(N-1)*.5+mv
    valid = ((coord>=0)&(coord<=N-1)).all(-1)
    coord = coord.clip(0,N-1)
    j,i = np.rint(coord).astype(int).transpose(2,0,1)
    prev_id = prev["id"][i,j]
    old = prev["x"][i,j]
    projected = blocker(p,q,k-1,spec)
    occ = valid & projected & ~foreground & ~prop & ~hud
    mixed = (prev_id==7) != projected
    lo,hi = np.floor(coord+1e-9).astype(int),np.ceil(coord-1e-9).astype(int)
    for a in (lo,hi):
        for b in (lo,hi):
            iy,ix = b[...,1],a[...,0]
            mixed |= (prev["id"][iy,ix] != prev_id) | prev["hud"][iy,ix]
    mixed |= hud | ((prev_id != m) & ~occ & ~foreground & ~prop)
    return mv,mv0,valid,occ,mixed,np.where(occ[...,None],old,0.)


def render(spec):
    phase = np.random.default_rng(spec["seed"]).uniform(0,2*np.pi)
    static = surface(spec,phase,wind(0))
    frames = []
    for k in range(F):
        c,s,t = pose(k,spec)
        x,y = c*U-s*V+t, s*U+c*V
        m = panels(x,y,spec["index"])
        offset = wind(k)
        u,v = (x+24)%16-8-offset[m], (y+24)%24-12
        atlas,n = surface(spec,phase,offset) if np.any(offset) else static
        z,norm = sample(atlas,x,y),sample(n,x,y)
        norm /= np.linalg.norm(norm,axis=-1,keepdims=True)
        base,rough = materials(m,u,v,phase,spec)
        (a,b),(a0,b0) = shading(spec,k,x,y,z,norm,atlas,base,rough,m)
        prop = (V>13)&(abs(U-6-.35*V)<1.9)
        foreground = blocker(x,y,k,spec)&~prop
        ox = x+31-3.15*k
        oy = y-1.25*np.sin(.5*k)
        paint = np.roll([.81,.084,.042],spec["seed"]%3)
        a[foreground] = paint
        b[foreground] = paint*(1.04+.08*np.cos(ox[foreground,None]))
        hud = ((U==.5)&(abs(V)<3)) | ((V==.5)&(abs(U)<3))
        hud |= (V==21.5)&(abs(U)<12)&(U%3<2)
        hud |= ((U+18)**2+(V+18)**2<11)
        menu = (U>9)&(V<9)&(k==23)
        for img in (a,b,a0,b0):
            img[prop] = [.13,.12,.081]
            if k==17:
                img *= 2.5
            elif k==19:
                smoke = .47*np.exp(-((U+6)**2+(V-5)**2)/155)[...,None]
                img[:] = img*(1-smoke)+.6*smoke
            elif k==20:
                img += np.exp(-((U-3)**2+(V+3)**2)/42)[...,None]*[1.,.32,.08]
            elif k==21:
                img *= [1.24,.64,.59]
            elif k==22:
                img[:] = .6*img+.4*np.take(img,np.arange(N)-1,axis=1,mode="clip")
            img[hud] = .94
            img[menu] = .5*img[menu]+.36
            np.clip(img,0.,1.,out=img)
        hud |= menu
        b[hud],b0[hud] = a[hud],a0[hud]
        ident = np.where(prop,8,np.where(foreground,7,m)).astype("u1")
        material = np.where(ident<7,m,0).astype("u1")
        uv = np.stack([x-offset[m],y],-1)
        uv[foreground] = np.stack([ox,oy],-1)[foreground]
        uv[prop] = np.stack([U,V],-1)[prop]
        d0 = np.where(prop,.1,.8-.042*z)
        mv,mv0,valid,occ,mixed,old = _previous(spec,k,m,x,y,ox,oy,foreground,prop,
                                               frames[-1] if frames else None,hud)
        changed = ~foreground & ((a!=a0)|(b!=b0)).any(-1)
        frames.append(dict(x=a,t=b,x0=a0,t0=b0,old=old,material=material,id=ident,
                 mv=mv,mv0=mv0,uv=uv,depth=np.where(foreground,.28,d0),depth0=d0,
                 valid=valid,occluded=occ,mixed=mixed,changed=changed,hud=hud,
                 cut=k in (0,23),event=k>=14,flash=k==17,
                 pose=np.array([c,s,t]),time=k/60.))
    return {key: np.asarray([f[key] for f in frames],dtype=
            np.float32 if np.asarray(v).dtype.kind=="f" else None) for key,v in frames[0].items()}


def registration(data):
    d = data
    if any(not np.isfinite(a).all() for a in d.values()):
        raise ValueError("Nonfinite")
    if not np.array_equal(d["material"], np.where(d["id"]<7,d["id"],0)):
        raise ValueError("Bad ID")
    outside = (d["id"] != 7)&~d["changed"]
    for key in ("x","t"):
        for k in (key,key+"0"):
            if d[k].shape != (F,N,N,3) or d[k].min()<0 or d[k].max()>1:
                raise ValueError("Geometry or range mismatch")
        if np.max(np.abs(d[key][outside]-d[key+"0"][outside]))>1e-6:
            raise ValueError("Twin disagreement")


def context(d):
    """Search neighboring RGB bins for different targets, and mark ambiguous 3x3 inputs."""
    x,t = d["x"],d["t"]
    key = np.sum(np.rint(x*255).astype(int)*[65536,256,1],-1)
    order = np.flatnonzero(~d["hud"].ravel())
    order = order[np.argsort(key.ravel()[order],kind="stable")]
    i,j = order[:-1],order[1:]
    mask = (key.ravel()[i]==key.ravel()[j]) & (abs(t.reshape(-1,3)[i]-t.reshape(-1,3)[j]).max(1)>.02)
    i,j = i[mask],j[mask]
    patches = np.lib.stride_tricks.sliding_window_view(
        np.pad(x,((0,0),(1,1),(1,1),(0,0)),mode="edge"),(3,3),axis=(1,2)).reshape(-1,27)
    gap = abs(patches[i]-patches[j]).max(1)
    d["ambiguous"] = np.zeros_like(key,dtype=bool)
    d["ambiguous"].flat[np.r_[i[gap==0],j[gap==0]]] = True
    return dict(context_pairs=int((gap>.04).sum()), ambiguous_pairs=int((gap==0).sum()))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(split, outdir):
    folder = Path(outdir)
    manifest = json.loads((folder/"manifest.json").read_text())
    expected = recipes(split)
    files = sorted(folder.glob("*.npz"))
    if (len(files)!=len(expected) or len(manifest["scenes"])!=len(expected)
            or manifest["split"]!=split):
        raise ValueError("Incomplete split")
    for row,spec in zip(manifest["scenes"],expected):
        path = folder/(spec["asset"]+".npz")
        if (path.is_symlink() or any(row[k]!=v for k,v in spec.items()) or sha(path)!=row["sha256"]):
            raise ValueError("Wrong scene or split")
    return files


def generate(split, outdir):
    folder = Path(outdir)
    if folder.is_symlink():
        raise ValueError("Invalid path")
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder/"manifest.json"
    if manifest.exists():
        return verify(split,folder)
    rows = []
    for spec in recipes(split):
        d = render(spec)
        registration(d)
        repeat = render(spec)
        error = max(float(abs(repeat[k]-d[k]).max()) for k in ("t","t0"))
        if error>1e-6 or not np.array_equal(repeat["id"],d["id"]):
            raise ValueError("Unstable target")
        stats = context(d)
        path = folder/(spec["asset"]+".npz")
        with path.open("xb") as f:
            np.savez_compressed(f,**d)
        rows.append(dict(**spec,**stats,sha256=sha(path), repeat_max=error,
                         x_t_mae=float(abs(d["x"]-d["t"]).mean()),
                         x_clipped=int((d["x"]>=1).sum()),t_clipped=int((d["t"]>=1).sum()),
                         changed=int(d["changed"].sum()),occluded=int(d["occluded"].sum())))
    with manifest.open("x") as f:
        json.dump(dict(split=split, scenes=rows),f,indent=2)
    return verify(split,folder)
