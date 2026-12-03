#include "FoveationMath.h"
#include "GuideReadLease.h"
#include "FinalImageGuideReadScope.h"
#if __has_include("DanielOutputPolicy.h")
#include "DanielOutputPolicy.h"
#endif
#include "NrColourGuardState.h"
#include "NrSourceDetailLifetime.h"
#include "../OptiScaler/dlssnr/backend/LegacyFrameHistory.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiNrControls.h"
#include "../OptiScaler/with_dx12/BridgeCopyPolicy.h"
#include "../OptiScaler/telemetry/FrameDropTrace.h"
#include "../OptiScaler/diagnostics/HostProgress.h"
#include "../OptiScaler/diagnostics/BridgeStall116.h" // 1.1.6 G4: _BridgeFailure publishes the bridge state
#if __has_include("PresentContinuity.h")
#include "PresentContinuity.h"
#endif
#include "residual.inc"
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include <memory>
#include <utility>
#include <climits>

namespace GuideProgress = Lemmylevni::Diagnostics::HostProgress;
using GuideDetail = GuideProgress::CoreGuideDetail;
using DlssNr::LegacyFrame::SourceHistory;
using DlssNr::LegacyFrame::SourceStamp;
using AmdPreSr::NrSourceDetail::FrameIdentity;
namespace Guard = AmdPreSr::NrColourGuard;
using UINT = unsigned;
using UINT64 = uint64_t;
using HRESULT = int;
constexpr HRESULT E_FAIL = -1;
constexpr HRESULT S_OK = 0;
constexpr HRESULT DXGI_ERROR_WAS_STILL_DRAWING = static_cast<HRESULT>(0x887A000Au);
constexpr HRESULT DXGI_ERROR_DEVICE_RESET = static_cast<HRESULT>(0x887A0007u);
constexpr UINT DXGI_PRESENT_DO_NOT_WAIT = 8;
uint64_t GetTickCount64();
#define LOG_ERROR(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_INFO(...) ((void)0)
#define LOG_TRACE(...) ((void)0)

int failures = 0;
void Expect(bool value, const char* description)
{
    if (!value) { std::fprintf(stderr, "FAIL %s\n", description); ++failures; }
}
constexpr bool FAILED(HRESULT result) { return result < 0; }
constexpr bool SUCCEEDED(HRESULT result) { return result >= 0; }
constexpr unsigned D3D12_RESOURCE_DIMENSION_TEXTURE2D=3, DXGI_FORMAT_R32_FLOAT=4;
struct ID3D12Device {};
ID3D12Device mainDevice, foreignDevice;
template<class T> struct Ptr {
    T* p{};
    T* Get() const { return p; }
    explicit operator bool() const { return p != nullptr; }
    bool operator==(std::nullptr_t) const { return p == nullptr; }
};
template<class T> struct ComPtr : Ptr<T> {
    ComPtr() = default;
    ComPtr(ComPtr&& other) noexcept { this->p = std::exchange(other.p, nullptr); }
    ComPtr& operator=(ComPtr&& other) noexcept {
        Reset();
        this->p = std::exchange(other.p, nullptr);
        return *this;
    }
    ComPtr& operator=(T* pointer) {
        if (pointer) pointer->AddRef();
        Reset();
        this->p = pointer;
        return *this;
    }
    ~ComPtr() { Reset(); }
    void Reset() {
        if constexpr (requires(T* item) { item->Release(); })
            if (this->p) this->p->Release();
        this->p = nullptr;
    }
    T* operator->() const { return this->p; }
    T** operator&() { return &this->p; }
};
#define IID_PPV_ARGS(arg) (arg)
struct Resource {
    int value = 0;
    struct Desc {
        unsigned Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D, Width=1280, Height=720, Format=DXGI_FORMAT_R32_FLOAT;
        struct { unsigned Count=1, Quality=0; } SampleDesc;
        unsigned MipLevels=1, DepthOrArraySize=1;
    } desc{};
    ID3D12Device* owner = &mainDevice;
    Desc GetDesc() const { return desc; }
    HRESULT GetDevice(ID3D12Device** out) { *out=owner; return owner ? 0 : E_FAIL; }
};
struct DepthRecordingSpy {
    Resource* resource=nullptr;unsigned calls=0;
    void Recorded(Resource* r){resource=r;++calls;}
};
struct D3D12_TEXTURE_COPY_LOCATION { Resource* pResource = nullptr; };
constexpr int D3D12_RESOURCE_STATE_COMMON=0, D3D12_RESOURCE_STATE_COPY_DEST=1,
    D3D12_RESOURCE_STATE_COPY_SOURCE=2, D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=3;
void Transition(int*, Resource*, int, int) {}
struct Cmd { int* Get() { return nullptr; } Cmd* operator->() { return this; }
    void CopyResource(Resource* dst, Resource* src) { *dst = *src; }
    void CopyTextureRegion(D3D12_TEXTURE_COPY_LOCATION*, int, int, int,
                           D3D12_TEXTURE_COPY_LOCATION*, void*) {} };

