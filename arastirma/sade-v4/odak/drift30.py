"""Drift 30 giriş üreticisi. Komut satırı yalnız ön kayıt verir, sahne yürütmez."""
from functools import lru_cache
from hashlib import sha256
import argparse
import json

import numpy as np
import harbor28 as H28

D, L, P, bind, once = H28.D, H28.L, H28.P, H28.bind, H28.once
W, H, LENGTH, AGES, MARGIN, TAGS = 448, 256, 24, 6, 5, P.TAGS
SURFACES, EVENTS = ("exact", "spill", "missing"), ("early", "late")
CASES = tuple(s+"/"+e for s in SURFACES for e in EVENTS)
TWINS = {s: tuple(("exact/"+e, s+"/"+e) for e in EVENTS) for s in SURFACES[1:]}
LAST_MOVING = {"early": 8, "late": 14}
QUIET = (LENGTH-1)*(H-2*MARGIN)*(W-MARGIN-330)*3
PLAN = D/"evidence/drift30_plan.json"
Y, X = np.indices((H, W), dtype=np.int32)


def parts(case):
    if case not in CASES:
        raise ValueError(case)
    return case.split("/")


def camera(event, t):
    if event not in EVENTS or not 0 <= t < LENGTH:
        raise ValueError((event, t))
    return 3*min(t, LAST_MOVING[event])


def screen_x(event, x, t):
    return (x-camera(event, t)) % W


def positions(t):
    q = min(18, max(t, 0))
    return np.array(((88+10*q, 79+2*q), (275-9*q, 177-2*q)), np.int32)


def coverage(t):
    (a, b), (c, d) = positions(t)
    u, v, i, j = X-a, Y-b, X-c, Y-d
    # A ring with a diamond-shaped opening and a slanted bar with a central notch.
    front = (abs(u) <= 31) & (abs(v) <= 43) & (abs(u)+abs(v) <= 60)
    front &= (2*abs(u)+abs(v) >= 23)
    rear = (abs(i) <= 38) & (abs(j) <= 30) & (abs(2*i+j) <= 74)
    rear &= (j < 0) | (abs(i) >= 9)
    return front.astype(np.uint8)+2*rear.astype(np.uint8)


@lru_cache(maxsize=2)
def layers(event):
    if event not in EVENTS:
        raise ValueError(event)
    z = np.stack([coverage(t) for t in range(LENGTH)])
    z.flags.writeable = False
    return z


def edge(previous, current):
    """Just uncovered background with visible near-layer support 1..6 pixels to the right."""
    front = (current & 1) != 0
    right = np.zeros_like(front)
    for dx in range(1, 7):
        right[:, :-dx] |= front[:, dx:]
    return ((previous & 1) != 0) & (current == 0) & right


def support(event, t):
    moving = camera(event, t) != camera(event, max(0, t-1))
    if not moving:
        return np.zeros((H, W), bool)
    z = layers(event)
    return edge(z[t-1], z[t])


