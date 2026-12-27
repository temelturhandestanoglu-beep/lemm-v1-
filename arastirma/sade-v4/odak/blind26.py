"""Blinded 3.00 fixture. Integer supersampling, RGB and motion twins, no model inputs."""
from functools import lru_cache
from hashlib import sha256
import argparse
import json
from pathlib import Path
import runpy
from types import FunctionType, SimpleNamespace
import numpy as np

D = Path(__file__).resolve().parent
RECORD = D/"evidence/blind26_scene.json"
P = SimpleNamespace(**runpy.run_path(str(D/"phaseveil.py")))
W, H, LENGTH, AGES, MARGIN, TAGS = P.W, P.H, P.LENGTH, P.AGES, P.MARGIN, P.TAGS
SURFACES = ("warm_near", "cool_near")
EVENTS = ("clear", "offset", "jitter", "jitter_offset")
CASES = tuple(f"{s}/{e}" for s in SURFACES for e in EVENTS)
Y, X = np.indices((H, W), dtype=np.int32)
SHIFT = (7, 5)
PALETTE = np.array([[231, 147, 98], [36, 198, 167]], np.int32)
# Coordinates in quarter pixels. Fringes face each other.
POS = np.array([[(540, 496), (748, 358)], [(575, 427), (715, 418)],
                [(601, 355), (708, 490)], [(586, 288), (762, 555)],
                [(539, 238), (815, 606)], [(471, 197), (901, 641)],
                [(421, 171), (942, 666)]], np.int32)


def parts(case):
    if case not in CASES:
        raise ValueError(case)
    return case.split("/")


def offset(event):
    return SHIFT if EVENTS.index(event) & 1 else (0, 0)