struct Palette {
    using Status = Guard::Status;
    Guard::ReferenceMode mode;
    FrameIdentity referenceIdentity{};
    bool referenceReady = false;
    uint64_t lastFrameTick=0, lastStatusTick=0;
    Guard::AllocationBackoff allocationBackoff;
    std::atomic<Status>& PublishedStatus = Guard::PublishedStatus;
#include "colour_invalidate.inc"
};
struct Runtime {
    unsigned invalidations = 0;
    void InvalidateHistory() { ++invalidations; }
};
struct Stabilizer { void Invalidate() {} };
namespace NC { constexpr unsigned FoveationReset = 1; }
struct {
    uintptr_t context = 0;
    bool safety = false, mfgEligible = false;
    uint64_t observedTick = 0;
} guideSafetyReport;
struct Guides {
    // Native-pair admission is tested separately; this fixture follows owned
    // estimated-motion copies and the game's common-state depth input.
    static constexpr bool usingNative = false;
#ifndef LEGACY_RESIDUAL
    AmdPresentExperimental::ResidualContinuity residualHistory;
#endif
    bool lastLayerInput = false;
    SourceHistory sourceHistory;
    Runtime* mochizuki = nullptr;
#if __has_include("DanielOutputPolicy.h")
    Runtime* daniel = nullptr;
    AmdPreSr::DanielOutput::Continuity danielResidualHistory;
#endif
    Stabilizer* stabilizer = nullptr;
    AmdPreSr::Foveation::Grid lastFoveationGrid{};
    unsigned telemetryEpoch = 0;
    bool guideResetPending = false, depthHeld = false, lastDepthReal = false;
    bool lastFlowValid = false, lastMfgEligible = false, lastGuideSafety = false;
    std::uint64_t sourceDetailGeneration = 1;
    SourceStamp guideSource{};
    unsigned resets = 0;
    unsigned width=1280, height=720;
    Ptr<ID3D12Device> device{&mainDevice};
    Resource mv{}, z{};
    Ptr<Resource> motion{&mv}, depth{&z}, cornerDepth{};
    Cmd cmd;
    DepthRecordingSpy depthRecording;
    Palette* colourGuard = nullptr;
    void ResetGuideHistory(bool = false) { ++resets; guideSource={}; guideResetPending=false; }
#include "guide.inc"
    void Frame(SourceStamp source, Resource* realDepth) {
        const auto inputDepthState = D3D12_RESOURCE_STATE_COMMON;
        auto* lease=&depthRecording;const auto previousRecordings=depthRecording.calls;
        FollowGuideSource(source);
#include "depth.inc"
        Expect(depthRecording.calls==previousRecordings+(lastDepthReal?1u:0u),
               "only accepted real depth notifies the recording lease");
        if(lastDepthReal)Expect(depthRecording.resource==realDepth,"recording lease names the exact copied depth");
    }
    void Hud(bool useLayers) {
#include "hud.inc"
    }
    void Grid(const AmdPreSr::Foveation::Grid& actualGrid) {
        struct Frame { bool reset = false; } f, neuralInput;
        struct { unsigned resetFlags = 0; } observation;
        const bool measure = false;
        const int telemetryId = 0;
        struct { void SetSourceEpoch(int, unsigned) {} } telemetry;
#include "grid.inc"
    }
};

struct Swap {
    SourceStamp source;
    unsigned calls = 0;
    UINT lastFlags = 0;
    HRESULT result = S_OK;
    HRESULT Present(UINT, UINT flags) { ++calls; lastFlags = flags; return result; }
};
namespace DlssNr::LegacyFrame {
SourceStamp SwapchainSource(Swap* swap) { return swap ? swap->source : SourceStamp{}; }
}
Swap a{{1,1}}, b{{2,1}};
SourceHistory history;
namespace AmdPresentExperimental {
struct Guides {};
::Guides* routedContext = nullptr;
void BypassSource(SourceStamp source) {
    history.Invalidate(source);
    if (routedContext) routedContext->BypassSource(source);
}
void Bypass(Swap* swap) { BypassSource(DlssNr::LegacyFrame::SwapchainSource(swap)); }
bool isTarget = true;
bool IsTarget() { return isTarget; }
bool Render(Swap*,int,int,int,Guides*,bool,bool,DlssNr::LegacyFrame::FrameUse,void*) { return true; }
}
enum class SwapchainInteropApi { None, Dx11wDx12, Dx9wDx12 };
enum class FGInput { Upscaler };
enum class FGOutput { XeFG };
enum class API { DX9 };
struct Feature { virtual ~Feature()=default; int* GetCommandQueue() { static int queue=0; return &queue; } };
// Final-image FG source admission is a separate sink from this NR history fixture.
struct XeFG_Dx12:Feature {
    struct PresentSource {std::uintptr_t owner=0;std::uint64_t epoch=0;};
    PresentSource QualifyPresentSource(Swap*){return {1,1};}
    std::uint64_t BeginFinalImageSource(PresentSource,SourceStamp){return 1;}
    void SkipPresentAdmission(){}
};
namespace DlssNr::Backend { bool PresentRuntimeSupported() { return true; } }
struct State {
    struct { bool modernRoute() const { return false; } } slFGInputs;
    Swap* currentFGSwapchain = &a;
    void* currentFeature = nullptr;
    float screenWidth = 0, screenHeight = 0;
    API swapchainApi = API::DX9;
    Feature feature;
    Feature* currentFG = &feature;
    SwapchainInteropApi swapchainInteropApi = SwapchainInteropApi::None;
    FGInput activeFgInput = FGInput::Upscaler;
    FGOutput activeFgOutput = FGOutput::XeFG;
    static State& Instance() { static State state; return state; }
};
// No native debug view is requested in this source-history fixture.
namespace native::motion_debug { int Selected() { return -1; } }
namespace FGHooks { bool IsDx12InteropPresentSC(Swap*) { return false; } }
namespace Hudfix_Dx11 { void PresentEnd() {} }
namespace Dx12SceneDepth {
struct Tracker {
    static Tracker& Instance() { static Tracker t; return t; }
    void Present(int*, int, int, bool, bool) {}
};
}
namespace MenuOverlayDx {
void FinalImageFrameGen(Swap*,Feature* = nullptr);
void Present(Swap*, UINT, UINT, void*, int, int, bool, Swap*, Resource* = nullptr) {}
}
struct ConfigOption { bool value; bool value_or_default() const { return value; } };
struct Config { ConfigOption DlssNrPresent{true}, FGEnabled{false}, NrDx12OrderedGuides{false}; static Config* Instance() { static Config c; return &c; } };
namespace Util { struct Path { int parent_path() { return 0; } }; Path DllPath() { return {}; } }
constexpr UINT DXGI_PRESENT_TEST = 1;

