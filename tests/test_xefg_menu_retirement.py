#!/usr/bin/env python3
"""Execute XeFG retirement and bridge final release against the real menu cleanup policy.

Production bodies are extracted unchanged. Windows fence/event operations and
vendor SDK calls are boundary doubles. No Windows/GPU/vendor-host claim is made.
"""
from pathlib import Path
import argparse
import hashlib
import json
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
p.add_argument('--out', type=Path, required=True)
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=True)
menu_file = a.repo / 'OptiScaler/menu/menu_overlay_dx.cpp'
xe_file = a.repo / 'OptiScaler/framegen/xefg/XeFG_Dx12.cpp'
bridge_file = a.repo / 'OptiScaler/with_dx12/dx11_with_dx12_sc.cpp'
menu, xe = menu_file.read_text(), xe_file.read_text()

def extract(text, sig):
    start = text.index(sig)
    left = text.index('{', start)
    end, depth = left + 1, 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]

menu_signatures = [
    'static HRESULT WaitForMenuFence(',
    'static bool RetireUntrackedMenuSubmission(',
    'static HRESULT PrepareMenuCleanup(',
    'HRESULT MenuOverlayDx::PrepareRenderTargetCleanup(',
    'HRESULT MenuOverlayDx::CleanupRenderTarget(bool',
]
xe_signatures = [
 'xefg_swapchain_result_t XeFG_Dx12::SetSdkEnabled(',
    'bool XeFG_Dx12::TryDeactivate()',
    'bool XeFG_Dx12::DestroySwapchainContext()',
    'bool XeFG_Dx12::Shutdown()',
    'bool XeFG_Dx12::ReleaseSwapchain(',
]
menu_bodies = [extract(menu, sig) for sig in menu_signatures]
xe_bodies = [extract(xe, sig) for sig in xe_signatures]
bridge_body = extract(bridge_file.read_text(), 'bool Dx11wDx12SC::_FinishFinalRelease()')

