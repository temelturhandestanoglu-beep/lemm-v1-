"""Exercise the shipping rebind predicates, depth eligibility and memory guard without a GPU."""
from pathlib import Path
import subprocess, tempfile
here=Path(__file__).resolve().parents[2]/'OptiScaler/dlssnr/backend/mochizuki_runtime'
runtime=(here/'MochizukiNrRuntime.cpp').read_text()
key=runtime[runtime.index('struct NetworkKey\n'):runtime.index('// Track the actual inputs accepted')]
plane=runtime[runtime.index('    ULONGLONG nextDepthAttempt'):runtime.index('    // What the network for `key` costs')]
swap=runtime[runtime.index('    bool RebindStage('):runtime.index('    bool MayKeep()')]
cpp="""
#include <cassert>
#include <cstdint>
#include <limits>
#include "StagePolicy217.h"
using VkFormat=unsigned;
using UINT=unsigned;
constexpr unsigned VK_FORMAT_UNDEFINED=0;
""" + key + """
#include <mutex>
#include <utility>
#include <atomic>
namespace nr { void logf(const char*,...) {} }
using UINT64=uint64_t;
using ULONGLONG=uint64_t;
constexpr int MZ_NR_JOB_RETIRED=9,DXGI_FORMAT_UNKNOWN=0,DXGI_FORMAT_R32_FLOAT=41,VK_FORMAT_R32_SFLOAT=100;
constexpr UINT64 kVramMarginBytes=64ull<<20,kVramRetryMs=10000;
static UINT64 tick=0;
UINT64 GetTickCount64(){return tick;}
static int fail=0,resources=0;
struct SharedBuffer {
    int resource=0;
    void Create(int,auto&,UINT64){resource=1; ++resources; if(fail==1)throw 1;}
    void Release(int){resources-=resource;resource=0;}
};
struct Image {
    int image=0;
    void Create(auto&,int,UINT,UINT){image=1;++resources;if(fail==2)throw 2;}
    void Release(int){resources-=image;image=0;}
};
struct Geometry { UINT width=2128,height=1200;int depthFormat=0; bool operator==(const Geometry&)const=default; };
struct Footprint {
    UINT64 bytes{};
    Footprint()=default;
    Footprint(int,int b,UINT w,UINT h):bytes(((UINT64(w)*b+255)/256)*256*h){}
};
struct Model {
    bool reno=true,pairReady=true,reuse=false,reuseKey=false;
};
struct Session {
    NetworkKey net;
    Geometry geometry;
    Model model;
    Model* runtime=&model;
    bool result=true,failed=false,deviceLost=false,prepared=false,gridBuild=false;
    bool infoBuilding=false,orphaned=false,untrackedProducer=false,resetPending=false;
    std::mutex submitMutex,jobMutex;
    unsigned jobGen=7,retiredGen=7,infoMaxPasses=1;
    std::atomic<unsigned> historyCount{5},historyBits{3};
    struct {bool active=false;} geometryHold,buildHold;
    struct { unsigned current_id=1,source_id=1;} originValue;
    struct { bool enqueued=true;unsigned state=MZ_NR_JOB_RETIRED;decltype(originValue) origin; } job;
    struct { UINT64 vramBudgetMb=0; } hooks;
    struct {
        bool ok=true;
        UINT64 usage=500ull<<20, budget=2048ull<<20;
        bool Read(UINT64& u,UINT64& b){u=usage;b=budget;return ok;}
    } vram;
    UINT64 NetworkEstimate(const NetworkKey& key){ return (100ull<<20)*key.maxPasses; }
    struct {int device=1;} vk;
    int device=1,depthVk=0;
    Footprint depthFootprint;
    Image depthImage;
    SharedBuffer depthBuffer;
""" + plane + swap + """
};
void verify() {
    Session s;
    s.net.renodx=true;
    for(unsigned n=1;n<=100000;n++){
        NetworkKey next=s.net;
        next.maxPasses=3-s.net.maxPasses;
        s.historyCount=9;s.historyBits=15;s.resetPending=false;
        assert(s.RebindStage(next,s.geometry));
        assert(s.stageSwitches==n && s.net==next && s.infoMaxPasses==next.maxPasses && s.resetPending);
        assert(!s.historyCount && !s.historyBits && s.runtime==&s.model);
    }
    auto next=s.net;next.maxPasses=2;
    auto deny=[&](auto& v,auto t){auto old=v;v=t;assert(!s.RebindStage(next,s.geometry));v=old;};
    deny(s.model.pairReady,false);deny(s.model.reuseKey,true);deny(s.model.reuse,true);
    deny(s.gridBuild,true);deny(s.infoBuilding,true);deny(s.geometryHold.active,true);deny(s.failed,true);
    deny(s.buildHold.active,true);deny(s.job.enqueued,false);deny(s.deviceLost,true);deny(s.orphaned,true);
    deny(s.job.origin.source_id,0);deny(s.retiredGen,4);deny(s.untrackedProducer,true);deny(s.job.state,0);
    deny(s.vram.ok,false);deny(s.hooks.vramBudgetMb,600);deny(s.vram.usage,0);
    assert(s.net.maxPasses==1 && s.stageSwitches==100000);
    for(fail=1;fail<=2;++fail){
        assert(!s.TryBoostPlane() && !resources && !s.geometry.depthFormat);
        assert(!s.TryBoostPlane() && !resources);
        tick+=kVramRetryMs;
    }
    fail=0;
    assert(s.TryBoostPlane() && resources==2 && s.geometry.depthFormat==41);
    for(unsigned i=0;i<10000;i++) assert(s.TryBoostPlane() && resources==2);
    s.depthBuffer.Release(1);s.depthImage.Release(1);assert(!resources);
}
using namespace DlssNr::Stage217;
int main() {
    verify();
    NetworkKey a{};
    a.width=a.renoWidth=2128; a.height=a.renoHeight=1200; a.renodx=true; a.format=37;
    for(int i=0;i<100000;++i){
        auto b=a; b.maxPasses=3-a.maxPasses;
        assert(SameModel(a,b));
        assert(!SameModel(a,a));
        auto c=b; c.firstPass=true; assert(!SameModel(a,c));
        c=b; c.layers=3; assert(!SameModel(a,c));
        c=b; c.renodx=false; assert(!SameModel(a,c));
        c=b; c.renoWidth+=1; assert(!SameModel(a,c));
        c=b; c.hist16=false; assert(!SameModel(a,c));
        c=b; c.linearNits+=.1f; assert(!SameModel(a,c));
        c=b; c.linear=true; assert(!SameModel(a,c));
        c=b; c.sourceEncoding=4; assert(!SameModel(a,c));
        c=b; c.original=true; assert(!SameModel(a,c));
        c=b; c.experimental=true; assert(!SameModel(a,c));
        c=b; c.format=44; assert(!SameModel(a,c));
        c=b; c.maxPasses=3; assert(!SameModel(a,c));
        a=b;
    }
    for(uint64_t i=1;i<=200000;i++){
        auto cap=Room(i,200000,0,100);
        auto limited=Room(i,200000,100000,100);
        assert(cap==(i+100<180000 ? 179900-i : 0));
        assert(limited==(i+100<90000 ? 89900-i : 0));
        assert(Room(i,200000,300000,100)==cap);
    }
    assert(!Room(0,200000,0,100) && !Room(7,0,200000,100));
    assert(!Room(1,UINT64_MAX,0,UINT64_MAX));
    for(unsigned mode=0;mode<2;mode++) for(unsigned method=0;method<5;method++)
    for(unsigned slots=1;slots<=8;slots++) for(unsigned preset=1;preset<=2;preset++)
    for(float strength:{1.f,2.f,2.01f,3.f,4.f,std::numeric_limits<float>::quiet_NaN()}){
        const bool expected=mode==1&&method==0&&slots==2&&preset==2&&strength>2.f&&strength<=3.f;
        assert(BoostDepth(mode,method,slots,preset,strength)==expected);
    }
}
"""
with tempfile.TemporaryDirectory() as tmp:
    out=Path(tmp)/'stage'
    subprocess.run(['g++','-std=c++20','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all','-no-pie','-I',here,'-x','c++','-','-o',out],
                   input=cpp,text=True,check=True)
    subprocess.run([out],check=True)
print('PASS 100000 real policy rebinds, guide rollback/reuse, 100000 key changes with mismatch controls, 200000 budgets, 960 depth eligibility cases')
