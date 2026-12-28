"""AC4's three working grids. Run the actual decision code with a controlled async builder and VRAM query."""
from pathlib import Path
import os, subprocess, tempfile

root = Path(__file__).resolve().parents[2] / 'OptiScaler' / 'dlssnr'
runtime = (root / 'backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text(encoding='utf-8')
present = (root / 'amd/PresentExperimental.h').read_text(encoding='utf-8')
backend = (root / 'backend/MochizukiBackend.cpp').read_text(encoding='utf-8')
assert 'mochizuki->HoldPresentGrid(' in present, '2.1.9 switches the working extent before the network is ready'
assert 'MochizukiNrHoldPresentGrid' in backend and 'MochizukiNrHoldPresentGrid' in runtime
assert 's->EnsureFrameNetwork(key, g, colour, why)' in runtime
assert present.index('mochizuki->HoldPresentGrid(') < present.index('const bool gridChanged') < present.index('foveation->Warp(')
assert ('if (modified)\n            Compose(back, backState, result, !foveated && result == runtimeAnswer, resultState);'
        in present)
# 2.1.14: the result's state for the BGRA8 draw: NON_PIXEL_SHADER_RESOURCE unless the image guard replaced it.
assert present.count('D3D12_RESOURCE_STATES resultState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;') == 1
assert ('if (result != nrAnswer)\n                    resultState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE |\n'
        '                                  D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;') in present
# 2.1.14: a foveated frame's unwarped answer is never copied as the runtime's own (ComposeCopies).
assert present.index('ID3D12Resource* const runtimeAnswer = result;') < present.index('result = foveation->Unwarp(')

def extract(start, end):
    i = runtime.index(start)
    return runtime[i:runtime.index(end, i)]

logic = extract('    bool HoldPresentGrid(', '    // The build for buildKey, on the builder thread')
assert 'Drain(' not in logic and 'wait_for(' not in logic and 'std::try_to_lock' in logic
src = r"""
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
using UINT = unsigned;
using UINT64 = uint64_t;
constexpr UINT64 kVramMarginBytes = 64ull<<20;
constexpr UINT DXGI_FORMAT_R32G32_FLOAT=16, DXGI_FORMAT_UNKNOWN=0, DXGI_FORMAT_R8G8B8A8_UNORM=28, DXGI_FORMAT_R16G16_FLOAT=34;
using DXGI_FORMAT=unsigned;
constexpr UINT DXGI_FORMAT_B8G8R8A8_UNORM=87;
struct Format{UINT vk;};
Format ColourFormat(UINT f){assert(f==28 || f==87);return {f==28?37u:44u};}
struct Geometry {
    UINT width=2560,height=1440,colourFormat=28,motionWidth=2560,motionHeight=1440,motionFormat=34;
    UINT depthFormat=0;
    bool bucketed=false,firstPass=false;
    bool operator==(const Geometry&) const=default;
};
struct NetworkKey {
    UINT width=2560,height=1440,renoWidth=2560,renoHeight=1440;
    UINT format=37;
    bool renodx=true,linear=false;
    bool operator==(const NetworkKey&) const=default;
};
struct Desc { UINT Width=2560,Height=1440,Format=28; bool operator==(const Desc&) const=default; };
struct ID3D12Resource { Desc GetDesc(){return {};} };
Desc ResultDesc(ID3D12Resource*,const Geometry& g){return {g.width,g.height,g.colourFormat};}
bool SameDesc(Desc a,Desc b){return a==b;}
struct FrameBuffers {Geometry geometry;Desc resultDesc;void Release(int){}};
namespace nr { void logf(const char*,...){} }
struct NrError {enum Kind {Invalid,DeviceLost};NrError(Kind,const char*){}};
UINT64 GetTickCount64(){return 1;}
struct Session {
 struct {bool active=false; bool Holds(NetworkKey,UINT64){return active;}
    void Failed(NetworkKey,NrError::Kind,const char*){active=true;}
    void Refused(NetworkKey,const char*){active=true;}} buildHold;
 struct {int queue=0,buildQueue=1,device=0;} vk;
 struct {void join(){}} builder;
 bool failed=false,building=false,buildDone=false,infoBuilding=false;
 bool gridBuild=false,gridWait=false,gridStale=false;
 std::mutex buildMutex;
 std::string fp16Off;
 NrError::Kind buildErrorKind=NrError::Invalid;
 const char* buildError="injected";
 UINT64 buildBaseUsage=0;
 UINT64 budget=11805ull<<20;
 bool known=true;
 ID3D12Resource texture;
 ID3D12Resource* result=&texture;
 NetworkKey net,buildKey;
 Geometry geometry;
 std::unique_ptr<int> runtime=std::make_unique<int>(1),built;
 std::unique_ptr<FrameBuffers> pending,builtBuffers;
 int launches=0,retired=0,installed=0;
 void ReleaseLater(std::unique_ptr<int>,UINT64){retired++;}
 UINT64 NetworkBytes(NetworkKey){return 3000ull<<20;}
 UINT64 FrameBytes(Geometry g){return UINT64(g.width)*g.height*64;}
 bool VramAdmits(UINT64 bytes,UINT,UINT,const char*,std::string&,UINT64* use){*use=known?1:0;return bytes<=budget;}
 bool Serves(NetworkKey k){return runtime && k.width==net.width && k.height==net.height && k.format==net.format;}
 void StartBuild(std::unique_ptr<int> old,UINT64,std::unique_ptr<FrameBuffers> f,bool keep){
    assert(!old && keep && !building && f); launches++; building=true; pending=std::move(f);
 }
 void done(int status=0){
    assert(building);buildDone=true;
    if(status!=1)built=std::make_unique<int>(42);
    if(!status)builtBuffers=std::move(pending);
 }
 bool EnsureNetwork(const NetworkKey& k,const Geometry& g,ID3D12Resource*,std::string&){
    if(building) {
       assert(buildDone && built && builtBuffers && buildKey==k && builtBuffers->geometry==g);
       runtime=std::move(built);builtBuffers.reset();geometry=g;net=buildKey;installed++;
       building=buildDone=false;
    }
    return Serves(k);
 }
 @LOGIC@
 bool frame(UINT w=0,UINT h=0,bool changeModel=false,UINT target=0){
    auto g=geometry;
    auto k=net;
    if(target){g.colourFormat=target;k.format=ColourFormat(target).vk;}
    if(changeModel)k.linear=!k.linear;
    if(w){k.width=k.renoWidth=g.width=g.motionWidth=w;k.height=k.renoHeight=g.height=g.motionHeight=h;}
    std::string why;
    return EnsureFrameNetwork(k,g,&texture,why);
 }
 bool request(UINT w=2240,UINT h=1344) { return HoldPresentGrid(net.width,net.height,w,h,net.width==2560 ? 2560ull*1440*8 : 0); }
};
int main(){
 // CoD2, single BGRA swapchain. A jitter-adjusted guide is RG32F on BOTH sides of the warp.
 // Replay the actual build lengths without waiting on wall clocks. No padding or stale image reuse.
 Session cod;
 cod.geometry.colourFormat=87; cod.net.format=44; cod.geometry.motionFormat=16;
 for(int i=0;i<2;++i){
    const UINT target=i ? 87 : 28, w=i ? 2560 : 2240, h=i ? 1440 : 1344;
    auto req=[&](){return cod.HoldPresentGrid(cod.net.width,cod.net.height,w,h,i ? 0 : 2560ull*1440*8,target);};
    const auto old=cod.runtime.get();
    for(int n=0;n<(i ? 140 : 136);++n) assert(req() && cod.frame() && cod.runtime.get()==old);
    cod.done();
    assert(cod.builtBuffers->geometry.motionFormat==16);
    assert(!req() && cod.frame(w,h,false,target) && cod.runtime.get()!=old);
    assert(cod.geometry.motionFormat==16 && cod.geometry.motionWidth==w && cod.geometry.motionHeight==h);
 }
 assert(cod.installed==2 && !cod.retired && cod.launches==2);
 for(int i=0;i<5;i++){
    Session no; no.geometry.motionFormat=16;
    if(i==0) no.geometry.motionFormat=41;
    if(i==1) no.geometry.motionWidth--;
    if(i==2) no.known=false;
    if(i==3) no.vk.buildQueue=no.vk.queue;
    if(i==4) no.geometry.bucketed=true;
    assert(!no.HoldPresentGrid(2560,1440,2240,1344,0,28) && !no.launches);
 }
 std::puts("CoD2 typed RG32F: 276 fresh old-grid frames, 2 switches, no missing results (builder replay)");
 // DX9 swaps the native BGRA8 input for the warped RGBA8 image. Never exchange red and blue.
 Session dx;
 dx.geometry.colourFormat=87;dx.net.format=44;
 for(int i=0;i<100;++i){
    const UINT target=i%2 ? 87 : 28, w=i%2 ? 2560 : 2240, h=i%2 ? 1440 : 1344;
    auto req=[&](){return dx.HoldPresentGrid(dx.net.width,dx.net.height,w,h,i%2 ? 0 : 2560ull*1440*8,target);};
    const auto old=dx.runtime.get();
    for(int n=0;n<71;++n) assert(req() && dx.frame() && dx.runtime.get()==old);
    dx.done();
    assert(dx.builtBuffers->resultDesc.Format==target);
    assert(!req() && dx.frame(w,h,false,target) && dx.runtime.get()!=old);
    assert(dx.geometry.colourFormat==target && dx.net.format==ColourFormat(target).vk);
 }
 assert(dx.installed==100 && !dx.retired && dx.launches==100);
 assert(!dx.HoldPresentGrid(2560,1440,2240,1344,0,10));
 dx.known=false;
 assert(!dx.HoldPresentGrid(2560,1440,2240,1344,2560ull*1440*8,28));
 std::puts("BGRA8: 100 swaps, 7100 retained frames, format and unknown budget vetoes");
 int kept=0;
 for(int n=1;n<=300;n++){
    Session s;
    for(auto shape:{std::pair{2240u,1344u},std::pair{1984u,1216u},std::pair{2560u,1440u}}){
      const auto [w,h]=shape;
      const auto prior=s.runtime.get();
      for(int i=0;i<n;i++){
        assert(s.request(w,h));
        if(i+1==n && n%2)s.done(); // completion races the current frame
        assert(s.frame() && s.runtime.get()==prior);
        kept++;
      }
      if(n%2==0)s.done();
      assert(!s.request(w,h));
      assert(s.frame(w,h) && s.runtime.get()!=prior && !s.gridBuild);
    }
    assert(s.installed==3 && s.launches==3 && !s.retired);
 }
 for(int i=0;i<10;i++) {
    Session s;
    if(i==0)s.vk.buildQueue=s.vk.queue;
    if(i==1)s.known=false;
    if(i==2)s.budget=10<<20;
    if(i==3)s.geometry.depthFormat=41;
    if(i==4)s.geometry.motionFormat=16;
    if(i==5)s.geometry.bucketed=true;
    if(i==6)s.geometry.firstPass=true;
    if(i==7)s.geometry.colourFormat=87;
    if(i==8)s.net.renoWidth=1440;
    if(i==9)s.result=nullptr;
    assert(!s.request() && !s.launches);
 }
 // The first foveated frame needs a full-resolution FP16 output in addition to the three warp targets.
 Session tight;
 tight.budget=(3000ull<<20)+2240ull*1344*(64+12)+kVramMarginBytes+2560ull*1440*8-1;
 assert(!tight.request() && !tight.launches);
 tight.budget++;
 assert(tight.request() && tight.launches==1);
 for(int err=1;err<=2;err++){
    Session s;auto old=s.runtime.get();
    assert(s.request() && s.frame());s.done(err);
    assert(s.request() && s.frame() && s.runtime.get()==old && !s.gridBuild && s.buildHold.active);
    assert(s.request() && s.frame() && s.launches==1);
 }
 Session model;
 assert(model.request() && model.frame());
 assert(model.request() && model.frame(0,0,true));
 model.done();
 assert(model.request() && model.frame(0,0,true));
 assert(model.runtime && model.retired==1 && !model.installed && !model.gridBuild);
 Session cancel;
 assert(cancel.request() && cancel.frame());cancel.done();
 assert(cancel.frame() && cancel.retired==1 && cancel.installed==0 && !cancel.gridBuild);
 Session resize;
 assert(!resize.request(1920,1080) && !resize.request(0,0) && !resize.request(16385,700));
 assert(!resize.launches);
 Session interrupted;
 assert(interrupted.request() && interrupted.frame());
 assert(interrupted.request(1984,1216) && interrupted.frame());
 assert(!interrupted.frame(1920,1080)); // never serve the current network at a mismatched geometry
 interrupted.done();
 assert(interrupted.frame() && interrupted.retired==1 && !interrupted.installed);
 Session replace;
 assert(replace.request() && replace.frame());replace.done();
 assert(replace.request(1984,1216) && replace.frame() && replace.retired==1);
 assert(replace.request(1984,1216) && replace.frame());replace.done();
 assert(!replace.request(1984,1216) && replace.frame(1984,1216) && replace.installed==1);
 Session lost;
 assert(lost.request() && lost.frame());lost.done(1);lost.buildErrorKind=NrError::DeviceLost;
 try{lost.frame();assert(false);}catch(const NrError&){}
 std::printf("AC4: 900 swaps, %d current frames retained; cancellation, replacement, errors and 13 fallback checks passed.\n",kept);
}
""".replace('@LOGIC@',logic)
with tempfile.TemporaryDirectory() as d:
    exe = str(Path(d) / 'fov')
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++20','-O2','-Wall','-Wextra','-Werror',
                    '-fsanitize=address,undefined','-fno-sanitize-recover=all','-no-pie','-x','c++','-','-o',exe],
                   check=True,input=src,text=True)
    subprocess.run([exe],check=True)