stub = r'''
#include <atomic>
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <mutex>
#include <optional>
#include <string>
#include <vector>
using ULONG = unsigned long;
using HRESULT = int;
using UINT = unsigned;
using UINT64 = std::uint64_t;
using HWND = void*;
using HANDLE = void*;
constexpr HRESULT S_OK = 0, E_FAIL = -1;
constexpr HRESULT DXGI_ERROR_WAS_STILL_DRAWING = -200, DXGI_ERROR_DEVICE_REMOVED = -201;
constexpr unsigned WAIT_OBJECT_0 = 0, WAIT_TIMEOUT = 258;
using xefg_swapchain_result_t=int;
constexpr int XEFG_SWAPCHAIN_RESULT_ERROR_OPERATION_IN_PROGRESS=-9, XEFG_SWAPCHAIN_RESULT_ERROR_UNINITIALIZED=-3;
constexpr int XEFG_SWAPCHAIN_RESULT_SUCCESS = 0;
#define LOG_INFO(...)
#define LOG_ERROR(...)
#define LOG_DEBUG(...)
#define LOG_WARN(...)
#define LOG_TRACE(...)
#define LOG_FUNC(...)
#define FAILED(x) ((x) < 0)
#define SUCCEEDED(x) ((x) >= 0)
#define SAFE_RELEASE(x) do { if (x) { (x)->Release(); (x) = nullptr; } } while (0)
std::vector<std::string> events;
unsigned waitResult = WAIT_TIMEOUT, waitCalls = 0;
unsigned WaitForSingleObject(HANDLE, unsigned ms) {
    if (ms != 2000) std::abort();
    ++waitCalls;
    events.emplace_back("menu-wait-2000ms");
    return waitResult;
}
struct Fence {
    UINT64 completed = 0;
    UINT64 GetCompletedValue() { return completed; }
    HRESULT SetEventOnCompletion(UINT64, HANDLE) { return S_OK; }
} menuFence;
struct Queue {
    HRESULT Signal(Fence*, UINT64) { return E_FAIL; }
    void Release() {}
};
// No use-ledger objects exist in this menu-fence fixture. Recovery issuance is
// an external boundary; the production menu fence policy below remains real.
namespace FrameLifecycle::Dx12 {
    struct UseBoundary { void RecoverQueue(Queue*) {} };
    UseBoundary& Uses() { static UseBoundary value; return value; }
}
Queue* g_pd3dCommandQueue = nullptr;
Fence* g_menuFence = &menuFence;
HANDLE g_menuFenceEvent = reinterpret_cast<HANDLE>(1);
UINT64 g_menuFenceValue = 7, g_menuLastSubmittedValue = 7, g_menuRecoveryFenceValue = 0;
Queue* g_menuUntrackedQueue = nullptr;
bool g_menuCleanupPending = false, g_menuCleanupClearQueue = false;
bool _dx11Device = false;
std::recursive_mutex _overlayMutex;
int menuReleased = 0, nrBeforeResize = 0, objectsReleased = 0;
bool menuHeld = false;
// These success-only helpers are never reached by the failing production
// CleanupRenderTarget branch. Their resource effects are boundary accounting.
HRESULT CleanupRenderTargetDx12(bool) { ++menuReleased; g_menuCleanupPending = false; return S_OK; }
void CleanupRenderTargetDx11(bool) { ++menuReleased; }
struct Ref {
    unsigned refs = 1;
    ULONG AddRef() { return ++refs; }
    ULONG Release() { return --refs; }
};
using ID3D12Resource = Ref;
namespace DlssNr::LegacyFrame {
    SourceStamp SwapchainSource(Ref* chain) { return {reinterpret_cast<std::uintptr_t>(chain), 1}; }
}
int nrRetireCalls = 0;
Ref* nrRetiredChain = nullptr;
template<class T> struct ComPtr {
    T* p = nullptr;
    ComPtr& operator=(T* v) { if(v)v->AddRef(); if(p)p->Release(); p=v; return *this; }
    ~ComPtr() { if(p)p->Release(); }
};
namespace AmdPresentExperimental {
    void BeforeResize() { ++nrBeforeResize; }
    void RetireSource(DlssNr::LegacyFrame::SourceStamp source) { ++nrRetireCalls; nrRetiredChain = reinterpret_cast<Ref*>(source.identity); }
    bool IsTarget() { return true; }
    struct Guides { Ref* motion = nullptr; Ref* depth = nullptr; };
    Guides LastGuides() { return {}; }
}
struct FakeMutex {
    bool isOwnedByCurrentThread() const { return false; }
    int getOwner() const { return 0; }
};
struct IFGFeature {
    FakeMutex Mutex;
    virtual ~IFGFeature() = default;
    virtual void* FrameGenerationContext() = 0;
    virtual bool IsActive() = 0;
    virtual void UpdateTarget() = 0;
    virtual void Deactivate() = 0;
    virtual bool ReleaseSwapchain(HWND) = 0;
    virtual HWND Hwnd() = 0;
    virtual void* SwapchainContext() = 0;
};
using IFGFeature_Dx12 = IFGFeature;
enum class SwapchainInteropApi { None, Dx9wDx12, Dx11wDx12 };
enum class FGInput { Upscaler, ForceXeLL };
struct State {
 // Metadata boundary spy; the S8 fixture separately asserts retirement ordering and exact generation.
 struct InputRetirement { unsigned calls=0;void* owner=nullptr;std::uint64_t generation=0;
  void modernRetireContext(void* value,std::uint64_t serial){++calls;owner=value;generation=serial;}
 } slFGInputs;

    FGInput activeFgInput=FGInput::Upscaler;
    bool isShuttingDown = false, fgChanged = false;
    void* currentFGSwapchain = reinterpret_cast<void*>(3);
    SwapchainInteropApi swapchainInteropApi = SwapchainInteropApi::None;
    IFGFeature* currentFG = nullptr;
    void* currentSwapchain = nullptr;
    void* currentWrappedSwapchain = nullptr;
    void* currentRealSwapchain = nullptr;
    void* currentD3D11Device = nullptr;
    static State& Instance() { static State s; return s; }
};
template<class T> struct Option { T value{}; T value_or_default() const { return value; } };
struct Config {
    Option<bool> DlssNrPresent, FGUseMutexForSwapchain;
    static Config* Instance() { static Config c; return &c; }
};
namespace magic_enum { template<class T> const char* enum_name(T) { return "result"; } }
namespace MenuOverlayDx {
    HRESULT PrepareRenderTargetCleanup(bool);
    HRESULT CleanupRenderTarget(bool, HWND);
    void HoldForResize(bool hold) { menuHeld = hold; }
}
int sdkOffResult = 0, sdkDestroyResult = 0;
int sdkOffCalls = 0, sdkDestroyCalls = 0, xellReleaseCalls = 0;
namespace XeFGProxy {
    int SetEnabledImpl(void*, bool enabled) {
        if (enabled) std::abort();
        ++sdkOffCalls; events.emplace_back("sdk-off"); return sdkOffResult;
    }
    auto SetEnabled() { return &SetEnabledImpl; }
    int DestroyImpl(void*) {
        ++sdkDestroyCalls; events.emplace_back("sdk-destroy"); return sdkDestroyResult;
    }
    auto Destroy() { return &DestroyImpl; }
}
namespace InputCommon {
    void release_xefg_xell() { ++xellReleaseCalls; events.emplace_back("release-xell"); }
}
struct OwnedLockGuard { OwnedLockGuard(FakeMutex&, int) {} };
class XeFG_Dx12 final : public IFGFeature {
public:
    std::uint64_t _sdkContextGeneration=1;
    void* _swapChainContext = reinterpret_cast<void*>(1);
    void* _fgContext = reinterpret_cast<void*>(2);
    void* _swapChain = reinterpret_cast<void*>(3);
    std::atomic<bool> _destroyCallInProgress{false};bool _swapchainDestroyUncertain=false;bool _swapChainContextReady = true, _xefgXellAcquired = true, _isActive = true;
    bool _generationOff = false, _waitingNewFrameData = false;
    int _framesToInterpolate = 2;
    std::atomic<bool> _shutdownInProgress{false};
    HWND _hwnd = reinterpret_cast<HWND>(4);
    enum class SdkGeneration { Off, On, LatencyOnly, Uncertain }; std::atomic<SdkGeneration> _sdkGeneration{SdkGeneration::Off};
    xefg::CutContinuity _finalImageContinuity;
    xefg::GenerationAccess _generationAccess; xefg_swapchain_result_t SetSdkEnabled(bool, bool* deferred=nullptr);
    bool TryDeactivate();
    bool DestroySwapchainContext();
    bool Shutdown();
    bool ReleaseSwapchain(HWND) override;
    int GetIndex() const { return 0; }
    bool SubmitUICommandList(UINT) { return true; }
    void ResetPresentState() { events.emplace_back("reset-present"); }
    void ClearPublishedContext() { events.emplace_back("reset-published"); }
    void ReleaseObjects() { ++objectsReleased; events.emplace_back("release-local-objects"); }
    void* FrameGenerationContext() override { return _fgContext; }
    bool IsActive() override { return _isActive; }
    void UpdateTarget() override {}
    void Deactivate() override { if (_isActive || _waitingNewFrameData) TryDeactivate(); }
    HWND Hwnd() override { return _hwnd; }
    void* SwapchainContext() override { return _swapChainContext; }
};
'''
caller_stub = r'''
namespace HostFgSwitch {
    struct Request { int before = 0; };
    struct C { std::optional<Request> Observe(unsigned, unsigned) { return {}; } } Control;
    void RestoreSettings(int) {}
    bool SaveCommittedSelection(bool) { return false; }
}
struct Dx11DepthCrossing { static bool BridgeHost() { return true; } };
int hookClears = 0;
namespace FGHooks { void ClearDx12InteropPresentSC(Ref*) { ++hookClears; } }
namespace GpuFence {
    enum class State { Complete, Removed };
    State Read(Fence*, UINT64) { return State::Complete; }
}
template<class T> void SafeRelease(T*& value) { if(value) { value->Release(); value = nullptr; } }
struct Dx11SceneDepth {
    static Dx11SceneDepth& Instance() { static Dx11SceneDepth d; return d; }
    void EndFor(Ref*) {}
};
namespace ResTrack_Dx11 { void OnDeviceReleased(Ref*) {} }
class Dx11wDx12SC;
std::mutex finalReleaseMutex;
// 1.1.6 H2: no second wrapper shares the FG swapchain in these cases.
bool SharedWithLiveBridge(const void*, const void*) { return false; }
Dx11wDx12SC* quarantinedFinalReleases = nullptr;
int wrappersDestroyed = 0;
class Dx11wDx12SC {
public:
    IFGFeature* _fg = nullptr;
    Ref* _fgSwapChain = nullptr;
    Ref* _real = nullptr;
    Ref* _dx11Device = nullptr;
    HWND _handle = reinterpret_cast<HWND>(4);
    bool _finalReleaseFailed = false, _finalReleasePrepared = false;
    bool _finalReleaseImage = false, _finalReleaseDetached = false;
    DlssNr::LegacyFrame::SourceStamp _finalReleaseSource {};
    ComPtr<Ref> _finalReleaseMotion, _finalReleaseDepth;
    Dx11wDx12SC* _nextFinalRelease = nullptr;
    UINT64 _lastInteropCopyFenceValue = 0, _copyFenceValue = 0;
    std::vector<UINT64> _copyAllocatorFenceValues, _sourceReadFenceValues;
    struct {} _copyTimeline;
    Fence* _copyFence = nullptr;
    // The transport copy has already retired. It does not certify the menu
    // generation on the presentation queue, whose real fence remains pending.
    bool _WaitForCopyQueueIdle() { return true; }
    bool _FinishFinalRelease();
    ~Dx11wDx12SC() { ++wrappersDestroyed; }
};
'''
caller_main = r'''
int TestCaller(const std::string& mode) {
    Ref chain;
    XeFG_Dx12 fg;
    fg._swapChain = &chain;
    const bool plain = mode == "caller-plain-timeout";
    auto* wrapper = new Dx11wDx12SC;
    wrapper->_fg = plain ? nullptr : &fg;
    wrapper->_fgSwapChain = &chain;
    wrapper->_finalReleaseSource = DlssNr::LegacyFrame::SwapchainSource(&chain);
    auto& state = State::Instance();
    state.currentFG = plain ? nullptr : &fg;
    state.currentFGSwapchain = &chain;
    state.currentSwapchain = wrapper;
    state.currentWrappedSwapchain = wrapper;
    state.swapchainInteropApi = SwapchainInteropApi::Dx11wDx12;
    if (mode == "caller-complete") menuFence.completed = 7;
    const bool retired = wrapper->_FinishFinalRelease();
    std::cout << "mode=" << mode << " finalReleaseReturned=" << retired
              << " wrapperDestroyed=" << wrappersDestroyed
              << " menuPending=" << g_menuCleanupPending
              << " menuReleased=" << menuReleased
              << " NRBeforeResize=" << nrBeforeResize
              << " sdkDestroy=" << sdkDestroyCalls
              << " localObjectsReleased=" << objectsReleased
              << " hookClears=" << hookClears
              << " menuHeld=" << menuHeld << '\n';
    if (mode == "caller-complete")
        return retired && wrappersDestroyed == 1 && sdkDestroyCalls == 1 && !menuHeld &&
               nrRetireCalls == 1 && nrRetiredChain == &chain ? 0 : 1;
    if (retired || wrappersDestroyed || sdkDestroyCalls || objectsReleased || nrRetireCalls) {
        std::cerr << "FAIL: actual bridge final release deleted its wrapper after unretired menu work\n";
        return 1;
    }
    // A transient menu timeout must preserve the complete old presentation
    // owner so the normal deferred collector can retry without recreating it.
    if (wrapper->_fgSwapChain != &chain || state.currentFGSwapchain != &chain ||
        chain.refs != 1 || wrapper->_finalReleaseFailed || hookClears || !menuHeld) {
        std::cerr << "FAIL: first cleanup refusal surrendered the chain/hooks or made retirement permanently failed\n";
        return 1;
    }
    if (mode == "caller-timeout-retry") {
        menuFence.completed = 7;
        const bool completed = wrapper->_FinishFinalRelease();
        std::cout << "retryReturned=" << completed << " wrapperDestroyed=" << wrappersDestroyed
                  << " sdkDestroy=" << sdkDestroyCalls << " hookClears=" << hookClears
                  << " menuHeld=" << menuHeld << '\n';
        if (!completed || wrappersDestroyed != 1 || sdkDestroyCalls != 1 ||
            hookClears != 1 || menuHeld || g_menuCleanupPending || nrRetireCalls != 1 || nrRetiredChain != &chain) {
            std::cerr << "FAIL: completed menu fence did not permit one successful final retirement\n";
            return 1;
        }
    }
    return 0;
}
'''
main = r'''
int main(int argc, char** argv) {
    if (argc != 2) return 2;
    const std::string mode = argv[1];
    if (mode.starts_with("caller-")) return TestCaller(mode);
    XeFG_Dx12 fg;
    State::Instance().currentFG = &fg;
    if (mode == "complete" || mode == "sdk-refusal") menuFence.completed = 7;
    if (mode == "stale-event") waitResult = WAIT_OBJECT_0;
    if (mode == "removed") menuFence.completed = UINT64(-1);
    if (mode == "sdk-refusal") sdkDestroyResult = -1;
    const bool expectedRetired = mode == "complete";
    const auto beforeContext = fg._swapChainContext;
    const auto beforeAlias = fg._fgContext;
    const auto beforeSwap = fg._swapChain;
    const bool retired = fg.ReleaseSwapchain(fg.Hwnd());
    std::cout << "mode=" << mode << " retired=" << retired
              << " menuPending=" << g_menuCleanupPending
              << " menuReleased=" << menuReleased
              << " NRBeforeResize=" << nrBeforeResize
              << " sdkDestroy=" << sdkDestroyCalls
              << " localObjectsReleased=" << objectsReleased
              << " contextRetained=" << (fg._swapChainContext == beforeContext)
              << " aliasRetained=" << (fg._fgContext == beforeAlias)
              << " swapRetained=" << (fg._swapChain == beforeSwap)
              << " currentFGSwapchain=" << State::Instance().currentFGSwapchain
              << " shutdownBusy=" << fg._shutdownInProgress.load() << '\n';
    for (const auto& e : events) std::cout << e << '\n';
    if (mode == "complete") {
        if (!retired || menuReleased != 1 || fg._swapChainContext || objectsReleased != 1) return 1;
        return 0;
    }
    if (mode == "sdk-refusal") {
        if (retired || fg._swapChainContext != beforeContext || objectsReleased) return 1;
        return 0;
    }
    // Literal retirement contract: without completion proof the provider must
    // keep its context/local dependants and report failure to its caller.
    if (retired != expectedRetired || fg._swapChainContext != beforeContext ||
        fg._fgContext != beforeAlias || fg._swapChain != beforeSwap ||
        sdkDestroyCalls || objectsReleased || xellReleaseCalls) {
        std::cerr << "FAIL: XeFG reported retirement and discarded provider state after production menu cleanup refused it\n";
        return 1;
    }
    return 0;
}
'''
unit = a.out / 'xefg_menu_retirement.cpp'
binary = a.out / 'xefg_menu_retirement'
unit.write_text(stub + '\n'.join(menu_bodies + xe_bodies) + caller_stub + bridge_body + caller_main + main)
commands = [('compile', ['c++', '-include', str(a.repo/'tests/host_progress_boundary_stub.h'), '-include', str(a.repo/'OptiScaler/framegen/xefg/XeFGPresentObservation.h'), '-include', str(a.repo/'OptiScaler/framegen/xefg/XeFGCutContinuity.h'), '-include', str(a.repo/'OptiScaler/misc/StageTiming103.h'), '-std=c++20', '-O0', '-g', '-fsanitize=undefined', str(unit), '-o', str(binary)])]
commands += [(mode, [str(binary), mode]) for mode in ['complete', 'sdk-refusal', 'timeout', 'stale-event', 'removed', 'caller-complete', 'caller-timeout', 'caller-timeout-retry', 'caller-plain-timeout']]
records = []
for name, command in commands:
    r = subprocess.run(command, text=True, capture_output=True)
    (a.out / (name + '.log')).write_text(r.stdout + r.stderr)
    records.append({'case': name, 'exit_code': r.returncode, 'command': command})
    print(name, r.returncode)
    if name == 'compile' and r.returncode:
        print(r.stderr)
        break
    if name != 'compile': print(r.stdout + r.stderr, end='')
(a.out / 'results.json').write_text(json.dumps({
    'repository_head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=a.repo, text=True).strip(),
    'commands': records,
    'production_bodies': dict(zip(menu_signatures + xe_signatures, [hashlib.sha256(x.encode()).hexdigest() for x in menu_bodies + xe_bodies])),
    'production_caller_body': {'bool Dx11wDx12SC::_FinishFinalRelease()': hashlib.sha256(bridge_body.encode()).hexdigest()},
    'production_files_sha256': {str(f.relative_to(a.repo)): hashlib.sha256(f.read_bytes()).hexdigest() for f in [menu_file, xe_file, bridge_file]},
    'windows_executed': False,
    'gpu_executed': False,
    'sdk_executed': False,
    'modeled_boundaries': ['Windows event/fence completion', 'use-ledger recovery issuance without native GPU objects', 'XeFG SDK Off/Destroy', 'local resource release accounting', 'success-only menu cleanup helpers', 'NR BeforeResize counter and exact-chain source retirement accounting', 'OwnedLockGuard disabled config', 'bridge transport copy already retired', 'bridge destructor counter', 'bridge COM and discovery notifications'],
}, indent=2) + '\n')
raise SystemExit(int(any(x['exit_code'] for x in records)))
