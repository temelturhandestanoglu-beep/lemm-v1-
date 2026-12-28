"""CPU replay. Synthetic luma pairs, not game footage or GPU measurements.
Use the production F5 histogram, spatial veto and both Present readback paths.
FidelityFX's GPU score is not available here. Only inject scores into its reader.
"""
from pathlib import Path
import os
import re
import subprocess
import tempfile

root = Path(os.environ.get("LEMMY_TEST_ROOT", Path(__file__).resolve().parents[2])).resolve()
amd = root / "OptiScaler/dlssnr/amd"
motion = root / "OptiScaler/legacy_motion/motion"
present = (amd / "PresentExperimental.h").read_text(encoding="utf-8")
f5 = (amd / "F5Flow.cpp").read_text(encoding="utf-8")
hist = (motion / "SceneCut_Hlsl.h").read_text(encoding="utf-8")
flow = (motion / "OpticalFlow_Dx12.h").read_text(encoding="utf-8")
guard = (motion / "SceneTransient.hlsl").read_text(encoding="utf-8")


def between(source, start, end):
    a = source.index(start)
    return source[a:source.index(end, a)]


# The synthetic image uses 3x3 tiles of 48x48 pixels. Sample texels 1,4,...,46 per tile.
assert "((uint2(i % 16, i / 16) * 2 + 1) * (hi - lo)) / 32" in guard
assert "tuning.transientCutGuard = false;" in f5
assert present.index("sceneCut = f5->ReadSceneCut()") < present.index("flowValid = f5->Record(")
assert present.index("sceneCut = ReadSceneCut()") < present.index("QueueSceneCut();")
assert "Cut[uint2(0, 0)] = gSum[0] > threshold ? 1 : 0;" in hist
assert "if (hasPrevious == 0 || Cut[uint2(0,0)] == 0) return;" in guard
assert "if (NrTransientSuppress(stable, NrTransientStable(a,b,aa,bb,ab,invalid), true))" in guard

# Replace dispatch, threadgroup barriers and resources. Keep shader math as single precision.
def scalar(s):
    return re.sub(r"(?<![.\w])(\d+\.\d+(?:e-?\d+)?)(?![.\w])", r"\1f", s.replace("[unroll]", ""))


