"""Run the real NGX input gate and HDR exposure copy/retirement on mock D3D12 objects, including 2.1.16."""
import argparse
import re
import subprocess
import tempfile
from pathlib import Path


def cut(text, start, end):
    at = text.index(start)
    return text[at:text.index(end, at)]


parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
args = parser.parse_args()
nr = args.root / 'OptiScaler/dlssnr'
bridge = (nr / 'amd/AmdBridge.cpp').read_text(encoding='utf-8-sig')
backend = (nr / 'backend/MochizukiBackend.cpp').read_text(encoding='utf-8-sig')
logical = (nr / 'submission/LogicalList.h').read_text(encoding='utf-8-sig')
gate = cut(bridge, '    // The render grid:', '    const bool dynamicResolution =')
exposure = cut(backend, 'namespace\n{\nfloat HalfToFloat', 'ID3D12Resource* MochizukiBackend::Record(')
fields = cut(backend, '    static constexpr uint32_t kExposureSlots', '    // MOCHIZUKI_NR_FEATURE_ANY_QUEUE:')
fixed = 'TrackReadback' in logical
if fixed:
    assert 'api->exposureMask = 0;' in cut(backend, 'void MochizukiBackend::ResetHistoryNow()', '\n}')
    assert 'api->discardExposure' in cut(backend, 'void MochizukiBackend::ListRecycled(', '\n}')
    record = cut(backend, 'ID3D12Resource* MochizukiBackend::Record(', '\n}')
    assert record.index('GameExposure(cmd, frame)') < record.index('api->table.PrepareFrame(')
    assert record.index('FinishRecord(cmd,') < record.index('CaptureExposure(cmd, frame)')
    assert 'api->exposureMask = 0;' in cut(record, 'const auto declineFrame', 'if (!cmd')
    assert not any(k in exposure for k in ('->Signal(', 'SetEventOnCompletion', 'WaitForSingleObject', '->Wait('))