def regions():
    dark = Y < 102
    line = ~dark & ((X+2*Y+3*(Y//13)) % 23 == 0)
    return dark, line


def wall():
    dark, line = regions()
    g = 21+(3*X+7*Y+(X//7)*(Y//5)) % 28
    rgb = np.stack((g+11, g, g+17), -1)
    rgb[dark] = (10, 16, 23)
    rgb[line] = (252, 203, 164)
    return rgb.astype(np.uint8)


def vectors(mode, current, delta, shift, mask):
    """Backward displacement. Only the guide changes, never the layer or its colour."""
    if mode not in SURFACES or np.any(mask & (current != 0)):
        raise ValueError("invalid guide area")
    mv = np.zeros((*current.shape, 2), "<f2")
    mv[..., 0] = shift
    mv[(current & 1) != 0] = delta[0]+[shift, 0]
    mv[current == 2] = delta[1]+[shift, 0]
    if mode != "exact":
        mv[mask] = delta[0]+[shift, 0] if mode == "spill" else (0, 0)
    return mv


def planes(case, t, event=True):
    mode, path = parts(case)
    past = max(0, t-1)
    view = camera(path, t)
    shift = view-camera(path, past)
    rgba = np.full((H, W, 4), 255, np.uint8)
    rgba[..., :3] = wall()
    depth = np.full((H, W), .875, "<f4")
    pos = positions(t)
    bits = layers(path)[t] if event else np.zeros((H, W), np.uint8)
    edit = support(path, t) if event else np.zeros((H, W), bool)
    mv = vectors(mode, bits, positions(past)-pos, shift, edit)
    for k, mask in enumerate(((bits & 1) != 0, bits == 2)):
        u, v = X[mask]-pos[k, 0], Y[mask]-pos[k, 1]
        stripe = ((u+48)//5+(v+48)//6) % 2
        rgb = (223, 68, 34) if k == 0 else (28, 162, 194)
        rgba[mask, :3] = rgb+stripe[:, None]*np.array((14, 12, 22))
        depth[mask] = .25 if k == 0 else .5625
    return tuple(np.roll(a, -view, axis=1) for a in (rgba, mv, depth))


_coordinates = bind(P._coordinates, LENGTH=LENGTH, W=W, H=H, X=X, Y=Y, MARGIN=MARGIN, AGES=AGES)
blocks = bind(P.blocks, EVENTS=EVENTS, CASES=CASES, parts=parts, layers=layers, _coordinates=_coordinates)


def coordinates(case):
    return _coordinates(layers(parts(case)[1]))


def groups(case):
    # All selectors are identical for the three guide modes of a camera path.
    _, path = parts(case)
    x, y, t = coordinates(case).T
    last = LAST_MOVING[path]
    prior = layers(path)[t-1, y, x]
    dark, line = (v[y, x] for v in regions())
    exposed = np.zeros(len(t), bool)
    for i in range(1, last+1):
        hit = t == i
        exposed[hit] = support(path, i)[y[hit], x[hit]]
    return dict(front=(prior & 1) != 0, rear=prior == 2, even=t % 2 == 0, odd=t % 2 == 1,
                dark=dark, line=line, grain=~(dark|line), during=t+AGES-1 <= last,
                straddle=(t <= last) & (t+AGES-1 > last), at_stop=t == last+1, after=t > last+1,
                would_edit=exposed, moving_unedited=(t <= last) & ~exposed)


detail_pairs = bind(L.detail_pairs, H=H, W=W, coordinates=coordinates, groups=groups)


SCENE = r"""
static_assert(W==448 && H==256 && Length==24 && margin==5);
static_assert(sizeof(_Float16)==2 && sizeof(float)==4 && std::endian::native==std::endian::little);
constexpr const char* surfaceNames[]={"exact","spill","missing"};
constexpr const char* eventNames[]={"early","late"};
int surface=0,eventID=0;
bool moving(){return true;}
void selectScene(int s,int e){
    require(s>=0 && s<3 && e>=0 && e<2,"invalid configuration");
    surface=s;eventID=e;kind=4;
}
using Colour=std::array<int,3>;
struct Point30{int x,y;};
int camera30(int t){return 3*std::clamp(t,0,eventID?14:8);}
Point30 position30(int t,int k){
    int q=std::clamp(t,0,18);
    return k?Point30{275-9*q,177-2*q}:Point30{88+10*q,79+2*q};
}
int front30(int x,int y,int t){
    auto a=position30(t,0),b=position30(t,1);
    int u=std::abs(x-a.x),v=std::abs(y-a.y);
    if(u<=31 && v<=43 && u+v<=60 && 2*u+v>=23)return 0;
    int i=x-b.x,j=y-b.y;
    if(std::abs(i)<=38 && std::abs(j)<=30 && std::abs(2*i+j)<=74
       && (j<0 || std::abs(i)>=9))return 1;
    return -1;
}
bool affected(int x,int y,int t){return front30(x,y,t)>=0;}
bool spill30(int x,int y,int t){
    if(camera30(t)==camera30(t-1) || front30(x,y,t-1)!=0 || affected(x,y,t))return false;
    for(int dx=1;dx<=6 && x+dx<int(W);dx++)if(front30(x+dx,y,t)==0)return true;
    return false;
}
Colour wall30(int x,int y){
    if(y<102)return {10,16,23};
    if((x+2*y+3*(y/13))%23==0)return {252,203,164};
    int g=21+(3*x+7*y+(x/7)*(y/5))%28;
    return {g+11,g,g+17};
}
void paintLab(Frame& c,Frame& m,Frame& z,unsigned index,bool event){
    const int t=int(index),cam=camera30(t),shift=cam-camera30(t-1);
    require(t>=0 && t<int(Length),"frame range");
    for(int y=0;y<int(H);++y)for(int sx=0;sx<int(W);++sx){
        int x=(sx+cam)%int(W),k=event?front30(x,y,t):-1;
        Colour p=wall30(x,y);
        int dx=shift,dy=0;
        float depth=.875f;
        if(k>=0){
            auto now=position30(t,k),old=position30(t-1,k);
            p=k?Colour{28,162,194}:Colour{223,68,34};
            if(((x-now.x+48)/5+(y-now.y+48)/6)%2){p[0]+=14;p[1]+=12;p[2]+=22;}
            dx+=old.x-now.x;dy=old.y-now.y;
            depth=k?.5625f:.25f;
        }else if(event && surface && spill30(x,y,t)){
            if(surface==1){
                auto now=position30(t,0),old=position30(t-1,0);
                dx+=old.x-now.x;dy=old.y-now.y;
                require(dx<0 && shift>0,"expected counter-motion");
            }else dx=dy=0;
        }
        _Float16 back[2]={static_cast<_Float16>(dx),static_cast<_Float16>(dy)};
        uint8_t rgba[4]={uint8_t(p[0]),uint8_t(p[1]),uint8_t(p[2]),255};
        std::memcpy(c.mapped+c.pitch*y+4*sx,rgba,4);
        std::memcpy(m.mapped+m.pitch*y+4*sx,back,4);
        std::memcpy(z.mapped+z.pitch*y+4*sx,&depth,4);
    }
}
void align30(Played& view){
    for(int t=0;t<int(Length);++t)for(auto* row:{&view.shown[t],&view.rgb[t]}){
        require(row->size()==3*W*H,"RGB size");
        for(int y=0;y<int(H);y++){
            auto first=row->begin()+3*y*W,last=first+3*W;
            std::rotate(first,last-3*camera30(t),last);
        }
    }
}
void checkWall30(const Played& bare,int t){
    for(int y=0;y<int(H);y++)for(int x=0;x<int(W);x++){
        auto rgb=wall30(x,y);
        for(int k=0;k<3;k++)require(bare.shown[t][3*(y*W+x)+k]==rgb[k],"wrong world address");
    }
}
"""
SCENE += P.SCENE[P.SCENE.index("struct Pixel {"):]
SCENE = once(SCENE, "bool times[7]={};", "bool times[Length]={};")
SCENE = once(SCENE, "for(int t=1;t<=6;t++)require(times[t]", "for(int t=1;t<=18;t++)require(times[t]")
SCENE = once(SCENE, "prev=j; times[t]=true;",
             'prev=j; times[t]=true;for(int i=0;i<6;i++)require(x-camera30(t+i)>=margin,"wrap");')


def fixture():
    return once(H28.fixture(), "W = 432, H = 240, Length = 28", "W = 448, H = 256, Length = 24")


staged = bind(H28.staged, fixture=fixture)
HOST = once(P.HOST, "frames==144*count", "frames==288*count")
HOST = once(HOST, "return run(gpu,net,tap,argv[id+2],3,front,true);",
            "auto p=run(gpu,net,tap,argv[id+2],3,front,true); align30(p); return p;")
DUMP = once(P.DUMP, "24*k+2*t+x/256", "64*k+2*t+x/256")
DUMP = once(DUMP, "savePair(out,mask,pair[0],pair[1]);",
            "align30(pair[0]);align30(pair[1]);savePair(out,mask,pair[0],pair[1]);")
DRY = once(P.DRY, "W=384,H=216,Length=12", "W=448,H=256,Length=24")


def harness(src=None, *, cpu=False):
    build = bind(P.harness, SCENE=SCENE, HOST=HOST, DUMP=DUMP, DRY=DRY)
    return once(build(src, cpu=cpu), 'require(bare.shown[t]==bare.shown[0],"control not stationary");',
                'require(bare.shown[t]==bare.shown[0],"control not stationary");checkWall30(bare,t);')


def _case(stream, case):
    """Bind Harbor's byte-by-byte input, world-address and trace-sentinel comparison."""
    mode, path = parts(case)
    hashes = {k: [sha256(), sha256()] for k in ("event", "control")}
    changed = []

    def audit(name, t, event):
        c, m, z = planes(name, t, event)
        if event:
            allowed = np.roll(support(path, t), -camera(path, t), axis=1)
            changed.append(int(allowed.sum()))
            if mode != "exact":
                ref_c, ref_m, ref_z = planes("exact/"+path, t)
                mask = np.any(m != ref_m, axis=2)
                if not (np.array_equal(c, ref_c) and np.array_equal(z, ref_z) and np.array_equal(mask, allowed)
                        and np.all(ref_m[mask] == [3, 0])
                        and np.all(m[mask] == ([-7, -2] if mode == "spill" else [0, 0]))):
                    raise ValueError(("unexpected guide difference", name, t))
        elif not (np.all(z == .875) and np.all(m == [camera(path, t)-camera(path, max(0, t-1)), 0])):
            raise ValueError(("control guide", name, t))
        rgbz, motion = hashes["event" if event else "control"]
        rgbz.update(c.tobytes())
        rgbz.update(z.tobytes())
        motion.update(m.tobytes())
        return c, m, z

    verify = bind(H28._case, W=W, H=H, LENGTH=LENGTH, parts=parts, coordinates=coordinates,
                  groups=groups, layers=layers, planes=audit, screen_x=screen_x, detail_pairs=detail_pairs)
    row = verify(stream, case)
    if not all(bool(n) == (0 < t <= LAST_MOVING[path]) for t, n in enumerate(changed)):
        raise ValueError(("inactive or late perturbation", case))
    row["guide_support"] = changed
    row["plane_sha256"] = {k: dict(rgb_depth=a.hexdigest(), motion=b.hexdigest()) for k, (a, b) in hashes.items()}
    return row


def check_twins(rows):
    if tuple(rows) != CASES:
        raise ValueError("case order")
    for path in EVENTS:
        cases = [rows[s+"/"+path] for s in SURFACES]
        for key in ("n", "starts", "groups", "detail", "address_sha256", "layers_sha256", "masks_sha256",
                    "tracked_screen_x_sha256", "sentinels_sha256", "guide_support"):
            if any(r[key] != cases[0][key] for r in cases):
                raise ValueError(("unpaired inputs", path, key))
        if (len({r["frames_sha256"]["control"] for r in cases}) != 1
                or len({r["plane_sha256"]["event"]["rgb_depth"] for r in cases}) != 1
                or len({r["plane_sha256"]["event"]["motion"] for r in cases}) != 3
                or len({r["frames_sha256"]["event"] for r in cases}) != 3):
            raise ValueError(("guide twins", path))
    a, b = (rows["exact/"+path] for path in EVENTS)
    if a["address_sha256"] != b["address_sha256"] or a["tracked_screen_x_sha256"] == b["tracked_screen_x_sha256"]:
        raise ValueError("camera paths")


def check():
    """Input-only comparison for a future, separately frozen runner. Not a CLI option."""
    build = bind(P.check, __file__=__file__, SCENE=SCENE, CASES=CASES, harness=harness,
                 _case=_case, W=W, H=H, LENGTH=LENGTH, AGES=AGES, MARGIN=MARGIN)
    spec = build()
    check_twins(spec["cases"])
    spec.update(fixture="drift30", quiet_start=330, address="world", last_moving=LAST_MOVING,
                controls="unoccluded wall with exact camera motion")
    spec["sha256"].update(fixture=P._sha(fixture().encode()), fast=L.FAST_PIN,
                          phaseveil=P._sha((D/"phaseveil.py").read_bytes()),
                          blind26=P._sha((D/"blind26.py").read_bytes()),
                          harbor28=P._sha((D/"harbor28.py").read_bytes()))
    return spec


def plan():
    """Only code and recipe identities. No scene, model, network, trace or score operations."""
    files = ("drift30.py", "test_drift30.py", "DRIFT30.md", "harbor28.py", "lantern27.py",
             "blind26.py", "phaseveil.py", "phaseveilrun.py", "phaseveilscore.py", "../isik/after.cpp",
             "../denge/reversal.inc", "../../../tests/fast217.cpp", "../../../tests/reno_gpu216_vk.cpp")
    return dict(fixture="drift30", size=[W, H], frames=LENGTH, ages=AGES, margin=MARGIN, strength=3.,
                cases=list(CASES), twins={k: [list(pair) for pair in pairs] for k, pairs in TWINS.items()},
                last_moving=LAST_MOVING, quiet=QUIET, quiet_start=330, address="world", frames_per_method=288,
                append=1, sources={f: P._sha((D/f).read_bytes()) for f in files},
                host=P._sha(harness().encode()), cpu=P._sha(harness(cpu=True).encode()),
                scene=P._sha(SCENE.encode()), fixture_include=P._sha(fixture().encode()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check-plan", action="store_true")
    a = p.parse_args()
    data = (json.dumps(plan(), indent=2, allow_nan=False)+"\n").encode()
    if a.check_plan:
        if PLAN.read_bytes() != data:
            raise ValueError("plan mismatch")
        print(sha256(data).hexdigest())
    else:
        print(data.decode(), end="")