def wall():
    # A flat dark zone, then a chirped strand pattern, then an isoluminant weave.
    wire = (12*X+7*Y+(Y*Y)//24) % (24+5*(np.maximum(0, X-118)//22)) < 7
    warm = ((X//3+(2*Y+X % 5)//5) % 2 == 0)
    tags = np.where(X < 118, 0, np.where(X < 205, 1+wire, 3+warm))
    colors = np.array([[13, 18, 21], [19, 16, 23], [98, 97, 108], [14, 33, 88], [62, 26, 16]], np.uint8)
    return colors[tags], tags


def _brush(u, v):
    body = (u*u+4*v*v <= 560**2) & (v <= 60+u*u//3000)
    strand = ((abs(u) <= 476) & (28 <= v) & (v <= 286+((u+512)//57 % 3)*32)
              & ((3*u+v+2048) % 73 < 17))
    return body | strand


@lru_cache(maxsize=1)
def canonical():
    # Bits 0..4: near samples. 5..9: visible far samples. Bit 10: at least one hidden far sample.
    result = []
    for ((ax, ay), (bx, by)) in POS:
        near = np.zeros((H, W), np.uint16)
        far = np.zeros_like(near)
        overlap = np.zeros_like(near, bool)
        for i in (-3, -1, 1, 3):
            x = 8*X+i
            for j in (-3, -1, 1, 3):
                y = 8*Y+j
                a = _brush(x-2*ax, y-2*ay)
                b = _brush(2*bx-x, 2*by-y)
                near += a
                far += b & ~a
                overlap |= a & b
        result.append(near+(far << 5)+1024*overlap.astype(np.uint16))
    bits = np.stack(result+[result[-1]]*5).astype("<u2")
    bits.flags.writeable = False
    return bits


@lru_cache(maxsize=4)
def layers(event):
    x, y = offset(event)
    result = np.roll(canonical(), (y, x), axis=(1, 2))
    result.flags.writeable = False
    return result


def coordinates(case):
    return P._coordinates(layers(parts(case)[1]))


def corruption(x, y, t):
    live = (t >= 1) & (t <= 6)
    wrong = live & ((x//11+2*(y//5)+t) % 6 == 0)
    biased = live & ~wrong & ((x//5+2*(y//7)+3*t) % 5 < 2)
    return wrong, biased


def groups(case):
    _, event = parts(case)
    x, y, t = coordinates(case).T
    dx, dy = offset(event)
    prior = layers(event)[t-1, y, x]
    a, b = prior & 31, (prior >> 5) & 31
    code = wall()[1][y-dy, x-dx]
    wrong, biased = corruption(x-dx, y-dy, t-1)
    return dict(near=a >= b, far=a < b, mixed=(a > 0) & (b > 0), occluded=(prior & 1024) != 0,
                thin=a+b <= 4, partial=(a+b > 4) & (a+b < 16), solid=a+b == 16,
                flat=code == 0, gaps=code == 1, wire=code == 2, blue=code == 3, red=code == 4,
                would_swap=wrong, would_bias=biased, even=t % 2 == 0, odd=t % 2 == 1,
                group_change=((x-dx)//16 != (x-dx+7)//16) | ((y-dy)//16 != (y-dy+5)//16))


def planes(case, t, event=True):
    """RGBA8, reverse motion in RG16F and depth R32F before upload."""
    s, path = parts(case)
    if not 0 <= t < LENGTH:
        raise ValueError(t)
    dx, dy = offset(path)
    tile = np.roll(wall()[0], (dy, dx), axis=(0, 1))
    rgba = np.full((H, W, 4), 255, np.uint8)
    rgba[:, :, :3] = tile
    mv = np.zeros((H, W, 2), "<f2")
    z = np.full((H, W), .8125, "<f4")
    if event:
        bits = layers(path)[t]
        y, x = np.nonzero(bits)
        n, f = (bits[y, x] & 31).astype(np.int32), ((bits[y, x] >> 5) & 31).astype(np.int32)
        colors = PALETTE[::1 if s == SURFACES[0] else -1]
        count = np.column_stack((n, f))
        rgb = count @ colors+(16-n-f)[:, None]*tile[y, x]
        rgba[y, x, :3] = (rgb+8)//16
        which = (n < f).astype(np.int32)
        z[y, x] = np.where(which == 0, .25, .5625)
        delta = POS[min(max(0, t-1), 6)]-POS[min(t, 6)]
        vectors = delta[which].copy()
        if path.startswith("jitter"):
            wrong, biased = corruption(x-dx, y-dy, t)
            vectors[wrong] = delta[1-which[wrong]]
            vectors[biased] += np.array([3, -2]) if t % 2 else np.array([-3, 2])
        mv[y, x] = vectors*.25
    return rgba, mv, z


SCENE = r"""
static_assert(W==384 && H==216 && Length==12 && margin==5);
static_assert(sizeof(_Float16)==2 && sizeof(float)==4 && std::endian::native==std::endian::little);
constexpr const char* surfaceNames[]={"warm_near","cool_near"};
constexpr const char* eventNames[]={"clear","offset","jitter","jitter_offset"};
int surface=0,eventID=0;
bool moving(){return true;}
void selectScene(int s,int e){
    require(0<=s && s<2 && 0<=e && e<4,"invalid configuration");
    surface=s;eventID=e;kind=4;
}
using Colour=std::array<int,3>;
struct Quarter26 {int x,y;};
Quarter26 pos26(int t,int k){
    constexpr Quarter26 a[]={{540,496},{575,427},{601,355},{586,288},{539,238},{471,197},{421,171}};
    constexpr Quarter26 b[]={{748,358},{715,418},{708,490},{762,555},{815,606},{901,641},{942,666}};
    t=std::clamp(t,0,6);
    return k?b[t]:a[t];
}
int localX(int x){return (x+384-7*(eventID&1))%384;}
int localY(int y){return (y+216-5*(eventID&1))%216;}
bool bristle(int x,int y){
    if(std::abs(x)>560 || std::abs(y)>350)return false;
    if(x*x+4*y*y<=560*560 && y<=60+x*x/3000)return true;
    return std::abs(x)<=476 && 28<=y && y<=286+32*((x+512)/57%3) && (3*x+y+2048)%73<17;
}
int masks26(int x,int y,int t){
    static const auto grid=[](){
        std::vector<uint16_t> bits(7*H*W);
        for(int frame=0;frame<7;frame++){
            auto a=pos26(frame,0),b=pos26(frame,1);
            for(int row=0;row<int(H);row++)for(int col=0;col<int(W);col++){
                int nearN=0,farN=0,shared=0;
                for(int yy=-3;yy<=3;yy+=2)for(int xx=-3;xx<=3;xx+=2){
                    int u=8*col+xx,v=8*row+yy;
                    bool front=bristle(u-2*a.x,v-2*a.y);
                    bool back=bristle(2*b.x-u,2*b.y-v);
                    nearN+=front;farN+=back&&!front;shared|=front&&back;
                }
                bits[(frame*H+row)*W+col]=uint16_t(nearN+32*farN+1024*shared);
            }
        }
        return bits;
    }();
    return grid[(std::min(6,t)*H+localY(y))*W+localX(x)];
}
bool affected(int x,int y,int t){return masks26(x,y,t)!=0;}
Colour tile(int x,int y){
    if(x<118)return {13,18,21};
    if(x<205){
        int d=24+5*((x-118)/22);
        return (12*x+7*y+y*y/24)%d<7 ? Colour{98,97,108} : Colour{19,16,23};
    }
    return (x/3+(2*y+x%5)/5)%2 ? Colour{14,33,88} : Colour{62,26,16};
}
void paintLab(Frame& c,Frame& m,Frame& z,unsigned index,bool event){
    const int t=int(index);
    require(t>=0 && t<int(Length),"frame");
    const Colour fg[2]={{231,147,98},{36,198,167}};
    for(int y=0;y<int(H);y++)for(int x=0;x<int(W);x++){
        int u=localX(x),v=localY(y);
        int bits=event?masks26(x,y,t):0;
        auto p=tile(u,v);
        _Float16 back[2]={0,0};
        float depth=.8125f;
        if(bits){
            int n=bits&31,f=(bits>>5)&31;
            for(int j=0;j<3;j++)
                p[j]=((16-n-f)*p[j]+n*fg[surface][j]+f*fg[1-surface][j]+8)/16;
            int k=n<f;
            depth=k?.5625f:.25f;
            int bias=0;
            if(eventID>=2 && t>0 && t<=6){
                if((u/11+2*(v/5)+t)%6==0)k=1-k;
                else if((u/5+2*(v/7)+3*t)%5<2)bias=t%2?1:-1;
            }
            auto prev=pos26(t-1,k),cur=pos26(t,k);
            back[0]=static_cast<_Float16>((prev.x-cur.x+3*bias)*.25f);
            back[1]=static_cast<_Float16>((prev.y-cur.y-2*bias)*.25f);
        }
        uint8_t rgba[4]={uint8_t(p[0]),uint8_t(p[1]),uint8_t(p[2]),255};
        std::memcpy(c.mapped+c.pitch*y+4*x,rgba,4);
        std::memcpy(m.mapped+m.pitch*y+4*x,back,4);
        std::memcpy(z.mapped+z.pitch*y+4*x,&depth,4);
    }
}
"""


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"unexpected template: {old}")
    return text.replace(old, new)


def bind(fn, **changes):
    """Use a private global scope. Never patch a previously imported module."""
    copy = FunctionType(fn.__code__, dict(fn.__globals__, **changes), fn.__name__, fn.__defaults__, fn.__closure__)
    copy.__kwdefaults__ = fn.__kwdefaults__
    return copy


def grid(text):
    return once(text, "for(int s=0;s<3;s++)for(int e=0;e<2;e++)",
                "for(int s=0;s<2;s++)for(int e=0;e<4;e++)")


if P._sha((D/"phaseveil.py").read_bytes()) != "4174b1a961d51436df418ee826af37fc0c0757816d00125a16f6f46c7c2ec2b4":
    raise ValueError("unverified host template")

SCENE += once(P.SCENE[P.SCENE.index("struct Pixel {"):], "for(int e=0;e<2;e++)", "for(int e=0;e<4;e++)")
HOST = once(once(grid(P.HOST), "frames==144*count", "frames==192*count"), "6 scenes 0 locked", "8 scenes 0 locked")
blocks = bind(P.blocks, EVENTS=EVENTS, CASES=CASES, parts=parts, layers=layers)


def harness(src=None, *, cpu=False):
    f = bind(P.harness, SCENE=SCENE, DUMP=grid(P.DUMP), HOST=HOST)
    return once(f(src, cpu=cpu), "ACHECK 6 paired", "ACHECK 8 paired")


def _case(f, case):
    xyz = coordinates(case)
    s, path = parts(case)
    masks = groups(case)
    P._match(f, np.array([len(xyz)], "<i4"), (case, "n"))
    P._match(f, xyz, (case, "xyz"))
    x, y, t = xyz.T
    signatures = {}
    for label, front in (("event", True), ("control", False)):
        digest = sha256()
        for i in range(LENGTH):
            for k, plane in enumerate(planes(case, i, front)):
                digest.update(P._match(f, plane, (case, label, i, k)))
        signatures[label] = digest.hexdigest()
    sentinels = sha256()
    for k in range(2):
        for u in range(AGES):
            code = np.column_stack((x % 256, y, 24*k+2*(t+u)+x//256)).astype(np.uint8)
            sentinels.update(P._match(f, code, (case, "ordering", k, u)))
    return dict(n=len(xyz), starts=np.bincount(t, minlength=7)[1:].tolist(),
                groups={k: int(v.sum()) for k, v in masks.items()}, address_sha256=P._sha(xyz),
                layers_sha256=P._sha(layers(path)), masks_sha256=P._sha(np.stack(list(masks.values()))),
                frames_sha256=signatures, sentinels_sha256=sentinels.hexdigest())


def check():
    test = bind(P.check, __file__=__file__, SCENE=SCENE, CASES=CASES, harness=harness, _case=_case)
    result = test()
    base = coordinates(CASES[0])
    for case in CASES:
        xyz = coordinates(case)
        if not np.array_equal(base+(*offset(parts(case)[1]), 0), xyz):
            raise ValueError("translation pairing failed")
    result.update(fixture="blind26", shift=list(SHIFT), unique_centers=len(base),
                  controls="single background, no foreground")
    result["sha256"]["template"] = P._sha((D/"phaseveil.py").read_bytes())
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--record", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--emit", type=Path, help="new temporary C++ host file, no compilation")
    args = p.parse_args()
    if args.emit:
        if args.emit.resolve().is_relative_to(D.parents[2]):
            raise ValueError("emit outside the checkout")
        text = harness()
        h = P._sha(text.encode())
        if h != json.loads(RECORD.read_bytes())["sha256"]["host"]:
            raise ValueError("unverified host source")
        with args.emit.open("x") as f:
            f.write(text)
        print(h)
        return
    result = check()
    if args.record:
        with RECORD.open("x") as f:
            json.dump(result, f, indent=2)
            f.write("\n")
    elif result != json.loads(RECORD.read_bytes()):
        raise ValueError("scene pin mismatch")
    print("blind26", result["centers"], result["paired_observations"], result["sha256"]["host"])


if __name__ == "__main__":
    main()
