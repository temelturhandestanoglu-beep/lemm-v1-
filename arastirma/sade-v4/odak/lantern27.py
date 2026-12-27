"""Input-only fixture for four paired motion and lighting conditions. No renderer calls."""
import argparse
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import runpy
from types import SimpleNamespace

import numpy as np

D = Path(__file__).resolve().parent
RECORD = D/"evidence/lantern27_input.json"
FAST = D.parents[2]/"tests/fast217.cpp"
B = SimpleNamespace(**runpy.run_path(str(D/"blind26.py")))
P, bind, once = B.P, B.bind, B.once
W, H, LENGTH, MARGIN, AGES, TAGS = 400, 224, 20, 5, 6, P.TAGS
SURFACES, EVENTS = ("flare", "shadow"), ("fps30", "fps60")
CASES = tuple(f"{s}/{e}" for s in SURFACES for e in EVENTS)
Y, X = np.indices((H, W), dtype=np.int32)
# Centers of three rigid parts at 60 Hz. The second is a sliding jaw of the first.
PANEL = [(84,91),(84,91),(84,91),(95,92),(108,93),(120,95),(127,96),(127,96),
         (127,96),(134,97),(145,99),(157,101),(168,103),(176,104),(180,105)]
EXTEND = [0,0,0,2,5,10,15,15,15,13,9,6,4,2,0]
FAR = [(249,143),(249,143),(249,143),(241,142),(231,141),(222,139),(216,137),(216,137),
       (216,137),(211,136),(202,134),(188,132),(172,130),(160,129),(154,128)]
POS = np.array([(p, (p[0]+22, p[1]+35+h), f) for p,h,f in zip(PANEL,EXTEND,FAR,strict=True)], np.int32)
BASE = np.array(((220,84,58),(231,174,44),(38,157,211)), np.int32)
DEPTH = (.25, .1875, .5625)
FAST_PIN = "a60b0b87e79df7132ae9adab0c02b0b2b20a5b1da137cd151f7c02683b58444d"


def parts(case):
    if case not in CASES:
        raise ValueError(case)
    return case.split("/")


def tick(event, t):
    if event not in EVENTS or not 0 <= t < LENGTH:
        raise ValueError((event, t))
    return t*(2 if event == "fps30" else 1)


def position(event, t):
    return POS[min(14, tick(event,t))]


def coverage(event, t):
    (a,b), (c,d), (p,q) = position(event,t)
    u,v = X-a,Y-b
    panel = (abs(u)<=37) & (abs(v)<=36) & (abs(u)+abs(v)<=61)
    panel &= ~((u<=-10) & (abs(v-3)<=4))
    u,v = X-c,Y-d
    jaw = (abs(u)<=13) & (abs(v)<=25) & ((v<=13) | (abs(u)>=5))
    u,v = X-p,Y-q
    far = (u*u + 2*v*v <= 48**2) & ~((abs(u)<6) & (v<4))
    return panel.astype(np.uint8)+2*jaw.astype(np.uint8)+4*far.astype(np.uint8)


@lru_cache(maxsize=2)
def layers(event):
    result = np.stack([coverage(event,t) for t in range(LENGTH)])
    result.flags.writeable = False
    return result


def owner(bits):
    return np.select([bits & 2 != 0, bits & 1 != 0, bits & 4 != 0], [1,0,2], default=-1)


