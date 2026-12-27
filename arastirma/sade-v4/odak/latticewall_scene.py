"""Latticewall. Analytic crossing of a sliding wire screen and a dark figure."""
import hashlib
import json
import numpy as np

SIZES = ((30,20),(36,24))
RATES = (20,30)
NETWORKS = ("wide","fine")
PHASES = (0,1)
GUIDES = ("exact","broken")
STREAMS = ("event","fence","actor")
LEVELS = (0.,.25,.5,.75,1.)
WARM,MARGIN,PATCH,SAMPLES = 4,5,5,8
EPS = 1.e-10
PIN = "a72e17b8c6f1b518b03209399385048e9f768c501037e70d70e27ae8ced4e925"


def backward(arr,motion):
    """Sample a previous raster using backwards pixel displacement."""
    t,y,x = np.indices(motion.shape[:3])
    t = np.maximum(t-1,0)
    u = (x+motion[...,0]).clip(0,arr.shape[2]-1)
    v = (y+motion[...,1]).clip(0,arr.shape[1]-1)
    a,b = u.astype(int),v.astype(int)
    tail = (1,)*(arr.ndim-3)
    f,g = (u-a).reshape(*u.shape,*tail),(v-b).reshape(*v.shape,*tail)
    def line(j):
        return (1.-f)*arr[t,j,a]+f*arr[t,j,np.minimum(a+1,arr.shape[2]-1)]
    return (1.-g)*line(b)+g*line(np.minimum(b+1,arr.shape[1]-1))


def path(w,hz):
    n = hz//10
    tick = np.arange(1-WARM,9*n+1)
    a = np.clip(tick/(2*n),0.,1.)
    b = np.clip((tick-4*n)/(2*n),0.,1.)
    u = np.clip(tick/(7*n),0.,1.)
    camera = (a[:,None]*[3.5,-.5]+b[:,None]*[2.5,.875])
    actor = [25.,9.625]+u[:,None]*[-10.5,.625]-camera
    fence = [.4375,.125]+u[:,None]*[17.5,-.5]-camera*1.25
    # Wall, figure and fence screen translations. Snap after depth and camera.
    pos = np.rint(np.stack((-camera,actor,fence),1)*(w/30.)*64.)/64.
    delta = -np.diff(pos,axis=0,prepend=pos[:1])
    return tick,pos,delta


def runner(a,b):
    head = (a+.625)**2+(b+2.125)**2<1.125**2
    collar = (abs(b+1.125)<.4375)&(abs(a+.5)<1.625)
    pack = (a>.5)&(a<2.125)&(abs(b-.25)<1.25)
    torso = (abs(a-.25*b)<1.375)&(b>=-1.5)&(b<1.625)
    legs = (abs(abs(a-.25)-(.4375+.5625*(b-1.375)))<.5)&(b>1.25)&(b<3.5)
    sleeve = (a<-.5)&(a> -2.625)&(abs(b+.25+.4375*a)<.4375)
    return head|collar|pack|torso|legs|sleeve,collar


def wire(a,b):
    # Alternating cool and warm wires meet in brighter rounded fasteners.
    u = (a+.6875*b+3.25)%6.5-3.25
    v = (a-.6875*b+3.25)%6.5-3.25
    cold,hot = abs(u)<.15625,abs(v)<.140625
    knot = u*u+v*v<.625**2
    return cold|hot|knot,cold&~knot,knot


