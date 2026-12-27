"""Two moving layers, one stationary paired background. CPU fixture and host source only."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile

import numpy as np

D = Path(__file__).resolve().parent
RECORD = D/"evidence/phaseveil_scene.json"
AFTER = D.parent/"isik/after.cpp"
REVERSAL = D.parent/"denge/reversal.inc"
W, H, LENGTH, AGES, MARGIN = 384, 216, 12, 6, 5
SURFACES = ("step", "strand", "inlay")
EVENTS = ("counter", "brake")
CASES = tuple(f"{s}/{e}" for s in SURFACES for e in EVENTS)
TAGS = ("AROW ", "AAGE ", "RROW ")
Y, X = np.indices((H, W), dtype=np.int32)


def parts(case):
    if case not in CASES:
        raise ValueError(case)
    return case.split("/")


def centers(event):
    """[frame, near/far, x/y]. Last five frames hold the two final positions."""
    if event == "counter":
        p = [((122+23*i, 101+4*i), (215-24*i, 119-3*i)) for i in range(7)]
    elif event == "brake":
        p = [((145, 51), (194, 160)), ((145, 51), (186, 136)),
             ((156, 76), (178, 109)), ((167, 101), (170, 87)),
             ((178, 127), (162, 72)), ((186, 141), (158, 65)),
             ((190, 151), (158, 65))]
    else:
        raise ValueError(event)
    return np.array(p+[p[-1]]*5, dtype=np.int32)


def layers(event):
    """Bit 0 is near and bit 1 is far. Both bits survive occlusion."""
    masks = []
    for ((ax, ay), (bx, by)) in centers(event):
        u, v = X-ax, Y-ay
        a = ((abs(u) <= 47) & (abs(v) <= 32) & (abs(u)+abs(v) <= 67)
             & ~((u < -18) & (abs(2*v+u+25) <= 5)))
        u, v = X-bx, Y-by
        b = ((abs(u) <= 34) & (abs(v) <= 43) & (2*abs(u)+abs(v) <= 94)
             & ~((u >= 6) & (u <= 13) & (v > 1)))
        masks.append(a.astype(np.uint8)+2*b.astype(np.uint8))
    return np.stack(masks)


def background(surface):
    """Unoccluded RGB and a mutually exclusive classification of the centers."""
    if surface == "step":
        slope = 3*X+2*Y
        g = 9+slope//109+13*(slope >= 705)
        rgb = np.stack((g, g+2, g+5), axis=-1)
        labels = {"low": slope < 695, "edge": (slope >= 695) & (slope < 715),
                  "high": slope >= 715}
    elif surface == "strand":
        wire = (X+Y//3+abs(Y % 52-26)//3) % 19 == 0
        strip = (Y+(383-X)//2+abs(X % 82-41)//5) % 29 < 3
        rgb = np.array(((23, 21, 27), (159, 147, 91), (14, 52, 84),
                        (187, 176, 184)))[wire.astype(int)+2*strip]
        labels = {"base": ~(wire | strip), "wire": wire & ~strip,
                  "strip": ~wire & strip, "crossing": wire & strip}
    elif surface == "inlay":
        u, v = (X+Y) % 17, (X+H-Y) % 17
        warm, cool = u < 2, v < 2
        rgb = np.array(((21, 33, 27), (182, 62, 16), (14, 91, 176),
                        (171, 159, 70)))[warm.astype(int)+2*cool]
        labels = {"base": ~(warm | cool), "warm": warm & ~cool,
                  "cool": ~warm & cool, "joint": warm & cool}
    else:
        raise ValueError(surface)
    return rgb.astype(np.uint8), labels


def _coordinates(bits):
    # The center and its full 5x5 neighborhood must clear on the same final frame.
    last = np.where(bits != 0, np.arange(LENGTH)[:, None, None], -1).max(0)
    around = np.lib.stride_tricks.sliding_window_view(last, (5, 5)).max((-1, -2))
    keep = (last >= 0) & (last < LENGTH-AGES)
    keep[2:-2, 2:-2] &= around == last[2:-2, 2:-2]
    keep &= (X >= MARGIN) & (X < W-MARGIN) & (Y >= MARGIN) & (Y < H-MARGIN)
    y, x = np.nonzero(keep)
    return np.column_stack((x, y, last[y, x]+1)).astype("<i4")


def coordinates(case):
    """[column, row, first visible frame] in the host trace's pixel order."""
    return _coordinates(layers(parts(case)[1]))