void MenuOverlayDx::FinalImageFrameGen(Swap* fgSwapChain,Feature*)
{
    const auto& state = State::Instance();
    auto fg = state.currentFG;
    [[maybe_unused]] const auto& config = *Config::Instance();
    const bool xefg = true, fgEnabled = false, neural = false;
    [[maybe_unused]] bool ready = false;
#include "native.inc"
}
void FgPresent(Swap* This, bool willPresent)
{
    Feature* nativeSourceLease=nullptr;
    [[maybe_unused]] auto* config = Config::Instance();
#include "fg.inc"
}
void Overlay(Swap* pSwapChain, UINT Flags, bool fgPresents)
{
    const bool attemptedOwnedRender = false;
    [[maybe_unused]] const bool _dx10Target = false;
#include "overlay.inc"
}
struct Interop {
    Swap* _fgSwapChain = &a;
    Swap* _real = &b;
    unsigned _presentFallbacks = 0;
    bool _fgSizeDiffers = false;
    struct DeviceHealth { HRESULT reason = S_OK; HRESULT GetDeviceRemovedReason() { return reason; } };
    DeviceHealth* _dx11Device = nullptr;
    DeviceHealth* _dx12Device = nullptr;
    BridgeCopy::Recovery _bridgeRecovery;
    BridgeCopy::Timeline _copyTimeline;
    bool _ResizeFgToReal() { return false; }
    int _dx12CommandQueue = 0, _handle = 0;
#include "dx11_failure.inc"
    HRESULT Present(UINT Flags) {
        const bool dx11HudfixPresent = false;
        const UINT SyncInterval = 0;
#include "dx11_test.inc"
        namespace Drop = Lemmylevni::Telemetry::FrameDrop;
        const auto finishTrace = [](HRESULT result, Drop::Failure) { return result; };
#include "dx11_drop.inc"
    }
    void BothOff() {
        Resource* realDepth = nullptr;
        struct { void Used(int) {} } _depthCrossing;
        const bool fgHookedPresenter = true;
        [[maybe_unused]] bool attemptedOwnedRender = false;
        const UINT SyncInterval = 0, Flags = 0;
#include "dx11_end.inc"
    }
};
namespace Dx9WithDx12 { bool depthWanted = true; bool DepthWanted() { return depthWanted; } }
struct Dx9 {
    Ptr<Swap> swap{&a};
    bool skipping = false;
    int queue12 = 0;
    bool NrWanted() { return false; }
    int NrSettings() { return 0; }
#include "dx9_skip.inc"
    bool DepthAdmission() {
        const Ptr<int> game;
        struct {
            bool Present(Ptr<int>) { return true; }
            bool Present(int*) { return true; }
        } sceneDepth;
#include "dx9_depth.inc"
        return depthFrame;
    }
    void BothOff() {
        void* realDepth = nullptr;
#include "dx9_delivery.inc"
        (void)ready;
    }
};

struct D3D12_RANGE { unsigned begin, end; };
struct Readback {
    uint32_t words[4]{};
    HRESULT Map(int, D3D12_RANGE*, void** out) { *out = words; return 0; }
    void Unmap(int, D3D12_RANGE*) {}
};
struct PalettePoll : Palette {
    struct Slot {
        uint64_t readbackFence;
        uint32_t readbackEpoch, readbackToken;
        Readback* readback;
    };
    std::unique_ptr<Slot> slot;
    std::atomic<std::uint32_t>& CaptureRequest = Guard::CaptureRequest;
#include "colour_poll.inc"
};

using HWND = void*;
constexpr UINT MinimumSize = 64;
constexpr HRESULT D3D_OK = 0;
constexpr unsigned D3DBACKBUFFER_TYPE_MONO = 0;
int mainWindow, otherWindow;
struct D3DSURFACE_DESC { unsigned Width = 1280, Height = 720; };
constexpr unsigned D3DSWAPEFFECT_FLIPEX = 5;
struct D3DPRESENT_PARAMETERS {
    HWND hDeviceWindow = &mainWindow;
    bool Windowed = true;
    unsigned SwapEffect = 0, PresentationInterval = 0;
};
struct D3DDEVICE_CREATION_PARAMETERS { HWND hFocusWindow = &mainWindow; };
struct IUnknown {
    int refs = 1;
    void AddRef() { ++refs; }
    void Release() { --refs; }
};
struct IDirect3DSurface9 {
    D3DSURFACE_DESC desc;
    bool describe = true;
    HRESULT GetDesc(D3DSURFACE_DESC* out) { *out = desc; return describe ? 0 : E_FAIL; }
};
unsigned dx9Thread = 1;
struct IDirect3DDevice9 {
    IUnknown* identity = nullptr;
    unsigned retainedInterfaces = 0, finalReleaseThread = 0;
    unsigned identityQueries = 0;
    bool appOwnsDevice = true;
    void AddRef() { ++retainedInterfaces; }
    void CheckFinalRelease() {
        if (!appOwnsDevice && !retainedInterfaces) finalReleaseThread = dx9Thread;
    }
    void Release() { --retainedInterfaces; CheckFinalRelease(); }
    void ReleaseApp() { appOwnsDevice = false; CheckFinalRelease(); }
    bool cooperative = true, creationParameters = true;
    HRESULT QueryInterface(IUnknown** out) {
        ++identityQueries;
        *out = identity;
        if (!identity) return E_FAIL;
        identity->AddRef();
        return 0;
    }
    HRESULT TestCooperativeLevel() const { return cooperative ? 0 : E_FAIL; }
    HRESULT GetCreationParameters(D3DDEVICE_CREATION_PARAMETERS* out) {
        *out = {};
        return creationParameters ? 0 : E_FAIL;
    }
};
struct IDirect3DSwapChain9 {
    IUnknown* identity = nullptr;
    IDirect3DSurface9 back;
    D3DPRESENT_PARAMETERS params;
    bool backBuffer = true, presentParameters = true;
    HRESULT QueryInterface(IUnknown** out) {
        *out = identity;
        if (!identity) return E_FAIL;
        identity->AddRef();
        return 0;
    }
    HRESULT GetBackBuffer(UINT, UINT, IDirect3DSurface9** out) {
        if (!backBuffer) return E_FAIL;
        *out = &back;
        return 0;
    }
    HRESULT GetPresentParameters(D3DPRESENT_PARAMETERS* out) {
        if (!presentParameters) return E_FAIL;
        *out = params;
        return 0;
    }
};
uint64_t dx9Now = 10;
uint64_t GetTickCount64() { return dx9Now; }
namespace MenuOverlayDx9 {
bool allocateObjects = false, objectsPending = false;
unsigned resetCalls = 0;
void Shutdown() { objectsPending = false; }
void BeforeReset() { ++resetCalls; objectsPending = false; }
void Present(IDirect3DDevice9*, IDirect3DSurface9*, HWND) {
    if (allocateObjects) objectsPending = true;
}
}
namespace Util { double MillisecondsNow() { return 0.0; } }
struct Dx9Entry {
#include "dx9_owner.inc"
    HWND flipWindow = nullptr;
    struct Staging {} stage;
    Ptr<Staging> stagingTexture;
    uint64_t lastPresent = 0;
    UINT otherFrames = 0, frames = 0;
    Ptr<Swap> swap{&a};
    SourceStamp nrSource{3,1};
    unsigned recordedFrames = 0, retirementAttempts = 0, presenterRetirementAttempts = 0;
    bool resetOnRecord = false, fullscreenSaid = false, presenterFailed = false;
    bool wantPresenter = true, wantNr = true, releaseFrameObjects = true, releasePresenter = true;
    bool createPresenter = true;
    double spentCapture = 0, spentMenu = 0;

