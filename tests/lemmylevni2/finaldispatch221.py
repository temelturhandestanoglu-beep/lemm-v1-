"""Exercise actual FSR prepare and callback guards without a device. CI uses MSVC and GCC."""
from pathlib import Path
import os
import subprocess
import tempfile

base = Path(__file__).resolve().parents[2] / 'OptiScaler/framegen/ffx'
cpp = (base / 'FSRFG_Dx12.cpp').read_text(encoding='utf-8-sig')
header = (base / 'FSRFG_Dx12.h').read_text(encoding='utf-8-sig')


def cut(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


assert cpp.count('if (State::Instance().amdFinal221 && !_amd22)') == 2
guards = ''
for fn in ('CreateSwapchainInternal', 'CreateSwapchain1Internal'):
    body = cut(cpp, 'bool FSRFG_Dx12::' + fn + '(', '\n}')
    assert body.index('BindAmdMfg22(') < body.index('amdFinal221 && !_amd22') < body.index('Api22().CreateContext')
    guards += 'bool ' + fn + '()' + cut(body, '{', 'IDXGIFactory* realFactory') + 'return true;}\n'
dispatch = cut(cpp, 'bool FSRFG_Dx12::Dispatch()', 'void InterpolateCameraBasis')
rectangle = cut(dispatch, 'fgConfig.allowAsyncWorkloads =', '    if (_reprojectionActive)').partition('\n')[2]
assert dispatch.index('FinalInputs221(') < dispatch.index('Api22().Dispatch(')
assert dispatch.index('ExecuteCommandList(fIndex)') < dispatch.index('_final221.Publish(')
assert 'state.amdGuides221.load(' in dispatch
callback = cut(cpp, 'ffxReturnCode_t FSRFG_Dx12::DispatchCallback(', '// Skipped while FG is off')
assert 'state.amdGuides221.load(' not in callback
ordinary = cut(cpp, '    // check for status\n    if (!Config::Instance()->IsFGEnabled()', 'auto scFormat =')
provider = cut(cpp, 'ffxReturnCode_t FSRFG_Dx12::DispatchProvider221(', 'FSRFG_Dx12::~FSRFG_Dx12()')
evaluate = cut(cpp, 'void FSRFG_Dx12::EvaluateState(', 'void FSRFG_Dx12::ReleaseObjects()')
destroy = cut(cpp, 'void FSRFG_Dx12::DestroyFGContext()', 'bool FSRFG_Dx12::Shutdown()')
base_fg = (base.parent / 'IFGFeature.cpp').read_text(encoding='utf-8-sig')
pause = cut(base_fg, 'bool IFGFeature::IsPaused()', 'bool IFGFeature::IsDispatched()').replace('IFGFeature::', '')
target = cut(base_fg, 'void IFGFeature::UpdateTarget()', 'UINT64 IFGFeature::FrameCount()').replace('IFGFeature::', '')
assert not any(token in evaluate for token in ('Sleep(', 'WaitFor', 'while ('))
for fn in ('CreateContext', 'Deactivate', 'ReleaseResourceCopies'):
    body = cut(cpp, 'void FSRFG_Dx12::'+fn+'(', '\n}')
    assert '_final221.Cancel()' in body
assert 'if (!_amd22 && !FfxApiProxy::IsFGReady())' in cpp
assert 'auto prepared = _final221.Consume(' in cpp

code = r'''
#include <atomic>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <optional>
#include <unordered_map>
using UINT64 = uint64_t;
using UINT = unsigned;
static constexpr int BUFFER_COUNT = 4;
static constexpr unsigned FFX_API_SURFACE_FORMAT_R32_FLOAT = 1;
static constexpr unsigned FFX_API_SURFACE_FORMAT_R16G16_FLOAT = 2;
enum FG_ResourceType { Depth, Velocity };
struct Description { unsigned width, height, format; };
struct Resource { void* resource; Description description; };
struct ffxDispatchDescFrameGenerationPrepare {
    UINT64 frameID;
    Resource motionVectors, depth;
    struct {unsigned width,height;} renderSize;
};
struct ID3D12GraphicsCommandList {};
using ffxReturnCode_t = unsigned;
constexpr unsigned FFX_API_RETURN_OK=0, FFX_API_RETURN_ERROR=1;
#define LOG_DEBUG(...)
#define LOG_WARN(...)
#define LOG_INFO(...) ((void)0)
#define LOG_FUNC()
struct ID3D12Device {};
struct FakeMutex {int getOwner(){return 0;} void unlockThis(int){}};
struct OwnedLockGuard {OwnedLockGuard(FakeMutex&,int){} ~OwnedLockGuard(){}};
struct FfxApiProxy {static bool IsFGReady(){return false;} static void InitFfxDx12(){assert(false);}};
struct Hudfix_Dx12 {static void ResetCounters(){}};
using Hudfix_Dx11 = Hudfix_Dx12;
enum class FG_Flags {Hdr,InfiniteDepth,InvertedDepth,JitteredMVs,DisplayResolutionMVs};
struct FG_Constants {unsigned displayWidth,displayHeight,flags=0;};
template<auto Flag> void CheckAndUpdateFlag(unsigned,const char*){}
enum class FGInput { Upscaler, NoFG };
struct Feature { unsigned frames = 0; unsigned FrameCount(){return frames;} };
struct State {
    bool amdFinal221=true;
    Feature* currentFeature{};
    void* currentFG{};
    void* currentFGSwapchain{};
    std::atomic_bool amdMfgBound22{true}, amdGuides221{true};
    std::atomic_bool amdMfgReady22{true};
    bool clearCapturedHudlesses=false;
    bool isShuttingDown=false, scChanged=false, fgChanged=false, openFgActive=false;
    FGInput activeFgInput=FGInput::Upscaler;
    static State& Instance(){static State s;return s;}
};
struct Option {bool b=true;bool value_or_default()const{return b;}};
struct Config {
    Option DlssNrPresent, OpenFGFinalImage;
    std::optional<int> FGRectLeft,FGRectTop,FGRectWidth,FGRectHeight;
    bool enabled=true;
    bool IsFGEnabled(){return enabled;}
    static Config* Instance(){static Config cfg;return &cfg;}
};
struct FfxApiRect2D {int32_t left,top,width,height;};
struct DXGI_SWAP_CHAIN_DESC {struct {UINT Width,Height;} BufferDesc;};
constexpr int S_OK=0;
struct MockSwap {
    int GetDesc(DXGI_SWAP_CHAIN_DESC* desc){desc->BufferDesc={1920,1080}; return S_OK;}
};
namespace OpenFG {bool Active(){return false;}}
struct ffxDispatchDescFrameGeneration {
    UINT64 frameID{};
    void* commandList{};
    Resource presentColor{}, outputs[1]{};
    UINT numGeneratedFrames=1;
    bool reset=false;
    int header{};
};
struct FSRFG_Dx12 {
    std::unordered_map<FG_ResourceType, UINT64> _resourceFrame;
    UINT64 _frameCount{};
    FG_Constants _constants;
''' + cut(header, 'struct PreparedFrames221', 'bool _amdRetiring22') + r'''
    bool FinalInputs221(const ffxDispatchDescFrameGenerationPrepare& input) const;
    bool _amd22=true, _amdRetiring22=false, _isActive=true;
    void* _fgContext=this;
    void* _swapChainContext=this;
    std::mutex _callbackResourceMutex;
    std::optional<UINT64> _lastFrameId;
    UINT64 _targetFrame=0;
    unsigned _version{}, _maxRenderWidth=1920, _maxRenderHeight=1080;
    unsigned destroyFailures=0, destroys=0, creates=0, activates=0, releases=0;
    FakeMutex Mutex;
    void Activate(){assert(!_amdRetiring22); ++activates; _isActive=true;}
    void Deactivate(){_isActive=false; _final221.Cancel();}
    void ReleaseResourceCopies(){assert(!_amdRetiring22); _final221.Cancel();}
    void ReleaseObjects(){assert(!_fgContext && !_amdRetiring22); ++releases;}
    unsigned DestroyContext(void** handle,void*){
        assert(*handle==this);
        ++destroys;
        if (destroyFailures) {--destroyFailures;return FFX_API_RETURN_ERROR;}
        *handle=nullptr;
        return FFX_API_RETURN_OK;
    }
    void CreateContext(ID3D12Device*,FG_Constants& input) {
        assert(!_fgContext && !_amdRetiring22);
        ++creates;
        _maxRenderWidth=input.displayWidth;
        _maxRenderHeight=input.displayHeight;
        _fgContext=this;
        _isActive=true;
    }
    void DestroyFGContext();
    void EvaluateState(ID3D12Device* device, FG_Constants& fgConstants);
    FfxApiRect2D Rectangle(bool finalImage) {
        struct {FfxApiRect2D generationRect{};} fgConfig;
        auto* config=Config::Instance();
        const int fIndex=0;
        UINT64 _interpolationWidth[]={1280};
        UINT _interpolationHeight[]={720};
        std::optional<UINT> _interpolationLeft[1]{},_interpolationTop[1]{};
        MockSwap swap;
        auto* _swapChain=&swap;
        (void)finalImage;
''' + rectangle + r'''
        return fgConfig.generationRect;
    }
''' + pause + target + guards + r'''
    bool IsActive(){return _isActive;}
    unsigned failures=0, calls=0;
    FSRFG_Dx12& Api22(){return *this;}
    unsigned Dispatch(void**, int*){++calls;return failures;}
    ffxReturnCode_t DispatchCallback(ffxDispatchDescFrameGeneration* params);
    ffxReturnCode_t DispatchProvider221(ffxDispatchDescFrameGeneration* params);
};
''' + cut(cpp, 'bool FSRFG_Dx12::FinalInputs221(', 'bool FSRFG_Dx12::Dispatch()') + callback + ordinary + r'''
    return 123; // Reached the ordinary upscaler path.
}
''' + provider + destroy + evaluate + r'''
int main() {
    FSRFG_Dx12 fg{};
    fg._constants = {1920,1080};
    auto& frames = fg._final221;
    int motion = 1, depth = 2;
    ffxDispatchDescFrameGenerationPrepare input{0,{&motion,{1920,1080,2}},{&depth,{1920,1080,1}},{1920,1080}};
    for (UINT64 id=1; id<=100000; ++id) {
        fg._frameCount = input.frameID = id;
        fg._resourceFrame[Depth] = fg._resourceFrame[Velocity] = id;
        assert(fg.FinalInputs221(input));
        for (unsigned issue = 0; issue < 10; ++issue) {
            auto bad = input;
            if (issue==0) bad.motionVectors.resource = nullptr;
            if (issue==1) bad.depth.resource = nullptr;
            if (issue==2) bad.depth.resource = &motion;
            if (issue==3) bad.frameID++;
            if (issue==4) bad.renderSize.width = 0;
            if (issue==5) bad.depth.description.height--;
            if (issue==6) bad.motionVectors.description.width++;
            if (issue==7) bad.depth.description.format = 2;
            if (issue==8) bad.motionVectors.description.format = 1;
            if (issue==9) bad.renderSize.height++;
            assert(!fg.FinalInputs221(bad));
        }
        fg._resourceFrame[Depth]--;
        assert(!fg.FinalInputs221(input));
        fg._resourceFrame[Depth]++;
        fg._resourceFrame.erase(Velocity);
        assert(!fg.FinalInputs221(input));
        auto token = frames.Begin(id);
        assert(!frames.Consume(id));
        assert(frames.Publish(token,id,true,true));
        assert(!frames.Consume(id+4));
        const auto got = frames.Consume(id);
        assert(got && got->finalImage && got->reset && !frames.Consume(id));
    }
    frames.Cancel();
    // One callback can arrive after preparation of the next frame.
    assert(frames.Publish(frames.Begin(7),7,true,true));
    assert(frames.Publish(frames.Begin(8),8,true,false));
    assert(frames.Consume(7)->reset && !frames.Consume(8)->reset);
    auto old = frames.Begin(11);
    assert(frames.Publish(frames.Begin(15),15,false,false));
    assert(!frames.Publish(old,11,true,true));
    assert(!frames.Consume(11) && !frames.Consume(15)->finalImage);
    auto retired = frames.Begin(16);
    assert(frames.Publish(frames.Begin(17),17,true,true));
    frames.Cancel();
    assert(!frames.Publish(retired,16,true,true) && !frames.Consume(17));
    assert(frames.Publish(frames.Begin(18),18,true,false));
    assert(frames.Publish(frames.Begin(19),19,true,false));
    assert(frames.Consume(19) && !frames.Consume(18));
    frames.Cancel();
    ID3D12GraphicsCommandList cmd;
    auto& s = State::Instance();
    s.currentFG=&fg;
    s.currentFGSwapchain=&cmd;
    auto& cfg = *Config::Instance();
    for(const int bad : {-8,0,32768}) {
        cfg.FGRectLeft=bad;
        cfg.FGRectTop=bad+2;
        cfg.FGRectWidth=bad-1;
        cfg.FGRectHeight=bad-2;
        const auto full=fg.Rectangle(true);
        assert(!full.left && !full.top && full.width==1920 && full.height==1080);
        const auto manual=fg.Rectangle(false);
        assert(manual.left==bad && manual.top==bad+2 && manual.width==bad-1 && manual.height==bad-2);
    }
    cfg.FGRectLeft=cfg.FGRectTop=cfg.FGRectWidth=cfg.FGRectHeight=std::nullopt;
    const auto centered=fg.Rectangle(false);
    assert(centered.left==320 && centered.top==180 && centered.width==1280 && centered.height==720);
    std::puts("PASS AMD full-frame rectangle, negative and oversized INI, ordinary overrides and centering");
    Feature feature{};
    assert(fg.DispatchCallback(nullptr)==FFX_API_RETURN_ERROR);
    UINT64 id=100;
    auto prepare = [&](bool finalImage, bool reset){
        ffxDispatchDescFrameGeneration p{};
        p.frameID=++id;
        p.commandList=&cmd;
        p.presentColor.resource=&motion;
        p.outputs[0].resource=&depth;
        assert(frames.Publish(frames.Begin(id),id,finalImage,reset));
        return p;
    };
    for (unsigned cycle=0; cycle<10000; ++cycle) {
        const auto before=fg.calls;
        auto first=prepare(true,true);
        auto second=prepare(true,false);
        s.amdGuides221=false; // A later present failed. These two already passed prepare.
        assert(!fg.DispatchCallback(&first) && first.numGeneratedFrames==1 && first.reset);
        assert(!fg.DispatchCallback(&second) && second.numGeneratedFrames==1 && !second.reset);
        assert(!fg.DispatchCallback(&second) && !second.numGeneratedFrames);
        assert(fg.calls==before+2);
        for (unsigned reason=0;reason<22;++reason) {
            auto p=prepare(true,false);
            auto retry=p;
            if (reason==0) frames.Cancel();
            if (reason==1) s.amdMfgBound22=false;
            if (reason==2) s.scChanged=true;
            if (reason==3) s.fgChanged=true;
            if (reason==4) s.isShuttingDown=true;
            if (reason==5) s.openFgActive=true;
            if (reason==6) s.activeFgInput=FGInput::NoFG;
            if (reason==7) cfg.enabled=false;
            if (reason==8) cfg.DlssNrPresent.b=false;
            if (reason==9) s.currentFeature=&feature;
            if (reason==10) fg._targetFrame=fg._frameCount;
            if (reason==11) fg._isActive=false;
            if (reason==12) fg._amdRetiring22=true;
            if (reason==13) fg._amd22=false;
            if (reason==14) fg._swapChainContext=nullptr;
            if (reason==15) fg._fgContext=nullptr;
            if (reason==16) p.commandList=nullptr;
            if (reason==17) p.outputs[0].resource=nullptr;
            if (reason==18) p.presentColor.resource=nullptr;
            if (reason==19) p.numGeneratedFrames=0;
            if (reason==20) s.currentFG=nullptr;
            if (reason==21) s.currentFGSwapchain=nullptr;
            assert(!fg.DispatchCallback(&p) && !p.numGeneratedFrames);
            s.amdMfgBound22=true;
            s.scChanged=s.fgChanged=s.isShuttingDown=s.openFgActive=false;
            s.activeFgInput=FGInput::Upscaler;
            cfg.enabled=cfg.DlssNrPresent.b=true;
            s.currentFeature=nullptr;
            s.currentFG=&fg;
            s.currentFGSwapchain=&cmd;
            fg._targetFrame=0;
            fg._amdRetiring22=false;
            fg._isActive=fg._amd22=true;
            fg._swapChainContext=fg._fgContext=&fg;
            assert(!fg.DispatchCallback(&retry) && !retry.numGeneratedFrames);
        }
        assert(fg.calls==before+2);
        auto modern=prepare(false,false);
        assert(!fg.DispatchCallback(&modern) && !modern.numGeneratedFrames);
        s.currentFeature=&feature;
        feature.frames=0;
        modern=prepare(false,false);
        assert(!fg.DispatchCallback(&modern) && !modern.numGeneratedFrames);
        feature.frames=1;
        modern=prepare(false,false);
        assert(fg.DispatchCallback(&modern)==123 && modern.numGeneratedFrames==1);
        s.currentFeature=nullptr;
        auto failed=prepare(true,false);
        fg.failures=1;
        s.amdGuides221=true;
        assert(fg.DispatchCallback(&failed)==FFX_API_RETURN_ERROR && !failed.numGeneratedFrames);
        assert(!s.amdGuides221 && fg.calls==before+3);
        fg.failures=0;
    }
    std::puts("PASS AMD final-image: 100k valid + 1.2M bad inputs, 10k callback cycles, 220k cancellations");
    ID3D12Device device;
    FG_Constants size{1280,720};
    auto tick=[&] {if (cfg.enabled) ++fg._frameCount;fg.EvaluateState(&device,size);};
    cfg.enabled=false;
    s.scChanged=s.fgChanged=true;
    tick();
    assert(!fg.IsActive() && !fg.destroys && !fg.creates && !s.scChanged && !s.fgChanged);
    cfg.enabled=true;
    fg.destroyFailures=2;
    tick();
    assert(fg._amdRetiring22 && fg._fgContext && !fg.IsActive() && fg.destroys==1);
    cfg.enabled=false;
    const auto stoppedAt=fg._frameCount;
    for (unsigned n=0;n<50;++n) tick();
    assert(fg._frameCount==stoppedAt && fg._amdRetiring22 && fg.destroys==1 && !fg.creates && !fg.releases);
    cfg.enabled=true;
    for(unsigned n=0;n<10;++n) {tick();assert(fg.IsPaused() && fg.destroys==1 && !fg.creates);}
    tick();
    assert(fg._amdRetiring22 && fg.IsPaused() && fg.destroys==2);
    for(unsigned n=0;n<10;++n) {
        tick();
        assert(fg.IsPaused() && fg.destroys==2 && !fg.creates && !fg.activates && !fg.releases);
    }
    tick();
    assert(fg.destroys==3 && fg.creates==1 && fg.releases==1 && !fg._amdRetiring22 && fg.IsPaused());
    assert(fg._maxRenderWidth==1280 && fg._maxRenderHeight==720);
    fg.Deactivate(); // Feed withholds guides during warm-up.
    for(unsigned n=0;n<10;++n) {tick();assert(fg.IsPaused() && !fg.IsActive());}
    tick();
    assert(fg.activates==1 && !fg.IsPaused() && fg.IsActive());
    for(unsigned n=0;n<100000;++n) tick();
    assert(fg.destroys==3 && fg.creates==1 && fg.activates==1);
    size.displayWidth=2560;
    fg.Deactivate();
    fg.UpdateTarget();
    tick();
    assert(fg.destroys==4 && !fg._fgContext);
    tick();
    assert(fg.creates==2 && fg._maxRenderWidth==2560 && fg.IsPaused());
    s.currentFeature=&feature;
    size.displayHeight=600;
    tick();
    assert(fg.destroys==4 && fg.creates==2);
    // Keep the original EvaluateState, DestroyFGContext, IsPaused and UpdateTarget.
    // Context allocation and D3D12 calls are simulated. Alternate missed invalidations and size changes.
    unsigned seed221=0x2219070u, waits221=0, active221=0;
    auto random221=[&] {
        seed221 ^= seed221<<13;
        seed221 ^= seed221>>17;
        seed221 ^= seed221<<5;
        return seed221;
    };
    s.currentFeature=nullptr;
    for(unsigned trial=0;trial<32768;++trial) {
        const unsigned pick=random221();
        const unsigned beforeCreates=fg.creates;
        size.displayWidth=(pick&1) ? 1920:3840;
        size.displayHeight=(pick&2) ? 1080:2160;
        cfg.enabled=(pick&4)!=0;
        fg.destroyFailures=(pick>>4)&3;
        s.scChanged=s.fgChanged=(pick&8)!=0;
        const unsigned offTicks=1+((pick>>6)&7);
        for(unsigned j=0;j<offTicks;++j) tick();
        cfg.enabled=true;
        for(unsigned j=0;j<64;++j) {
            const auto previous=fg._frameCount;
            tick();
            assert(fg._frameCount==previous+1);
            if(fg._amdRetiring22) {
                assert(!fg.IsActive() && fg._fgContext);
                ++waits221;
            }
            if(fg.IsActive() && !fg.IsPaused()) {
                assert(fg._fgContext && !fg._amdRetiring22);
                assert(fg._maxRenderWidth==size.displayWidth && fg._maxRenderHeight==size.displayHeight);
                ++active221;
            }
        }
        assert(fg.creates-beforeCreates<=1);
        assert(fg.IsActive() && !fg.IsPaused() && !fg._amdRetiring22 && fg._fgContext);
    }
    assert(waits221>100000 && active221>600000);
    std::printf("PASS 32768 randomized FG cycles, 2097152 steady/recovery steps, %u busy, %u active\n",waits221,active221);
    for(unsigned mask=0;mask<16;++mask) {
        fg._amd22=(mask&1)!=0;
        fg._amdRetiring22=(mask&2)!=0;
        fg._fgContext=(mask&4)?&fg:nullptr;
        fg._swapChainContext=(mask&8)?&fg:nullptr;
        const bool allow=!(mask&1) || !(mask&14);
        assert(fg.CreateSwapchainInternal()==allow && fg.CreateSwapchain1Internal()==allow);
        assert(fg._fgContext==((mask&4)?&fg:nullptr) && fg._swapChainContext==((mask&8)?&fg:nullptr));
    }
    std::puts("PASS AMD resize, two failed destroys, paced retry, warm-up, 100k stable frames and both entry guards");
}
'''
with tempfile.TemporaryDirectory() as td:
    work = Path(td)
    (work / 'test.cpp').write_text(code, encoding='utf-8')
    if os.name == 'nt':
        cmd = ['cl', '/nologo', '/std:c++20', '/EHsc', '/utf-8', '/W4', '/WX', 'test.cpp', '/Fe:test.exe']
    else:
        cmd = ['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-no-pie',
               '-fsanitize=address,undefined', '-fno-sanitize-recover=all', 'test.cpp', '-o', 'test.exe']
    subprocess.run(cmd, cwd=td, check=True)
    subprocess.run([str(work / 'test.exe')], cwd=td, check=True)