def _groups(bits, labels, xyz):
    x, y, t = xyz.T
    history = bits[:, y, x]
    prior = bits[t-1, y, x]
    return dict(near=(prior & 1) != 0, far=prior == 2, prior_both=prior == 3,
                overlap=(history == 3).any(0),
                switched=((history & 1) != 0).any(0) & (history == 2).any(0),
                reopened=((history[1:] == 0) & (history[:-1] != 0) &
                          (np.arange(1, LENGTH)[:, None] < t)).any(0),
                even=t % 2 == 0, odd=t % 2 == 1,
                **{key: m[y, x] for key, m in labels.items()})


def groups(case):
    """Boolean selectors for the pixel axis of blocks(). Some overlap by design."""
    s, e = parts(case)
    bits = layers(e)
    return _groups(bits, background(s)[1], _coordinates(bits))


def blocks(path, methods):
    """Read RGB8 by method, pair, age, center, channel. Reject partial or trailing bytes."""
    if isinstance(methods, str):
        raise ValueError("expected a sequence of labels")
    methods = tuple(methods)
    if not methods or len(set(methods)) != len(methods):
        raise ValueError("empty or duplicate methods")
    sizes = {e: len(_coordinates(layers(e))) for e in EVENTS}
    lengths = {case: sizes[parts(case)[1]] for case in CASES}
    n = 2*AGES*3*len(methods)
    if Path(path).stat().st_size != sum(lengths.values())*n:
        raise ValueError("wrong trace length")
    with Path(path).open("rb") as f:
        for case, count in lengths.items():
            block = np.fromfile(f, np.uint8, n*count)
            yield case, block.reshape(len(methods), 2, AGES, count, 3)