    bool ReleasePresenter(bool) {
        ++presenterRetirementAttempts;
        if (!releasePresenter) return false;
        swap.p = nullptr;
        return true;
    }
    bool ReleaseFrameObjects() {
        ++retirementAttempts;
        if (!releaseFrameObjects) return false;
        stagingTexture.p = nullptr;
        return true;
    }
    bool PresenterWanted() const { return wantPresenter; }
    bool EnsureD3D12(IDirect3DDevice9*) { return true; }
    bool Size(const D3DSURFACE_DESC&) { stagingTexture.p = &stage; return true; }
    bool CreatePresenter() {
        MenuOverlayDx9::Shutdown();
        if (!createPresenter) { presenterFailed = true; return false; }
        swap.p = &a;
        return true;
    }
    bool NrWanted() { return wantNr; }
    bool Capture(IDirect3DSurface9*) { return true; }
    void Report() {}
    void PresentThroughSwap(IDirect3DSurface9*, UINT) { Record(swap.Get()->source); }
    void NeuralInPlace(IDirect3DSurface9*) { Record(nrSource); }

    void Record(SourceStamp source) {
        ++recordedFrames;
        auto& context = *AmdPresentExperimental::routedContext;
        resetOnRecord = context.sourceHistory.ResetRequired(source);
        context.FollowGuideSource(source);
        context.sourceHistory.Recorded(source);
#ifndef LEGACY_RESIDUAL
        context.residualHistory.passes = 2;
#endif
    }
#include "dx9_input.inc"
#include "dx9_entry.inc"
};

