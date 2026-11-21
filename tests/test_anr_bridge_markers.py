"""Replay the production Streamline marker ordering with a queued source and a resumed provider."""
from pathlib import Path
import subprocess
import tempfile


root = Path(__file__).resolve().parents[1]
hooks = (root / "OptiScaler/hooks/FG_Hooks.cpp").read_text()
before = hooks[hooks.index("    sl::FrameToken* localToken"):hooks.index("    if (willPresent) LegacyLatency::PresentStart();")]
prepare = hooks[hooks.index("        const auto bridgeDlssg"):hooks.index("        finalImagePrepared = prepared;") + len("        finalImagePrepared = prepared;")]
after = hooks[hooks.index("    // The old game's process"):hooks.index("    HRESULT result;", hooks.index("    // The old game's process"))]
end = hooks.index("    if (tokenResult ==", hooks.index("    const auto presentStart ="))
finish = hooks[end:hooks.index("    if (state.swapchainInteropApi", end)]

driver = r"""
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <framegen/dlssg/PresentedRate.h>
#include <framegen/xefg/XeFGPresentObservation.h>
enum class FGOutput { DLSSG };
enum class FGInput { Upscaler };
enum class SwapchainInteropApi { None, Dx11wDx12 };
namespace sl {
enum class Result { eOk, eErrorReflexAPI };
struct FrameToken { unsigned id; };
enum class PCLMarker { ePresentStart, ePresentEnd };
}
struct ScopedOptiScalerReflex {};
struct Flags { bool value_or_default() const { return true; } };
struct CFG { Flags FGDLSSGUseGamesReflexMarkers; };
struct SC { int GetCurrentBackBufferIndex() { return 0; } };
using IDXGISwapChain4 = SC;

bool enabled, accepted, gameMarkers, failStart, nullToken, haveSleep, haveMark, haveGet, failGet;
unsigned starts, ends, sleeps, gets, activeId, endId;
sl::FrameToken dispatched{945}, newest{946};
struct FG {
    virtual ~FG() = default;
    virtual bool Present() { return accepted; }
    unsigned FrameCount() const { return newest.id; }
};
struct DLSSG_Dx12 : FG {
    PresentedRate _presentedRate;
    PresentedRate::PresentScope BeginPresentObservation() { return _presentedRate.BeginPresent(); }
    bool PresentWithToken(sl::FrameToken*& token) {
        enabled = accepted;
        token = nullToken ? nullptr : &dispatched;
        return accepted;
    }
};
struct XeFG_Dx12 : FG {xefg::PresentObservation* Observation(){std::abort();}};
struct State {
    FGOutput activeFgOutput = FGOutput::DLSSG;
    FGInput activeFgInput = FGInput::Upscaler;
    SwapchainInteropApi swapchainInteropApi = SwapchainInteropApi::Dx11wDx12;
    FG* currentFG{};
    int dlssgDetectedInterpolationCount = 0;
    struct Inputs {
        bool modernRoute() const { return false; }
        bool modernPresent(XeFG_Dx12*) { std::abort(); }
    } slFGInputs;
};
namespace ReflexHooks { bool gameIsSendingMarkers() { return gameMarkers; } }
namespace Util { bool IsDx9BridgeHost() { return true; } }
sl::Result get(sl::FrameToken*& target, const uint32_t* id) {
    ++gets;
    if (*id != newest.id) std::abort();
    target = nullToken ? nullptr : &newest;
    return failGet ? sl::Result::eErrorReflexAPI : sl::Result::eOk;
}
sl::Result mark(sl::PCLMarker event, const sl::FrameToken& token) {
    if (event == sl::PCLMarker::ePresentStart) {
        ++starts;
        if (enabled) activeId = token.id;
        return failStart ? sl::Result::eErrorReflexAPI : sl::Result::eOk;
    }
    ++ends;
    endId = token.id;
    return sl::Result::eOk;
}
sl::Result sleepMarker(const sl::FrameToken& token) { if (token.id != endId) std::abort(); ++sleeps; return sl::Result::eOk; }
struct StreamlineProxy {
    static auto GetNewFrameToken() { return haveGet ? &get : nullptr; }
    static auto PCLSetMarker() { return haveMark ? &mark : nullptr; }
    static auto ReflexSleep() { return haveSleep ? &sleepMarker : nullptr; }
};
constexpr unsigned DXGI_PRESENT_DO_NOT_WAIT=8;
void run(bool bridge, bool owner, unsigned Flags) {
    XeFG_Dx12* xefgOwner=nullptr;
    CFG cfg;
    auto* config = &cfg;
    SC sc;
    auto* This = &sc;
    DLSSG_Dx12 provider;
    FG* fg = &provider;
    State state;
    state.currentFG = fg;
    if (!bridge) state.swapchainInteropApi = SwapchainInteropApi::None;
    bool willPresent = true, fgFeatureActive = true, finalImagePrepared = false, finalImageOwned = owner;
    BEFORE_MARKERS
    PROVIDER_CALL
    AFTER_DISPATCH
    FINISH_MARKERS
}
int main() {
    unsigned cases = 0;
    // In the native route Reflex is already live. In the bridge route dispatch re-enables it.
    for (int flags = 0; flags < 2048; ++flags) {
        bool bridge = flags & 1, owner = flags & 2;
        accepted = flags & 4; gameMarkers = flags & 8; nullToken = flags & 16;
        failStart = flags & 32; haveSleep = flags & 64;
        haveMark = flags & 128; haveGet = flags & 256; failGet = flags & 512;
        enabled = !bridge;
        starts = ends = sleeps = gets = activeId = endId = 0;
        const bool nonblocking=(flags & 1024)!=0;
        run(bridge, owner, nonblocking?DXGI_PRESENT_DO_NOT_WAIT:0);
        const bool lookup = !bridge && !gameMarkers && haveGet && haveMark;
        const bool start = haveMark && !nullToken && (bridge ? (owner && accepted) : (lookup && !failGet));
        const bool end = start && !failStart;
        const unsigned expectedId = bridge ? dispatched.id : newest.id;
        if (gets != unsigned(lookup) || starts != unsigned(start) || ends != unsigned(end) ||
            sleeps != unsigned(end && haveSleep && !nonblocking) || (start && activeId != expectedId) || (end && endId != expectedId)) {
            std::cerr << "marker regression flags=" << flags << '\n';
            return 1;
        }
        ++cases;
    }
    std::cout << cases << " private/native Reflex cases passed\n";
}
"""
for placeholder, body in (("BEFORE_MARKERS", before), ("PROVIDER_CALL", prepare),
                          ("AFTER_DISPATCH", after), ("FINISH_MARKERS", finish)):
    driver = driver.replace(placeholder, body)
with tempfile.TemporaryDirectory() as tmp:
    cpp = Path(tmp) / "markers.cpp"
    exe = cpp.with_suffix("")
    cpp.write_text(driver)
    subprocess.run(["c++", "-std=c++20", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                    "-I" + str(root / "OptiScaler"), str(cpp), "-o", str(exe)], check=True)
    subprocess.run([str(exe)], check=True)
