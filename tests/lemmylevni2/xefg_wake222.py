"""Exercise XeFG's real wake, shutdown and debug transitions against a CPU recording SDK."""
import argparse
import subprocess
import tempfile
from pathlib import Path
from run import CXX, cut

parser = argparse.ArgumentParser()
parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
fg = parser.parse_args().root / 'OptiScaler/framegen'
cpp = (fg / 'xefg/XeFG_Dx12.cpp').read_text(encoding='utf-8-sig')
header = (fg / 'xefg/XeFG_Dx12.h').read_text(encoding='utf-8-sig')
base = (fg / 'IFGFeature.cpp').read_text(encoding='utf-8-sig')
dx = (fg / 'IFGFeature_Dx12.cpp').read_text(encoding='utf-8-sig')
debug = cut(cpp, '    if (!_noDistortionField[fIndex])', '    xefg_swapchain_frame_constant_data_t constData')
parts = {
    '@FIELDS@': cut(header, '    bool _uiComposition =', '    // XeFG continuity'),
    '@INIT@': cut(cpp, '        _uiComposition = false;', '        _hudlessFormats.Clear();'),
    '@DEBUG@': debug.split('\n    }\n', 1)[1],
    '@STATE@': cut(base, 'bool IFGFeature::IsActive()', 'bool IFGFeature::IsDispatched()'),
    '@TARGET@': cut(base, 'void IFGFeature::UpdateTarget()', 'UINT64 IFGFeature::FrameCount()'),
    '@WAKE@': cut(dx, '    if (_waitingNewFrameData)', '    auto fIndex = GetIndex();'),
    '@PRESENT@': cut(cpp, '    if ((_fgFramePresentId - _lastFGFramePresentId) > 3', 'bool XeFG_Dx12::SetResource('),
    '@LIFETIME@': cut(cpp, 'void XeFG_Dx12::Activate()', 'bool XeFG_Dx12::Shutdown()'),
    '@EVALUATE@': cut(cpp, '    // If FG Enabled from menu', '    state.scChanged = false;'),
}
assert all(parts.values())
source = r"""
#include <atomic>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <optional>
#define LOG_DEBUG(...) ((void)0)
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
using UINT64 = uint64_t;
using xefg_swapchain_result_t = int;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS = 0, S_OK = 0;
constexpr int XEFG_SWAPCHAIN_DEBUG_FEATURE_TAG_INTERPOLATED_FRAMES = 0;
constexpr int XEFG_SWAPCHAIN_DEBUG_FEATURE_SHOW_ONLY_INTERPOLATION = 1;
namespace XeFGProxy {
int starts = 0, stops = 0, calls[2]{};
bool fail[2]{}, value[2]{}, missing = false;
auto SetEnabled() { return [](void*,bool on) { ++(on ? starts : stops); return 0; }; }
int debug(void*, int option, bool on, void*) {
    ++calls[option];
    if (fail[option]) return -4;
    value[option] = on;
    return 0;
}
auto EnableDebugFeature() { return missing ? nullptr : &debug; }
}
struct Config {
    static Config* Instance(){ static Config c; return &c; }
    struct Flag { bool on = false; bool value_or_default() const { return on; } };
    Flag DlssNrPresent, FGXeFGIgnoreInitChecks, FGXeFGDebugView;
    bool enabled = true;
    bool IsFGEnabled() const { return enabled; }
};
enum class FGInput { DLSSG, Upscaler };
enum GameQuirk { ForceFGRenderSizeMVs = 1 };
struct State {
    static State& Instance() { static State s; return s; }
    FGInput activeFgInput = FGInput::DLSSG;
    int gameQuirks = 0;
    bool fgOnlyGenerated = false, clearCapturedHudlesses = false, fgChanged = false, scChanged = false;
    struct View {
        View TryRead(){ return {}; }
        bool operator!=(std::nullptr_t) const { return false; }
        bool operator==(std::nullptr_t) const { return true; }
        View* operator->(){ return this; }
        int RenderWidth(){ return 1; }
        int DisplayWidth(){ return 1; }
        void Reset(){}
    } currentFeature;
};
struct Hudfix_Dx12 { static void ResetCounters(){} };
using Hudfix_Dx11 = Hudfix_Dx12;
struct ID3D12CommandList { int Close(){ return 0; } };
struct Feature {
    bool _isActive = true, _waitingNewFrameData = false, _generationOff = false, _countNeedsReinit = false;
    UINT64 _frameCount = 5806, _lastDispatchedFrame = 5806, _targetFrame = 0;
    UINT64 _fgFramePresentId = 4, _lastFGFramePresentId = 0;
    void* _swapChainContext = this;
    void* _fgContext = this;
    struct { void Restart(){} void Reset(){} } _dynamicCount, _dynamicCap;
    struct { std::atomic<bool> blocked{false}; void Clear(){ blocked = false; } } _hudlessFormats;
    struct { int getOwner(){ return 0; } void unlockThis(int){} } Mutex;
    struct Queue {
        void ExecuteCommandLists(int, ID3D12CommandList**){ assert(false); }
        void Signal(int,int){ assert(false); }
    } queue, *_gameCommandQueue = &queue;
    ID3D12CommandList* _uiCommandList[1]{};
    bool _uiCommandListResetted[1]{};
    int _uiFence = 0, _uiAllocatorFenceValues[1]{}, device = 0, fgConstants = 0;
    std::optional<int> _depthInvert;
    int GetIndex() { return 0; }
    bool IsLowResMV() { return true; }
    void CreateContext(int,int){ _fgContext = this; }
    void ReleaseObjects(){}
    void ReleaseResourceCopies(){}
    bool Dispatch(){ return true; }
    @FIELDS@
    @STATE@
    @TARGET@
    @LIFETIME@
    bool Present(){
        @PRESENT@
    void NewFrame(){
        ++_frameCount;
        @WAKE@
        _lastFGFramePresentId = _fgFramePresentId;
    }
    void Evaluate(){
        auto& state = State::Instance();
        @EVALUATE@
        state.scChanged = false;
    }
    void Created(){
        @INIT@
    }
    void Debug(){
        auto& state = State::Instance();
        @DEBUG@
    }
};

int main(){
    using namespace XeFGProxy;
    int failures = 0;
    auto check = [&](bool ok,const char* what) {
        if (!ok) { ++failures; std::fprintf(stderr,"FAIL %s\n",what); }
    };
    auto& cfg = *Config::Instance();
    auto& state = State::Instance();
    for (auto input : {FGInput::DLSSG, FGInput::Upscaler}) {
        state.activeFgInput = input;
        // Four presents without new guides arm the existing deferred wake.
        Feature f;
        cfg.enabled = true;
        starts = stops = 0;
        assert(!f.Present() && f.IsActive() && !f._isActive && stops == 1);
        // Streamline may start a frame BEFORE EvaluateState sees the menu's off switch.
        cfg.enabled = false;
        f.NewFrame();
        f.Evaluate();
        check(!f.IsActive() && !starts && stops == 1, "off while waiting must not briefly wake SDK");
        f.Activate();
        check(!f.IsActive() && !starts, "direct activation while off");

        Feature pending;
        assert(!pending.Present());
        pending.Evaluate();
        check(!pending.IsActive(), "off before new input must cancel pending wake");
        Feature destroyed;
        assert(!destroyed.Present());
        destroyed.DestroyFGContext();
        check(!destroyed.IsActive() && !destroyed._fgContext, "no deferred wake across destruction");

        cfg.enabled = true;
        Feature live;
        starts = stops = 0;
        assert(!live.Present());
        live.NewFrame();
        live.Activate();
        check(starts == 1 && stops == 1 && live._isActive && !live._waitingNewFrameData &&
              live._lastDispatchedFrame == 0 && live._targetFrame == 5817, "normal wake exactly once");
        for (int i=0; i<11; ++i) {
            live.NewFrame();
            live.Evaluate();
            check(live.IsPaused() == (i < 10), "preserve ten-frame safety window");
        }
        check(starts == 1 && live._frameCount == 5818, "no repeated activation or frame renumbering");
    }

    Feature d;
    d.Created();
    for (int i=0;i<10000;++i) d.Debug();
    check(!calls[0] && !calls[1], "SDK defaults require no debug writes");
    cfg.FGXeFGDebugView.on = state.fgOnlyGenerated = true;
    for (int i=0;i<10000;++i) d.Debug();
    check(calls[0]==1 && calls[1]==1 && value[0] && value[1], "one write per change");
    Feature second;
    second.Created();
    second.Debug();
    check(calls[0]==2 && calls[1]==2, "debug selection is local to a swapchain");
    d.Created();
    d.Debug();
    check(calls[0]==3 && calls[1]==3, "recreated context reapplies both choices");
    cfg.FGXeFGDebugView.on = false;
    fail[0] = true;
    for (int i=0;i<10000;++i) d.Debug();
    check(calls[0]==4 && calls[1]==3 && value[0], "no repeated rejected setter");
    cfg.FGXeFGDebugView.on = true;
    d.Debug();
    fail[0] = false;
    cfg.FGXeFGDebugView.on = state.fgOnlyGenerated = false;
    d.Debug();
    check(calls[0]==5 && calls[1]==4 && !value[0] && !value[1], "retry on user change");
    if (failures) return 1;
    missing = true;
    cfg.FGXeFGDebugView.on = state.fgOnlyGenerated = true;
    d.Debug();
    assert(calls[0]==5 && calls[1]==4);
    missing = false;
    d.Debug();
    assert(calls[0]==6 && calls[1]==5 && value[0] && value[1]);
    std::puts("XeFG wake: off, destroy, resume, ten-frame guard and debug SDK transitions passed");
}
"""
for anchor, block in parts.items():
    source = source.replace(anchor, block.replace('XeFG_Dx12::', '').replace('IFGFeature::', ''))
with tempfile.TemporaryDirectory() as work:
    exe = Path(work) / 'wake'
    subprocess.run(CXX + ['-x', 'c++', '-', '-o', str(exe)], input=source, text=True, check=True)
    subprocess.run([str(exe)], check=True)
