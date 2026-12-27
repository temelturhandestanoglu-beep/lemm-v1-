"""Harbor28. A camera reversal and two moving layers. No scene executes on import."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

import numpy as np
import lantern27 as L

D = Path(__file__).resolve().parent
P, bind, once = L.P, L.bind, L.once
W, H, LENGTH, AGES, MARGIN, TAGS = 432, 240, 28, 6, 5, P.TAGS
SURFACES, EVENTS = ("beam", "shade"), ("fps24", "fps48")
CASES = tuple(s+"/"+e for s in SURFACES for e in EVENTS)
CAM = (0, 0, 0, 3, 6, 9, 12, 15, 17, 18, 18, 18, 18, 18, 17, 15, 13, 11, 9, 7, 5, 3, 2)
Y, X = np.indices((H, W), dtype=np.int32)


def parts(case):
    if case not in CASES:
        raise ValueError(case)
    return case.split("/")


def tick(event, t):
    if event not in EVENTS or not 0 <= t < LENGTH:
        raise ValueError((event, t))
    return (2 if event == "fps24" else 1)*t


def camera(event, t):
    return CAM[min(tick(event, t), len(CAM)-1)]


def screen_x(event, x, t):
    return (x-camera(event, t)) % W


def positions(q):
    u = min(21, max(0, q-1))
    return np.array(((71+8*u, 88+min(u, 21-u)), (267-7*u, 149-u//3)), np.int32)


def coverage(q):
    (ax, ay), (bx, by) = positions(q)
    a, b = X-ax, Y-ay
    u, v = X-bx, Y-by
    # A moving shield with three narrow horizontal slots and a toothed lower rail.
    panel = (abs(a) <= 32) & (abs(b) <= 46) & (abs(a)+abs(b) <= 65)
    panel &= ~((abs(a) < 23) & (abs(b) <= 19) & ((b+18) % 18 < 3))
    rail = (abs(u) <= 35) & (abs(v) <= 25)
    rail |= (abs(u) <= 34) & (v > 25) & (v <= 47) & ((u+35) % 8 < 3)
    return panel.astype(np.uint8) + 2*rail.astype(np.uint8)


@lru_cache(maxsize=2)
def layers(event):
    z = np.stack([coverage(tick(event, t)) for t in range(LENGTH)])
    z.flags.writeable = False
    return z


def regions():
    dark = X < 154
    line = ~dark & ((X+Y//3+7*((Y//19) % 2)) % 29 == 0)
    return dark, line


def light(q):
    if 6 <= q < 12:
        cx, cy, strength = 99, 91, 84
    elif 14 <= q < 21 or 24 <= q < 26:
        cx, cy, strength = 223, 143, 94 if q < 21 else 43
    else:
        return np.zeros_like(X)
    return np.maximum(0, strength-((X-cx)**2+2*(Y-cy)**2)//83)


def wall(surface, q):
    dark, line = regions()
    gain = light(q)[..., None]
    grain = 36+(X*7+Y*11+X*Y % 23) % 17
    rgb = np.stack((grain, grain+5, grain+11), -1)
    rgb[dark] = (12, 14, 18)
    rgb[line] = (235, 244, 252)
    if surface == "beam":
        rgb += gain
    elif surface == "shade":
        rgb = (rgb*(128-gain)+64)//128
    else:
        raise ValueError(surface)
    return np.minimum(rgb, 255).astype(np.uint8)


def planes(case, t, event=True):
    """Generate in world coordinates. Move into screen coordinates only for the input."""
    surface, motion = parts(case)
    past = max(0, t-1)
    now = tick(motion, t)
    view = camera(motion, t)
    shift = view-camera(motion, past)
    rgba = np.full((H, W, 4), 255, np.uint8)
    rgba[..., :3] = wall(surface, now)
    mv = np.zeros((H, W, 2), "<f2")
    mv[..., 0] = shift
    depth = np.full((H, W), .875, "<f4")
    if event:
        bits = layers(motion)[t]
        pos = positions(now)
        delta = positions(tick(motion, past))-pos
        for k, mask in enumerate(((bits & 1) != 0, bits == 2)):
            dx, dy = X[mask]-pos[k, 0], Y[mask]-pos[k, 1]
            stripe = ((dx+48)//7+(dy+50)//11) % 2
            base = (244, 36, 72) if k == 0 else (27, 149, 231)
            rgba[mask, :3] = base + stripe[:, None]*np.array((7, 13, 17))
            mv[mask] = delta[k]+[shift, 0]
            depth[mask] = .1875 if k == 0 else .5625
    return tuple(np.roll(v, -view, axis=1) for v in (rgba, mv, depth))


_coordinates = bind(P._coordinates, LENGTH=LENGTH, W=W, H=H, X=X, Y=Y, MARGIN=MARGIN, AGES=AGES)
blocks = bind(P.blocks, EVENTS=EVENTS, CASES=CASES, parts=parts, layers=layers, _coordinates=_coordinates)


def coordinates(case):
    return _coordinates(layers(parts(case)[1]))


def groups(case):
    _, event = parts(case)
    x, y, t = coordinates(case).T
    before = layers(event)[t-1, y, x]
    dark, line = (v[y, x] for v in regions())
    times = np.arange(LENGTH)
    light_level = np.stack([light(tick(event, i))[y, x] for i in times])
    lit = light_level[t+np.arange(AGES)[:, None], np.arange(len(t))]
    view = np.array([camera(event, i) for i in times])
    shift = view[t]-view[t-1]
    return dict(panel=(before & 1) != 0, rail=before == 2, even=t%2 == 0, odd=t%2 == 1,
                dark=dark, line=line, grain=~(dark|line), forward=shift > 0, brake=shift == 0,
                reverse=shift < 0, lit_start=lit[0] > 0, light_change=(np.diff(lit, axis=0) != 0).any(0),
                unlit=(lit == 0).all(0))


detail_pairs = bind(L.detail_pairs, H=H, W=W, coordinates=coordinates, groups=groups)


SCENE = r"""
static_assert(W==432 && H==240 && Length==28 && margin==5);
static_assert(sizeof(_Float16)==2 && sizeof(float)==4 && std::endian::native==std::endian::little);
constexpr const char* surfaceNames[]={"beam","shade"};
constexpr const char* eventNames[]={"fps24","fps48"};
int surface=0,eventID=0;
bool moving(){return true;}
void selectScene(int s,int e){
    require(s>=0 && s<2 && e>=0 && e<2,"invalid configuration");
    surface=s;eventID=e;kind=4;
}
using Colour=std::array<int,3>;
struct Point28{int x,y;};
int tick28(int t){return std::max(t,0)*(eventID?1:2);}
int camera28(int t){
    constexpr int view[]={0,0,0,3,6,9,12,15,17,18,18,18,18,18,17,15,13,11,9,7,5,3,2};
    return view[std::min(22,tick28(t))];
}
Point28 position28(int t,int k){
    int u=std::clamp(tick28(t)-1,0,21);
    if(k==0)return {71+8*u,88+std::min(u,21-u)};
    return {267-7*u,149-u/3};
}
int front28(int x,int y,int t){
    auto a=position28(t,0),b=position28(t,1);
    int u=x-a.x,v=y-a.y;
    if(std::abs(u)<=32 && std::abs(v)<=46 && std::abs(u)+std::abs(v)<=65
       && !(std::abs(u)<23 && std::abs(v)<=19 && (v+18)%18<3))return 0;
    u=x-b.x;v=y-b.y;
    if(std::abs(u)<=35 && std::abs(v)<=25)return 1;
    if(std::abs(u)<=34 && v>25 && v<=47 && (u+35)%8<3)return 1;
    return -1;
}
bool affected(int x,int y,int t){return front28(x,y,t)>=0;}
Colour wall28(int x,int y,int t){
    int g=36+(7*x+11*y+x*y%23)%17;
    Colour colour=x<154?Colour{12,14,18}:Colour{g,g+5,g+11};
    if(x>=154 && (x+y/3+7*((y/19)%2))%29==0)colour={235,244,252};
    int q=tick28(t);
    if((q>=6 && q<12)||(q>=14 && q<21)||(q>=24 && q<26)){
        int a=x-(q<12?99:223),b=y-(q<12?91:143);
        int gain=std::max(0,(q<12?84:(q<21?94:43))-(a*a+2*b*b)/83);
        for(int& v:colour)v=surface?(v*(128-gain)+64)/128:std::min(255,v+gain);
    }
    return colour;
}
void paintLab(Frame& c,Frame& m,Frame& z,unsigned index,bool event){
    int t=int(index),cam=camera28(t),shift=cam-camera28(t-1);
    require(t>=0 && t<int(Length),"frame range");
    for(int y=0;y<int(H);++y)for(int sx=0;sx<int(W);++sx){
        int x=(sx+cam)%int(W),k=event?front28(x,y,t):-1;
        Colour p=wall28(x,y,t);
        int dx=shift,dy=0;
        float depth=.875f;
        if(k>=0){
            auto current=position28(t,k),prev=position28(t-1,k);
            int stripe=((x-current.x+48)/7+(y-current.y+50)/11)%2;
            p=k?Colour{27,149,231}:Colour{244,36,72};
            if(stripe){p[0]+=7;p[1]+=13;p[2]+=17;}
            dx+=prev.x-current.x;dy=prev.y-current.y;
            depth=k?.5625f:.1875f;
        }
        _Float16 back[2]={static_cast<_Float16>(dx),static_cast<_Float16>(dy)};
        uint8_t rgba[4]={uint8_t(p[0]),uint8_t(p[1]),uint8_t(p[2]),255};
        std::memcpy(c.mapped+c.pitch*y+4*sx,rgba,4);
        std::memcpy(m.mapped+m.pitch*y+4*sx,back,4);
        std::memcpy(z.mapped+z.pitch*y+4*sx,&depth,4);
    }
}
// Only after the complete trial. Renderer history and network input bytes are untouched.
void align28(Played& view){
    for(int t=0;t<int(Length);++t)for(auto* row:{&view.shown[t],&view.rgb[t]}){
        require(row->size()==3*W*H,"RGB size");
        for(int y=0;y<int(H);y++){
            auto first=row->begin()+3*y*W,last=first+3*W;
            std::rotate(first,last-3*camera28(t),last);
        }
    }
}
void checkWall28(const Played& bare,int t){
    for(int y=0;y<int(H);y++)for(int x=0;x<int(W);x++){
        auto p=wall28(x,y,t);
        for(int k=0;k<3;k++)require(bare.shown[t][3*(y*W+x)+k]==p[k],"unpaired light or address");
    }
}
"""
SCENE += P.SCENE[P.SCENE.index("struct Pixel {"):]
SCENE = once(SCENE, "bool times[7]={};", "bool times[Length]={};")
SCENE = once(SCENE, 'for(int t=1;t<=6;t++)require(times[t],"missing start");',
             'require(times[eventID?2:1] && times[eventID?22:11],"incomplete path");')
SCENE = once(SCENE, 'prev=j; times[t]=true;',
             'prev=j; times[t]=true; for(int i=0;i<6;i++)require(x-camera28(t+i)>=margin,"wrap");')


def fixture():
    return once(L.fixture(), "W = 400, H = 224, Length = 20", "W = 432, H = 240, Length = 28")


def staged(tmp, rows, orchard, scene, manifest_pin):
    import phaseveilrun
    pin = P._sha(fixture().encode())
    if pin != scene["sha256"]["fixture"]:
        raise ValueError("fixture pin")
    adapted = dict(orchard, generated={**orchard["generated"], "fast217_fixture.inc": pin})
    return phaseveilrun.staged(tmp, rows, adapted, scene, manifest_pin)


HOST = once(L.HOST, "frames==160*count", "frames==224*count")
HOST = once(HOST, "return run(gpu,net,tap,argv[id+2],3,front,true);",
            "auto p=run(gpu,net,tap,argv[id+2],3,front,true); align28(p); return p;")
DUMP = once(L.DUMP, "savePair(out,mask,pair[0],pair[1]);",
            "align28(pair[0]);align28(pair[1]);savePair(out,mask,pair[0],pair[1]);")
DRY = once(L.DRY, "W=400,H=224,Length=20", "W=432,H=240,Length=28")


def harness(src=None, *, cpu=False):
    build = bind(P.harness, SCENE=SCENE, HOST=HOST, DUMP=DUMP, DRY=DRY)
    text = once(build(src, cpu=cpu), "ACHECK 6 paired", "ACHECK 4 paired")
    return once(text, 'require(bare.shown[t]==bare.shown[0],"control not stationary");', "checkWall28(bare,t);")


def _case(stream, case):
    xyz = coordinates(case)
    _, event = parts(case)
    masks = groups(case)
    if not all(np.any(v) for v in masks.values()):
        raise ValueError("empty group")
    x, y, t = xyz.T
    P._match(stream, np.array([len(xyz)], "<i4"), (case, "n"))
    P._match(stream, xyz, (case, "xyz"))
    signatures = {}
    for tag, present in (("event", True), ("control", False)):
        digest = sha256()
        for i in range(LENGTH):
            for j, plane in enumerate(planes(case, i, present)):
                digest.update(P._match(stream, plane, (case, tag, i, j)))
        signatures[tag] = digest.hexdigest()
    trace = sha256()
    screen = np.stack([screen_x(event, x, i) for i in range(LENGTH)])
    at = screen[t+np.arange(AGES)[:, None], np.arange(len(t))]
    if at.min() < MARGIN or at.max() >= W-MARGIN:
        raise ValueError("wrapped trace")
    for k in range(2):
        for u, sx in enumerate(at):
            data = np.column_stack((sx % 256, y, 64*k+2*(t+u)+sx//256)).astype(np.uint8)
            trace.update(P._match(stream, data, (case, k, u)))
    detail = {axis: {k: dict(n=len(a), sha256=P._sha(a)) for k, a in detail_pairs(case, axis).items()}
              for axis in ("x", "y")}
    if not all(v["n"] for parts_ in detail.values() for v in parts_.values()):
        raise ValueError("empty physical edge set")
    return dict(n=len(xyz), detail=detail, starts=np.bincount(t)[1:].tolist(),
                groups={k: int(v.sum()) for k, v in masks.items()}, address_sha256=P._sha(xyz),
                layers_sha256=P._sha(layers(event)), masks_sha256=P._sha(np.stack(list(masks.values()))),
                frames_sha256=signatures, sentinels_sha256=trace.hexdigest(),
                tracked_screen_x_sha256=P._sha(at.astype("<i4")))


def check():
    """Full CPU input-only comparison. Invoke only through the frozen-list runner."""
    check_input = bind(P.check, __file__=__file__, SCENE=SCENE, CASES=CASES, harness=harness,
                       _case=_case, W=W, H=H, LENGTH=LENGTH, AGES=AGES, MARGIN=MARGIN)
    doc = check_input()
    doc.update(fixture="harbor28", fps=[24, 48], quiet_start=330, address="world",
               controls="paired background with identical camera and lighting")
    doc["sha256"].update(fixture=P._sha(fixture().encode()), fast=L.FAST_PIN,
                         phaseveil=P._sha((D/"phaseveil.py").read_bytes()),
                         blind26=P._sha((D/"blind26.py").read_bytes()))
    return doc
