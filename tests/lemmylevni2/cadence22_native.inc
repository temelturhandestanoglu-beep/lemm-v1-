// CPU mocks only. No image data, Windows calls, driver timing or VRAM measurements.
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <map>
#include <mutex>
#include <optional>
#include <shared_mutex>
#include <vector>
using UINT = unsigned;
using UINT64 = uint64_t;
using DWORD = uint32_t;
using DXGI_FORMAT = unsigned;
using HRESULT = int;
constexpr int D3D12_HEAP_FLAG_NONE = 0, D3D12_RESOURCE_STATE_COMMON = 0, DXGI_FORMAT_UNKNOWN = 0;
constexpr int D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS = 1, D3D12_RESOURCE_DIMENSION_TEXTURE2D = 2;
constexpr int D3D12_HEAP_TYPE_DEFAULT = 1, BUFFER_COUNT = 4;
#define FAILED(hr) ((hr)<0)
#define SUCCEEDED(hr) ((hr)>=0)
#define IID_PPV_ARGS(out) (out)
#define LOG_ERROR(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
void ignoreLog(auto&&...) {}
#define LOG_INFO(...) ignoreLog(__VA_ARGS__)
#define LOG_WARN(...) ((void)0)
struct D3D12_HEAP_PROPERTIES { int Type; };
struct D3D12_RESOURCE_DESC {
    UINT64 Width; UINT Height; DXGI_FORMAT Format;
    int Dimension{}, DepthOrArraySize{}, MipLevels{}, Flags{};
    struct { UINT Count, Quality; } SampleDesc{};
};
constexpr D3D12_RESOURCE_DESC hd{2560,1440,1}, uhd{3840,2160,2};
uint64_t bytes(D3D12_RESOURCE_DESC d) { return d.Width * d.Height * (d.Format==2 ? 8 : 4); }
uint64_t live = 0, used = 0;
struct ID3D12Resource {
    D3D12_RESOURCE_DESC d;
    D3D12_RESOURCE_DESC GetDesc() const { return d; }
    void Release() { assert(live && used >= bytes(d)); --live; used -= bytes(d); delete this; }
};
struct ID3D12Device {
    int calls = 0, fail = -1;
    uint64_t budget = UINT64_MAX;
    HRESULT CreateCommittedResource(D3D12_HEAP_PROPERTIES*, int, D3D12_RESOURCE_DESC* d,
                                    int, void*, ID3D12Resource** out) {
        assert(!*out);
        if (++calls == fail || used+bytes(*d)>budget) return -1;
        ++live; used += bytes(*d); *out = new ID3D12Resource{*d}; return 0;
    }
};

namespace DeferredRelease {
std::vector<ID3D12Resource*> retired;
void Release(ID3D12Resource*& p) { retired.push_back(p); p = nullptr; }
}
namespace Hudfix_Dx12 { void ReleaseBuffers() {} }
struct IFGFeature_Dx12 {
    std::shared_mutex _resourceMutex[BUFFER_COUNT];
    std::map<int,ID3D12Resource*> _frameResources[BUFFER_COUNT], _resourceCopy[BUFFER_COUNT];
    std::optional<int> _mvFlip, _depthFlip;
    void ReleaseResourceCopies();
};
@RELEASE@
void checkCopies() {
    // Same copy slots used by XeFG and FFX. Model deferred ownership, not driver reclamation.
    IFGFeature_Dx12 fg;
    ID3D12Device device;
    for(int n=0;n<10000;++n) {
        auto d = n%2 ? hd : uhd;
        fg._depthFlip = fg._mvFlip = 1;
        for(int slot=0;slot<BUFFER_COUNT;++slot) for(int guide=0;guide<3;++guide) {
            auto& p = fg._resourceCopy[slot][guide];
            assert(!p && !device.CreateCommittedResource(nullptr,0,&d,0,nullptr,&p));
            fg._frameResources[slot][guide] = p;
        }
        fg.ReleaseResourceCopies();
        fg.ReleaseResourceCopies(); // disable then resize
        assert(!fg._depthFlip && !fg._mvFlip && live==12 && DeferredRelease::retired.size()==12);
        for(int slot=0;slot<BUFFER_COUNT;++slot) {
            assert(fg._frameResources[slot].empty() && fg._resourceCopy[slot].size()==3);
            for(const auto& entry:fg._resourceCopy[slot]) assert(!entry.second);
        }
        for(auto p:DeferredRelease::retired) p->Release();
        DeferredRelease::retired.clear();
        assert(!live && !used);
    }
}

