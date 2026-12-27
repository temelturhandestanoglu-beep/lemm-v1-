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
    assert 'if (f.subrectOnly)\n        b->InvalidateSubrect();' in bridge
    assert 'f.subrectOnly = false;' in cut(bridge, 'if (output.TakeReset(runSerial) || resetNext)', '// Person protection')
    assert 'if (subrectOnly)\n        ResetTemporalNow();' in backend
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
constexpr int D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE=8;
struct D3D12_RESOURCE_DESC {
    int Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D,Flags=0;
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
    UINT v[NPARAMS]{},activeWidth=0,activeHeight=0;
    unsigned missing=NPARAMS,signedKey=NPARAMS;
    const char* legacy=nullptr;
    bool signedLegacy=false;
    float scale=1;
    int Get(unsigned,float* out){*out=scale;return 0;}
    int Get(const char* name,UINT* out){
        if(!std::strcmp(name,"FSR.upscaleSize.width"))*out=activeWidth;
        else if(!std::strcmp(name,"FSR.upscaleSize.height"))*out=activeHeight;
        else if(legacy && !signedLegacy && !std::strcmp(name,legacy))*out=1;
        else return -1;
        return 0;
    }
    int Get(const char* name,int* out){
        if(!legacy || !signedLegacy || std::strcmp(name,legacy))return -1;
        *out=-1; return 0;
    }
    int Get(unsigned which,UINT* out){
        if(which==missing || which==signedKey)return -1;
        *out=v[which];return 0;
    }
    int Get(unsigned which,int* out){
        if(which!=signedKey)return -1;
        *out=-2;return 0;
    }
};
namespace AmdPreSr {
DXGI_FORMAT ReadFormat(int f){return f;}
struct Frame {
    ID3D12Resource *colour=nullptr,*motion=nullptr,*depth=nullptr,*exposure=nullptr;
    UINT width=0,height=0,motionWidth=0,motionHeight=0,guideWidth=0,guideHeight=0;
    int exposureState=0;
    float preExposure=1,exposureScale=1,motionScaleX=1,motionScaleY=1;
    bool reset=false,frameReuseEligible=true,subrectOnly=false,postMotionConfirmed=false;
};
}
namespace DlssNr::Backend { enum class Kind { Mochizuki }; }
struct State {
    struct Feature { UINT w=0,h=0; int GetFeatureFlags(){return 0;} UINT DisplayWidth(){return w;} UINT DisplayHeight(){return h;} }
        *currentFeature=nullptr;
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
    c.desc.DepthOrArraySize=2;check(attempt()==0&&historyBreak,"array colour");c.desc.DepthOrArraySize=1;
    m.desc.DepthOrArraySize=2;check(attempt()==1,"array motion");m.desc.DepthOrArraySize=1;
    c.desc.Flags=8;check(attempt()==0&&historyBreak,"denied colour view");c.desc.Flags=0;
    m.desc.Flags=8;check(attempt()==1,"denied motion view");m.desc.Flags=0;
    p.scale=NAN;check(attempt()==1,"nonfinite mv scale");
    p.scale=INFINITY;check(attempt()==1,"infinite mv scale");
    p.scale=-1;check(attempt()==2,"signed motion scale");p.scale=1;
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
    auto grid=[&](UINT w,UINT h){
        AmdPreSr::Frame f;f.colour=&c; f.motion=&m;
        return !Bypass(&p,f,false) && f.motion && f.motionWidth==w && f.motionHeight==h;
    };
    p.activeWidth=2560;p.activeHeight=1080;
    check(grid(2560,1080),"FFX active grid before maximum allocation");
    m.desc.Width=2560;m.desc.Height=1080;
    check(grid(2560,1080),"FFX active grid fits compact MV texture");
    p.activeHeight=1081;
    check(attempt()==1,"FFX extent exceeds actual resource");
    p.activeHeight=0;
    check(attempt()==1,"FFX partial pair");
    m.desc.Width=4096;m.desc.Height=2176;
    p.activeHeight=2160;p.activeWidth=3841;
    check(attempt()==1,"FFX exceeds declared maximum inside padded texture");
    flags=3;
    check(grid(0,0),"FFX high resolution metadata does not change render MV");
    flags=1;p.activeWidth=p.activeHeight=0;
    check(grid(3840,2160),"no active override retains NGX display extent");
    // GetOptimalSettings left the render size in the evaluate block (OpenNR 0.8.1's fault, The Witcher 3).
    State::Feature upscaler;upscaler.w=3840;upscaler.h=2160;
    p.v[NVSDK_NGX_Parameter_OutWidth]=1920;p.v[NVSDK_NGX_Parameter_OutHeight]=1080;
    check(grid(1920,1080),"no upscaler of ours: the block is all there is");
    State::Instance().currentFeature=&upscaler;
    check(grid(3840,2160),"display MV at the upscaler's output, not at the overwritten size");
    m.desc.Width=1920;m.desc.Height=1080;
    check(grid(1920,1080),"a motion texture of the render size stays so");
    m.desc.Width=4096;m.desc.Height=2176;upscaler.w=1920;upscaler.h=1080;
    check(grid(1920,1080),"native AA: render and output are one size");
    upscaler.w=3840;upscaler.h=2160;flags=3;
    check(grid(0,0),"render resolution MV are not touched");flags=1;
    {
        ID3D12Resource out;out.desc.Width=3840;out.desc.Height=2160;
        AmdPreSr::Frame f;f.colour=&out;f.motion=&m;
        check(!Bypass(&p,f,true)&&f.width==3840&&f.height==2160&&f.guideWidth==1920,"post-SR frame is the whole output");
    }
    p.v[NVSDK_NGX_Parameter_OutWidth]=2560;p.v[NVSDK_NGX_Parameter_OutHeight]=1440;
    check(grid(2560,1440),"another output size the block names is kept");
    p.v[NVSDK_NGX_Parameter_OutWidth]=3840;p.v[NVSDK_NGX_Parameter_OutHeight]=2160;
    State::Instance().currentFeature=nullptr;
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
struct ID3D12Fence;
ID3D12Fence* waiting=nullptr;
UINT64 waitTarget=0,clockMs=0;
bool canWait=false;
std::vector<DWORD> budgets;
UINT64 GetTickCount64(){return clockMs;}
struct ID3D12Fence : IUnknown {
    UINT64 done=0;
    DWORD delay=0;
    UINT64 GetCompletedValue(){return done;}
    int SetEventOnCompletion(UINT64 v,HANDLE){assert(canWait && !waiting);waiting=this;waitTarget=v;return 0;}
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
    bool oom=false;
    ID3D12CommandAllocator alloc;
    ID3D12GraphicsCommandList continuation;
    int CreateCommittedResource(void*,int,D3D12_RESOURCE_DESC*,int,void*,ID3D12Resource** out){*out=&ring;return 0;}
    int CreateFence(int,int,ID3D12Fence** out){
        if(oom)return E_OUTOFMEMORY;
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
    int signals=0,submits=0;
    UINT64 last=0;
    int rc=0;
    void ExecuteCommandLists(int,ID3D12CommandList**){++submits;}
    ID3D12Fence* fence=nullptr;
    int Signal(ID3D12Fence* f,UINT64 v){fence=f;last=v; ++signals;return rc;}
};
struct SuppressProxyWrap { ~SuppressProxyWrap(){} };
struct LogicalExecuteScope { ~LogicalExecuteScope(){} };
void (*g_rawExecuteCommandLists)(ID3D12CommandQueue*,int,ID3D12CommandList**)=nullptr;
std::atomic<unsigned> g_splitSubmissions=0,g_continuationSubmissions=0;
HANDLE CreateEventW(void*,int,int,void*){assert(canWait);return 1;}
void CloseHandle(HANDLE){waiting=nullptr;}
DWORD WaitForSingleObject(HANDLE,DWORD ms){
    assert(waiting && canWait && ms);
    budgets.push_back(ms);
    clockMs+=std::min(ms,waiting->delay);
    if(waiting->delay>ms)return 258;
    waiting->done=waitTarget;
    return 0;
}
@LOGICAL@
@TRACKER@
struct MochizukiBackend {
    struct Api {
@FIELDS@
    } data, *api=&data;
    void ShutdownRing(){
        @SHUTDOWN@
    }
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
    f.reset=true;
    for(int i=0;i<480;++i){
        f.width=(i/4)%2 ? 1600 : 1920;
        f.height=(i/4)%2 ? 900 : 1080;
        f.reset=(i%4==0);
        f.subrectOnly=f.reset && i>0;
        check(step(2)==(i<7?0.f:3.f),"HDR survives DRS-only model reset");
    }
    f.reset=true;
    f.subrectOnly=false;
    check(step(2)==0.f,"scene cut with DRS overrides exposure reuse");
    f.reset=false;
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
        p.legacy=key==NVSDK_NGX_Parameter_DLSS_Input_MV_SubrectBase_X?
            "DLSS.Input.MV.SubrectBase.X":"DLSS.Input.MV.SubrectBase.Y";
        for(bool sign:{true,false}){
            p.signedLegacy=sign;
            check(attempt()==2 && attempt(true)==2,"canonical zero overrides legacy origin");
            p.missing=key;
            check(attempt()==1 && attempt(true)==1 && !historyBreak,"legacy MV origin declines temporal only");
            p.missing=NPARAMS;
        }
        p.legacy=nullptr;
        p.signedKey=key;
        check(attempt()==1 && attempt(true)==1,"signed MV origin");
        p.signedKey=NPARAMS;
    }
    ID3D12Resource depth;
    auto validDepth=[&](bool post=false){
        AmdPreSr::Frame f; f.colour=&c; f.depth=&depth; f.motion=&m;
        check(!Bypass(&p,f,post) && f.motion==&m && f.frameReuseEligible,"bad depth preserves colour and MV");
        return f.depth==&depth;
    };
    check(validDepth() && validDepth(true),"padded depth on render grid");
    for(auto key:{NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_X,NVSDK_NGX_Parameter_DLSS_Input_Depth_Subrect_Base_Y}){
        for(UINT v:{1u,UINT32_MAX}){
            p.v[key]=v;
            check(!validDepth() && !validDepth(true),"no shifted depth for any consumer");
        }
        p.v[key]=0;
        p.signedKey=key;
        check(!validDepth(),"signed depth origin");
        p.signedKey=NPARAMS;
    }
    depth.desc.Width=1919;check(!validDepth() && !validDepth(true),"depth overrun X");
    depth.desc.Width=1920;depth.desc.Height=1079;check(!validDepth(),"depth overrun Y");
    depth.desc.Height=1080;check(validDepth() && validDepth(true),"exact render depth");
    depth.desc.SampleDesc.Count=2;check(!validDepth(),"MSAA depth");depth.desc.SampleDesc.Count=1;
    depth.desc.DepthOrArraySize=2;check(!validDepth(),"depth array");depth.desc.DepthOrArraySize=1;
    depth.desc.Flags=8;check(!validDepth(),"unreadable depth");depth.desc.Flags=0;
    depth.desc.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;check(!validDepth(),"buffer depth");
    p.v[NVSDK_NGX_Parameter_DLSS_Output_Subrect_Base_Y]=1;
    check(attempt(true)==0 && historyBreak && attempt()==2,"only post-SR reads output origin");
"""
params = sorted(set(re.findall(r'NVSDK_NGX_Parameter_\w+', gate + offsets)))
tracker = r"""
namespace DlssNr::Submission {
struct IReadbackList {
    LogicalList& logical;
    bool TrackReadback(const std::shared_ptr<ReadbackTicket>& ticket,ID3D12Resource* buffer){
        return logical.TrackReadback(ticket,buffer);
    }
    void Release(){}
};
}
"""
extra = r"""
    for(int mode=0; mode<3; ++mode){
        ID3D12Device d;
        ID3D12GraphicsCommandList producer;
        ID3D12CommandQueue a;
        MochizukiBackend owner;
        auto& t=owner.api->exposureTickets[0];
        owner.api->exposureRing=&d.ring;
        t=std::make_shared<ReadbackTicket>();
        LogicalList l;
        assert(l.BindProducer(&d,&d.alloc,&producer)==0 && l.Split()==0);
        assert(l.TrackReadback(t,&d.ring) && l.Close()==0);
        if(mode) assert(l.Execute(&a)==0);
        if(mode==2) assert(l.Reset(&d.alloc,nullptr)==0);
        owner.ShutdownRing();
        check(!owner.api->exposureRing && !t && d.ring.refs==1,"live copy retains ring across shutdown");
        if(mode)a.fence->done=a.last;
        l.Release();
        check(d.ring.refs==0,"pending, submitted and retired rings released after shutdown");
    }
    for(int initial=0;initial<2;++initial){
        ID3D12Device d;
        ID3D12GraphicsCommandList producer;
        ID3D12CommandQueue a,b;
        LogicalList l;
        auto hold=std::make_shared<ReadbackTicket>();
        assert(l.BindProducer(&d,&d.alloc,&producer)==0);
        if(!initial)
            assert(l.Split()==0 && l.Close()==0 && l.Execute(&a)==0 && l.Reset(&d.alloc,nullptr)==0);
        assert(l.Split()==0 && l.TrackReadback(hold,&d.ring) && l.Close()==0);
        d.oom=true;
        int between=0;
        const auto cb=[](ID3D12CommandQueue* q,void* ctx){
            assert(q->submits==1);
            ++*static_cast<int*>(ctx);
        };
        check(l.Execute(&b,cb,&between)==E_OUTOFMEMORY && between==1 && b.submits==2 && !b.signals,
              "OOM preserves producer, between and continuation without signalling the old fence");
        if(!initial){
            check(a.signals==1 && !a.fence->done,"OOM leaves older queue untouched");
            a.fence->done=a.last;
        }
        assert(l.Reset(&d.alloc,nullptr)==0);
        l.Release();
        check(!hold->Ready(true) && !hold->Ready(false) && d.ring.refs==2 && producer.refs==2 &&
              d.continuation.refs==2 && d.alloc.refs==3 && d.refs==2 && d.fence.refs==1,
              "OOM quarantines only the generation lacking proof");
    }
    // Release after a queue switch: the current fence may finish before an older continuation.
    for (int mode=0; mode<3; ++mode) {
        ID3D12Device d;
        ID3D12GraphicsCommandList producer;
        ID3D12CommandQueue a,b;
        LogicalList l;
        assert(l.BindProducer(&d,&d.alloc,&producer)==0);
        assert(l.Split()==0 && l.Close()==0 && l.Execute(&a)==0 && l.Reset(&d.alloc,nullptr)==0);
        assert(l.Split()==0 && l.Close()==0 && l.Execute(&b)==0);
        assert(a.fence!=b.fence);
        if(!mode)b.fence->done=b.last;
        b.fence->delay=14000;
        a.fence->delay=mode==2 ? 20000 : 12000;
        budgets.clear();
        const UINT64 begin=clockMs;
        canWait=true;
        l.Release();
        canWait=false;
        check(budgets==(mode ? std::vector<DWORD>{30000,16000}:std::vector<DWORD>{30000}),
              "one wait budget across current and old fences");
        check(clockMs-begin<=30000,"bounded release");
        if(mode==2)
            check(a.fence->done<a.last && d.continuation.refs>1 && d.alloc.refs>1,"timeout pins live storage");
        else
            check(d.refs==1 && producer.refs==1 && d.alloc.refs==1 && d.continuation.refs==1 &&
                  a.fence->refs==1 && b.fence->refs==1,"both queues retire on final release");
    }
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
    check(!list.TrackReadback(ticket,&dev.ring),"reject unsplit list");
    assert(list.Split()==0 && list.TrackReadback(ticket,&dev.ring));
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
    assert(list.Split()==0 && list.TrackReadback(ticket,&dev.ring));
    assert(list.Close()==0 && list.Reset(&dev.alloc,nullptr)==0);
    check(!ticket->Ready(true) && ticket->Ready(false),"cancel is never readable");
    auto late=std::make_shared<ReadbackTicket>();
    assert(list.Split()==0 && list.TrackReadback(late,&dev.ring));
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
        assert(list.Split()==0 && list.TrackReadback(ticket,&dev.ring) && list.Close()==0 && list.Execute(&q)==0);
        q.fence->done=q.last;
        std::thread recycle([&]{assert(list.Reset(&dev.alloc,nullptr)==0);});
        while(!ticket->Ready(true))std::this_thread::yield();
        recycle.join();
    }
    assert(list.Split()==0 && list.TrackReadback(ticket,&dev.ring));
    q.rc=-1;
    assert(list.Close()==0 && list.Execute(&q)<0 && list.Reset(&dev.alloc,nullptr)==0);
    q.fence->done=q.last+10;
    check(!ticket->Ready(true) && !ticket->Ready(false),"failed Signal remains quarantined");
"""
if fixed:
    decision = cut(bridge, '    f.reset = reset != 0 || continuity.reset || changedSubrect;', '    subrectWidth = f.width;')
    cpp = cpp.replace('void hdr(){', r"""
void resizePolicy(){
    struct Controller {
        unsigned temporal=0, full=0;
        void InvalidateSubrect(){++temporal;}
        void InvalidateHistory(){++full;}
    };
    for(unsigned mask=0;mask<256;mask++){
        AmdPreSr::Frame f;
        Controller route;
        Controller* b=&route;
        const bool changedSubrect=mask&1, reset=mask&2, afterUpscale=mask&4, keyChanged=mask&8, resetNext=mask&16;
        unsigned subrectWidth=mask&32?0:1920,subrectHeight=mask&64?0:1080;
        struct {bool reset;} continuity{bool(mask&128)};
        @DECISION@
        check(f.reset==(changedSubrect || reset || continuity.reset),"model reset");
        check(f.subrectOnly==(mask==1) && route.temporal==(mask==1),"DRS exposure policy");
        check(route.full==(changedSubrect && mask!=1),"coincident scene, recovery or resource reset");
    }
}
void hdr(){
    resizePolicy();""".replace('@DECISION@', decision))
for key, val in {
    'PARAMS': ','.join(params), 'GATE': gate, 'OFFSETS': offsets, 'EXPOSURE': exposure,
    'LOGICAL': logical[logical.index('namespace DlssNr::Submission'):], 'FIELDS': fields,
    'TRACKER': tracker if fixed else '', 'SET': 'IReadbackList proxy{list}; cmd.tracking=&proxy;' if fixed else '',
    'SHUTDOWN': cut(backend, '        if (api->exposureRing)\n', '            api->exposureMapped = nullptr;')
                + '            api->exposureMapped = nullptr;\n        }' if fixed else '',
    'CAPTURE': 'backend.api->CaptureExposure(&cmd,f);' if fixed else '', 'EXTRA': extra if fixed else '',
}.items():
    cpp = cpp.replace('@' + key + '@', val)
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'input217'
    subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-pthread', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-x', 'c++', '-', '-o', str(exe)],
                   input=cpp, text=True, check=True)
    raise SystemExit(subprocess.run([exe], timeout=20).returncode)