def regions():
    dark = X < 138
    line = ~dark & ((X + Y//4 + (Y//13)%3) % 23 == 0)
    return dark, line


def light(q):
    # Two short pulses, including the final stop. The quiet strip starts at x=330.
    if 6 <= q < 10:
        return np.maximum(0, 80-((X-103)**2+2*(Y-104)**2)//64)
    if 14 <= q < 16:
        return np.maximum(0, 80-((X-224)**2+2*(Y-139)**2)//64)
    return np.zeros_like(X)


def wall(surface, q):
    dark,line = regions()
    grain = (7*X+11*Y+X*Y%13)%9
    a = 9+grain+6*((X//6+Y//5)%2)
    b = 38+grain+10*((X//7+Y//8)%2)
    rgb = np.where(dark[...,None], np.stack((a,a+3,a+7),-1), np.stack((b+10,b+6,b),-1))
    rgb[line] = (126,153,162)
    level = light(q)[...,None]
    if surface == "flare":
        rgb += level*np.array((4,3,2),np.int32)//2
    elif surface == "shadow":
        rgb = (rgb*(112-level)+56)//112
    else:
        raise ValueError(surface)
    return np.minimum(rgb,255).astype(np.uint8)


def planes(case, t, event=True):
    s,e = parts(case)
    rgba = np.full((H,W,4),255,np.uint8)
    rgba[...,:3] = wall(s,tick(e,t))
    mv = np.zeros((H,W,2),"<f2")
    depth = np.full((H,W),.875,"<f4")
    if event:
        ids = owner(layers(e)[t])
        pos = position(e,t)
        delta = position(e,max(0,t-1))-pos
        for i, (cx,cy) in enumerate(pos):
            m = ids == i
            stripe = ((X[m]-cx+64)//9+(Y[m]-cy+64)//7)%2
            rgba[m,:3] = BASE[i]+stripe[:,None]*np.array([8,12,14])
            mv[m] = delta[i]
            depth[m] = DEPTH[i]
    return rgba,mv,depth


_coordinates = bind(P._coordinates, LENGTH=LENGTH, W=W, H=H, X=X, Y=Y, MARGIN=MARGIN, AGES=AGES)
blocks = bind(P.blocks, EVENTS=EVENTS, CASES=CASES, parts=parts, layers=layers, _coordinates=_coordinates)


def coordinates(case):
    return _coordinates(layers(parts(case)[1]))


def groups(case):
    _,e = parts(case)
    x,y,t = coordinates(case).T
    hist = layers(e)[:,y,x]
    prev = hist[t-1,np.arange(len(t))]
    obj = owner(prev)
    dark, line = (a[y,x] for a in regions())
    lit = np.stack([light(tick(e,i))[y,x] for i in range(LENGTH)])
    z = lit[t+np.arange(6)[:,None],np.arange(len(t))]
    first = z[0] > 0
    return dict(panel=obj==0, jaw=obj==1, far=obj==2, overlap=(prev & (prev-1)) != 0,
                even=t%2==0, odd=t%2==1, dark=dark, line=line, grain=~(dark|line),
                lit_start=first, light_change=(np.diff(z,axis=0)!=0).any(0), unlit=(z==0).all(0),
                early=t*(2 if e=="fps30" else 1)<=6)


SCENE = r"""
static_assert(W==400 && H==224 && Length==20 && margin==5);
static_assert(sizeof(_Float16)==2 && sizeof(float)==4 && std::endian::native==std::endian::little);
constexpr const char* surfaceNames[]={"flare","shadow"};
constexpr const char* eventNames[]={"fps30","fps60"};
int surface=0,eventID=0;
bool moving(){return true;}
void selectScene(int s,int e){
    require(s>=0 && s<2 && e>=0 && e<2,"invalid configuration");
    surface=s;eventID=e;kind=4;
}
using Colour=std::array<int,3>;
struct XY27{int x,y;};
int tick27(int t){return t*(eventID?1:2);}
XY27 pos27(int t,int k){
    constexpr XY27 a[]={{84,91},{84,91},{84,91},{95,92},{108,93},{120,95},{127,96},{127,96},
        {127,96},{134,97},{145,99},{157,101},{168,103},{176,104},{180,105}};
    constexpr int slide[]={0,0,0,2,5,10,15,15,15,13,9,6,4,2,0};
    constexpr XY27 b[]={{249,143},{249,143},{249,143},{241,142},{231,141},{222,139},{216,137},{216,137},
        {216,137},{211,136},{202,134},{188,132},{172,130},{160,129},{154,128}};
    int j=std::clamp(tick27(t),0,14);
    if(k==1)return {a[j].x+22,a[j].y+35+slide[j]};
    return k==0?a[j]:b[j];
}
int front27(int x,int y,int t){
    auto a=pos27(t,0),b=pos27(t,1),c=pos27(t,2);
    int u=x-b.x,v=y-b.y;
    if(std::abs(u)<=13 && std::abs(v)<=25 && (v<=13 || std::abs(u)>=5))return 1;
    u=x-a.x;v=y-a.y;
    if(std::abs(u)<=37 && std::abs(v)<=36 && std::abs(u)+std::abs(v)<=61
       && !(u<=-10 && std::abs(v-3)<=4))return 0;
    u=x-c.x;v=y-c.y;
    return u*u+2*v*v<=48*48 && !(std::abs(u)<6 && v<4)?2:-1;
}
bool affected(int x,int y,int t){return front27(x,y,t)>=0;}
Colour wall27(int x,int y,int t){
    int g=(7*x+11*y+x*y%13)%9;
    int a=9+g+6*((x/6+y/5)%2), b=38+g+10*((x/7+y/8)%2);
    Colour p=x<138?Colour{a,a+3,a+7}:Colour{b+10,b+6,b};
    if(x>=138 && (x+y/4+(y/13)%3)%23==0)p={126,153,162};
    int q=tick27(t);
    if((6<=q && q<10) || (14<=q && q<16)){
        int u=x-(q<10?103:224),v=y-(q<10?104:139);
        int l=std::max(0,80-(u*u+2*v*v)/64);
        for(int k=0;k<3;k++)
            p[k]=surface?(p[k]*(112-l)+56)/112:std::min(255,p[k]+l*(4-k)/2);
    }
    return p;
}
Colour part27(int x,int y,int t,int k){
    constexpr Colour base[]={{220,84,58},{231,174,44},{38,157,211}};
    auto a=pos27(t,k); auto p=base[k];
    if(((x-a.x+64)/9+(y-a.y+64)/7)%2){p[0]+=8;p[1]+=12;p[2]+=14;}
    return p;
}
void paintLab(Frame& c,Frame& m,Frame& z,unsigned index,bool event){
    int t=int(index);
    require(t>=0 && t<int(Length),"frame range");
    constexpr float depths[]={.25f,.1875f,.5625f};
    for(int y=0;y<int(H);y++)for(int x=0;x<int(W);x++){
        int k=event?front27(x,y,t):-1;
        Colour p=k<0?wall27(x,y,t):part27(x,y,t,k);
        float depth=k<0?.875f:depths[k];
        _Float16 back[2]={0,0};
        if(k>=0){
            auto now=pos27(t,k),prev=pos27(t-1,k);
            back[0]=static_cast<_Float16>(prev.x-now.x);
            back[1]=static_cast<_Float16>(prev.y-now.y);
        }
        uint8_t rgba[4]={uint8_t(p[0]),uint8_t(p[1]),uint8_t(p[2]),255};
        std::memcpy(c.mapped+c.pitch*y+4*x,rgba,4);
        std::memcpy(m.mapped+m.pitch*y+4*x,back,4);
        std::memcpy(z.mapped+z.pitch*y+4*x,&depth,4);
    }
}
void checkWall27(const Played& bare,int t){
    for(int y=0;y<int(H);y++)for(int x=0;x<int(W);x++){
        auto p=wall27(x,y,t);
        for(int k=0;k<3;k++)require(bare.shown[t][3*(y*W+x)+k]==p[k],"unpaired light");
    }
}
"""
SCENE += P.SCENE[P.SCENE.index("struct Pixel {"):]
SCENE = once(SCENE,"bool times[7]={};","bool times[Length]={};")
SCENE = once(SCENE,'for(int t=1;t<=6;t++)require(times[t],"missing start");',
             'require(times[eventID?3:2] && times[eventID?14:7],"missing motion interval");')


def fixture():
    """Only the frame helpers from the existing host. The original test runner is unused."""
    if P._sha(FAST.read_bytes()) != FAST_PIN:
        raise ValueError("unexpected Fast217 source")
    src = FAST.read_text().split("// Odd period so both alternating slots",1)
    if len(src) != 2:
        raise ValueError("helper boundary")
    return once(src[0],"W = 128, H = 72, Length = 12", "W = 400, H = 224, Length = 20")+"}\n"


def staged(tmp, rows, orchard, scene, manifest_pin):
    """Use with phaseveilrun.staged after writing fixture() in the new scratch directory."""
    phaseveilrun = SimpleNamespace(**runpy.run_path(str(D/"phaseveilrun.py")))
    pin = P._sha(fixture().encode())
    if pin != scene["sha256"]["fixture"]:
        raise ValueError("fixture pin")
    adapted = dict(orchard, generated={**orchard["generated"], "fast217_fixture.inc": pin})
    return phaseveilrun.staged(tmp, rows, adapted, scene, manifest_pin)


def grid(text):
    return once(text,"for(int s=0;s<3;s++)for(int e=0;e<2;e++)",
                "for(int s=0;s<2;s++)for(int e=0;e<2;e++)")


HOST = once(once(grid(P.HOST), "frames==144*count", "frames==160*count"),
            "6 scenes 0 locked", "4 scenes 0 locked")
DUMP = once(grid(P.DUMP),"24*k+2*t+x/256","64*k+2*t+x/256")
DRY = once(P.DRY,"W=384,H=216,Length=12", "W=400,H=224,Length=20")


def harness(src=None, *, cpu=False):
    build = bind(P.harness, SCENE=SCENE, HOST=HOST, DUMP=DUMP, DRY=DRY)
    text = once(build(src, cpu=cpu), "ACHECK 6 paired", "ACHECK 4 paired")
    # The paired wall now has illumination, but each frame must equal the prescribed clean input.
    return once(text, 'require(bare.shown[t]==bare.shown[0],"control not stationary");', "checkWall27(bare,t);")


def detail_pairs(case, axis):
    """Same-reveal adjacent center indices, split using only the physical wall labels."""
    if axis not in ("x", "y"):
        raise ValueError(axis)
    x,y,t = coordinates(case).T
    grid = np.full((H,W), -1, "<i4")
    grid[y,x] = np.arange(len(t))
    other = grid[y+int(axis=="y"), x+int(axis=="x")]
    i = np.flatnonzero((other >= 0) & (t == t[other]))
    j = other[i]
    pairs = np.column_stack((i,j)).astype("<i4")
    masks = groups(case)
    return dict(all=pairs, dark=pairs[masks["dark"][i] & masks["dark"][j]],
                line=pairs[masks["line"][i] ^ masks["line"][j]])


def _case(f, case):
    xyz = coordinates(case)
    x,y,t = xyz.T
    _,e = parts(case)
    masks = groups(case)
    P._match(f,np.array([len(xyz)],"<i4"),(case,"n"))
    P._match(f,xyz,(case,"xyz"))
    signatures = {}
    for label, event in (("event",True),("control",False)):
        digest = sha256()
        for frame in range(LENGTH):
            for k, plane in enumerate(planes(case,frame,event)):
                digest.update(P._match(f,plane,(case,label,frame,k)))
        signatures[label] = digest.hexdigest()
    trace = sha256()
    for k in range(2):
        for age in range(AGES):
            data = np.column_stack((x%256,y,64*k+2*(t+age)+x//256)).astype(np.uint8)
            trace.update(P._match(f,data,(case,"trace order",k,age)))
    detail = {axis:{k:dict(n=len(v),sha256=P._sha(v)) for k,v in detail_pairs(case,axis).items()}
              for axis in ("x", "y")}
    return dict(n=len(xyz), detail=detail, starts=np.bincount(t)[1:].tolist(), groups={k:int(v.sum()) for k,v in masks.items()},
                address_sha256=P._sha(xyz), layers_sha256=P._sha(layers(e)),
                masks_sha256=P._sha(np.stack(list(masks.values()))), frames_sha256=signatures,
                sentinels_sha256=trace.hexdigest())


def check():
    check_input = bind(P.check, __file__=__file__, SCENE=SCENE, CASES=CASES, harness=harness,
                       _case=_case, W=W, H=H, LENGTH=LENGTH, AGES=AGES, MARGIN=MARGIN)
    result = check_input()
    result.update(fixture="lantern27", fps=[30,60], quiet_start=330,
                  controls="paired background with identical lighting, no foreground")
    result["sha256"].update(fixture=P._sha(fixture().encode()), fast=FAST_PIN,
                            phaseveil=P._sha((D/"phaseveil.py").read_bytes()),
                            blind26=P._sha((D/"blind26.py").read_bytes()))
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--record", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--emit", type=Path, help="new scratch directory for the two generated C++ files")
    args = p.parse_args()
    if args.emit:
        folder = args.emit.resolve()
        if folder.is_relative_to(D.parents[2]):
            raise ValueError("use scratch outside checkout")
        hashes = json.loads(RECORD.read_bytes())["sha256"]
        text, inc = harness(), fixture()
        if hashes["host"] != P._sha(text.encode()) or hashes["fixture"] != P._sha(inc.encode()):
            raise ValueError("input pin mismatch")
        folder.mkdir(parents=True, exist_ok=False)
        (folder/"surface.cpp").write_text(text)
        (folder/"fast217_fixture.inc").write_text(inc)
        return
    result = check()
    if args.record:
        with RECORD.open("x") as f:
            json.dump(result,f,indent=2)
            f.write("\n")
    elif result != json.loads(RECORD.read_bytes()):
        raise ValueError("scene pin mismatch")
    print(result["fixture"], result["centers"], result["frames_per_method"], P._sha(RECORD.read_bytes()))


if __name__ == "__main__":
    main()