cpp = r"""
#include <algorithm>
#include <array>
#include <bit>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <random>
#include "SceneTransientPolicy.hlsli"
using namespace std;
using uint = unsigned;
using UINT = unsigned;
struct D3D12_RANGE {size_t a,b;};
struct Buffer {
    unsigned bits = 0;
    int Map(int,const D3D12_RANGE* r,void** p){assert(r->a==0 && r->b==4); *p=&bits; return 0;}
    void Unmap(int,const D3D12_RANGE*){}
};
bool FAILED(int i){return i!=0;}
void Check(int i){assert(i==0);}
struct F5Flow {
    Buffer mem;
    Buffer *cutReadback_=&mem;
    bool cutRecorded_=false;
    bool ReadSceneCut();
    struct Motion { void Reset(){} } flow_,trust_;
    void Reset();
};
@f5@
struct History {
    unsigned n=0;
    void Invalidate(){++n;}
    void InvalidateHistory(){++n;}
};
struct Present {
    Buffer mem;
    Buffer *flowScdReadback=&mem;
    bool sceneReadbackPending=false, lastNeural=true, lastReset=false;
    History references,model,stab,guard;
    History *mochizuki=&model,*stabilizer=&stab,*koruma=&guard;
    @ffx@
    void resize(F5Flow* f5){
        // Keep the real reset sequence. A zero-size placeholder has no flow input.
        bool f5WasValid=true;
        unsigned flowFrames=9;
        @size@
        assert(!flowFrames && !f5WasValid && !sceneReadbackPending);
        assert(!ReadSceneCut() && (!f5 || !f5->ReadSceneCut()));
    }
    void change(F5Flow* f5,bool lastUsedF5){
        bool usedF5=!lastUsedF5,flowCreated=true,f5WasValid=true;
        unsigned flowFrames=9;
        @switch@
        assert(flowFrames==0 && !sceneReadbackPending && !f5WasValid && lastUsedF5==usedF5);
        assert(!f5->ReadSceneCut());
    }
    void step(bool sceneCut, bool flowJustValid=false, bool gridChanged=false, bool neural=true){
        const unsigned old=model.n;
        const bool want = sceneCut || flowJustValid || gridChanged || (!lastNeural && neural);
        @reset@
        const bool flowValid = !sceneCut || flowJustValid;
        struct {bool reset,fastMotionAvailable;} f{};
        @bits@
        assert(model.n==old+want && references.n==model.n && stab.n==model.n && guard.n==model.n);
        assert(f.reset==sceneCut && lastReset==sceneCut && lastNeural==neural);
        assert(f.fastMotionAvailable==flowValid);
    }
};
constexpr int N=48;
using Tile = array<float,N*N>;
using Frame = array<Tile,9>;
@constants@
@kernel@
@threshold@
struct Hist { float v[256], total; };
Hist build(const Tile& tile){
    float gCounted[256]={},gSum[256]={};
    Hist out{};
    auto& gSmooth=out.v;
    for (float sample:tile){
        float l=max(sample,1.0e-6f);
        @bin@
        ++gCounted[bin];
    }
    for(int i=0;i<256;++i){
        @smooth@
    }
    for(int s=128;s;s>>=1)for(int i=0;i<s;++i)gSum[i]+=gSum[i+s];
    out.total=gSum[0];
    return out;
}
struct Moments {
    float a=0,b=0,aa=0,bb=0,ab=0;
    void add(Moments x,float d){
        a+=x.a/d;b+=x.b/d;aa+=x.aa/d;bb+=x.bb/d;ab+=x.ab/d;
    }
    bool stable()const{return NrTransientStable(a,b,aa,bb,ab,0);}
};
struct Decision {bool cut,vetoed; float score;};
Decision compare(const Frame& prev,const Frame& now){
    unsigned sums[kShifts]={};
    Moments global;
    unsigned stable=0;
    for (int t=0;t<9;++t){
        const Hist before=build(prev[t]), current=build(now[t]);
        const auto& gSmooth=current.v;
        const float total=current.total;
        float gBefore[256];
        for(int j=0;j<256;++j)gBefore[j]=before.v[j]/before.total;
        for(unsigned i=0;i<kShifts;++i){
            @kl@
            sums[i]+=@score@;
        }
        Moments m[256];
        for(int i=0;i<256;++i){
            int p=(1+3*(i/16))*N+1+3*(i%16);
            float a=prev[t][p],b=now[t][p];
            assert(a>=0 && b>=0 && a<=1 && b<=1);
            m[i]={a/256,b/256,a*a/256,b*b/256,a*b/256};
        }
        for(int d=128;d;d>>=1)for(int i=0;i<d;++i)m[i].add(m[i+d],1);
        stable+=m[0].stable();
        global.add(m[0],9);
    }
    float score=*min_element(begin(sums),end(sums))/1000000.f;
    bool cut=score>sceneCutThreshold;
    return {cut,cut && NrTransientSuppress(stable,global.stable(),true),score};
}
Frame scene(mt19937& rng){
    Frame f;
    for(auto& tile:f){
        float level=0.03f+(rng()%700)/1000.f;
        for(int i=0;i<N*N;++i)
            tile[i]=level*(.5f+.6f*(rng()%1000)/1000.f +.24f*((i/4+i/N/5)%2));
    }
    return f;
}
Frame effect(const Frame& a, int k, mt19937& rng){
    Frame b=a;
    if(k==5)return scene(rng);
    if(k==6)reverse(b.begin(),b.end());
    if(k==7)for(auto& tile:b)reverse(tile.begin(),tile.end()); // distinct layout, matched histograms
    float power=.72f+.2f*(rng()%100)/100.f;
    for(int t=0;t<9;++t)for(int y=0;y<N;++y)for(int x=0;x<N;++x){
        float &p=b[t][y*N+x];
        if(k==0)p=p*.55f+.32f; // affine veil, no clipping
        if(k==1)p=min(1.f,p+power);
        if(k==2 || k==3){
            float s=0;
            for(int j=-3;j<=3;++j)for(int i=-3;i<=3;++i)
                s+=a[t][clamp(y+j,0,N-1)*N+clamp(x+i,0,N-1)];
            p=s/49;
            if(k==3)p=p*(1-power*.8f)+(t==4?.02f:.12f); // local damage darkening and blur
        }
        if(k==4)p=clamp(p*(1-power*.75f)+(t<6?.45f:.16f),0.f,1.f);
    }
    return b;
}
int main(){
    mt19937 rng(220);
    const char* names[]={"veil","flash","blur","damage_blur","local_smoke","new_scene","tile_swap","matched_layout"};
    int count=0;
    for(int k=0;k<8;++k){
        int n=k<5?100:k==7?100:200;
        int cuts=0,vetoes=0,both=0;
        for(int z=0;z<n;++z){
            Frame a=scene(rng), b=effect(a,k,rng);
            auto d=compare(a,b);
            assert(isfinite(d.score) && d.score>=0 && d.score<=1);
            if(k==7)assert(!d.cut); // exactly equal counts, independent of spatial order
            if(k>=5)assert(!d.vetoed);
            cuts+=d.cut;vetoes+=d.vetoed;++count;
            // One decision at N, consumed once at N+1. A fresh cut and a warm-up cannot double-invalidate.
            F5Flow f;
            Present p;
            p.step(f.ReadSceneCut());
            f.mem.bits=d.cut;
            f.cutRecorded_=true;
            p.step(f.ReadSceneCut());
            assert(p.lastReset==d.cut);
            assert(!f.ReadSceneCut() && p.model.n==unsigned(d.cut));
            // Reversal is a new decision from the same transient event, NOT a replay of the first flag.
            if(k<5){
                auto back=compare(b,a);
                f.mem.bits=back.cut;
                f.cutRecorded_=true;
                p.step(f.ReadSceneCut());
                assert(p.model.n==unsigned(d.cut)+unsigned(back.cut));
                both+=p.model.n==2;
            }
            const unsigned resets=p.model.n;
            p.step(f.ReadSceneCut());
            assert(!p.lastReset && resets==p.model.n);
            Present ff;
            ff.mem.bits=bit_cast<unsigned>(d.score);
            ff.sceneReadbackPending=true;
            ff.step(ff.ReadSceneCut());
            assert(ff.lastReset==d.cut);
            ff.step(ff.ReadSceneCut());
            assert(!ff.lastReset && ff.model.n==unsigned(d.cut));
        }
        if(k==0)assert(vetoes>0 && vetoes<cuts);
        if(k>=1 && k<5)assert(vetoes==0 && cuts>0 && both>0);
        if(k==5 || k==6)assert(cuts>=190);
        printf("%-18s pairs=%3d F5_cuts=%3d optional_veto=%3d retained=%3d",names[k],n,cuts,vetoes,cuts-vetoes);
        if(k<5)printf(" cuts_on_entry_and_exit=%3d",both);
        puts("");
    }
    assert(count==1000);
    for(int mask=0;mask<32;++mask){
        Present p;p.lastNeural=mask&16;
        p.step(mask&1,mask&2,mask&4,mask&8);
    }
    for(float s:{.45f,nextafterf(.45f,1.f),NAN,INFINITY,-INFINITY}){
        Present p;p.mem.bits=bit_cast<unsigned>(s);p.sceneReadbackPending=true;
        assert(p.ReadSceneCut()==(s==nextafterf(.45f,1.f)));
    }
    for(int mode=0;mode<2;++mode){
        F5Flow f; Present p;
        f.cutRecorded_=true; f.mem.bits=1;
        p.sceneReadbackPending=true; p.mem.bits=bit_cast<unsigned>(1.f);
        p.change(&f,mode);
        for(unsigned width : {1024,1920,2560,2560,0,1024,1920,1024}){
            if(!width) continue;
            if(mode) { f.cutRecorded_=true; f.mem.bits=1; }
            p.sceneReadbackPending=true;
            p.resize(mode?&f:nullptr);
            // First valid motion after the new size must not consume the old cut.
            unsigned old=p.model.n;
            p.step(mode ? f.ReadSceneCut() : p.ReadSceneCut(), true);
            p.step(false);
            assert(p.model.n==old+1 && !p.lastReset);
        }
        assert(!p.ReadSceneCut());
    }
    auto a=scene(rng);
    assert(!compare(a,a).cut);
    Frame light=a;
    for(auto& tile:light)for(float& x:tile)x*=.9f;
    assert(!compare(a,light).cut);
    puts("PASS cod220: 500 transient + 500 changed layouts, 32 reset combinations, single-use flags, engine switches, reset sizes, still and exposure controls, threshold edges. CPU only.");
}
"""
for key, code in {
    "f5": between(f5, "bool F5Flow::ReadSceneCut()", "bool F5Flow::Record("),
    "size": between(present[present.index("void ResetSize()"):], "flowFrames = 0;", "flowInput.Reset();"),
    "switch": between(present, "if (usedF5 != lastUsedF5)", "// 2.1.14: motion arrives"),
    "ffx": between(present, "bool ReadSceneCut()", "void QueueSceneCut()"),
    "reset": between(present, "if (mochizuki && (sceneCut", "AmdPreSr::Frame f"),
    "bits": between(present, "f.reset = sceneCut;", "lastFlowValid =") + " " +
            between(present, "lastReset = sceneCut;", "if (record && !neuralTimer)"),
    "threshold": between(flow, "float sceneCutThreshold =", ";") + ";",
    "constants": scalar(between(hist, "static const float kStops", "static const uint kCopies")),
    "kernel": scalar(between(hist, "static const float kKernel", "groupshared float gCounted")),
    "bin": scalar(between(hist, "const uint bin =", "InterlockedAdd(gCounts")),
    "smooth": scalar(between(hist, "float v = 1.0;", "GroupMemoryBarrierWithGroupSync();")),
    "kl": scalar(between(hist, "const int shift = int(i)", "InterlockedAdd(State[uint2(i, 18)]")),
    "score": scalar(between(hist, "(uint) ((1.0 - exp(", ");")),
}.items():
    cpp = cpp.replace("@" + key + "@", code)
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "cod220"
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++20", "-I", motion, "-Wall", "-Wextra", "-Werror",
                    "-O2", "-x", "c++", "-", "-o", exe], input=cpp, text=True, check=True)
    subprocess.run([exe], check=True)