namespace OpenFG {
using namespace std::chrono_literals;
struct Clock {
    using time_point = std::chrono::steady_clock::time_point;
    static inline time_point t{};
    static time_point now() { return t; }
};
double Ms(Clock::time_point::duration dt) { return dt.count()/1000000.; }
constexpr UINT MaxGen=5, Sets=6, PrepareGen=3;
std::atomic<UINT> s_gameFrames{1}, s_dynMax{5};
std::atomic<bool> s_installed{true}, s_dynamic{false}, s_fed{true};
int64_t s_lastChange;
bool Active() { return true; }
bool PacerFed() { return s_fed; }
DXGI_FORMAT PlainFormat(DXGI_FORMAT fmt) { return fmt; }
struct PacerFrame { UINT set{}, count{}, token{}; ID3D12Resource* outputs[MaxGen]{}; };
@MULT@
struct Pacer {
    std::mutex _jobMutex;
    struct {
        bool wait_for(auto&,auto,auto pred) { return pred(); }
        void notify_all() {}
    } _jobCv;
    bool _setBusy[Sets]{}, _stop{}, _toldMismatch{}, _gensFailed{}, fenceDone=true;
    UINT _nextSet{}, _token{}, _setToken[Sets]{}, _setGenMarks[Sets]{}, _setFence[Sets]{};
    Clock::time_point _gensFailedAt{};
    D3D12_RESOURCE_DESC _desc1=hd;
    struct { int fence; } _present{};
    struct { unsigned busy; } _stats{};
    bool WaitFence(int,UINT,int) { return fenceDone; }
    @SURFACES@
    @BEGIN@
    ~Pacer() {
        for(auto& row:_gens) for(auto* p:row) if(p) p->Release();
        for(auto& x:_graveyard) x.resource->Release();
    }
} *pacer;
bool generate;
UINT attempts, captured, marked, submitted;
bool PacerBeginFrame(ID3D12Device* dev, D3D12_RESOURCE_DESC desc, UINT count, PacerFrame& f) {
    return pacer->Begin(dev,desc,count,f);
}
bool GenerateForPacer(int*,UINT,ID3D12Resource*,int,PacerFrame& f,UINT count) {
    ++attempts;
    assert(f.count==count && f.count && f.count<=MaxGen && pacer->_setBusy[f.set]);
    for(UINT k=0;k<MaxGen;++k) {
        assert((f.outputs[k]!=nullptr)==(k<count));
        if (k<count) assert(bytes(f.outputs[k]->GetDesc())==bytes(pacer->_desc1));
    }
    return generate;
}
void PacerCaptureReal(int*,PacerFrame&,ID3D12Resource*,int) { ++captured; }
void PacerMarkGenerated(int*,PacerFrame&) { ++marked; }
void PacerEndFrame(const PacerFrame& frame,UINT generated) {
    auto& _setBusy=pacer->_setBusy;
    auto& _jobCv=pacer->_jobCv;
    @END_EMPTY@
    assert(generated==frame.count && generate);
    submitted+=generated;
    _setBusy[frame.set]=false; // model a successful present and immediate retirement
}
void allocation() {
    for(int fail=1;fail<=18;++fail) {
        Pacer p; ID3D12Device dev; PacerFrame f;
        dev.fail=fail;
        assert(!p.Begin(&dev,hd,1,f));
        assert(!live && !used && p._gensN==0 && p._graveyard.empty());
        Clock::t+=1999ms;
        assert(!p.Begin(&dev,hd,1,f) && dev.calls==fail);
        Clock::t+=1ms;
        assert(p.Begin(&dev,hd,1,f) && live==18);
    }
    for(int fail=1;fail<=12;++fail) {
        Pacer p; ID3D12Device dev; PacerFrame prior, f;
        assert(p.Begin(&dev,hd,3,prior));
        dev.fail=dev.calls+fail;
        assert(!p.Begin(&dev,hd,5,f) && live==18 && used==18*bytes(hd));
        for(UINT i=0;i<3;++i) assert(prior.outputs[i]==p._gens[prior.set][i]);
        assert(p.Begin(&dev,hd,2,f)); // working lower count survives failed growth
        Clock::t+=2s;
        assert(p.Begin(&dev,hd,5,f) && live==30);
        p._desc1=uhd;
        assert(!p.Begin(&dev,uhd,3,f) && live==30);
    }
    {
        Pacer p; ID3D12Device dev; PacerFrame f;
        assert(p.Begin(&dev,hd,5,f));
        p._setBusy[f.set]=false;
        dev.budget=30*bytes(uhd);
        p._desc1=uhd;
        assert(!p.Begin(&dev,uhd,5,f) && live==30 && p._graveyard.size()==30);
        Clock::t+=4s;
        assert(p.Begin(&dev,uhd,5,f) && used==dev.budget && p._graveyard.empty());
    }
    assert(!live && !used);
}
}

