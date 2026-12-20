"""Exercise production XeFG evidence, readback and deferred UI tag with D3D12 doubles."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv
import subprocess
import sys
from run import CXX, cut

root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
sdk = root / 'OptiScaler'
source = (sdk / 'framegen/xefg/XeFG_Dx12.cpp').read_text(encoding='utf-8-sig')
for name in ['HudlessProbe', 'TranslucentHud']:
    assert 'FGXeFG' + name + ' { false }' in (sdk / 'Config.h').read_text(encoding='utf-8-sig')
    config = (sdk / 'Config.cpp').read_text(encoding='utf-8-sig')
    assert f'readBool("XeFG", "{name}")' in config and f'SetValue("XeFG", "{name}"' in config
    assert name + '=auto' in (root / 'OptiScaler.ini').read_text(encoding='utf-8-sig')
methods = cut(source, 'void XeFG_Dx12::ObserveHud22(', 'bool XeFG_Dx12::Present()')
entry = source[source.index('bool XeFG_Dx12::Present()'):source.index('bool XeFG_Dx12::SetResource(')]
assert entry.index('ObserveHud22(fIndex)') < entry.index('_renderUI->Dispatch(')
assert 'closeResult != S_OK || FAILED(signal)' in entry
assert source.index('TagUi22(fIndex, willDispatchFrame)') < source.index('XeFGProxy::TagFrameConstants()(')
assert '_hudComposition22 = _uiComposition && uiResult == XEFG_SWAPCHAIN_RESULT_SUCCESS' in source
probe = (sdk / 'dlssnr/HudProbe22_Dx12.h').read_text()
assert not any(s in probe + methods for s in ('WaitFor', 'SetEventOnCompletion', 'Flush(', 'CopyResource(',
                                             'ExecuteCommandLists(', 'SetUiCompositionState('))
cpp = r"""
#include <array>
#include <cassert>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <compare>
#include <memory>
#include <shared_mutex>
#include <mutex>
#include <optional>
#include <map>
#define LOG_WARN(...) ((void)0)
#define LOG_INFO(...) ((void)0)
#define FAILED(x) ((x) < 0)
#define SUCCEEDED(x) ((x) >= 0)
#define IID_PPV_ARGS(x) (x)
using UINT=unsigned; using UINT64=uint64_t; using DXGI_FORMAT=int; using D3D12_RESOURCE_STATES=int;
constexpr int D3D12_TEXTURE_DATA_PLACEMENT_ALIGNMENT=512,D3D12_TEXTURE_DATA_PITCH_ALIGNMENT=256,
 D3D12_HEAP_TYPE_READBACK=1,D3D12_RESOURCE_DIMENSION_BUFFER=2,D3D12_TEXTURE_LAYOUT_ROW_MAJOR=3,
 D3D12_HEAP_FLAG_NONE=0,D3D12_RESOURCE_STATE_COPY_DEST=6,D3D12_RESOURCE_BARRIER_TYPE_TRANSITION=7,
 D3D12_RESOURCE_STATE_COPY_SOURCE=8,D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX=9,
 D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT=10,D3D12_RESOURCE_DIMENSION_TEXTURE2D=11,
 DXGI_FORMAT_R8G8B8A8_UNORM=12,DXGI_FORMAT_B8G8R8A8_UNORM=13,D3D12_RESOURCE_STATE_PRESENT=0;