void Dx9EarlyCases()
{
    Guides context;
    Palette palette;
    palette.mode.Observe(true);
    context.colourGuard = &palette;
    AmdPresentExperimental::routedContext = &context;
    IUnknown ownedIdentity, otherIdentity, deviceIdentity, otherDeviceIdentity;
    IDirect3DDevice9 game{&deviceIdentity}, gameAlias{&deviceIdentity}, otherDevice{&otherDeviceIdentity};
    IDirect3DSwapChain9 chain{&ownedIdentity}, alias{&ownedIdentity}, otherChain{&otherIdentity};
    auto entryOwner = std::make_unique<Dx9Entry>();
    auto& entry = *entryOwner;

    Expect(entry.Present(&game, &chain, nullptr), "owned D3D9 input establishes history");
    const auto epoch = palette.mode.epoch;
    chain.backBuffer = false;
    otherChain.backBuffer = false;
    Expect(!entry.Present(&otherDevice, &chain, nullptr) && !entry.Present(&game, &otherChain, nullptr) &&
           !entry.Present(&game, &chain, &otherWindow) && !context.guideResetPending && palette.mode.epoch == epoch,
           "failed foreign device, chain and override target preserve the active source");
    chain.params.hDeviceWindow = &otherWindow;
    Expect(!entry.Present(&game, &chain, nullptr) && !context.guideResetPending && palette.mode.epoch == epoch,
           "fresh metadata identifies a foreign target despite backbuffer failure");
    chain.params.hDeviceWindow = &mainWindow;
    Expect(!entry.Present(&game, &chain, nullptr), "owned acquisition failure rejects the input");
    Expect(context.guideResetPending && palette.mode.epoch != epoch && context.sourceHistory.ResetRequired(a.source),
           "owned acquisition failure invalidates guide and palette history");
#ifndef LEGACY_RESIDUAL
    Expect(!context.residualHistory.passes, "owned acquisition failure invalidates residual history");
#endif
    chain.backBuffer = true;
    Expect(entry.Present(&game, &chain, nullptr) && entry.resetOnRecord && entry.recordedFrames == 2,
           "same-size recovery begins with reset history");
    alias.presentParameters = false;
    Expect(!entry.Present(&game, &alias, nullptr) && context.guideResetPending,
           "metadata failure on a canonical alias invalidates the verified source");
    Expect(entry.Present(&game, &chain, nullptr), "owner recovers after metadata failure");
    chain.back.desc.Width = 32;
    Expect(!entry.Present(&game, &chain, nullptr) && context.guideResetPending,
           "undersized owned input invalidates history");
    chain.back.desc.Width = 1280;
    Expect(entry.Present(&game, &chain, nullptr), "owner recovers after undersized input");
    game.cooperative = false;
    const auto cooperativeEpoch = palette.mode.epoch;
    chain.params.hDeviceWindow = &otherWindow;
    Expect(!entry.Present(&game, &chain, nullptr) && !context.guideResetPending &&
           palette.mode.epoch == cooperativeEpoch,
           "cooperative rejection preserves history for an available foreign default target");
    chain.params.hDeviceWindow = &mainWindow;
    Expect(!entry.Present(&game, &chain, nullptr) && context.guideResetPending,
           "known owner cooperative-level rejection invalidates history");
    Expect(ownedIdentity.refs == 2 && otherIdentity.refs == 1, "exactly one verified chain reference is retained");
    game.cooperative = true;
    Expect(entry.Present(&game, &chain, nullptr), "owner recovers after cooperative-level failure");
    const auto beforeTransition = palette.mode.epoch;
    otherChain.backBuffer = true;
    otherChain.params.hDeviceWindow = &otherWindow;
    Expect(entry.Present(&game, &otherChain, &mainWindow) && entry.resetOnRecord && palette.mode.epoch != beforeTransition,
           "accepted chain replacement on the same device and target resets history before processing");
    Expect(ownedIdentity.refs == 1 && otherIdentity.refs == 2, "accepted replacement releases the old chain reference");
    otherChain.presentParameters = false;
    Expect(!entry.Present(&game, &otherChain, nullptr) && !context.guideResetPending,
           "the observed foreign default target cannot invalidate an overridden active target");
    Expect(!entry.Present(&game, &otherChain, &mainWindow) && context.guideResetPending,
           "the same rejected chain with the active override invalidates its history");
    entry.BeforeReset(&otherDevice, nullptr);
    Expect(otherIdentity.refs == 2, "foreign reset preserves the verified chain reference");
    entry.releaseFrameObjects = false;
    const auto beforeReset = entry.retirementAttempts;
    entry.BeforeReset(&gameAlias, nullptr);
    Expect(otherIdentity.refs == 1, "native reset through a device alias releases the chain before GPU retirement");
    Expect(deviceIdentity.refs == 1, "native reset releases the verified device identity");
    Expect(entry.retirementAttempts == beforeReset + 1 && entry.stagingTexture,
           "the failed first alias reset leaves the staging resource pending");
    entry.releaseFrameObjects = true;
    entry.BeforeReset(&otherDevice, nullptr);
    Expect(entry.retirementAttempts == beforeReset + 1 && entry.stagingTexture,
           "a foreign reset cannot retire the pending staging resource");
    entry.BeforeReset(&gameAlias, nullptr);
    const bool frameRetry = entry.retirementAttempts == beforeReset + 2 && !entry.stagingTexture &&
                            deviceIdentity.refs == 1 && !gameAlias.retainedInterfaces;

    otherChain.presentParameters = true;
    Expect(entry.Present(&game, &otherChain, &mainWindow), "owner reestablishes the presenter after reset");
    // The visible presenter can outlive a failed stage allocation after resize.
    entry.stagingTexture.p = nullptr;
    D3DPRESENT_PARAMETERS fullscreen;
    fullscreen.Windowed = false;
    entry.releasePresenter = false;
    const auto beforePresenterReset = entry.presenterRetirementAttempts;
    entry.BeforeReset(&gameAlias, &fullscreen);
    const bool firstPresenterReset = entry.presenterRetirementAttempts == beforePresenterReset + 1 && entry.swap &&
                                     otherIdentity.refs == 1 && deviceIdentity.refs == 1;
    entry.releasePresenter = true;
    IDirect3DDevice9 retryAlias{&deviceIdentity};
    entry.BeforeReset(&retryAlias, &fullscreen);
    const bool presenterRetry = firstPresenterReset && entry.presenterRetirementAttempts == beforePresenterReset + 2 &&
                                !entry.swap && !gameAlias.retainedInterfaces && !retryAlias.retainedInterfaces;
    entry.swap.p = nullptr;
    entry.wantPresenter = false;
    Expect(!entry.Present(&game, &chain, nullptr) && context.guideSource == entry.nrSource,
           "in-place D3D9 admission remembers the producer");
    chain.back.describe = false;
    Expect(!entry.Present(&game, &chain, nullptr) && context.guideResetPending &&
           context.sourceHistory.ResetRequired(entry.nrSource), "owned in-place metadata failure invalidates its source");

    dx9Now += 2000;
    otherChain.params.hDeviceWindow = &mainWindow;
    entry.releaseFrameObjects = false;
    const auto beforeReplacement = entry.frames;
    entry.Present(&otherDevice, &otherChain, nullptr);
    const bool failedReplacementKeepsOwner = entry.frames == beforeReplacement;
    entry.releaseFrameObjects = true;
    entry.Present(&otherDevice, &otherChain, nullptr);
    const bool replacementFollows = entry.frames == beforeReplacement + 1 && !game.retainedInterfaces;
    Expect(frameRetry && presenterRetry && failedReplacementKeepsOwner && replacementFollows,
           "alias Reset retries retire frame and presenter resources with verified owner replacement");
    entryOwner.reset();
    Expect(!otherDevice.retainedInterfaces, "bridge teardown releases the final followed-device reference");
    AmdPresentExperimental::routedContext = nullptr;
}

void Dx9NativeTeardownCases()
{
    for (const bool exclusive : {true, false})
    {
        IUnknown deviceIdentity, replacementIdentity, chainIdentity, replacementChainIdentity;
        IDirect3DDevice9 oldDevice{&deviceIdentity}, replacement{&replacementIdentity};
        IDirect3DSwapChain9 oldChain{&chainIdentity}, replacementChain{&replacementChainIdentity};
        oldChain.params.Windowed = !exclusive;
        replacementChain.params.hDeviceWindow = &otherWindow;
        Dx9Entry entry;
        entry.swap.p = nullptr;
        entry.wantPresenter = entry.wantNr = false;

        dx9Thread = 1;
        const bool nativeFirst = !entry.Present(&oldDevice, &oldChain, nullptr) && entry.frames == 1 &&
                                 !entry.swap && !entry.stagingTexture && chainIdentity.refs == 1;
        oldDevice.ReleaseApp();
        dx9Now += 2000;
        dx9Thread = 2;
        // A different D3D9 object's exclusive device stays lost until its predecessor dies.
        if (exclusive) replacement.cooperative = oldDevice.finalReleaseThread != 0;
        entry.Present(&replacement, &replacementChain, nullptr);
        if (exclusive)
            Expect(nativeFirst && entry.frames == 2 && oldDevice.finalReleaseThread == 1,
                   "native-only fullscreen releases the exclusive device before replacement Present");
        else
            Expect(nativeFirst && entry.frames == 2 && oldDevice.finalReleaseThread == 1,
                   "cross-window handoff cannot perform the final device Release on the incoming thread");
    }
    dx9Thread = 1;
}