# This exact C++ fragment is used in both builds. There is no synthetic history override.
SCENE = r"""
static_assert(W==384 && H==216 && Length==12 && margin==5);
static_assert(sizeof(_Float16)==2 && sizeof(float)==4 && std::endian::native==std::endian::little);
constexpr const char* surfaceNames[]={"step","strand","inlay"};
constexpr const char* eventNames[]={"counter","brake"};
int surface=0, eventID=0;
bool moving(){return true;}
void selectScene(int s,int e){
    require(s>=0 && s<3 && e>=0 && e<2,"bad scene");
    surface=s; eventID=e; kind=4;
}
using Colour=std::array<int,3>;
struct PVPoint { int x,y; };
PVPoint centre(int layer,int t){
    t=std::min(t,6);
    if(!eventID)return layer==1?PVPoint{122+23*t,101+4*t}:PVPoint{215-24*t,119-3*t};
    constexpr PVPoint a[]={{145,51},{145,51},{156,76},{167,101},{178,127},{186,141},{190,151}};
    constexpr PVPoint b[]={{194,160},{186,136},{178,109},{170,87},{162,72},{158,65},{158,65}};
    return layer==1?a[t]:b[t];
}
int cover(int x,int y,int t){
    auto a=centre(1,t),b=centre(2,t);
    int i=x-a.x,j=y-a.y,u=x-b.x,v=y-b.y;
    bool nearPlate=std::abs(i)<=47 && std::abs(j)<=32 && std::abs(i)+std::abs(j)<=67
                   && !(i<-18 && std::abs(2*j+i+25)<=5);
    bool farPlate=std::abs(u)<=34 && std::abs(v)<=43 && 2*std::abs(u)+std::abs(v)<=94
                  && !(u>=6 && u<=13 && v>1);
    return int(nearPlate)+2*int(farPlate);
}
bool affected(int x,int y,int t){return cover(x,y,t)!=0;}
Colour tile(int x,int y){
    if(surface==0){
        int n=3*x+2*y,g=9+n/109+(n>=705?13:0);
        return {g,g+2,g+5};
    }
    if(surface==1){
        bool wire=(x+y/3+std::abs(y%52-26)/3)%19==0;
        bool strip=(y+(383-x)/2+std::abs(x%82-41)/5)%29<3;
        if(wire)return strip?Colour{187,176,184}:Colour{159,147,91};
        return strip?Colour{14,52,84}:Colour{23,21,27};
    }
    bool warm=(x+y)%17<2,cool=(x+216-y)%17<2;
    if(warm)return cool?Colour{171,159,70}:Colour{182,62,16};
    return cool?Colour{14,91,176}:Colour{21,33,27};
}
void paintLab(Frame& c,Frame& m,Frame& z,unsigned index,bool event){
    const int t=int(index);
    require(t>=0 && t<int(Length),"frame range");
    for(int y=0;y<int(H);y++)for(int x=0;x<int(W);x++){
        int bits=event?cover(x,y,t):0;
        int layer=(bits&1)?1:bits;
        Colour p=tile(x,y);
        _Float16 back[2]={0,0};
        float depth=.875f;
        if(layer){
            auto now=centre(layer,t),old=centre(layer,std::max(0,t-1));
            int a=x-now.x+64,b=y-now.y+64;
            if(layer==1){
                int w=(a/6+b/9)%2;
                p={224+14*w,41+24*w,101-44*w};
                depth=.1875f;
            }else{
                int w=(b/4+a/11)%2;
                p={22+45*w,181-37*w,218+21*w};
                depth=.5f;
            }
            back[0]=static_cast<_Float16>(old.x-now.x);
            back[1]=static_cast<_Float16>(old.y-now.y);
        }
        uint8_t rgba[4]={uint8_t(p[0]),uint8_t(p[1]),uint8_t(p[2]),255};
        std::memcpy(c.mapped+c.pitch*y+4*x,rgba,4);
        std::memcpy(m.mapped+m.pitch*y+4*x,back,4);
        std::memcpy(z.mapped+z.pitch*y+4*x,&depth,4);
    }
}
struct Pixel {int index,start;};
std::vector<Pixel> cohort(){
    std::vector<int> last(W*H,-1);
    for(int t=0;t<int(Length);t++)for(int y=0;y<int(H);y++)for(int x=0;x<int(W);x++)
        if(affected(x,y,t))last[y*W+x]=t;
    std::vector<Pixel> mask;
    for(int y=margin;y<int(H)-margin;y++)for(int x=margin;x<int(W)-margin;x++){
        int i=y*int(W)+x,t=last[i]+1;
        if(t<1 || t+5>=int(Length))continue;
        bool clear=true;
        for(int dy=-2;dy<=2;dy++)for(int dx=-2;dx<=2;dx++)
            if(last[i+dy*int(W)+dx]>=t)clear=false;
        if(clear)mask.push_back({3*i,t});
    }
    require(mask.size()>1000,"missing six-frame cohort");
    return mask;
}
void checkMasks(){
    for(int e=0;e<2;e++){
        selectScene(0,e);
        int prev=-1;
        bool times[7]={};
        for(auto [j,t]:cohort()){
            int x=j/3%W,y=j/3/W;
            require(j>prev && j%3==0 && t>0 && t+5<int(Length),"address");
            prev=j; times[t]=true;
            require(affected(x,y,t-1),"not a reveal");
            for(int r=t;r<int(Length);r++)
                for(int v=y-2;v<=y+2;v++)for(int u=x-2;u<=x+2;u++)
                    require(!affected(u,v,r),"unpaired region");
        }
        for(int t=1;t<=6;t++)require(times[t],"missing start");
        for(int t=0;t<int(Length);t++)for(int y=0;y<int(H);y++)for(int x=330;x<int(W);x++)
            require(!affected(x,y,t),"nonempty quiet strip");
    }
}
"""