def render(w,h,hz):
    if (w,h) not in SIZES or hz not in RATES:
        raise ValueError((w,h,hz))
    tick,pos,delta = path(w,hz)
    n = hz//10
    t,y,x = np.indices((len(tick),h,w))
    s = 30./w
    # Eight rows of eight subpixels. Reduce each row immediately to bound memory.
    count = {k:np.zeros_like(t) for k in ("actor","wire","overlap","knot","cool","stripe",
             "prior_wire","prior_actor","prior_over","band")}
    pigment = {k:np.zeros((*t.shape,3)) for k in STREAMS}
    dx = (np.arange(SAMPLES)+.5)/SAMPLES
    old = np.concatenate((pos[:1],pos[:-1]))
    def xy(layer,follow=None):
        origin = pos[:,layer] if follow is None else old[:,layer]-delta[:,follow]
        return ((X-origin[:,None,None,0:1])*s,(Y-origin[:,None,None,1:2])*s)
    X = x[...,None]+dx
    for dy in dx:
        Y = y[...,None]+dy
        a,b = xy(0)
        panel = np.broadcast_to((b>=8.)&(b<12.5),a.shape)
        groove = ((a+2.*np.floor(b/2.5))%5.)<.3125
        level = np.where(panel,0.,np.where(groove,-6.,2.*(np.floor(b/2.5)%3)))
        wall = [21.,28.,37.]+level[...,None]
        body,collar = runner(*xy(1))
        mesh,cool,knot = wire(*xy(2))
        coat = np.where(collar[...,None],[53.,24.,47.],[6.,10.,15.])
        screen = np.where(knot[...,None],[184.,188.,148.],
                          np.where(cool[...,None],[94.,171.,162.],[191.,123.,59.]))
        person = np.where(body[...,None],coat,wall)
        pigment["actor"] += person.sum(3)
        pigment["fence"] += np.where(mesh[...,None],screen,wall).sum(3)
        pigment["event"] += np.where(mesh[...,None],screen,person).sum(3)
        # Previous occlusion is evaluated at the current material footprint,
        # independently of bilinear history or the chosen guide.
        prior_mesh = wire(*xy(2,0))[0]
        prior_body = runner(*xy(1,0))[0]
        prior_over = wire(*xy(2,1))[0]&body
        for key,z in (("actor",body),("wire",mesh),("overlap",mesh&body),("knot",knot),
                      ("cool",cool),("stripe",collar&~mesh),("prior_wire",prior_mesh),
                      ("prior_actor",prior_body&~prior_mesh),("prior_over",prior_over),("band",panel)):
            count[key] += z.sum(-1)
    images = {k:v/(SAMPLES**2*255.) for k,v in pigment.items()}
    d = {k:v/(SAMPLES**2) for k,v in count.items()}
    actor,fence = d["actor"],d["wire"]
    visible = actor-d["overlap"]
    mass = np.stack((1.-visible-fence,visible,fence),-1)
    # Nearest surface wins ties. The absent layer has zero mass in each counterpart.
    owner = 2-np.argmax(mass[...,::-1],axis=-1)
    owners = dict(event=owner,actor=(actor>=.5).astype(int),fence=2*(fence>=.5).astype(int))
    u = tick[:,None,None]
    tile = (x//3+3*(y//2)+t)%7
    brake = (u==2*n+1)|(u==6*n+1)
    active = (u>0)&(u<=7*n)
    guides = {}
    for k in STREAMS:
        exact = delta[t,owners[k]]
        prev = np.concatenate((exact[:1],exact[:-1]))
        # Wrong signed shift, neighbouring motion, a lost block and a spurious match.
        bad = np.where((tile==1)[...,None],-exact,exact)
        bad = np.where((tile==2)[...,None],prev,bad)
        bad = np.where((tile==3)[...,None],prev[t,y,np.minimum(x+2,w-1)],bad)
        bad = np.where((tile==4)[...,None],0.,bad)
        bad = np.where((tile>=5)[...,None],[-2.,.5],bad)
        bad = np.where(brake[...,None],prev,bad)
        guides[k] = dict(exact=exact,broken=np.where(active[...,None],bad,0.))
    trust = np.array([.25,1.,0.,1.,1.,.75,1.,.5])[(x//2+2*(y//3)+3*t)%8]
    trust = np.where(active,trust,1.)
    d.update(tick=tick,pos=pos,delta=delta,owner=owner,mass=mass,trust=trust)
    return images,guides,d


def arrays(data,path=""):
    if isinstance(data,np.ndarray):
        yield path,data
    else:
        items = sorted(data.items()) if isinstance(data,dict) else enumerate(data)
        for k,v in items:
            yield from arrays(v,path+"/"+str(k))


def freeze(data):
    for _,a in arrays(data):
        a.flags.writeable = False
    return data


def inputs(w,h,hz):
    images,guides,d = render(w,h,hz)
    return freeze((images,guides,d["trust"]))


def layers(w,h,hz):
    images,guides,d = render(w,h,hz)
    t,y,x = np.indices(d["owner"].shape)
    n = hz//10
    u = d["tick"][:,None,None]
    core = (t>=WARM)&(x>=MARGIN)&(x<w-MARGIN)&(y>=MARGIN)&(y<h-MARGIN)
    mesh = d["wire"]>0.
    body = d["actor"]>0.
    open_wall = ~mesh&~body
    clear = core&open_wall
    old_actor,old_wire = d["prior_actor"]>0.,d["prior_wire"]>0.
    reveal = clear&(old_actor|old_wire)
    across = d["overlap"]>0.
    over = d["prior_over"]>0.
    c = d["trust"]
    final = core&(u>7*n+1)
    wrong = (guides["event"]["exact"]!=guides["event"]["broken"]).any(-1)
    full = core&(c==1.)
    z = dict(all=core,valid=core,clear=clear,flat=clear&(d["band"]==1.),
             actor=core&(d["mass"][...,1]>0.),body_only=core&body&~mesh,
             fence=core&mesh,wire_only=core&mesh&~body,thin=core&mesh&(d["wire"]<=.25),
             knot=core&(d["knot"]>0.),stripe=core&(d["stripe"]>0.),
             crossing=core&across,uncover_actor=core&over&~mesh,cover_actor=core&across&~over,
             reveal=reveal,actor_reveal=reveal&old_actor,fence_reveal=reveal&old_wire,
             joint_reveal=reveal&old_actor&old_wire,flat_reveal=reveal&(d["band"]==1.),
             motion=core&(u<=7*n),pan=core&(((u>0)&(u<=2*n))|((u>4*n)&(u<=6*n))),
             halt1=core&(u==2*n+1),pause=core&(u>2*n)&(u<=4*n),restart=core&(u==4*n+1),
             halt2=core&(u==6*n+1),final=final,final_wall=final&clear,last=core&(t==len(t)-1),
             missing=core&(c==0.),partial=core&(c>0.)&(c<1.),full=full,
             full_wrong=full&wrong,full_wrong_wall=full&wrong&clear)
    # Compare the same wall point over three frames only while the camera is still.
    stationary = (d["delta"][:,0]==0.).all(-1)[:,None,None]
    triple = reveal&(t+2<len(t))
    for j in (1,2):
        triple &= np.roll(clear&stationary,-j,axis=0)
    for j in range(3):
        z["open"+str(j)] = np.roll(triple,j,axis=0)
    by = {}
    support = {}
    for g,mv in guides["event"].items():
        past = backward(d["mass"],mv)
        own = past[t,y,x,d["owner"]]
        support[g] = own
        by[g] = dict(other=core&(own<1.),weak=core&(own<.25),
                     full_weak=full&(own<.25),wire_on_actor=z["body_only"]&(past[...,2]>0.),
                     actor_on_wall=clear&(past[...,1]>0.),wire_on_wall=clear&(past[...,2]>0.))
    z["full_lost"] = full&(support["broken"]==0.)&(support["exact"]>=.5)
    return freeze((images,guides,z,by,d))


def check():
    digest = hashlib.sha256()
    total = dict(cases=0,frames=0,pixels=0,counts={},by_guide={g:{} for g in GUIDES})
    for w,h in SIZES:
        for hz in RATES:
            data = layers(w,h,hz)
            _,_,z,b,_ = data
            repeat = len(PHASES)*len(NETWORKS)
            cases = repeat*len(GUIDES)
            total["cases"] += cases
            total["frames"] += len(z["all"])*cases
            total["pixels"] += len(z["all"])*w*h*cases
            digest.update(np.array([w,h,hz],dtype="<i4").tobytes())
            for key,v in arrays(data):
                digest.update(key.encode()+b"\0"+np.array(v.shape,dtype="<i4").tobytes())
                digest.update(v.astype({"b":"u1","i":"<i8","f":"<f8"}[v.dtype.kind],copy=False).tobytes())
            for target,source,mult in [(total["counts"],z,cases)]+[
                    (total["by_guide"][k],b[k],repeat) for k in GUIDES]:
                for k,v in source.items():
                    target[k] = target.get(k,0)+int(v.sum())*mult
    return dict(sha256=digest.hexdigest(),**total)


if __name__=="__main__":
    data = check()
    print(json.dumps(data,indent=2))
    if data["sha256"]!=PIN:
        raise RuntimeError("Latticewall girdi özeti uyuşmuyor")