void Dx9UnadmittedResetCases()
{
    // These routes acquire cleanup obligations without admitting a producer.
    // Keeping identity capture in followInput (or only in Follow) breaks them.
    for (const bool stageBeforePresenterFailure : {true, false})
    {
        IUnknown deviceIdentity, foreignIdentity, chainIdentity;
        IDirect3DDevice9 game{&deviceIdentity}, alias{&deviceIdentity}, foreign{&foreignIdentity};
        IDirect3DSwapChain9 chain{&chainIdentity};
        Dx9Entry entry;
        entry.swap.p = nullptr;
        entry.wantNr = false;
        entry.wantPresenter = stageBeforePresenterFailure;
        entry.createPresenter = false;
        MenuOverlayDx9::objectsPending = false;

        for (unsigned cycle = 0; cycle < 2; ++cycle)
        {
            // Presenter failure latches off further attempts. After successful
            // Reset, the native menu can acquire fresh objects on this device.
            const bool expectStaging = stageBeforePresenterFailure && cycle == 0;
            MenuOverlayDx9::allocateObjects = !expectStaging;
            Expect(!entry.Present(&game, &chain, nullptr) && entry.frames == cycle + 1 &&
                   entry.recordedFrames == 0 && !entry.inputChain && !entry.swap &&
                   bool(entry.stagingTexture) == expectStaging &&
                   MenuOverlayDx9::objectsPending == !expectStaging,
                   "native fallback acquires staging or menu cleanup without producer admission");
            Expect(deviceIdentity.refs == 1 && chainIdentity.refs == 1 && !game.retainedInterfaces,
                   "unadmitted cleanup ownership adds no persistent COM reference");

            const auto retirements = entry.retirementAttempts;
            const auto menuResets = MenuOverlayDx9::resetCalls;
            const auto gameQueries = game.identityQueries;
            // A rejected foreign Present must not replace the cleanup owner.
            Expect(!entry.Present(&foreign, &chain, nullptr) && entry.frames == cycle + 1,
                   "recent native owner rejects foreign Present takeover");
            entry.BeforeReset(&foreign, nullptr);
            Expect(entry.retirementAttempts == retirements && MenuOverlayDx9::resetCalls == menuResets,
                   "foreign Reset cannot retire unadmitted staging or menu objects");

            entry.releaseFrameObjects = false;
            entry.BeforeReset(&alias, nullptr);
            Expect(entry.retirementAttempts == retirements + 1 && MenuOverlayDx9::resetCalls == menuResets &&
                   bool(entry.stagingTexture) == expectStaging &&
                   MenuOverlayDx9::objectsPending == !expectStaging,
                   "unadmitted alias Reset respects pending frame retirement");
            entry.releaseFrameObjects = true;
            entry.BeforeReset(&foreign, nullptr);
            IDirect3DDevice9 retryAlias{&deviceIdentity};
            entry.BeforeReset(&retryAlias, nullptr);
            Expect(entry.retirementAttempts == retirements + 2 && !entry.stagingTexture &&
                   MenuOverlayDx9::resetCalls == menuResets + 1 && !MenuOverlayDx9::objectsPending,
                   expectStaging
                       ? "alias Reset retires staging after failed first presenter"
                       : "alias Reset retires native menu without producer admission and after recovery");
            Expect(game.identityQueries == gameQueries && deviceIdentity.refs == 1 &&
                   !alias.retainedInterfaces && !retryAlias.retainedInterfaces,
                   "alias Reset queries only its live interface and balances temporary references");
            // Exact-interface control also prevents an alias regression from
            // leaving resources behind in the next recovery scenario.
            entry.BeforeReset(&game, nullptr);
            Expect(!entry.stagingTexture && !MenuOverlayDx9::objectsPending,
                   "exact-interface Reset retires unadmitted native resources");
            // Simulate successful native Reset: the next Present reacquires
            // resources on the same device/window without another Follow.
        }
    }
    MenuOverlayDx9::allocateObjects = false;
}

void DepthCases()
{
    Guides context;
    Resource fresh{21};
    context.Frame(a.source, &fresh);
    Expect(context.lastDepthReal && context.z.value == 21, "fresh depth copied");
    context.Frame(b.source, nullptr);
    Expect(context.resets == 2 && !context.lastDepthReal && context.z.value == 50, "same-size A to B cannot use A depth");
    context.Frame(b.source, &fresh);
    context.Frame(b.source, nullptr);
    Expect(!context.lastDepthReal && context.z.value == 50, "missing same-source depth clears old depth");
    fresh.value = 31;
    context.Frame(b.source, &fresh);
    context.Frame(b.source, nullptr); // explicit owner disable also passes null
    Expect(!context.lastDepthReal && context.z.value == 50, "disable discards previous real depth");
    fresh.value = 42;
    context.Frame(b.source, &fresh);
    Expect(context.lastDepthReal && context.z.value == 42, "fresh re-enable copies new depth");
    fresh.desc.Format = 99;
    context.Frame(b.source, &fresh);
    Expect(!context.lastDepthReal && context.z.value == 50, "non-copy-compatible depth is synthetic");
    fresh.desc.Format = DXGI_FORMAT_R32_FLOAT;
    fresh.owner = &foreignDevice;
    context.Frame(b.source, &fresh);
    Expect(!context.lastDepthReal && context.z.value == 50, "another device's depth is synthetic");
    Dx9 presenter;
    Dx9WithDx12::depthWanted = false;
    Expect(!presenter.DepthAdmission(), "explicit D3D9 disable overrides an available depth capture");
    Dx9WithDx12::depthWanted = true;
    Expect(presenter.DepthAdmission(), "explicit D3D9 re-enable admits a fresh capture");
}