HEAD = r"""
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
"""

TRACE = r"""
void savePair(std::ostream& out,const std::vector<Pixel>& mask,const Played& a,const Played& b){
    verifyPair(a,b);
    std::vector<unsigned char> bytes;
    bytes.reserve(36*mask.size());
    for(const Played* r:{&a,&b})for(int u=0;u<6;u++)for(auto [j,start]:mask){
        const auto* v=&r->rgb[start+u][j];
        bytes.insert(bytes.end(),v,v+3);
    }
    out.write((const char*)bytes.data(),bytes.size());
    require(bool(out),"binary write");
}
"""

HOST = r"""
int main(int argc,char**argv) try {
    if(argc==2 && std::string(argv[1])=="--self-check"){selfCheck();return 0;}
    require(argc>=4,"net reference [method ...] output");
    option("NR_RENODX_ROBUST","1");option("NR_RDX_CD","0");
    option("NR_RENODX_PROF","0");option("NR_RDX_SDR_INPLACE","1");
    const int count=argc-3;
    std::vector<std::string> names;
    for(int i=0;i<count;i++){
        auto label=methodName(argv[i+2]);
        require(std::find(names.begin(),names.end(),label)==names.end(),"duplicate label");
        names.push_back(label);
    }
    require(!std::filesystem::exists(argv[argc-1]),"trace already exists");
    std::ofstream out(argv[argc-1],std::ios::binary); require(bool(out),"output path");
    Gpu gpu;gpu.open(false);Surrogate net(gpu,argv[1]);Tap tap(gpu);ClearFixtures cleanup;
    std::cout<<std::setprecision(14);
    int frames=0;
    std::cout<<"AFIELDS surface event method delta_scene delta_control pixels first first3 first6 last3 rms6 peak p99 area2 temporal wall_dt quiet quiet_n chroma scene_mae control_mae residual_mae worst_age"<<std::endl;
    for(int s=0;s<3;s++)for(int e=0;e<2;e++){
        selectScene(s,e);
        auto mask=cohort();
        auto trial=[&](int id,bool front){
            frames+=Length;
            return run(gpu,net,tap,argv[id+2],3,front,true);
        };
        auto ref=trial(0,true),bare=trial(0,false);
        for(int id=0;id<count;id++){
            Played scene,wall;
            if(id){scene=trial(id,true);wall=trial(id,false);equalInputs(ref,scene);equalInputs(bare,wall);}
            const Played& a=id?scene:ref;
            const Played& b=id?wall:bare;
            savePair(out,mask,a,b);
            assess(mask,names[id],a,b,ref,bare);
        }
    }
    out.close();require(bool(out)&&frames==144*count,"coverage");
    std::cout<<"ADONE "<<frames<<" frames 6 scenes 0 locked"<<std::endl;
    return 0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<std::endl;return 1;}
"""

# CPU build uses byte arrays, independent pitches and no GPU headers, textures or shaders.
DRY = r"""
constexpr unsigned W=384,H=216,Length=12;
constexpr int margin=5;
int kind=0;
void require(bool ok,const char* s){if(!ok)throw std::runtime_error(s);}
struct Frame {
    int pitch;
    std::vector<unsigned char> store;
    unsigned char* mapped;
    explicit Frame(int pad):pitch(4*W+pad),store(H*pitch,0xa5),mapped(store.data()){}
    void write(std::ostream& out) const {
        for(int y=0;y<int(H);y++){
            const auto* row=mapped+pitch*y;
            out.write((const char*)row,4*W);
            for(int j=4*W;j<pitch;j++)require(row[j]==0xa5,"overwrote row padding");
        }
    }
};
struct Played {
    std::array<std::vector<unsigned char>,Length> shown,rgb;
};
"""

