"""Cut 33. Only source/recipe digests on the CLI. No candidate or scoring code."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import lantern27 as L

P = L.P
W, H = 224, 128
PREFIX, PERIOD, CYCLES, TAIL = 32, 16, 6, 32
TRAVEL = PERIOD*CYCLES
POST = TRAVEL+TAIL
LENGTH = PREFIX+POST
ARMS = ("cold", "a", "b", "join", "repeat_a")
STAGE_SHA = "78877389d2e3aa727d5b7a0cfc2bdb2c463927d5b1d82a331b6f4eae3425d5f8"
LAB_SHA = "8f9aa6bb778a92195bb074711cfe006e46cc89328be71bc7ca7ac22329a17348"
D = Path(__file__).resolve().parent


def offset(arm):
    if arm not in ARMS:
        raise ValueError(arm)
    return 0 if arm == "cold" else PREFIX


def calls(frame):
    if not 0 <= frame < LENGTH:
        raise ValueError(frame)
    return ((0, True), (1, True)) if frame == 0 else ((frame % 2, False),)


def key(arm, frame):
    """An input recipe key. Never use the arm as an input to the renderer."""
    start = offset(arm)
    if not 0 <= frame < start+POST:
        raise ValueError((arm, frame))
    if frame < start:
        blue = arm == "b" or (arm == "join" and frame < PREFIX-1)
        return (2 if blue else 1), frame % PERIOD
    u = frame-start
    return 0, (u % PERIOD if u < TRAVEL else 0)


def pose(style, q):
    pos = min(q, PERIOD-1-q)
    return (173-16*pos, 78-3*pos) if style else (44+18*pos, 48+3*pos)


def raster(style, q, x, y):
    cx, cy = pose(style, q)
    prev_x, prev_y = pose(style, (q-1) % PERIOD)
    u, v = x-cx, y-cy
    plate = (abs(u) <= 26) & (abs(v) <= 40) & (2*abs(u)+abs(v) <= 74)
    plate &= ~((abs(u) < 16) & (abs(v) % 15 < 3))
    g = 23+(5*x+9*y+x*y % 31) % 29
    line = (x+2*y+3*(x//17)) % 27 == 0
    dark = ((11, 15, 20), (15, 19, 22), (8, 11, 15))[style]
    ink = ((212, 231, 154), (232, 163, 29), (35, 182, 239))[style]
    fill = ((221, 56, 101), (191, 172, 33), (31, 127, 202))[style]
    base = ((17, 4, 6), (61, 28, 0), (3, 22, 78))[style]
    color = np.full((*x.shape, 4), 255, np.uint8)
    rgb = color[..., :3]
    rgb[:] = g[..., None]+np.array(base)
    rgb[line] = ink
    rgb[x < 68] = dark
    stripe = ((u[plate]+32)//5+(v[plate]+48)//9) % 2
    rgb[plate] = np.array(fill)+stripe[:, None]*[13, 21, 11]
    vector = np.zeros((*x.shape, 2), "<f2")
    vector[plate] = [prev_x-cx, prev_y-cy]
    depth = np.where(plate, .375, .875).astype("<f4")
    return color, vector, depth


def planes(arm, frame):
    y, x = np.indices((H, W), dtype=np.int32)
    return raster(*key(arm, frame), x, y)


def fixture():
    return L.once(L.fixture(), "W = 400, H = 224, Length = 20", "W = 224, H = 128, Length = 160")


def instrument(stage):
    """Only add a check on existing callback arguments to a scratch copy of stage.inc."""
    if sha256(stage.encode()).hexdigest() != STAGE_SHA:
        raise ValueError("stage.inc identity")
    token = 'require(pass < 2 && calls < 2, "Unexpected network call");'
    return L.once(stage, token, token+"""
            require(i==0 ? reset && pass==calls : !reset && calls==0 && pass==(i&1u),
                    "Cut33 reset or slot");""")


SCENE = r"""
static_assert(W==224 && H==128 && Length==160);
static_assert(sizeof(_Float16)==2 && sizeof(float)==4 && std::endian::native==std::endian::little);
constexpr int cutArms=5, cutPrefix=32, cutPost=128;
int cutArm=0;
int cutSize(int arm){return arm ? int(Length) : cutPost;}
struct Point33 {int x,y;};
Point33 pose33(int style,int q){
    int p=std::min(q,15-q);
    return style?Point33{173-16*p,78-3*p}:Point33{44+18*p,48+3*p};
}
void paintLab(Frame& c,Frame& m,Frame& z,unsigned index,bool front){
    require(front && cutArm>=0 && cutArm<cutArms && int(index)<cutSize(cutArm),"Cut33 order");
    int t=int(index),u=t-(cutArm?cutPrefix:0);
    int style=u>=0?0:((cutArm==2 || (cutArm==3 && t<31))?2:1);
    int q=u<0?t%16:(u<96?u%16:0);
    auto now=pose33(style,q),prev=pose33(style,(q+15)%16);
    constexpr int dark[][3]={{11,15,20},{15,19,22},{8,11,15}};
    constexpr int ink[][3]={{212,231,154},{232,163,29},{35,182,239}};
    constexpr int fill[][3]={{221,56,101},{191,172,33},{31,127,202}};
    constexpr int base[][3]={{17,4,6},{61,28,0},{3,22,78}};
    constexpr int delta[]={13,21,11};
    for(int y=0;y<int(H);y++)for(int x=0;x<int(W);x++){
        int a=x-now.x,b=y-now.y;
        bool plate=std::abs(a)<=26 && std::abs(b)<=40 && 2*std::abs(a)+std::abs(b)<=74
                    && !(std::abs(a)<16 && std::abs(b)%15<3);
        int g=23+(5*x+9*y+x*y%31)%29;
        bool line=(x+2*y+3*(x/17))%27==0;
        uint8_t rgba[4]={0,0,0,255};
        for(int k=0;k<3;k++){
            int val=x<68?dark[style][k]:(line?ink[style][k]:g+base[style][k]);
            if(plate)val=fill[style][k]+delta[k]*(((a+32)/5+(b+48)/9)%2);
            rgba[k]=uint8_t(val);
        }
        _Float16 motion[2]={static_cast<_Float16>(plate?prev.x-now.x:0),
                            static_cast<_Float16>(plate?prev.y-now.y:0)};
        float depth=plate?.375f:.875f;
        std::memcpy(c.mapped+c.pitch*y+4*x,rgba,4);
        std::memcpy(m.mapped+m.pitch*y+4*x,motion,4);
        std::memcpy(z.mapped+z.pitch*y+4*x,&depth,4);
    }
}
"""

CPU = r"""
int main(int argc,char** argv)try{
    require(argc==2 && !std::filesystem::exists(argv[1]),"new output path");
    std::ofstream out(argv[1],std::ios::binary);
    for(cutArm=0;cutArm<cutArms;cutArm++)for(int i=0;i<cutSize(cutArm);i++){
        Frame c(12),m(28),z(44);
        paintLab(c,m,z,i,true);
        c.write(out);m.write(out);z.write(out);
    }
    out.close();require(bool(out),"dump");
    return 0;
}catch(const std::exception& e){std::cerr<<e.what()<<std::endl;return 1;}
"""

# Fragment for a separately pinned host. The call site will manage method order and capture identity.
RUN = r"""
Played play33(Gpu& gpu,Surrogate& net,Tap& tap,const char* shaders,int arm){
    require(arm>=0 && arm<cutArms,"Cut33 arm");
    if(!arm)require(states.empty(),"start cold with no retained fixture");
    kind=4;cutArm=arm;
    Setup setup{"Cut33",true,false,0,false,5,false};
    int count=cutSize(arm);
    auto p=play(gpu,net,tap,shaders,std::vector<Choice>(count,{V3,3.f}),0,count,setup);
    require(p.rgb.size()==unsigned(count) && p.shown.size()==p.rgb.size(),"frame count");
    for(int t=0;t<count;t++){
        require(p.version.at(t)==3u && p.inputs.at(t).size()==(t?1u:2u),"fallback or count");
        require(p.restarts.at(t)==std::vector<bool>(t?1u:2u,!t),"restart");
        require(p.rgb[t].size()==3*W*H && p.shown[t].size()==3*W*H,"RGB length");
    }
    return p;
}
"""


def harness(*, cpu=False):
    dry = L.once(P.DRY, "W=384,H=216,Length=12", "W=224,H=128,Length=160")
    return P.HEAD+(dry if cpu else '#include "lab.inc"\n')+"namespace {\n"+SCENE+(("}\n"+CPU) if cpu else RUN+"}\n")


def verify_inputs(stream):
    """For a future frozen run only. Compare every byte of the CPU C++ dump to NumPy."""
    results = {}
    seen = {}
    for arm in ARMS:
        frames = []
        for i in range(offset(arm)+POST):
            tags = tuple(P._sha(P._match(stream, a, (arm, i, j))) for j, a in enumerate(planes(arm, i)))
            if tags != seen.setdefault(key(arm, i), tags):
                raise ValueError("unequal input recipe")
            frames.append(tags)
        results[arm] = frames
    if stream.read(1):
        raise ValueError("trailing bytes")
    check_matches(results)
    return results


def check_matches(results):
    if tuple(results) != ARMS or any(len(results[k]) != offset(k)+POST for k in ARMS):
        raise ValueError("arm coverage")
    a, b, joined = (results[k] for k in ("a", "b", "join"))
    if a != results["repeat_a"] or any(results[k][PREFIX:] != results["cold"] for k in ARMS[1:]):
        raise ValueError("repeat or common sequence")
    if joined[:PREFIX-1] != b[:PREFIX-1] or joined[PREFIX-1] != a[PREFIX-1]:
        raise ValueError("join history")
    for i in range(PREFIX):
        if a[i][0] == b[i][0] or a[i][1:] != b[i][1:]:
            raise ValueError("prefix isolation")
    cold = results["cold"]
    if any(cold[i] != cold[i % PERIOD if i < TRAVEL else 0] for i in range(POST)):
        raise ValueError("period or stop")


def recipe():
    files = ("cut33.py", "test_cut33.py", "lantern27.py", "blind26.py", "phaseveil.py",
             "../../../tests/fast217.cpp", "../../../tests/reno_gpu216_vk.cpp",
             "../../../third_party/mochizuki/windows/src/core/nr_renodx.cpp")
    return dict(size=[W, H], strength=3., arms=list(ARMS), prefix=PREFIX, period=PERIOD,
                cycles=CYCLES, tail=TAIL, frames=sum(offset(k)+POST for k in ARMS),
                calls=sum(offset(k)+POST+1 for k in ARMS),
                sources={k: P._sha((D/k).read_bytes()) for k in files},
                cpu=P._sha(harness(cpu=True).encode()), host_fragment=P._sha(harness().encode()),
                fixture=P._sha(fixture().encode()), stage=STAGE_SHA, lab=LAB_SHA)


if __name__ == "__main__":
    print(json.dumps(recipe(), indent=2))