void OwnerCases()
{
    history.Recorded(a.source);
    FgPresent(&a, true);
    Expect(history.ResetRequired(a.source), "native FG both-off real frame invalidates source");
    history.Recorded(a.source);
    FgPresent(&a, false);
    Interop crossing;
    const auto beforeTest = b.calls;
    Expect(crossing.Present(DXGI_PRESENT_TEST) == S_OK && b.calls == beforeTest + 1 &&
           crossing._presentFallbacks == 0 && b.lastFlags == DXGI_PRESENT_TEST,
           "TEST forwards the original flags without entering bridge failure handling");
    Overlay(&a, DXGI_PRESENT_TEST, false);
    Overlay(&a, 0, true);
    FgPresent(&b, true);
    Expect(!history.ResetRequired(a.source), "TEST, generated and foreign source preserve active history");
    const SourceStamp oldGeneration{a.source.identity, a.source.generation};
    const SourceStamp newGeneration{a.source.identity, a.source.generation + 1};
    history.Recorded(newGeneration);
    history.Invalidate(oldGeneration);
    Expect(!history.ResetRequired(newGeneration), "a stale source generation cannot invalidate the current generation");
    history.Recorded(a.source);
    Swap alias{a.source};
    FgPresent(&alias, true);
    Expect(history.ResetRequired(a.source), "native FG aliases share the private-data source");
    history.Recorded(a.source);
    Config::Instance()->DlssNrPresent.value = false;
    AmdPresentExperimental::isTarget = false;
    FgPresent(&a, true);
    Expect(history.ResetRequired(a.source), "explicit native route disable invalidates its real source");
    Config::Instance()->DlssNrPresent.value = true;
    AmdPresentExperimental::isTarget = true;
    history.Recorded(a.source);
    Expect(crossing.Present(0) == DXGI_ERROR_WAS_STILL_DRAWING && history.ResetRequired(a.source),
           "interop copy failure invalidates the visible source and defers its receipt");
    history.Recorded(b.source);
    Expect(crossing.Present(0) == DXGI_ERROR_WAS_STILL_DRAWING &&
           (b.lastFlags & DXGI_PRESENT_DO_NOT_WAIT) != 0,
           "hidden successful drain remains nonblocking and cannot create a visible receipt");
    Expect(!history.ResetRequired(b.source), "interop copy failure preserves the hidden source");
    bool repeatedDeferred = true;
    for (unsigned frame = 0; frame < 40; ++frame) {
        history.Recorded(a.source);
        repeatedDeferred &= crossing.Present(0) == DXGI_ERROR_WAS_STILL_DRAWING && history.ResetRequired(a.source);
    }
    Expect(repeatedDeferred && crossing._presentFallbacks == 42,
           "healthy repeated failures retain source invalidation without synthesizing device loss");
    Interop::DeviceHealth device;
    device.reason = DXGI_ERROR_DEVICE_RESET;
    crossing._dx12Device = &device;
    const auto beforeLoss = b.calls;
    Expect(crossing.Present(0) == DXGI_ERROR_DEVICE_RESET && b.calls == beforeLoss,
           "actual device health error propagates before draining the hidden chain");
    crossing._dx12Device = nullptr;
    b.result = E_FAIL;
    Expect(crossing.Present(0) == E_FAIL, "actual hidden chain error remains a failure");
    b.result = S_OK;
    history.Recorded(a.source);
    crossing.BothOff();
    Expect(history.ResetRequired(a.source), "interop both-off invalidates the visible source");
    history.Recorded(a.source);
    Dx9 presenter;
    presenter.Skip("copy", E_FAIL);
    Expect(history.ResetRequired(a.source), "owned D3D9 copy failure invalidates the presenter source");
    history.Recorded(a.source);
    State::Instance().swapchainInteropApi = SwapchainInteropApi::Dx9wDx12;
    FgPresent(&a, true);
    Overlay(&a, 0, false);
    Expect(!history.ResetRequired(a.source), "owned D3D9 output does not invalidate bridge input history");
    State::Instance().swapchainInteropApi = SwapchainInteropApi::None;
    history.Recorded(a.source);
    presenter.BothOff();
    Expect(history.ResetRequired(a.source), "owned D3D9 both-off invalidates the presenter source");
}