DUMP = r"""
int main(int argc,char** argv) try {
    require(argc==2,"output");
    std::ofstream out(argv[1],std::ios::binary);
    selfCheck();
    for(int s=0;s<3;s++)for(int e=0;e<2;e++){
        selectScene(s,e);
        auto mask=cohort();
        int32_t n=int32_t(mask.size());
        out.write((const char*)&n,sizeof(n));
        for(auto [j,t]:mask){
            int32_t xyz[3]={j/3%int(W),j/3/int(W),t};
            out.write((const char*)xyz,sizeof(xyz));
        }
        Played pair[2];
        for(int k=0;k<2;k++)for(int t=0;t<int(Length);t++){
            Frame c(12),m(28),z(44);
            paintLab(c,m,z,t,k==0);
            c.write(out);m.write(out);z.write(out);
            for(int y=0;y<int(H);y++)for(int x=0;x<int(W);x++){
                const auto* p=c.mapped+c.pitch*y+4*x;
                for(int channel=0;channel<3;channel++)pair[k].shown[t].push_back(p[channel]);
                // Address sentinel only. No display transform.
                pair[k].rgb[t].push_back(uint8_t(x));
                pair[k].rgb[t].push_back(uint8_t(y));
                pair[k].rgb[t].push_back(uint8_t(24*k+2*t+x/256));
            }
        }
        savePair(out,mask,pair[0],pair[1]);
    }
    out.close();require(bool(out),"dump");
    return 0;
}catch(const std::exception& e){std::cerr<<"ERROR "<<e.what()<<std::endl;return 1;}
"""


def _common(src):
    """Keep the original verifyPair, Measure, metric check and method labels."""
    def section(a, b):
        i = src.index(a)
        return src[i:src.index(b, i)]

    measures = section("void verifyPair(", "void selfCheck()")
    if '#include "reversal.inc"' not in measures:
        measures = measures.replace("void assess(", '#include "reversal.inc"\nvoid assess(')
        measures = measures.replace("    Measure r;\n", "    Measure r;\n    assessReversal(mask,name,a,b);\n")
    check = section("    Measure v;\n", '    std::cout<<"ACHECK ')
    method = section("std::string methodName(", "int main(")
    return measures, check, method


def harness(src=None, *, cpu=False):
    """Accept wallcapture's temporary surface.cpp, or regenerate from the checked-in source."""
    reference = _common(AFTER.read_text())
    if src is not None and _common(src) != reference:
        raise ValueError("paired host metrics or method parsing changed")
    measures, check, method = reference
    if cpu:
        # There are no rendered frames for assess() in this build.
        measures = measures[:measures.index("void assess(")]
    return "".join((HEAD, DRY if cpu else '#include "lab.inc"\n', "namespace {\n",
                    SCENE, measures, TRACE, "void selfCheck(){\n    checkMasks();checkReversal();\n",
                    check, '    std::cout<<"ACHECK 6 paired cohorts and metrics passed"<<std::endl;\n}\n',
                    method, DUMP if cpu else HOST))


