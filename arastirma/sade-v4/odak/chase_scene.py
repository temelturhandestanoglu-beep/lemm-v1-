"""Chase. Immutable RGB, motion, confidence and scoring masks, independent of all models."""
import hashlib
import json
import numpy as np

SIZES = ((36,24),(48,32))
RATES = (36,60)
NETWORKS = ("wide","fine")
PHASES = (0,1)
GUIDES = ("exact","late")
STREAMS = ("event","wall")
WARM, MARGIN, PATCH = 4,5,5
LEVELS = (0.,.25,.5,.75,1.)
PIN = "e8d497800fbb0780184a2a282d8cfdba34d5784b8ed5d5f30fd1b44f5e2ef4bb"


def previous(arr, motion):
    """Reproject one frame back on the integer lattice. Caller checks outside samples."""
    t,y,x = np.indices(motion.shape[:-1])
    u,v = x+motion[...,0],y+motion[...,1]
    h,w = arr.shape[1:3]
    valid = (0 <= u) & (u < w) & (0 <= v) & (v < h)
    return arr[np.maximum(t-1,0),v.clip(0,h-1),u.clip(0,w-1)], valid


def step(pos):
    return np.diff(pos,axis=0,prepend=pos[:1])


def inputs(w,h,hz):
    # Integer displacements make true visibility and same-point RGB steps exact.
    scale = w/36.
    frame,y,x = np.indices((WARM+hz*2//3,h,w))
    u = np.maximum(frame[:,0,0]-WARM+1,0)*12./hz
    pos = np.minimum(u/4.,1.)
    camera = np.rint(scale*np.stack((6.*pos*(2.-pos),2.*pos),-1)).astype(int)
    a = np.minimum(u,6.)
    slide = np.rint(scale*np.stack((-10.5+5.25*a,1.5-abs(a-3.)), -1)).astype(int)
    X,Y = x+camera[:,None,None,0],y+camera[:,None,None,1]
    sx,sy = (X-slide[:,None,None,0])/scale,(Y-slide[:,None,None,1])/scale
    # Opaque steel carriage. Each pixel belongs to one surface, including through slots.
    notch = ((sx < 2.4) | (sx >= 8.)) & (sy < 5.5)
    holes = (2. <= sx) & (sx < 8.) & (sy >= 7.) & (sy < 19.) & ((sy-7.)%4 < 1.8)
    solid = (sx >= 0.) & (sx < 10.) & (sy >= 2.5) & (sy < 22.) & ~notch & ~holes
    rim = (sx < 1.) | (sx >= 9.) | (sy >= 20.)
    hazard = ((sx+sy)%4 < 2.) & (sy >= 5.) & (sy < 7.)
    steel = np.where(rim[...,None],[133.,148.,172.],[24.,30.,37.])
    steel = np.where(hazard[...,None],[216.,156.,30.],steel)
    steel += ((3*X-3*slide[:,None,None,0]+Y-slide[:,None,None,1])%5)[...,None]
    # Stationary panel with thin coloured tracks, relief, dark grooves and broad midtones.
    tracks = (X+2*Y)%11 == 0
    grooves = (X%7 == 2) | (Y%9 == 4)
    panel = np.where(((X//9+Y//6)%3==0)[...,None],[79.,88.,73.],[26.,27.,33.])
    panel = np.where(grooves[...,None],[12.,14.,19.],panel)
    panel = np.where(tracks[...,None],np.where((X%2==1)[...,None],[118.,36.,27.],[15.,59.,92.]),panel)
    panel += ((7*X+5*Y+X*Y)%7-3)[...,None]
    # Lamps blink at 24 Hz. A slotted shade sweeps against the carriage.
    clock = np.maximum(0,frame-WARM+1)
    tick = (24*clock-1)//hz
    active = (clock > 0) & (clock <= hz//2)
    shadow = active & ((X+Y//3+np.rint(4.*scale*u[:,None,None]))%(14.*scale) < 5.*scale)
    lamp = np.array([[94,27,6],[1,9,48],[4,92,87],[0,0,0],[92,6,77],[31,23,5]])
    index = (tick+X//8-Y//6)%len(lamp)
    illumination = np.where(active[...,None],lamp[index],0)
    # The shutter blocks the illumination as well as the underlying surface.
    wall = np.where(shadow[...,None],(panel+illumination)*.1875,panel+illumination)
    images = {"event":np.where(solid[...,None],steel,wall)/255., "wall":wall/255.}
    data = dict(camera=camera,slide=slide,solid=solid,panel=panel,shadow=shadow,
                illumination=illumination,active=active,tracks=tracks)
    return images,data


def guidance(images,d):
    occ = d["solid"]
    t,y,x = np.indices(occ.shape)
    cam = step(d["camera"])[:,None,None,:]
    obj = step(d["slide"])[:,None,None,:]
    # A moving packet loss with three intermediate support levels at its perimeter.
    dist = np.maximum(abs(x-((7*t+3)%(occ.shape[2]-8)+4)),abs(y-(3*t%(occ.shape[1]-8)+4)))
    support = np.where(d["active"],np.clip(dist-2,0,4),4)
    guides = {}
    for key,img in images.items():
        material = occ if key == "event" else np.zeros_like(occ)
        mv = cam-material[...,None]*obj
        late = np.concatenate((mv[:1],mv[:-1]))
        late = np.where((((x//5+2*(y//4)+t)%5 == 0) & d["active"])[...,None],0,late)
        guides[key] = {}
        for name,vector in zip(GUIDES,(mv,late),strict=True):
            old,valid = previous(img,vector)
            before,_ = previous(material,vector)
            jump = np.max(abs(img-old),axis=-1)*255.
            reliability = 4-np.searchsorted([6.,18.,42.,80.],jump+1.e-9,side="right")
            trust = np.where(valid & (material == before),np.minimum(reliability,support),0)/4.
            # Late can remain wrong even after the RGB comparison.
            guides[key][name] = dict(mv=vector,trust=trust)
    return guides,support


def layers(w,h,hz):
    if (w,h) not in SIZES or hz not in RATES:
        raise ValueError((w,h,hz))
    images,d = inputs(w,h,hz)
    guides,d["support"] = guidance(images,d)
    solid = d["solid"]
    t,y,x = np.indices(solid.shape)
    core = (t>=WARM) & (x>=MARGIN) & (x<w-MARGIN) & (y>=MARGIN) & (y<h-MARGIN)
    clear = core & ~solid
    wall_mv = guides["wall"]["exact"]["mv"]
    covered_before,_ = previous(solid,wall_mv)
    reveal = clear & covered_before
    prior,_ = previous(images["wall"],wall_mv)
    jump = ((images["wall"]-prior)*255.) @ np.array([.2126,.7152,.0722])
    before,_ = previous(d["shadow"],wall_mv)
    entry = clear & d["shadow"] & ~before
    exit_ = clear & ~d["shadow"] & before
    border = np.zeros_like(solid)
    for axis in (1,2):
        for j in (-1,1):
            border |= solid != np.roll(solid,j,axis=axis)
    final = core & (t>=WARM+hz//2+1)
    zones = dict(all=core,clear=clear,covered=core&solid,border=core&border,
                 reveal=reveal,lit_reveal=reveal & (abs(jump)>=32.),
                 shadow=entry,sun=exit_,rise=clear&(jump>=32.),fall=clear&(jump<=-32.),
                 track=clear&d["tracks"],outage=core&(d["support"]==0),
                 final=final,final_wall=final&clear,last=core&(t==len(t)-1))
    # World-space reveal groups. Follow the same point for three samples and
    # keep it only if all three land on visible interior wall pixels.
    tt,yy,xx = np.where(reveal)
    world = np.column_stack((xx,yy))+d["camera"][tt]
    ok = (tt+2 < len(t))
    for j in range(3):
        k = (tt+j).clip(0,len(t)-1)
        a,b = (world-d["camera"][k]).T
        ok &= clear[k,b,a]
    for j in range(3):
        k = tt[ok]+j
        a,b = (world[ok]-d["camera"][k]).T
        mask = np.zeros_like(core)
        mask[k,b,a] = True
        zones["open"+str(j)] = mask
    result = images,guides,zones,d
    for k,v in arrays(result):
        v.flags.writeable = False
    return result


def arrays(obj,prefix=""):
    if isinstance(obj,np.ndarray):
        yield prefix,obj
    else:
        parts = sorted(obj.items()) if isinstance(obj,dict) else enumerate(obj)
        for name,val in parts:
            yield from arrays(val,prefix+"/"+str(name))


def check():
    digest = hashlib.sha256()
    counts = {}
    cases = pixels = frames = 0
    hist = {k:[0]*len(LEVELS) for k in STREAMS}
    for w,h in SIZES:
        for hz in RATES:
            result = layers(w,h,hz)
            images,guides,zones,_ = result
            n = len(images["event"])
            repeat = len(NETWORKS)*len(PHASES)*len(GUIDES)
            cases += repeat
            pixels += n*w*h*repeat
            frames += n*repeat
            digest.update(np.asarray([w,h,hz],dtype="<i4").tobytes())
            for key,v in arrays(result):
                dtype = {"b":"u1","i":"<i8","f":"<f8"}[v.dtype.kind]
                digest.update(key.encode()+b"\0"+np.array(v.shape,dtype="<i4").tobytes())
                digest.update(v.astype(dtype,copy=False).tobytes())
            for key,mask in zones.items():
                counts[key] = counts.get(key,0)+int(mask.sum())*repeat
            for stream in STREAMS:
                for guide in GUIDES:
                    trust = guides[stream][guide]["trust"][zones["all"]]
                    for i,level in enumerate(LEVELS):
                        hist[stream][i] += int(np.sum(trust==level))*repeat//len(GUIDES)
    assert all(sum(z)==counts["all"] for z in hist.values())
    return dict(sha256=digest.hexdigest(),cases=cases,pixels=pixels,frames=frames,counts=counts,trust=hist)


if __name__ == "__main__":
    data = check()
    print(json.dumps(data,indent=2))
    if data["sha256"] != PIN:
        raise RuntimeError("Chase girdileri değişti")