void PaletteCases()
{
    Guides context;
    PalettePoll poll;
    poll.mode.Observe(true);
    context.colourGuard = &poll;
    context.FollowGuideSource(a.source);
    const auto initial = context.sourceDetailGeneration;
    const auto oldEpoch = poll.mode.epoch;
    Readback rb{{oldEpoch, 0, 0, 1}};
    poll.slot = std::make_unique<PalettePoll::Slot>(PalettePoll::Slot{5,oldEpoch,0,&rb});
    Guard::PublishedStatus.store(Guard::Status::NeedReference);
    context.FollowGuideSource(a.source);
    Expect(context.sourceDetailGeneration == initial, "same-source pan keeps palette epoch");
    context.FollowGuideSource(b.source);
    Expect(context.sourceDetailGeneration != initial && poll.mode.epoch != oldEpoch, "same-size B rotates palette epoch");
    poll.PollCapture(4);
    Expect(poll.slot->readbackFence == 5, "stale readback remains leased until its real fence");
    poll.PollCapture(5);
    Expect(!poll.referenceReady && Guard::PublishedStatus.load() == Guard::Status::NeedReference &&
           !poll.slot->readbackFence, "a completed stale palette readback cannot publish Ready");
    rb.words[0] = poll.mode.epoch;
    poll.slot->readbackEpoch = poll.mode.epoch;
    poll.slot->readbackFence = 6;
    poll.PollCapture(6);
    Expect(poll.referenceReady && Guard::PublishedStatus.load() == Guard::Status::Ready,
           "the current palette readback can publish Ready");
    const auto beforeGeneration = context.sourceDetailGeneration;
    context.FollowGuideSource({b.source.identity, b.source.generation + 1});
    Expect(context.sourceDetailGeneration != beforeGeneration, "new generation rotates palette epoch");
    const auto beforeHud = context.sourceDetailGeneration;
    context.Hud(true);
    Expect(context.sourceDetailGeneration != beforeHud, "HUD source transition rotates palette epoch");
    context.FollowGuideSource(context.guideSource);
    const auto beforeGrid = context.sourceDetailGeneration;
    namespace Fov = AmdPreSr::Foveation;
    context.Grid(Fov::MakeGrid(1280,720,Fov::Preset(0)));
    context.Grid(Fov::MakeGrid(1280,720,Fov::Preset(1)));
    Expect(context.sourceDetailGeneration != beforeGrid, "actual grid transition rotates palette epoch");
    const auto stableGrid = context.sourceDetailGeneration;
    context.Grid(Fov::MakeGrid(1280,720,Fov::Preset(1)));
    Expect(context.sourceDetailGeneration == stableGrid, "unchanged actual grid keeps palette epoch");

    const auto active = context.guideSource;
    Runtime runtime;
    context.mochizuki = &runtime;
    context.sourceHistory.Recorded(active);
    context.lastDepthReal = context.lastFlowValid = true;
    context.BypassSource(a.source);
    Expect(!context.guideResetPending && context.lastDepthReal && !runtime.invalidations &&
           context.sourceDetailGeneration == stableGrid, "foreign bypass preserves the current guide and palette");
    poll.mode.SelectManual(true);poll.referenceReady=true;
    const auto manualDropEpoch=poll.mode.epoch;
    context.BypassSource(active);
    Expect(context.guideResetPending && !context.lastDepthReal && !context.lastFlowValid &&
           context.sourceHistory.ResetRequired(active) && runtime.invalidations == 1 &&
           context.sourceDetailGeneration != stableGrid, "owned drop invalidates histories without retiring resources");
    Expect(poll.mode.manual&&!poll.referenceReady&&poll.mode.epoch!=manualDropEpoch,
           "owned-source interruption keeps manual mode but invalidates its palette; recapture is required");
}

void ResidualCases()
{
#ifdef LEGACY_RESIDUAL
    const bool previousStable = true, safeHistory = true;
    const unsigned now = 100, lastModifiedTick = 90;
    const struct { bool reset = false; } f;
    const auto oldDecision = [&] { return LEGACY_CONTINUOUS; };
    Expect(!oldDecision(), "changed model generation rejects old residual");
    Expect(!oldDecision(), "changed settings generation rejects old residual");
    Expect(!oldDecision(), "zero-pass submission rejects old residual");
#else
    using AmdPresentExperimental::PreparedIdentity;
    using AmdPresentExperimental::ResidualContinuity;
    MochizukiNrInfo proof{};
    proof.struct_size = sizeof proof;
    proof.model_identity_flags = MOCHIZUKI_NR_MODEL_RESOLVED;
    proof.model_generation = 4;
    proof.model_settings_generation = 5;
    proof.fast_frame_id = 9;
    proof.fast_observed_tick = 101;
    proof.fast_real_passes = 2;
    const auto identity = PreparedIdentity(proof, 3, 7, 8);
    Expect(identity == FrameIdentity{3,7,4,5,9}, "fresh prepared frame supplies exact identity");
    Expect(!PreparedIdentity(proof, 3, 7, 9).Valid(3), "cached prepared frame is refused");
    ResidualContinuity residual;
    residual.Commit(identity, &proof, 100);
    Expect(residual.passes == 2, "matching submission records pass count");
    const FrameIdentity next{3,7,4,5,10};
    Expect(residual.CanBlend(next, 115, true, false), "consecutive admitted residual can blend");
    Expect(!residual.CanBlend({3,7,8,5,10}, 115, true, false), "changed model generation rejects old residual");
    Expect(!residual.CanBlend({3,7,4,6,10}, 115, true, false), "changed settings generation rejects old residual");
    Expect(!residual.CanBlend({3,8,4,5,10}, 115, true, false), "new source epoch rejects old residual");
    Expect(!residual.CanBlend({3,7,4,5,11}, 115, true, false), "skipped runtime attempt rejects old residual");
    Expect(!residual.CanBlend(next, 115, false, false), "missing current guide evidence rejects old residual");
    Expect(!residual.CanBlend(next, 115, true, true), "guide reset rejects old residual");
    Expect(!residual.CanBlend(next, 350, true, false), "old residual is expired");
    proof.fast_real_passes = 0;
    residual.Commit(identity, &proof, 100);
    Expect(!residual.CanBlend(next, 115, true, false), "zero-pass submission rejects old residual");
    proof.fast_real_passes = 2;
    residual.Commit(identity, &proof, 102);
    Expect(!residual.CanBlend(next, 115, true, false), "stale submission time rejects old residual");
    proof.struct_size = offsetof(MochizukiNrInfo, model_settings_generation);
    residual.Commit(identity, &proof, 100);
    Expect(!residual.CanBlend(next, 115, true, false), "partial identity rejects old residual");
    residual.Commit(identity, nullptr, 100);
    Expect(!residual.CanBlend(next, 115, true, false), "missing submission proof rejects old residual");
#endif
}

int main()
{
    DepthCases();
    OwnerCases();
    Dx9EarlyCases();
    Dx9NativeTeardownCases();
    Dx9UnadmittedResetCases();
    PaletteCases();
    ResidualCases();
    if (!failures) std::puts("source_continuity_140 passed");
    return failures ? 1 : 0;
}
