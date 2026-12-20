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
for fn in ('CreateSwapchainInternal', 'CreateSwapchain1Internal'):
    body = cut(cpp, 'bool FSRFG_Dx12::' + fn + '(', '\n}')
    assert body.index('BindAmdMfg22(') < body.index('amdFinal221 && !_amd22') < body.index('Api22().CreateContext')
dispatch = cut(cpp, 'bool FSRFG_Dx12::Dispatch()', 'void InterpolateCameraBasis')
assert dispatch.index('FinalInputs221(') < dispatch.index('Api22().Dispatch(')
assert dispatch.index('ExecuteCommandList(fIndex)') < dispatch.index('_final221.Publish(')
assert 'state.amdGuides221.load(' in dispatch
callback = cut(cpp, 'ffxReturnCode_t FSRFG_Dx12::DispatchCallback(', '// Skipped while FG is off')
assert 'state.amdGuides221.load(' not in callback
ordinary = cut(cpp, '    // check for status\n    if (!Config::Instance()->IsFGEnabled()', 'auto scFormat =')
provider = cut(cpp, 'ffxReturnCode_t FSRFG_Dx12::DispatchProvider221(', 'FSRFG_Dx12::~FSRFG_Dx12()')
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
enum class FGInput { Upscaler, NoFG };
struct Feature { unsigned frames = 0; unsigned FrameCount(){return frames;} };
struct State {
    bool amdFinal221=true;
    Feature* currentFeature{};
    void* currentFG{};
    void* currentFGSwapchain{};
    std::atomic_bool amdMfgBound22{true}, amdGuides221{true};
    bool isShuttingDown=false, scChanged=false, fgChanged=false, openFgActive=false;
    FGInput activeFgInput=FGInput::Upscaler;
    static State& Instance(){static State s;return s;}
};
struct Option {bool b=true;bool value_or_default()const{return b;}};
struct Config {
    Option DlssNrPresent, OpenFGFinalImage;
    bool enabled=true;
    bool IsFGEnabled(){return enabled;}
    static Config* Instance(){static Config cfg;return &cfg;}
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
    struct { unsigned displayWidth, displayHeight; } _constants;
''' + cut(header, 'struct PreparedFrames221', 'bool _amdRetiring22') + r'''
    bool FinalInputs221(const ffxDispatchDescFrameGenerationPrepare& input) const;
    bool _amd22=true, _amdRetiring22=false, _isActive=true, paused=false;
    void* _fgContext=this;
    void* _swapChainContext=this;
    std::mutex _callbackResourceMutex;
    std::optional<UINT64> _lastFrameId;
    bool IsPaused(){return paused;}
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
''' + provider + r'''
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
            if (reason==10) fg.paused=true;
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
            fg.paused=fg._amdRetiring22=false;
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