def _planes(tile, bits, pos, t, event):
    rgba = np.full((H, W, 4), 255, np.uint8)
    rgba[:, :, :3] = tile
    motion = np.zeros((H, W, 2), "<f2")
    depth = np.full((H, W), .875, "<f4")
    if event:
        for k, mask in enumerate(((bits[t] & 1) != 0, bits[t] == 2)):
            dx, dy = pos[t, k]
            u, v = X[mask]-dx+64, Y[mask]-dy+64
            if k == 0:
                palette = ((224, 41, 101), (238, 65, 57))
                sel = (u//6+v//9) % 2
            else:
                palette = ((22, 181, 218), (67, 144, 239))
                sel = (v//4+u//11) % 2
            rgba[mask, :3] = np.array(palette, dtype=np.uint8)[sel]
            motion[mask] = pos[max(t-1, 0), k]-pos[t, k]
            depth[mask] = (.1875, .5)[k]
    return rgba, motion, depth


def _sha(data):
    return sha256(data).hexdigest()


def _match(f, expected, tag):
    buf = f.read(expected.nbytes)
    if buf != expected.tobytes():
        raise ValueError(f"host mismatch at {tag}")
    return buf


def _case(f, case):
    s, e = parts(case)
    tile, labels = background(s)
    bits, pos = layers(e), centers(e)
    xyz = _coordinates(bits)
    selectors = _groups(bits, labels, xyz)
    _match(f, np.array([len(xyz)], "<i4"), (case, "count"))
    _match(f, xyz, (case, "coordinates"))
    x, y, t = xyz.T
    record = dict(n=len(xyz), starts=np.bincount(t, minlength=7)[1:].tolist(),
                  groups={k: int(v.sum()) for k, v in selectors.items()},
                  address_sha256=_sha(xyz), layers_sha256=_sha(bits),
                  masks_sha256=_sha(np.stack(list(selectors.values()))))
    signatures = {}
    for event in (True, False):
        sha = sha256()
        for i in range(LENGTH):
            for axis, plane in enumerate(_planes(tile, bits, pos, i, event)):
                sha.update(_match(f, plane, (case, event, i, axis)))
        signatures["event" if event else "control"] = sha.hexdigest()
    trace = sha256()
    for k in range(2):
        for age in range(AGES):
            expected = np.column_stack((x % 256, y, 24*k+2*(t+age)+x//256)).astype(np.uint8)
            trace.update(_match(f, expected, (case, "trace order", k, age)))
    return dict(record, frames_sha256=signatures, sentinels_sha256=trace.hexdigest())


def check():
    source = harness(cpu=True)
    with tempfile.TemporaryDirectory(prefix="phaseveil-") as tmp:
        tmp = Path(tmp)
        cpp, binary, dump = tmp/"fixture.cpp", tmp/"fixture", tmp/"inputs.bin"
        cpp.write_text(source)
        subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-O2", "-I", REVERSAL.parent,
                        cpp, "-o", binary], check=True)
        subprocess.run([binary, dump], check=True)
        with dump.open("rb") as f:
            rows = {case: _case(f, case) for case in CASES}
            if f.read(1):
                raise ValueError("unexpected C++ bytes")
    n = sum(r["n"] for r in rows.values())
    return dict(fixture="phaseveil", size=[W, H], frames=LENGTH, paired_ages=AGES, margin=MARGIN,
                cases=rows, order=list(CASES), centers=n, paired_observations=n*AGES,
                bytes_per_method=n*36, frames_per_method=len(CASES)*2*LENGTH,
                sha256=dict(scene=_sha(SCENE.encode()), cpu=_sha(source.encode()),
                            host=_sha(harness().encode()), reversal=_sha(REVERSAL.read_bytes()),
                            generator=_sha(Path(__file__).read_bytes())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--record", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--emit", type=Path, help="new host C++ source, no build or rendering")
    parser.add_argument("--from-host", type=Path, help="check wallcapture's temporary surface.cpp")
    a = parser.parse_args()
    source = harness(None if a.from_host is None else a.from_host.read_text())
    if a.emit:
        with a.emit.open("x") as f:
            f.write(source)
        print("surface.cpp", _sha(source.encode()))
        return
    result = check()
    if a.record:
        with RECORD.open("x") as f:
            json.dump(result, f, indent=2)
            f.write("\n")
    elif result != json.loads(RECORD.read_text()):
        raise ValueError("input pin mismatch")
    print("phaseveil", result["centers"], result["paired_observations"], result["sha256"]["host"])


if __name__ == "__main__":
    main()
