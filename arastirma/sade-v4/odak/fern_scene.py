"""Blind inputs. Two overlapping fronds in front of an illuminated wall. No models."""
import hashlib
import json
import numpy as np

SIZES = ((30,22),(45,33))
RATES = (30,50)
NETWORKS = ("wide","fine")
PHASES = (0,1)
STREAMS = ("event","wall")
GUIDES = ("exact","broken")
LEVELS = (0.,.25,.75,1.)
WARM,MARGIN,PATCH = 4,5,5
PIN = "7cf56db5a5609208daf25056332454c647e930151ac13cbf7a1b5983f4839560"


def advance(steps,stop,displacement):
    """Integer motion with a nonzero last step, followed by an abrupt halt."""
    dist = np.abs(displacement)
    remain = (stop-np.minimum(steps,stop))[:,None]
    return np.sign(displacement)*(dist-(remain*dist+stop-1)//stop)


def frond(x,y,flip):
    """A translated plant silhouette with a slender central stem and tapered leaves."""
    u = x*flip-.19*(y-11.)-.026*(y-10.)**2
    stem = (abs(u)<.43) & (y>=1.6) & (y<23.)
    leaves = np.zeros_like(stem)
    tip = np.zeros_like(stem)
    for j in range(7):
        length = (3.75,5.7,7.05,7.4,6.5,5.6,4.1)[j]
        for side in (-1,1):
            t = side*u/length
            dy = y-(4.7+2.51*j+.52*side)+(.62-.038*j)*length*t+1.2*t*(1.-t)
            part = (t>0.) & (t<1.) & (abs(dy)<.15+2.4*t*(1.-t))
            leaves |= part
            tip |= part & (t>.73)
    return stem,leaves,tip


def backward(arr,mv):
    """Read the previous screen pixel. There are no fractional coordinates."""
    t,y,x = np.indices(arr.shape[:3])
    u,v = x+mv[...,0],y+mv[...,1]
    return arr[np.maximum(t-1,0),v.clip(0,arr.shape[1]-1),u.clip(0,arr.shape[2]-1)]


def render(w,h,hz):
    if (w,h) not in SIZES or hz not in RATES:
        raise ValueError((w,h,hz))
    t,y,x = np.indices((WARM+3*hz//5,h,w))
    scale = w/30.
    clock = np.maximum(0,t[:,0,0]+1-WARM)
    pan,stop = 3*hz//10,2*hz//5
    def pos(end,dx,dy):
        return advance(clock,end,np.rint(scale*np.array([dx,dy])).astype(int))
    cam = pos(pan,5,-2)
    rear = pos(stop,-10,2)
    front = pos(stop,15,-2)
    X,Y = x+cam[:,None,None,0],y+cam[:,None,None,1]
    plants = []
    for origin,slide,side in ((25.,rear,-1.),(6.,front,1.)):
        a = (X+.5-slide[:,None,None,0])/scale-origin
        b = (Y+.5-slide[:,None,None,1])/scale
        plants.append(frond(a,b,side))
    far,near = [stem|leaves for stem,leaves,tip in plants]
    owner = np.where(near,2,np.where(far,1,0))
    stem = plants[1][0] | (plants[0][0] & ~near)
    tips = plants[1][2] | (plants[0][2] & ~near)
    # A common pigment deliberately gives exact centre aliases, before any rounding.
    shared = np.array([18,23,25])
    joint = ((Y+3)%8 == 0) | ((X+(Y//8)*5)%12 == 0)
    accent = (2*X-Y)%15 == 1
    wall = np.where(joint[...,None],[11,12,16],shared)
    wall[accent] = [34,27,15]
    wall[(X+Y)%13 == 2] = [16,25,36]
    # A diagonal beam changes only the wall. Masking it never changes material ID.
    n = np.minimum(clock,stop)[:,None,None]
    stripe = ((X-2*Y)/scale+29.*n/stop)%23. < 8.25
    light = np.where(((20*n//hz)%3 == 1)[...,None],[4,21,44],[45,17,5])
    light = np.where(stripe[...,None],light,0)
    base = wall+light
    green = np.where((owner==1)[...,None],[11,35,25],[24,44,20])
    plant = np.where((stem|tips)[...,None],green,shared)
    images = dict(event=np.where((owner>0)[...,None],plant,base)/255.,wall=base/255.)
    # Only the geometry constructs its motion field. Corruption is screen-based.
    pose = np.stack((cam,cam-rear,cam-front),axis=1)
    dv = np.diff(pose,axis=0,prepend=pose[:1])
    guides = {}
    for name,ids in (("event",owner),("wall",np.zeros_like(owner))):
        exact = dv[t,ids]
        wrong = np.concatenate((exact[:1],exact[:-1]))
        lost = ((x//4+2*(y//3)+3*t)%7 == 2)
        guides[name] = dict(exact=exact,broken=np.where(lost[...,None],0,wrong))
    # The rotating checkerboard is independent of the mask, content and guide.
    levels = np.array([1.,1.,.25,1.,.75,1.,0.,1.])
    trust = np.where((t>=WARM)&(t<=WARM+stop),levels[(x//3+y//2+3*t)%8],1.)
    data = dict(camera=cam,rear=rear,front=front,owner=owner,stem=stem,tips=tips,
                overlap=far&near,light=light,stone=wall,accent=accent,trust=trust)
    return images,guides,data


def freeze(obj):
    for _,v in arrays(obj):
        v.flags.writeable = False
    return obj


def inputs(w,h,hz):
    """Only RGB, the vector maps and a prescribed trust field. No labels or reference."""
    images,guides,data = render(w,h,hz)
    return freeze((images,guides,data["trust"]))


def layers(w,h,hz):
    """For scoring only. Render images, motion, common masks, per-guide masks and labels."""
    images,guides,d = render(w,h,hz)
    ids = d["owner"]
    t,y,x = np.indices(ids.shape)
    core = (t>=WARM)&(x>=MARGIN)&(x<w-MARGIN)&(y>=MARGIN)&(y<h-MARGIN)
    cam_stop = WARM+3*hz//10
    stop = WARM+2*hz//5
    clear = core&(ids==0)
    final = core&(t>stop)
    edge = np.zeros_like(core)
    for axis in (1,2):
        edge |= (ids!=np.roll(ids,1,axis)) | (ids!=np.roll(ids,-1,axis))
    guide = guides["event"]["exact"]
    wall_mv = guides["wall"]["exact"]
    prev_id = backward(ids,guide)
    changed = core&(ids!=prev_id)
    reveal = clear&changed
    lamp = (d["light"]!=backward(d["light"],wall_mv)).any(-1)
    same_rgb = (images["event"]==backward(images["event"],guide)).all(-1)
    alias = changed&same_rgb
    illumination = clear&~changed&lamp
    # A fixed centre can keep the same colour even when either opposite pair changes.
    neighbour = np.zeros_like(core)
    for axis in (1,2):
        for shift in (-1,1):
            q = np.roll(images["event"],shift,axis=axis)
            neighbour |= (q!=backward(q,guide)).any(-1)
    c = d["trust"]
    common = dict(all=core,clear=clear,covered=core&(ids!=0),stem=core&d["stem"],
                  tips=core&d["tips"],border=core&edge,track=clear&d["accent"],
                  overlap=core&d["overlap"],reveal=reveal,hide=core&(ids!=0)&(backward(ids,wall_mv)==0),
                  switch=changed,alias=alias,alias_reveal=alias&clear,alias_neighbours=alias&neighbour,
                  illumination=illumination,stable_wall=clear&~changed&~lamp,
                  lamp_reveal=reveal&lamp,pan_stop=core&(t==cam_stop),
                  settling=core&(t>=cam_stop)&(t<stop),halt=core&(t==stop),final=final,
                  final_wall=final&clear,last=core&(t==len(t)-1),missing=core&(c==0.),
                  partial=core&(c>0.)&(c<1.),full=core&(c==1.),
                  full_alias=alias&(c==1.),full_light=illumination&(c==1.))
    tt,yy,xx = np.where(reveal)
    world = np.column_stack((xx,yy))+d["camera"][tt]
    ok = np.ones(len(tt),bool)
    for j in (1,2):
        a,b = (world-d["camera"][tt+j]).T
        ok &= clear[tt+j,b,a]
    for j in range(3):
        k = tt[ok]+j
        a,b = (world[ok]-d["camera"][k]).T
        q = np.zeros_like(core)
        q[k,b,a] = True
        common["open"+str(j)] = q
    groups = {}
    for name,mv in guides["event"].items():
        same = (ids==backward(ids,mv))
        equal = (images["event"]==backward(images["event"],mv)).all(-1)
        # Conditions below use the actual source selected by that guide.
        groups[name] = dict(other_equal=core&~same&equal,other_unequal=core&~same&~equal,
                            same_equal=core&same&equal,same_unequal=core&same&~equal,
                            same_lamp=illumination&same&~equal,full_other_equal=core&~same&equal&(c==1.))
    return freeze((images,guides,common,groups,d))


def arrays(obj,path=""):
    if isinstance(obj,np.ndarray):
        yield path,obj
    else:
        items = sorted(obj.items()) if isinstance(obj,dict) else enumerate(obj)
        for k,v in items:
            yield from arrays(v,path+"/"+str(k))


def check():
    digest = hashlib.sha256()
    counts = {}
    by_guide = {v:{} for v in GUIDES}
    frames = pixels = cases = 0
    for w,h in SIZES:
        for hz in RATES:
            bundle = layers(w,h,hz)
            _,_,common,groups,_ = bundle
            n = len(common["all"])
            mult = len(NETWORKS)*len(PHASES)
            frames += n*mult*len(GUIDES)
            pixels += w*h*n*mult*len(GUIDES)
            cases += mult*len(GUIDES)
            digest.update(np.array([w,h,hz],dtype="<i4").tobytes())
            for key,v in arrays(bundle):
                digest.update(key.encode()+b"\0"+np.array(v.shape,dtype="<i4").tobytes())
                digest.update(v.astype({"b":"u1","i":"<i8","f":"<f8"}[v.dtype.kind],copy=False).tobytes())
            for k,mask in common.items():
                counts[k] = counts.get(k,0)+mult*len(GUIDES)*int(mask.sum())
            for name,zones in groups.items():
                row = by_guide[name]
                for k,mask in zones.items():
                    row[k] = row.get(k,0)+mult*int(mask.sum())
    return dict(sha256=digest.hexdigest(),cases=cases,frames=frames,pixels=pixels,
                counts=counts,by_guide=by_guide)


if __name__ == "__main__":
    record = check()
    print(json.dumps(record,indent=2))
    if record["sha256"] != PIN:
        raise RuntimeError("Fern girdileri değişti")
