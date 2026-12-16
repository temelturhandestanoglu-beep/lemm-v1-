"""Test actual frame budget / recovery decisions against a fake D3D12 resource and VRAM counter."""
from pathlib import Path
import subprocess
import sys
import tempfile

runtime = Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrRuntime.cpp'
src = (Path(sys.argv[1]) if len(sys.argv) == 2 else runtime).read_text(encoding='utf-8')


def cut(a, b):
    i = src.index(a)
    return src[i:src.index(b, i)]


cpp = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <vector>
using UINT = unsigned;
using UINT64 = uint64_t;
using ULONGLONG = uint64_t;
using VkFormat = UINT;
using DXGI_FORMAT = UINT;
constexpr UINT DXGI_FORMAT_UNKNOWN=0, VK_FORMAT_UNDEFINED=0, D3D12_TEXTURE_DATA_PITCH_ALIGNMENT=256;
constexpr UINT64 MB=1ull<<20, kVramMarginBytes=64*MB, kFramePixelBytes=48, kVramRetryMs=10000;
constexpr double kVramBudgetShare=.9;
namespace nr { void logf(const char*, ...) {} }
struct Format { UINT bytes; };
Format MotionFormat(UINT n) {return {n};}
Format DepthFormat(UINT n) {return {n};}
Format ColourFormat(UINT n) {return {n};}
struct D3D12_RESOURCE_DESC {
    UINT64 Width=1920;
    UINT Height=1080;
    bool operator==(const D3D12_RESOURCE_DESC&)const=default;
};
struct ID3D12Resource { D3D12_RESOURCE_DESC desc; };
@geometry@
D3D12_RESOURCE_DESC ResultDesc(ID3D12Resource* c,const Geometry&) {return c->desc;}
bool SameDesc(D3D12_RESOURCE_DESC a,D3D12_RESOURCE_DESC b){return a==b;}
ULONGLONG GetTickCount64(){return 0;}
struct FrameBuffers { Geometry geometry; D3D12_RESOURCE_DESC resultDesc; void Release(int) {} };
struct NrError {enum Kind {DeviceLost,Other};};
auto KindOf(const std::exception&) {return NrError::Other;}
auto KindName(NrError::Kind){return "test";}
struct Hold {
    bool blocked=false;
    std::string message;
    bool Holds(const Geometry&,ULONGLONG){return blocked;}
    void Refused(const Geometry&, const char*) {blocked=true;}
    ULONGLONG Failed(const Geometry&,NrError::Kind,const char*,bool){return 0;}
};
struct Session {
    struct {UINT64 vramBudgetMb=0;} hooks;
    struct {int device=0;} vk;
    struct {
        int reads=0;
        UINT64 usage=890*MB;
        bool known=true;
        bool Read(UINT64& u,UINT64& b) {
            ++reads;
            if (!known) return false;
            u=usage;b=1000*MB;return true;
        }
    } vram;
    Hold buildHold,geometryHold;
    Geometry net;
    std::unique_ptr<FrameBuffers> prepared;
    std::unique_ptr<int> runtime = std::make_unique<int>(42);
    std::vector<int> buried;
    std::mutex submitMutex;
    bool lose=false, releasing=false, unknown=false;
    UINT64 freed=210*MB;
    int drains=0, made=0, used=0, errors=0;
    void Drain() {
        ++drains;
        if(lose)throw std::runtime_error("lost device");
        if(!buried.empty()||releasing)vram.usage-=freed;
        buried.clear();vram.known=!unknown;
    }
    bool Releasing() {return releasing;}
    void NoteError(const char*) {++errors;}
    void Measured(Geometry,UINT64) {}
    void CreateGeometry(Geometry,ID3D12Resource*) {++made;}
    void UseBuffers(FrameBuffers&) {++used;}
    void ReleaseGeometry() {}
    @cost@
    @admit@
    @recover@
};
template <class S>
UINT64 frame(const Geometry& g,D3D12_RESOURCE_DESC d){
    if constexpr(requires { S::FrameBytes(g,d); })return S::FrameBytes(g,d);
    else return S::FrameBytes(g);
}
static Geometry shape(UINT w,UINT h,UINT c,UINT m){
    Geometry g;
    g.width=g.motionWidth=w;
    g.height=g.motionHeight=h;
    g.colourFormat=c;g.motionFormat=m;
    return g;
}
int main(){
    ID3D12Resource c;
    Geometry g=shape(1920,1080,4,4);
    std::string why;
    auto small=shape(320,180,4,4);
    auto wide=shape(1280,720,8,8);
    wide.bucketed=true;
    wide.motionWidth=3840;wide.motionHeight=2160;
    auto first=shape(1280,720,16,8);
    first.firstPass=true;
    printf("frame MiB: 320x180 %.3f, 720p with 4K render targets and vectors %.3f, FP32+first %.3f\n",
        frame<Session>(small,{320,180})/double(MB),frame<Session>(wide,{3840,2160})/double(MB),
        frame<Session>(first,{3840,2160})/double(MB));
    Session recovery;
    auto* active=recovery.runtime.get();
    recovery.buried={1};
    const bool ok=recovery.MakeGeometry(g,&c,why);
    printf("pressure after resize: retained=%d made=%d drains=%d retry=%d\n",int(recovery.runtime.get()==active),
           recovery.made,recovery.drains,int(recovery.buildHold.blocked));
    fflush(stdout);
    assert(ok && recovery.runtime.get()==active && recovery.made==1 && recovery.drains==1);
    assert(!recovery.buildHold.blocked && !recovery.errors && why.empty());
    assert(frame<Session>(small,{320,180}) >= 48*MB + 320*180*12);
    assert(frame<Session>(wide,{3840,2160}) >= 3840ull*2160*8*3 + 32*MB);
    assert(frame<Session>(first,{3840,2160}) >= 3840ull*2160*32 + 64*MB);
    int tests=0;
    for(UINT cBytes:{2u,4u,8u,16u})for(UINT m:{0u,4u,8u,16u})for(UINT d:{0u,2u,4u})
    for(UINT scale:{1u,2u,3u})for(UINT w:{319u,1280u,1920u,2160u,3840u,4096u})
    for(bool bucket:{false,true}) for(bool fp:{false,true})for(bool extra:{false,true}){
        auto q=shape(w, w/2,cBytes,m);
        q.depthFormat=d;q.bucketed=bucket;q.firstPass=fp;q.netFormat=extra;
        q.motionWidth*=scale;q.motionHeight*=scale;
        const UINT64 area=UINT64(q.width)*q.height;
        const UINT64 target=area*scale*scale;
        const UINT64 old=area*(48+(bucket?m:0)+(fp?32:0)+(extra?8:0)+2*d);
        const UINT64 floor=(3*area+target)*cBytes+2*target*m+area*(2*d+(bucket?m:0)+(extra?8:0))
                           +(fp?(area+target)*16:0);
        const auto got=frame<Session>(q,{q.motionWidth,q.motionHeight});
        assert(got>=old && got>=floor);
        ++tests;
    }
    // One drain at most, both strong and weak recovery and a disappearing budget query.
    for(int i=0;i<10000;i++){
        Session s;
        s.unknown=(i%11)==0;
        if(i%2)s.buried={1};
        else s.releasing=true;
        s.freed=(i%2==0 || i%3==0)?220*MB:10*MB;
        auto* before=s.runtime.get();
        const bool expect=!s.unknown && s.freed>100*MB;
        assert(s.MakeGeometry(g,&c,why)==expect);
        assert(s.drains==1 && s.made==int(expect));
        assert((s.runtime.get()==before)==expect && s.buildHold.blocked!=expect);
        if(!expect)assert(!s.runtime && why.find("insufficient VRAM")!=std::string::npos);
    }
    Session low;
    assert(!low.MakeGeometry(g,&c,why) && low.drains==1 && !low.runtime && low.buildHold.blocked);
    Session lost;lost.lose=true;lost.buried={1};
    try{lost.MakeGeometry(g,&c,why);assert(false);}catch(const std::runtime_error&){}
    assert(lost.drains==1 && !lost.made && lost.runtime);
    Session ready;
    ready.prepared=std::make_unique<FrameBuffers>();
    ready.prepared->geometry=g;
    assert(ready.MakeGeometry(g,&c,why) && ready.used==1 && !ready.made && !ready.drains && !ready.vram.reads);
    Session normal;normal.vram.usage=150*MB;
    assert(normal.MakeGeometry(g,&c,why) && normal.made==1 && !normal.drains && normal.vram.reads==1);
    Session reject;reject.vram.usage=810*MB;
    ID3D12Resource sm{{320,180}};
    assert(!reject.MakeGeometry(small,&sm,why) && !reject.made);
    printf("PASS VRAM212 %d geometry budgets, 10000 pressure recoveries/refusals, loss, prepared and normal paths\n",tests);
}
"""
for key, a, b in [
    ("geometry", "struct Geometry\n{", "// A file's bytes;"),
    ("cost", "    static UINT64 FrameAllowance(" if "static UINT64 FrameAllowance(" in src else "    static UINT64 FrameBytes(", "    // A network measured:"),
    ("admit", "    bool VramAdmits(", "    // Passthrough k's copy"),
    ("recover", "    // The network goes because the VRAM check", "    // The blit a bucket makes"),
]:
    cpp = cpp.replace('@'+key+'@',cut(a,b))
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / "budget"
    subprocess.run(["g++", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror", "-pthread", "-no-pie",
                    "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-x", "c++", "-", "-o", exe],
                   input=cpp.encode(), check=True)
    subprocess.run([exe], check=True)