struct D3D12_HEAP_PROPERTIES {int type;};
struct D3D12_RESOURCE_DESC {
    int Dimension=11,Layout=0; UINT Width=1920, Height=1080,DepthOrArraySize=1,MipLevels=1;
    struct {UINT Count=1;} SampleDesc;
    int Format=12;
};
struct D3D12_RANGE {size_t Begin,End;};
struct D3D12_BOX {UINT left,top,front,right,bottom,back;};
struct ID3D12Device;
struct ID3D12Resource {
    D3D12_RESOURCE_DESC desc{};
    ID3D12Device* owner{};
    int state=0,maps=0;bool broken=false;
    uint8_t bytes[65536]{};
    D3D12_RESOURCE_DESC GetDesc(){return desc;}
    int GetDevice(ID3D12Device** at){*at=owner;return 0;}
    int Map(int,D3D12_RANGE* r,void** ptr){
        assert(r->Begin==0 && (r->End==40960 || r->End==61440));
        *ptr=bytes;++maps;return broken?-1:0;
    }
    void Unmap(int,D3D12_RANGE* r){assert(r->Begin==0 && r->End==0);}
};
namespace Microsoft::WRL {
template<class T> struct ComPtr {
 T* p{};
 T* Get()const{return p;} T** operator&(){return &p;}
 T* operator->()const{return p;} explicit operator bool()const{return p;}
 T* Detach(){auto* a=p;p=nullptr;return a;}
};
}
namespace DeferredRelease { static int releases=0;void Release(ID3D12Resource*& r){++releases;r=nullptr;} }
struct ID3D12Device {
 ID3D12Resource data;
 int CreateCommittedResource(D3D12_HEAP_PROPERTIES* h,int,D3D12_RESOURCE_DESC* d,int state,void*,ID3D12Resource** r){
   assert(d->Width==61440 && h->type==1 && state==6);*r=&data;return 0;
 }
};
struct D3D12_RESOURCE_BARRIER {
 int Type; struct { ID3D12Resource* pResource;UINT subresource;int StateBefore, StateAfter;} Transition;
};
struct D3D12_TEXTURE_COPY_LOCATION {
 ID3D12Resource* pResource;int Type;
 struct {UINT64 Offset; struct {DXGI_FORMAT format;UINT Width, Height, Depth, RowPitch;} Footprint;} PlacedFootprint;
};
struct ID3D12GraphicsCommandList {
 unsigned copies=0,barriers=0;
 void ResourceBarrier(int n,D3D12_RESOURCE_BARRIER* b){
    assert(n==1 && b->Type==7 && b->Transition.subresource==0);
    auto& t=b->Transition; assert(t.pResource->state==t.StateBefore);
    t.pResource->state=t.StateAfter; ++barriers;
 }
 void CopyTextureRegion(D3D12_TEXTURE_COPY_LOCATION* dst,int,int,int,D3D12_TEXTURE_COPY_LOCATION* src,const D3D12_BOX* box){
    const auto fp=dst->PlacedFootprint; const auto d=src->pResource->desc;
    assert(src->pResource->state==8 && fp.Offset%512==0 && fp.Offset+512<=61440);
    assert(src->Type==9 && dst->Type==10 && fp.Footprint.RowPitch==512 && fp.Footprint.format==d.Format);
    assert(fp.Footprint.Width==8 && fp.Footprint.Height==1 && fp.Footprint.Depth==1);
    assert(box->right<=d.Width && box->bottom<=d.Height && box->right==box->left+8 && box->top+1==box->bottom);
    std::memcpy(dst->pResource->bytes+fp.Offset,src->pResource->bytes+fp.Offset%20480,32);++copies;
 }
};
#include "dlssnr/HudProbe22_Dx12.h"
using namespace Hud22;
struct IDXGISwapChain3 {
 ID3D12Resource back; int QueryInterface(IDXGISwapChain3** out){*out=this;return 0;}
 int GetCurrentBackBufferIndex(){return 1;}
 int GetBuffer(int i, ID3D12Resource** out){assert(i==1);*out=&back;return 0;}
};
struct feature_version{int a,b,c;auto operator<=>(const feature_version&) const=default;};
enum class FGInput{Upscaler,DLSSG,FSRFG,FSRFG30,XeFG,NvngxFG};
enum class FG_ResourceValidity{ValidNow,UntilPresent};
enum class FG_ResourceType{Depth,Velocity,HudlessColor,UIColor};
struct Dx12Resource {
 ID3D12Resource *resource{}, *copy{};
 FG_ResourceValidity validity=FG_ResourceValidity::UntilPresent;
 bool waitingExecution=false; UINT left=0,top=0,width=1920,height=1080;int state=4;
 ID3D12Resource* GetResource(){return copy?copy:resource;}
};
struct State {
 FGInput activeFgInput=FGInput::DLSSG;bool fgHudlessCompare=false;
 static State& Instance(){static State s;return s;}
};
struct Config {
 struct Opt{bool on=false;bool value_or_default()const{return on;}};
 Opt FGXeFGTranslucentHud,FGXeFGHudlessProbe,FGDrawUIOverFG,FGDisableHudless,FGDisableUI,FGXeFGUIComposition;
 std::optional<int> FGRectLeft,FGRectTop,FGRectWidth,FGRectHeight;
 static Config* Instance(){static Config c;return &c;}
};
struct Tag {int validity;ID3D12Resource* pResource;struct {UINT x,y;} resourceBase,resourceSize;};
constexpr int XEFG_SWAPCHAIN_RV_UNTIL_NEXT_PRESENT=1,XEFG_SWAPCHAIN_RESULT_SUCCESS=0;
namespace XeFGProxy{
    uint32_t id;unsigned count;bool reject;
    int submit(void*,void* list,uint32_t frame,Tag* ui){
        assert(!list && ui->pResource && ui->validity==1); ++count;id=frame;return reject ? -1:0;
    }
    auto D3D12TagFrameResource(){return &submit;}
}
struct XeFG_Dx12 {
 bool _isActive=true,_waitingNewFrameData=false,_generationOff=false,_countNeedsReinit=false,_guideMisses=false,
      _reset[1]{},_noUi[1]{},_noHudless[1]{},_hudPremul22=true,hdr=false,_hudComposition22=false;
 struct {std::atomic<bool> blocked{false};} _hudlessFormats;
 UINT64 _lastDispatchedFrame=9,_frameCount=10,_uiAllocatorFenceValues[1]{};
 std::optional<UINT> _interpolationLeft[1],_interpolationTop[1];UINT _interpolationWidth[1]{},_interpolationHeight[1]{};
 UINT _width=1920,_height=1080;
 std::shared_mutex _resourceMutex[1];
 std::shared_ptr<Probe> _hud22;
 struct Fence {UINT64 completed=0;UINT64 GetCompletedValue(){return completed;}} f,*_uiFence=&f;
 ID3D12Device d,*_device=&d;int _gameCommandQueue=1;void* _swapChainContext=this;
 IDXGISwapChain3 sc,*_swapChain=&sc;ID3D12Resource h,u;
 ID3D12GraphicsCommandList list;
 bool _uiCommandListResetted[1]{},_uiCommandList[1]{true},_uiCommandAllocator[1]{true};
 std::map<FG_ResourceType,Dx12Resource> _frameResources[1];
 bool guide=true,delivered=false,uiReady=false;
 XeFG_Dx12(){
    sc.back.owner=h.owner=u.owner=&d;h.state=u.state=4;
    _frameResources[0][FG_ResourceType::HudlessColor].resource=&h;
    _frameResources[0][FG_ResourceType::UIColor].resource=&u;
 }
 bool IsPaused(){return false;}bool IsHdr(){return hdr;}int GetIndex(){return 0;}
 bool WaitingExecution(int){return false;}
 bool IsResourceReady(FG_ResourceType t,int){
    if(t==FG_ResourceType::HudlessColor)return delivered;
    if(t==FG_ResourceType::UIColor)return uiReady;
    return guide;
 }
 ID3D12GraphicsCommandList* GetUICommandList(int i){
    assert(_uiAllocatorFenceValues[i]<=f.completed);_uiAllocatorFenceValues[i]=_frameCount;return &list;
 }
 feature_version Version(){return {1,2,2};}
 Tag GetResourceData(FG_ResourceType t,int i){
    auto& r=_frameResources[i][t];return {int(r.validity),r.GetResource(),{r.left,r.top},{r.width,r.height}};
 }
 void ObserveHud22(int);
 void TagUi22(int,UINT64);
 void Tick(){_lastDispatchedFrame=_frameCount++;ObserveHud22(0);}
 void Blend(bool premul,bool full=false){
    for(UINT i=0;i<Patches;++i)for(UINT p=0;p<Pixels;++p){
        unsigned at=i*Probe::Pitch+p*4;
        unsigned alpha=full||i%3==0?128:0;
        for(unsigned k=0;k<3;++k){
            const unsigned raw=220-30*k,bg=45+3*i;
            h.bytes[at+k]=bg;
            u.bytes[at+k]=premul?(raw*alpha+127)/255:raw;
            sc.back.bytes[at+k]=(raw*alpha+bg*(255-alpha)+127)/255;
        }
        u.bytes[at+3]=alpha;
    }
 }
};
@METHODS@
int main(){
    auto x=std::make_unique<XeFG_Dx12>();
    auto& c=*Config::Instance();
    auto inspect=[&](bool ui=true,bool pm=true){return Inspect(x->sc.back.bytes,x->h.bytes,ui?x->u.bytes:nullptr,512,pm);};
    assert(inspect()==Finding::DarkOrFlat);
    for(unsigned i=0;i<Patches;++i){
        std::memset(x->sc.back.bytes+i*512,i<4?255:18,32);
    }
    assert(inspect()==Finding::DarkOrFlat);
    std::memset(x->sc.back.bytes,90,Probe::Plane);assert(inspect()==Finding::DarkOrFlat);
    x->Blend(false);assert(inspect(true,false)==Finding::Translucent && inspect()==Finding::InconsistentUI);
    x->Blend(true,true);assert(inspect()==Finding::DarkOrFlat);
    x->Blend(true);assert(inspect()==Finding::Translucent && inspect(true,false)==Finding::InconsistentUI);
    assert(inspect(false)==Finding::Scene);
    x->sc.back.bytes[4]^=127;assert(inspect()==Finding::InconsistentUI);
    std::memset(x->h.bytes,0,Probe::Plane);assert(inspect()==Finding::EmptyCandidate);
    History h;Pair pair{1,2};
    h.Observe(1,pair,Finding::EmptyCandidate);assert(!h.confirmed);
    h.Observe(8,pair,Finding::DarkOrFlat);assert(!h.confirmed);
    h.Observe(15,pair,Finding::EmptyCandidate);h.Observe(22,pair,Finding::EmptyCandidate);assert(h.confirmed);
    h.Observe(29,pair,Finding::Translucent);assert(!h.confirmed && !h.Supports(30,pair));
    h.Observe(36,pair,Finding::Translucent);assert(h.Supports(37,pair) && !h.Supports(37,{3,4}) && !h.Supports(51,pair));
    h.Observe(43,pair,Finding::Scene);assert(!h.Supports(44,pair));

    x->ObserveHud22(0);assert(!x->_hud22);
    c.FGXeFGHudlessProbe.on=true;
    x->Blend(true);
    State::Instance().activeFgInput=FGInput::Upscaler;x->Tick();assert(!x->_hud22);
    State::Instance().activeFgInput=FGInput::FSRFG;
    x->_reset[0]=true;x->Tick();assert(!x->_hud22);x->_reset[0]=false;
    x->guide=false;x->Tick();assert(!x->_hud22);x->guide=true;
    x->hdr=true;x->Tick();assert(!x->_hud22);x->hdr=false;
    x->h.desc.Width--;x->Tick();assert(!x->_hud22);x->h.desc.Width++;
    x->h.owner=nullptr;x->Tick();assert(!x->_hud22);x->h.owner=&x->d;
    auto& clean=x->_frameResources[0][FG_ResourceType::HudlessColor];
    clean.validity=FG_ResourceValidity::ValidNow;x->Tick();assert(!x->_hud22);
    clean.validity=FG_ResourceValidity::UntilPresent;
    x->_uiCommandListResetted[0]=true;x->Tick();assert(x->list.copies==0);
    x->_uiCommandListResetted[0]=false;
    x->_uiAllocatorFenceValues[0]=1;x->Tick();assert(x->list.copies==0);x->f.completed=1;
    x->Tick();assert(x->list.copies==120 && x->list.barriers==6 && x->h.state==4 && x->u.state==4 && x->sc.back.state==0);
    auto& t=*x->_hud22;
    for(int i=0;i<3;++i)x->Tick();
    assert(!x->d.data.maps && x->list.copies==120);
    x->f.completed=t.fence;x->Tick();assert(x->d.data.maps==1 && t.history.positives==1);
    for(int i=0;i<3;++i)x->Tick();
    assert(t.fence && x->list.copies==240);
    x->f.completed=t.fence;x->Tick();assert(t.history.Supports(x->_frameCount,t.current));
    c.FGXeFGUIComposition.on=true;
    x->delivered=true;x->TagUi22(0,x->_frameCount);assert(!XeFGProxy::count);
    c.FGXeFGTranslucentHud.on=true;x->TagUi22(0,x->_frameCount);assert(!XeFGProxy::count);
    x->_hudComposition22=true;c.FGXeFGTranslucentHud.on=false;
    x->TagUi22(0,x->_frameCount);assert(!XeFGProxy::count);
    c.FGXeFGTranslucentHud.on=true;x->delivered=false;x->TagUi22(0,x->_frameCount);assert(!XeFGProxy::count);
    x->delivered=true;x->TagUi22(0,x->_frameCount-1);assert(!XeFGProxy::count);
    c.FGDrawUIOverFG.on=true;x->TagUi22(0,x->_frameCount);assert(!XeFGProxy::count);c.FGDrawUIOverFG.on=false;
    x->u.desc.Width--;x->_frameResources[0][FG_ResourceType::UIColor].width--;
    x->TagUi22(0,x->_frameCount);assert(!XeFGProxy::count);
    x->u.desc.Width++;x->_frameResources[0][FG_ResourceType::UIColor].width++;
    x->uiReady=true;x->TagUi22(0,x->_frameCount);assert(!XeFGProxy::count);x->uiReady=false;
    x->TagUi22(0,x->_frameCount);assert(XeFGProxy::count==1 && XeFGProxy::id==x->_frameCount);
    XeFGProxy::reject=true;x->TagUi22(0,x->_frameCount);x->TagUi22(0,x->_frameCount);
    assert(t.rejected && XeFGProxy::count==2);
    x->delivered=false;
    x->_reset[0]=true;x->Tick();assert(!t.history.positives);x->_reset[0]=false;
    x->_noUi[0]=true;x->Tick();assert(x->list.copies==320 && t.fence);
    x->_reset[0]=true;x->Tick();x->_reset[0]=false;
    x->f.completed=t.fence;x->Tick();assert(x->d.data.maps==2 && t.fence);
    x->f.completed=t.fence;x->d.data.broken=true;x->Tick();assert(t.stopped && !t.Due());
    auto y=std::make_unique<XeFG_Dx12>();y->Tick();y->f.completed=UINT64_MAX;y->Tick();
    assert(y->_hud22->stopped && !y->d.data.maps);y.reset();assert(DeferredRelease::releases==1);
    puts("PASS matched SDR, alpha modes, empty/fade/logo, live UI only, rejection, copy bounds, fences and reset");
}
"""
assert methods
with TemporaryDirectory() as temp:
    path = Path(temp)
    for header in ['misc/DeferredRelease.h', 'd3d12.h', 'wrl/client.h']:
        f = path / header
        f.parent.mkdir(exist_ok=True)
        f.touch()
    exe = path / 'hud22'
    unit = path / 'hud22.cpp'
    unit.write_text('#include <atomic>\n' + cpp.replace('@METHODS@', methods))
    subprocess.run(CXX + ['-I', str(path), '-I', str(sdk), str(unit), '-o', str(exe)], check=True)
    subprocess.run([exe], check=True)

# Re-score archived F5 transitions by turn direction; do not confuse an
# improvement in one phase with a generally usable anti-ghost rule.
with (root / 'arastirma/akis/gecisler-213.csv').open(newline='') as f:
    data = list(csv.DictReader(f))
for height in ('1440', '2160'):
    rows = {(a['method'], a['scene'], int(a['transition'])): a for a in data
            if a['height'] == height and a['engine'] == 'f5' and a['scene'] != 'unseen'}
    scenes = sorted({s for m, s, t in rows})
    assert len(scenes) == 4
    def phases(method):
        return [sum(int(rows[method, scene, step]['hits']) for scene in scenes) for step in range(1, 5)]
    base, depth = phases('raw'), phases('depth')
    assert phases('hud_sdk') == base and sum(depth) > sum(base)
    assert depth[1] > base[1]
    if height == '2160':
        assert depth[3] < base[3] and depth[0] > base[0]
    for method in ('raw', 'depth', 'camera', 'trusted'):
        hits = phases(method)
        thin = sum(float(rows[method, s, t]['thin']) > float(rows['raw', s, t]['thin'])
                   for s in scenes for t in range(1, 5))
        print(height, method, 'hits', hits, 'total', sum(hits), 'thin regressions', thin, 'of 16')

# FG-only counterexample. The same two real frames and same proposed midframe
# can describe a valid glint on a moving wire or a bright rim on a flat field.
# A clamp to the local endpoint range deletes both signals equally.
for step in (1, 3, 7):
    for background in (0, 30, 128):
        for width in (1, 2):
            previous = [background] * 32
            current = previous.copy()
            proposal = previous.copy()
            proposal[step:step + width] = [235] * width
            clipped = [min(max(z, min(a, b)), max(a, b)) for a, b, z in zip(previous, current, proposal)]
            assert clipped == previous and sum(a != b for a, b in zip(clipped, proposal)) == width
print('PASS 18 paired synthetic highlights and overshoots. Endpoint clamp loses every valid highlight.')