cpp = r"""
#include <algorithm>
#include <array>
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <memory>
#include <thread>
#include <vector>
using UINT = unsigned;
using UINT64 = uint64_t;
using ULONGLONG = uint64_t;
using DWORD = unsigned;
using HRESULT = int;
using HANDLE = int;
using DXGI_FORMAT = int;
#define FAILED(hr) ((hr)<0)
#define SUCCEEDED(hr) ((hr)>=0)
#define IID_PPV_ARGS(x) x
#define __uuidof(x) 1
enum { FALSE=0, S_OK=0, E_UNEXPECTED=-3, E_OUTOFMEMORY=-4, E_INVALIDARG=-2, D3D12_FENCE_FLAG_NONE=0,
D3D12_COMMAND_LIST_TYPE_DIRECT, D3D12_RESOURCE_DIMENSION_TEXTURE2D, D3D12_RESOURCE_DIMENSION_BUFFER,
D3D12_HEAP_TYPE_READBACK, D3D12_HEAP_FLAG_NONE, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_COPY_SOURCE,
D3D12_TEXTURE_LAYOUT_ROW_MAJOR, D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX, D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT,
D3D12_RESOURCE_BARRIER_TYPE_TRANSITION, D3D12_TEXTURE_DATA_PLACEMENT_ALIGNMENT=512,
D3D12_TEXTURE_DATA_PITCH_ALIGNMENT=256 };
enum { DXGI_FORMAT_UNKNOWN, DXGI_FORMAT_R32_FLOAT, DXGI_FORMAT_R32G32_FLOAT, DXGI_FORMAT_R32G32B32A32_FLOAT,
DXGI_FORMAT_R16_FLOAT, DXGI_FORMAT_R16G16B16A16_FLOAT, DXGI_FORMAT_R32_TYPELESS, DXGI_FORMAT_R32G32_TYPELESS,
DXGI_FORMAT_R32G32B32A32_TYPELESS, DXGI_FORMAT_R16_TYPELESS, DXGI_FORMAT_R16G16B16A16_TYPELESS,
DXGI_FORMAT_R8G8B8A8_UNORM, DXGI_FORMAT_R8G8B8A8_UNORM_SRGB, DXGI_FORMAT_B8G8R8A8_UNORM,
DXGI_FORMAT_B8G8R8A8_UNORM_SRGB, DXGI_FORMAT_B8G8R8A8_TYPELESS, DXGI_FORMAT_R10G10B10A2_UNORM };
enum { @PARAMS@, NPARAMS };
enum { NVSDK_NGX_Result_Success=0, NVSDK_NGX_DLSS_Feature_Flags_IsHDR=1, NVSDK_NGX_DLSS_Feature_Flags_MVLowRes=2 };
struct IUnknown {
    int refs=1;
    void AddRef() {++refs;}
    void Release(){ assert(refs>0); --refs; }
};
struct D3D12_RESOURCE_DESC {
    int Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;
    UINT64 Width=2048;
    UINT Height=1152, DepthOrArraySize=1, MipLevels=1, Layout=0;
    DXGI_FORMAT Format=DXGI_FORMAT_R32_FLOAT;
    struct { int Count=1; } SampleDesc;
};
struct ID3D12Resource : IUnknown {
    D3D12_RESOURCE_DESC desc;
    float value=1;
    unsigned char data[4096]{};
    D3D12_RESOURCE_DESC GetDesc(){return desc;}
    int Map(int,void*,void** out) { *out=data; return 0; }
};
struct Param {
    UINT v[NPARAMS]{};
    int Get(unsigned which,UINT* out){*out=v[which];return 0;}
};
namespace AmdPreSr {
DXGI_FORMAT ReadFormat(int f){return f;}
struct Frame {
    ID3D12Resource *colour=nullptr,*motion=nullptr,*depth=nullptr,*exposure=nullptr;
    UINT width=0,height=0,motionWidth=0,motionHeight=0,guideWidth=0,guideHeight=0;
    int exposureState=0;
    float preExposure=1,exposureScale=1;
    bool reset=false,frameReuseEligible=true;
};
}
namespace DlssNr::Backend { enum class Kind { Mochizuki }; }
struct State {
    struct Feature { int GetFeatureFlags(){return 0;} } *currentFeature=nullptr;
    static State& Instance(){static State s; return s;}
};
std::atomic<bool> historyBreak=false;
void Message(const char*) {}
bool Bypass(Param* params, AmdPreSr::Frame& f, bool afterUpscale) {
    auto active = DlssNr::Backend::Kind::Mochizuki;
    @GATE@
    (void)reset;(void)settlingWidth;(void)settlingHeight;(void)settlingFormat;(void)settlingScale;(void)settlingSince;
    return false;
}
int failures=0;
void check(bool yes,const char* name) { if(!yes){std::printf("FAIL %s\n",name);++failures;} }
void inputs(){
    ID3D12Resource c,m,e;
    Param p;
    p.v[NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Width]=1920;
    p.v[NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Height]=1080;
    p.v[NVSDK_NGX_Parameter_OutWidth]=3840;
    p.v[NVSDK_NGX_Parameter_OutHeight]=2160;
    auto& flags=p.v[NVSDK_NGX_Parameter_DLSS_Feature_Create_Flags];
    flags=3;
    auto attempt=[&](bool post=false,bool noMV=false){
        AmdPreSr::Frame f;
        f.colour=&c; f.motion=noMV?nullptr:&m; f.exposure=&e;
        historyBreak=false;
        const bool bypass=Bypass(&p,f,post);
        return bypass?0:f.motion?2:1;
    };
    check(attempt()==2 && !historyBreak,"padded render");
    p.v[NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_X]=1;
    check(attempt()==0 && historyBreak,"colour offset invalidates history");
    p.v[NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_X]=0;
    c.desc.Width=1919;
    check(attempt()==0 && historyBreak,"colour width");
    c.desc.Width=2048;
    c.desc.Height=1079;
    check(attempt()==0 && historyBreak,"colour height");
    c.desc.Height=1152;
    m.desc.Height=1079;
    check(attempt()==1,"low-resolution MV bound");
    m.desc.Height=1152;
    m.desc.SampleDesc.Count=2;
    check(attempt()==1,"multisampled MV");
    m.desc.SampleDesc.Count=1;
    flags=1;
    check(attempt()==1,"display MV bound");
    m.desc.Width=4096;m.desc.Height=2176;
    check(attempt()==2,"padded display MV");
    c.desc.Width=4096;c.desc.Height=2176;
    check(attempt(true)==2,"post-SR display MV");
    m.desc.Width=1920;m.desc.Height=1080;flags=3;
    check(attempt(true)==2,"post-SR render MV");
    @OFFSETS@
}
struct D3D12_RESOURCE_BARRIER {
    int Type;
    struct { ID3D12Resource* pResource; int Subresource,StateBefore,StateAfter; } Transition;
};
struct D3D12_HEAP_PROPERTIES { int Type; };
struct D3D12_TEXTURE_COPY_LOCATION {
    ID3D12Resource* pResource;
    int Type;
    struct { UINT64 Offset; struct {int Format, Width, Height, Depth, Pitch;} Footprint; } PlacedFootprint;
};
struct D3D12_BOX {int a,b,c,d,e,f;};
struct ID3D12Fence : IUnknown {
    UINT64 done=0;
    UINT64 GetCompletedValue(){return done;}
    int SetEventOnCompletion(UINT64,HANDLE){assert(false);return -1;}
};
struct ID3D12CommandAllocator : IUnknown {};
struct ID3D12PipelineState {};
struct ID3D12Device;
struct ID3D12CommandList : IUnknown {};
struct ID3D12GraphicsCommandList : ID3D12CommandList {
    void* tracking=nullptr;
    ID3D12Device* dev=nullptr;
    int copies=0,barriers=0,resetRc=0;
    int Close(){return 0;}
    int Reset(ID3D12CommandAllocator*,void*){return resetRc;}
    int QueryInterface(int,void** out){*out=tracking;return tracking?0:-1;}
    int GetDevice(ID3D12Device** out);
    void ResourceBarrier(int,D3D12_RESOURCE_BARRIER*){++barriers;}
    void CopyTextureRegion(D3D12_TEXTURE_COPY_LOCATION* dst,int,int,int,D3D12_TEXTURE_COPY_LOCATION* src,const D3D12_BOX*){
        ++copies;
        assert(dst->PlacedFootprint.Offset<=3584 && !(dst->PlacedFootprint.Offset%512));
        auto* addr=dst->pResource->data+dst->PlacedFootprint.Offset;
        std::memcpy(addr,&src->pResource->value,sizeof(float));
    }
};
struct ID3D12Device : IUnknown {
    ID3D12Resource ring;
    ID3D12Fence fence, more[8];
    int fences=0;
    ID3D12CommandAllocator alloc;
    ID3D12GraphicsCommandList continuation;
    int CreateCommittedResource(void*,int,D3D12_RESOURCE_DESC*,int,void*,ID3D12Resource** out){*out=&ring;return 0;}
    int CreateFence(int,int,ID3D12Fence** out){
        assert(fences<8);
        *out=fences?&more[fences-1]:&fence;
        ++fences;
        (*out)->AddRef();return 0;
    }
    int CreateCommandAllocator(int,ID3D12CommandAllocator** out){*out=&alloc;alloc.AddRef();return 0;}
    int CreateCommandList(int,int,ID3D12CommandAllocator*,void*,ID3D12GraphicsCommandList** out){
        *out=&continuation;continuation.AddRef();return 0;
    }
};
int ID3D12GraphicsCommandList::GetDevice(ID3D12Device** out){*out=dev;dev->AddRef();return 0;}
struct ID3D12CommandQueue {
    int signals=0;
    UINT64 last=0;
    int rc=0;
    void ExecuteCommandLists(int,ID3D12CommandList**){}
    ID3D12Fence* fence=nullptr;
    int Signal(ID3D12Fence* f,UINT64 v){fence=f;last=v; ++signals;return rc;}
};
struct SuppressProxyWrap { ~SuppressProxyWrap(){} };
struct LogicalExecuteScope { ~LogicalExecuteScope(){} };
void (*g_rawExecuteCommandLists)(ID3D12CommandQueue*,int,ID3D12CommandList**)=nullptr;
std::atomic<unsigned> g_splitSubmissions=0,g_continuationSubmissions=0;
HANDLE CreateEventW(void*,int,int,void*){return 0;}
void CloseHandle(HANDLE){}
DWORD WaitForSingleObject(HANDLE,int){assert(false);return 0;}
@LOGICAL@
@TRACKER@
struct MochizukiBackend {
    struct Api {
@FIELDS@
    } data, *api=&data;
    float GameExposure(ID3D12GraphicsCommandList*,const AmdPreSr::Frame&);
};
@EXPOSURE@
void hdr(){
    using namespace DlssNr::Submission;
    ID3D12Device dev;
    ID3D12GraphicsCommandList cmd;
    ID3D12CommandQueue q;
    cmd.dev=&dev;
    ID3D12Resource exp;
    AmdPreSr::Frame f;
    f.exposure=&exp;
    f.preExposure=2; f.exposureScale=3;
    MochizukiBackend backend;
    LogicalList list;
    assert(list.BindProducer(&dev,&dev.alloc,&cmd)==0);
    @SET@
    auto step=[&](int i,bool submit=true,bool done=true){
        exp.value=float(i);
        const float read=backend.GameExposure(&cmd,f);
        assert(list.Split()==0);
        @CAPTURE@
        assert(list.Close()==0);
        if(submit) { assert(list.Execute(&q)==q.rc); if(done)dev.fence.done=q.last; }
        assert(list.Reset(&dev.alloc,nullptr)==0);
        return read;
    };
    for(int i=1;i<=32;++i)check(step(i)==(i<8?0:(i-7)*1.5f),"steady seven-frame sample");
    f.reset=true;
    check(step(33)==0,"reset discards old HDR exposure");
    f.reset=false;
    check(step(34)==0,"reset invalidates all slots");
    for(int i=35;i<=40;++i)step(i);
    check(step(41)==51.f,"sample after reset");
    for(int i=42;i<=48;++i)step(i,true,false);
    check(step(49,true,false)==0,"incomplete read");
    int before=cmd.copies;
    step(50,true,false);
    check(cmd.copies==before,"incomplete overwrite");
    dev.fence.done=q.last;
    for(int i=51;i<=62;++i)step(i);
    step(63,false);
    for(int i=64;i<=69;++i)step(i);
    check(step(70)==0,"unsubmitted copy invalid");
    check(cmd.barriers==2*cmd.copies,"resource state restored");
    check(q.signals==69,"one existing signal per submit");
    @EXTRA@
}
int main(){
    inputs();
    hdr();
    if(!failures) std::puts("PASS NGX subrect gate and real exposure copy + logical list retirement");
    return failures?1:0;
}
"""
offsets = r"""
    for(auto key:{NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X,NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_Y}){
        p.v[key]=UINT32_MAX;
        check(attempt()==1 && attempt(true)==1,"nonzero MV origin");
        check(attempt(false,true)==1,"absent MV");
        p.v[key]=0;
    }
    p.v[NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_Y]=1;
    check(attempt(true)==0 && historyBreak && attempt()==2,"only post-SR reads output origin");
"""
params = sorted(set(re.findall(r'NVSDK_NGX_Parameter_\w+', gate + offsets)))
tracker = r"""
namespace DlssNr::Submission {
struct IReadbackList {
    LogicalList& logical;
    bool TrackReadback(const std::shared_ptr<ReadbackTicket>& ticket){return logical.TrackReadback(ticket);}
    void Release(){}
};
}
"""
extra = r"""
    backend.api->discardExposure.store(true);
    check(step(71)==0,"discard on invalidation");
    for(int i=72;i<=78;++i)step(i);
    dev.fence.done=UINT64_MAX;
    before=cmd.copies;
    check(step(79,true,false)==0 && cmd.copies==before,"device lost blocks read and overwrite");
    dev.fence.done=q.last;
    f.exposure=nullptr;
    before=cmd.copies;
    check(step(80)==0 && cmd.copies==before,"missing texture");
    f.exposure=&exp;
    exp.desc.Format=DXGI_FORMAT_R32_TYPELESS;
    for(int i=81;i<=87;++i)check(step(i)==0,"no stale samples when texture returns");
    check(step(88)==121.5f,"typeless float");
    exp.desc.Format=DXGI_FORMAT_R10G10B10A2_UNORM;
    before=cmd.copies;
    check(step(89)==0 && cmd.copies==before,"reject nonfloat");
    exp.desc.Format=DXGI_FORMAT_R16_FLOAT;
    for(int i=90;i<=96;++i)step(i);
    const uint16_t half=0x3800;
    const auto slot=(backend.api->exposureWrite+1)%8;
    std::memcpy(dev.ring.data+512*slot,&half,sizeof half);
    check(step(97)==.75f,"R16 float scale and pre-exposure");
    cmd.tracking=nullptr;
    before=cmd.copies;
    step(98);
    check(cmd.copies==before,"unsupported proxy never records an orphan copy");
    cmd.tracking=&proxy;
    auto ticket=std::make_shared<ReadbackTicket>();
    check(!list.TrackReadback(ticket),"reject unsplit list");
    assert(list.Split()==0 && list.TrackReadback(ticket));
    assert(list.Close()==0);
    assert(list.Execute(&q)==0);
    dev.fence.done=q.last;
    check(!ticket->Ready(true) && !ticket->Ready(false),"closed list may be replayed");
    cmd.resetRc=-1;
    assert(list.Reset(&dev.alloc,nullptr)<0);
    check(!ticket->Ready(false),"failed reset holds slot");
    cmd.resetRc=0;
    assert(list.Execute(&q)==0 && list.Reset(&dev.alloc,nullptr)==0);
    check(!ticket->Ready(true) && !ticket->Ready(false),"second submit incomplete");
    dev.fence.done=q.last;
    check(ticket->Ready(true) && ticket->Ready(false),"both submits complete");
    assert(list.Split()==0 && list.TrackReadback(ticket));
    assert(list.Close()==0 && list.Reset(&dev.alloc,nullptr)==0);
    check(!ticket->Ready(true) && ticket->Ready(false),"cancel is never readable");
    auto late=std::make_shared<ReadbackTicket>();
    assert(list.Split()==0 && list.TrackReadback(late));
    assert(list.Close()==0 && list.Execute(&q)==0 && list.Reset(&dev.alloc,nullptr)==0);
    ID3D12CommandQueue other;
    assert(list.Split()==0 && list.Close()==0 && list.Execute(&other)==0 && list.Reset(&dev.alloc,nullptr)==0);
    check(other.fence!=q.fence && dev.fences==2,"switch in flight uses independent fence");
    other.fence->done=other.last;
    assert(list.Split()==0 && list.Close()==0 && list.Execute(&other)==0);
    other.fence->done=other.last;
    assert(list.Reset(&dev.alloc,nullptr)==0);
    check(dev.continuation.refs==2 && dev.alloc.refs==3,"old allocator and continuation still retained");
    check(!late->Ready(true) && !late->Ready(false),"higher signal from a second queue is not proof");
    q.fence->done=q.last;
    assert(list.Close()==0 && list.Reset(&dev.alloc,nullptr)==0);
    check(dev.continuation.refs==1 && dev.alloc.refs==2 && late->Ready(true),"old fence releases old continuation");
    for(int i=0;i<64;++i){
        assert(list.Split()==0 && list.TrackReadback(ticket) && list.Close()==0 && list.Execute(&q)==0);
        q.fence->done=q.last;
        std::thread recycle([&]{assert(list.Reset(&dev.alloc,nullptr)==0);});
        while(!ticket->Ready(true))std::this_thread::yield();
        recycle.join();
    }
    assert(list.Split()==0 && list.TrackReadback(ticket));
    q.rc=-1;
    assert(list.Close()==0 && list.Execute(&q)<0 && list.Reset(&dev.alloc,nullptr)==0);
    q.fence->done=q.last+10;
    check(!ticket->Ready(true) && !ticket->Ready(false),"failed Signal remains quarantined");
"""
for key, val in {
    'PARAMS': ','.join(params), 'GATE': gate, 'OFFSETS': offsets, 'EXPOSURE': exposure,
    'LOGICAL': logical[logical.index('namespace DlssNr::Submission'):], 'FIELDS': fields,
    'TRACKER': tracker if fixed else '', 'SET': 'IReadbackList proxy{list}; cmd.tracking=&proxy;' if fixed else '',
    'CAPTURE': 'backend.api->CaptureExposure(&cmd,f);' if fixed else '', 'EXTRA': extra if fixed else '',
}.items():
    cpp = cpp.replace('@' + key + '@', val)
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'input217'
    subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-pthread', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-x', 'c++', '-', '-o', str(exe)],
                   input=cpp, text=True, check=True)
    raise SystemExit(subprocess.run([exe], timeout=20).returncode)