enum class FGInput { Upscaler };
constexpr int FFX_API_RETURN_OK = 0;
using FfxApiResourceState = int;
int GetD3D12State(int n) { return n; }
struct Config {
    struct Option { int n=0; int value_or_default() { return n; } };
    Option OpenFGFinalImage, DlssNrPresent, OpenFGMultiplier, FGSkipReset;
    bool enabled=true;
    bool IsFGEnabled() { return enabled; }
    static Config* Instance() { static Config cfg; return &cfg; }
};

namespace XeFGProxy {
bool reject=false, enabled=true;
int set(void*,bool on) { if(reject) return -4; enabled=on; return 0; }
auto SetEnabled() { return &set; }
}
namespace DlssNr::Events213 {
unsigned submitted=0, last;
void Submitted(UINT id,IFGFeature_Dx12* owner) { assert(owner); last=id; ++submitted; }
}
namespace magic_enum { int enum_name(int n) { return n; } }
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS=0;
struct ScopedSkipSpoofingGlobal { ScopedSkipSpoofingGlobal() {} };
enum class FG_ResourceType { Depth, Velocity };
struct IFGFeature : IFGFeature_Dx12 {
    UINT GetInterpolatedFrameCount() const;
    std::atomic<unsigned (*)()> _amdBatch22 { nullptr };
    bool _generationOff{};
    int _framesToInterpolate=1;
};
@GET@
struct XeFG_Dx12 : IFGFeature {
    bool _isActive=true;
    void* _swapChainContext=this;
    struct { std::atomic<bool> blocked{}; } _hudlessFormats;
    struct { bool resetHistory; } constData{};
    std::map<FG_ResourceType,bool> _resourceReady[BUFFER_COUNT];
    UINT64 _guideMisses{};
    bool _reset[BUFFER_COUNT]{};
    bool IsPaused() const { return false; }
    void SetGenerationOff(bool);
    bool dispatch(UINT frameId,unsigned mask) {
        const UINT fIndex=frameId%BUFFER_COUNT;
        auto& readyMap=_resourceReady[fIndex];
        readyMap.clear();
        if(mask&1) readyMap[FG_ResourceType::Depth]=true;
        if(mask&2) readyMap[FG_ResourceType::Velocity]=true;
        @GUIDES@
        @RESET@
        @SUCCESS@
};
@TOGGLE@
void runXe() {
    using namespace DlssNr::Events213;
    XeFG_Dx12 fg;
    for(UINT n=0;n<100000;++n) {
        UINT id=UINT32_MAX-1500+10*n;
        UINT generated=1+n%7;
        // Seed the count already accepted by the provider. xefg_rejection.py tests the setter.
        fg._framesToInterpolate=generated;
        const auto before=submitted;
        XeFGProxy::reject=true;
        fg.SetGenerationOff(true);
        assert(fg.GetInterpolatedFrameCount()==generated && XeFGProxy::enabled);
        XeFGProxy::reject=false;
        fg.SetGenerationOff(true);
        assert(!fg.GetInterpolatedFrameCount() && !XeFGProxy::enabled);
        assert(!fg.dispatch(id,1) && !fg.dispatch(id+1,2));
        assert(fg.dispatch(id+2,3) && fg._guideMisses==2 && submitted==before);
        XeFGProxy::reject=true;
        fg.SetGenerationOff(false);
        assert(!fg.GetInterpolatedFrameCount() && !XeFGProxy::enabled);
        XeFGProxy::reject=false;
        fg.SetGenerationOff(false);
        assert(fg.GetInterpolatedFrameCount()==generated && XeFGProxy::enabled);
        assert(!fg.dispatch(id+3,0) && fg._guideMisses==3);
        fg._hudlessFormats.blocked.store(true);
        assert(!fg.dispatch(id+4,3) && submitted==before);
        fg._hudlessFormats.blocked.store(false);
        assert(fg.dispatch(id+5,3) && !fg._guideMisses && fg.constData.resetHistory);
        assert(submitted==before+1 && last==id+5);
        assert(fg.dispatch(id+6,3) && !fg.constData.resetHistory && submitted==before+2);
    }
    std::puts("XeFG: 100k 2-8x to 1x and back cycles, 700k labelled guide dispatches passed.");
}
struct Frame {
    UINT64 frameID; UINT numGeneratedFrames;
    struct { ID3D12Resource* resource; int state; } presentColor;
};
struct Engine {
    bool _amd22=false;
    std::optional<UINT64> _lastFrameId;
    unsigned FrameCount() { return 1; }
    struct { bool scChanged=false, fgChanged=false; Engine* currentFeature{}; FGInput activeFgInput=FGInput::Upscaler; } state;
    ID3D12Device* _device;
    int* _fgContext{};
    bool IsActive() { return true; }
    int dispatch(Frame* params, int* cmdList, int fIndex) {
        @GATES@
        if (_amd22) { _lastFrameId=params->frameID; return 123; }
        @SUBMIT@
        return -1;
    }
};
void runOpen() {
    using namespace OpenFG;
    allocation();
    Pacer p; pacer=&p;
    Engine e; ID3D12Device device; e._device=&device;
    auto* cfg=Config::Instance();
    int cmd=1;
    ID3D12Resource bb{hd};
    for (int n = 0; n < 100000; ++n) {
        Engine amd; amd._amd22=true; amd._fgContext=&cmd; amd.state.currentFeature=&amd;
        Frame frame{0,1,{&bb,0}};
        cfg->enabled=true;
        assert(amd.dispatch(&frame,&cmd,0)==123);
        assert(amd.dispatch(&frame,&cmd,0)==0 && !frame.numGeneratedFrames);
        for(int reason=0;reason<9;++reason) {
            frame.frameID++;
            cfg->enabled=reason!=0;
            amd.state.scChanged=reason==1;
            amd.state.fgChanged=reason==2;
            amd.state.currentFeature=reason==3?nullptr:&amd;
            frame.numGeneratedFrames=reason!=4;
            amd._fgContext=reason==7?nullptr:&cmd;
            frame.presentColor.resource=reason==8?nullptr:&bb;
            assert(amd.dispatch(&frame,reason==5?nullptr:&cmd,reason==6?-1:0)==0);
            assert(!frame.numGeneratedFrames && *amd._lastFrameId==0);
        }
    }
    std::puts("AMD callback: 100k new contexts, 100k duplicates and 900k cancellations passed.");
    unsigned expected=0, expectedMarked=0, expectedAttempts=0;
    for(int i=1;i<=1000000;++i) {
        int event=i%61;
        int mult=2+(i%5);
        cfg->OpenFGMultiplier.n=mult;
        cfg->enabled=event!=1;
        e._fgContext=event==2 ? nullptr : &cmd;
        e.state.scChanged=event==3;
        e.state.fgChanged=event==4;
        e.state.currentFeature=(event==5 || event==15) ? nullptr : &e;
        cfg->OpenFGFinalImage.n=cfg->DlssNrPresent.n=event==15;
        generate=event!=6;
        p.fenceDone=event!=7;
        p._setBusy[p._nextSet]=event==8;
        bb.d=event==9 ? uhd : hd;
        Frame frame{UINT64(i),unsigned(event!=10),{event==11?nullptr:&bb,0}};
        assert(e.dispatch(&frame,event==12 ? nullptr : &cmd,event==13 ? -1 : 0)==0);
        assert(!frame.numGeneratedFrames);
        if(event==0 || event>=14) { expected+=mult-1; ++expectedMarked; }
        if(event==0 || event==6 || event>=14) ++expectedAttempts;
        assert(submitted==expected && marked==expectedMarked && captured==marked && attempts==expectedAttempts);
        assert(live<=30 && (!expected || used==live*bytes(hd)));
        frame.numGeneratedFrames=1;
        assert(!e.dispatch(&frame,&cmd,0) && !frame.numGeneratedFrames && submitted==expected);
        assert(!p._setBusy[p._nextSet] || event==8);
    }
    assert(device.calls==30);
    std::printf("OpenFG 1M callbacks and 1M duplicates, accepted=%u generated=%u. Shared copies 10k cycles.\n",marked,submitted);
}

@AMD@
int main() {
    static unsigned queued = 2;
    IFGFeature amdCount;
    assert(amdCount.GetInterpolatedFrameCount()==1);
    amdCount._amdBatch22.store(+[](){return queued;});
    for (unsigned n=0;n<1000000;++n) {
        queued = n%9;
        assert(amdCount.GetInterpolatedFrameCount()==(queued>=2 && queued<=6 ? queued-1 : 0));
    }
    amdCount._amdBatch22.store(nullptr);
    assert(amdCount.GetInterpolatedFrameCount()==1);
    runXe();
#ifdef AMD_TEST
    checkAmd();
#endif
    runOpen();
    assert(!live && !used);
}
