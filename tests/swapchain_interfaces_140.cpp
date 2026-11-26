#include "QueueIdle.h"
#include <array>
#include <optional>
#include <string_view>

#define LOG_INFO(...)
#define LOG_WARN(...)
#define LOG_ERROR(...)
#define LOG_DEBUG(...)
#define LOG_TRACE(...)
#define STDMETHODCALLTYPE
#define __stdcall
#define USE_LOCAL_MUTEX
#define __uuidof(type) std::string_view{#type}

#include "OwnedMutex.h"

// WRL ownership boundary used by the unchanged production constructor below.
// Raw construction retains; QI writes an already owned reference; Detach alone
// transfers it to the wrapper. Every remaining owner releases on scope exit.
template<class T> class ComPtr
{
    T* value = nullptr;
  public:
    ComPtr() = default;
    explicit ComPtr(T* object) : value(object) { if (value) value->AddRef(); }
    ~ComPtr() { if (value) value->Release(); }
    ComPtr(const ComPtr&) = delete;
    ComPtr& operator=(const ComPtr&) = delete;
    T* Get() const { return value; }
    T** GetAddressOf() { return &value; }
    T* Detach() { return std::exchange(value, nullptr); }
};

using ULONG = unsigned long;
using LONG = long;
using BOOL = bool;
using HWND = void*;
using REFIID = std::string_view;
// This fixture supplies a D3D12 queue, so the constructor never enters its D3D11 branch.
using ID3D11Device = ID3D12CommandQueue;
struct DXGI_PRESENT_PARAMETERS {};
constexpr UINT DXGI_PRESENT_TEST = 1;
constexpr UINT DXGI_PRESENT_DO_NOT_WAIT = 8;
constexpr HRESULT E_NOTIMPL = -10;

inline LONG InterlockedIncrement(LONG* value) { return ++*value; }
inline LONG InterlockedDecrement(LONG* value) { return --*value; }
inline LONG InterlockedIncrement(ULONG* value) { return ++*value; }
inline LONG InterlockedDecrement(ULONG* value) { return --*value; }

struct Ledger
{
    int supported;
    bool common = false;
    std::array<int, 8> queries{}, destructions{};
    std::vector<int> releases;
    const void* base = nullptr;
    const void* lastForwarded = nullptr;
    UINT interval = 0, flags = 0;
    unsigned bindingRetries = 0;
    const DXGI_PRESENT_PARAMETERS* parameters = nullptr;
};

struct Native : IUnknown
{
    Ledger& ledger;
    int id;

    Native(Ledger& ledger, int id) : ledger(ledger), id(id)
    {
        if (!id) ledger.base = this;
    }

    ~Native() override { ++ledger.destructions[id]; }

    ULONG Release()
    {
        assert(refs > 0);
        assert(!ledger.destructions[0]);
        ledger.releases.push_back(id);
        const int remaining = --refs;
        if (!remaining) delete this;
        return remaining;
    }

    template<class Interface> HRESULT QueryInterface(Interface** out)
    {
        constexpr int version = Interface::version;
        ++ledger.queries[version];
        if (version > ledger.supported)
        {
            *out = nullptr;
            return E_NOINTERFACE;
        }
        if (ledger.common)
        {
            *out = static_cast<Interface*>(this);
            AddRef();
        }
        else
            *out = new Interface(ledger, version);
        return S_OK;
    }

    HRESULT Present(UINT interval, UINT flags)
    {
        return Record(interval, flags, nullptr);
    }

    HRESULT Present1(UINT interval, UINT flags, const DXGI_PRESENT_PARAMETERS* parameters)
    {
        return Record(interval, flags, parameters);
    }

    HRESULT RegisterAdaptersChangedEvent(HANDLE event, DWORD* cookie)
    {
        assert(event);
        *cookie = id + 40;
        return Record(0, 0, nullptr);
    }

    HRESULT Record(UINT interval, UINT flags, const DXGI_PRESENT_PARAMETERS* parameters)
    {
        assert(!ledger.destructions[0]);
        ledger.lastForwarded = this;
        ledger.interval = interval;
        ledger.flags = flags;
        ledger.parameters = parameters;
        return 100 + id;
    }
};

namespace DanielSwapchainInterop
{
void RetryPending(Native* native)
{
    assert(native && native == native->ledger.base);
    ++native->ledger.bindingRetries;
}
}

template<int N> struct Interface : Interface<N - 1>
{
    using Interface<N - 1>::Interface;
    static constexpr int version = N;
};
template<> struct Interface<0> : Native { using Native::Native; };

using IDXGISwapChain = Interface<0>;
using IDXGISwapChain1 = Interface<1>;
using IDXGISwapChain2 = Interface<2>;
using IDXGISwapChain3 = Interface<3>;
using IDXGISwapChain4 = Interface<4>;
using IDXGIFactory = Interface<0>;
using IDXGIFactory1 = Interface<1>;
using IDXGIFactory2 = Interface<2>;
using IDXGIFactory3 = Interface<3>;
using IDXGIFactory4 = Interface<4>;
using IDXGIFactory5 = Interface<5>;
using IDXGIFactory6 = Interface<6>;
using IDXGIFactory7 = Interface<7>;
using IDXGIObject = Interface<0>;
using IDXGIDeviceSubObject = Interface<0>;
#include "native_owner_scope103.inc"

struct WrappedIDXGISwapChain4;
struct FG
{
    HWND window = nullptr;
    ID3D12CommandQueue* queue = nullptr;
    bool releaseSucceeds = false;
    int releaseAttempts = 0;
    OwnedMutex Mutex;

    HWND Hwnd() { return window; }
    ID3D12CommandQueue* GetCommandQueue() { return queue; }
    FG* SwapchainContext() { return this; }
    void Deactivate() {}
    bool ReleaseSwapchain(HWND) { ++releaseAttempts; return releaseSucceeds; }
};
enum class FGOutput { NoFG };
struct State
{
    WrappedIDXGISwapChain4* currentWrappedSwapchain = nullptr;
    void* currentSwapchain = nullptr;
    void* currentRealSwapchain = nullptr;
    void* currentFGSwapchain = nullptr;
    FG* currentFG = nullptr;
    bool reflexLimitsFps = true;
    FGOutput activeFgOutput = FGOutput::NoFG;

    static State& Instance() { static State state; return state; }
};
struct Flag { bool value_or_default() { return false; } };
struct Config
{
    Flag FGPreserveSwapChain;
    static Config* Instance() { static Config config; return &config; }
};

static IDXGISwapChain* expectedOwner = nullptr;
namespace MenuOverlayDx
{
    struct RenderTargetGeneration {};
    int cleanupResult = S_OK;
    void SpaceFrameGenerationPresent(UINT) {}

    HRESULT CaptureRenderTargetGeneration(IDXGISwapChain* owner, std::shared_ptr<RenderTargetGeneration>& record)
    {
        assert(owner == expectedOwner);
        record = std::make_shared<RenderTargetGeneration>();
        return S_OK;
    }

    HRESULT CleanupRenderTargetGeneration(const std::shared_ptr<RenderTargetGeneration>& record)
    {
        assert(record);
        return cleanupResult;
    }
}
namespace DlssNr
{
    namespace LegacyFrame {
        struct SourceStamp { std::uint64_t identity=0,generation=0; };
        void CreatedColor(IDXGISwapChain*) {}
        SourceStamp SwapchainSource(IDXGISwapChain*) { return {}; }
    }
    namespace Backend { bool SubmissionHooksWanted() { return false; } }
    namespace Submission::Hooks
    {
        bool IsArmed() { return false; }
        bool ProxyWrapEnabled() { return false; }
        void SetProxyWrap(bool) {}
    }
    namespace AmdBridge { bool EnsureSubmissionHook(ID3D12CommandQueue*) { return false; } }
}
namespace AmdPresentExperimental { void RetireSource(DlssNr::LegacyFrame::SourceStamp) {} }
namespace XeFGInputs { bool IsXeFGSwapChainIID(REFIID) { return false; } }
struct IdentifyGpu
{
    bool dxgiIsDxvk = false;
    static IdentifyGpu getPrimaryGpu() { return {}; }
};
namespace InputCommon { bool can_limit_fps() { return false; } }
namespace FrameLimit { void sleep(bool) {} }
bool IsCompositionWindow(HWND) { return false; }
HWND FindCompositionWindow() { return nullptr; }

static int scCount = 0;
static UINT fCount = 0;

struct WrapperLifetime
{
    static inline int live = 0;
    WrapperLifetime() { ++live; }
    ~WrapperLifetime() { --live; }
};

struct WrappedIDXGISwapChain4 : IUnknown
{
    WrapperLifetime lifetime;
    IUnknown* _device;
    HWND _handle;
    LONG _refcount;
    bool _uwp, _composition;
    int _id = 0;
    UINT _lastFlags = 0;
    QueueIdleSet _idleQueues;
    bool _isD3D11 = false, _retired = false, _menuCaptured = false;
    void* _fgAtRetirement = nullptr;
    std::shared_ptr<MenuOverlayDx::RenderTargetGeneration> _menuAtRetirement;
    DlssNr::LegacyFrame::SourceStamp _nrAtRetirement{};
    bool _nrCaptured = false;
    OwnedMutex _localMutex;
    void CheckForHdrOutput() {}
#include "main_declarations.inc"
};

struct WrappedIDXGIFactory7
{
    WrapperLifetime lifetime;
    UINT _id = 0;
    ULONG _refCount = 0;
#include "factory_declarations.inc"
};

struct ReprojectionDXGISwapChain
{
    WrapperLifetime lifetime;
    QueueIdle _idleQueue; bool _retired=false;
    HWND _handle;
    LONG _refcount;
    bool _uwp;
    int _id = 0;
    UINT _lastFlags = 0;
#include "reprojection_declarations.inc"
};

#include "present.inc"
#include "main_definitions.inc"
#include "factory_definitions.inc"
#include "reprojection_definitions.inc"

void CheckLive(const Ledger& ledger, int queriedVersions)
{
    assert(WrapperLifetime::live == 1);
    assert(ledger.destructions[0] == 0 && "base must remain alive");
    for (int version = 1; version <= queriedVersions; ++version)
    {
        assert(ledger.queries[version] == 1);
        assert(ledger.destructions[version] == 0 && "queried alias must remain alive");
    }
    assert(ledger.releases.empty());
}

void CheckReleased(const Ledger& ledger)
{
    assert(WrapperLifetime::live == 0);
    assert(ledger.releases.size() == size_t(ledger.supported + 1));
    assert(ledger.releases.back() == 0);
    assert(ledger.destructions[0] == 1);
    for (int version = 1; version <= ledger.supported; ++version)
        assert(ledger.destructions[version] == !ledger.common);
}

template<class Wrapper> void CheckAlias(Wrapper* wrapper, REFIID id, HRESULT expected)
{
    void* result = nullptr;
    assert(wrapper->QueryInterface(id, &result) == expected);
    if (expected == S_OK)
    {
        assert(result == wrapper);
        assert(wrapper->Release() == 1);
    }
    else
        assert(!result);
}

template<class Wrapper> void CheckPresent(Wrapper* wrapper, Ledger& ledger)
{
    assert(wrapper->Present(2, DXGI_PRESENT_TEST) == 100);
    assert(ledger.lastForwarded == ledger.base && ledger.interval == 2 && ledger.flags == DXGI_PRESENT_TEST);

    DXGI_PRESENT_PARAMETERS parameters;
    for (UINT flags : {DXGI_PRESENT_TEST, 0u})
    {
        assert(wrapper->Present1(3, flags, &parameters) == (ledger.common ? 100 : 101));
        assert((ledger.lastForwarded == ledger.base) == ledger.common);
        assert(ledger.interval == 3 && ledger.flags == flags && ledger.parameters == &parameters);
    }
    assert(wrapper->Present(4, 0) == 100);
    assert(ledger.lastForwarded == ledger.base && ledger.interval == 4 && ledger.flags == 0 && !ledger.parameters);
}

template<class Wrapper, class Base> void RunSwapchain(Wrapper* wrapper, Ledger& ledger, Base* base)
{
    CheckLive(ledger, 4);
    CheckPresent(wrapper, ledger);
    CheckAlias(wrapper, "IDXGISwapChain1", S_OK);
    CheckAlias(wrapper, "IDXGISwapChain4", ledger.supported == 4 ? S_OK : E_NOINTERFACE);
    CheckLive(ledger, 4);
    if (ledger.common)
        assert(base->refs == ledger.supported + 1);
    else
        assert(base->refs == 1);
}

// The callback can re-enqueue itself. Remove the current item first, as the
// production collector does, and run at most one collection per test step.
void CollectOnce()
{
    auto& items = DeferredRelease::items;
    assert(items.size() == 1);
    if (!items.front().ready()) return;
    auto destroy = std::move(items.front().destroy);
    items.clear();
    destroy();
}

void TestMain(Ledger& ledger, IDXGISwapChain* base)
{
    ID3D12Device device;
    ID3D12CommandQueue queue(&device);
    queue.complete = false;
    HWND window = &device;
    expectedOwner = base;
    auto* wrapper = new WrappedIDXGISwapChain4(base, &queue, window, 0, false, false);
    const auto registered=FrameLifecycle::Dx12::OwnerOf(base);
    assert(registered && registered->owner==reinterpret_cast<std::uintptr_t>(wrapper));
    assert(FrameLifecycle::Dx12::OwnerOf(wrapper)->native==registered->native);
    RunSwapchain(wrapper, ledger, base);
    assert(!FrameLifecycle::Dx12::OwnerOf(base)->presenting);
    assert(ledger.bindingRetries == 2); // Only real Present/Present1, using retained base identity.

    FG provider {window, &queue};
    auto& state = State::Instance();
    state.currentWrappedSwapchain = wrapper;
    state.currentFGSwapchain = &provider;
    state.currentFG = &provider;

    assert(wrapper->Release() == 0);
    assert(queue.signals == 1 && device.last && device.last->value == 0 && handles == 1);
    CheckLive(ledger, 4);
    CollectOnce();
    assert(queue.signals == 1 && !provider.releaseAttempts);
    CheckLive(ledger, 4);

    device.last->value = 1;
    MenuOverlayDx::cleanupResult = E_FAIL;
    CollectOnce();
    assert(!provider.releaseAttempts);
    CheckLive(ledger, 4);
    MenuOverlayDx::cleanupResult = S_OK;
    CollectOnce();
    assert(provider.releaseAttempts == 1);
    CheckLive(ledger, 4);
    provider.releaseSucceeds = true;
    CollectOnce();
    assert(DeferredRelease::items.empty() && queue.refs == 1 && handles == 0 && queue.signals == 1);
    assert(provider.releaseAttempts == 2 && !state.currentFGSwapchain);
    state.currentFG = nullptr;
    CheckReleased(ledger);
    assert(!FrameLifecycle::Owners().Snapshot(reinterpret_cast<std::uintptr_t>(ledger.base)));
}

void TestFactory(Ledger& ledger, IDXGIFactory* base)
{
    auto* wrapper = new WrappedIDXGIFactory7(base);
    CheckLive(ledger, 7);
    Event event;
    DWORD cookie = 0;
    if (ledger.supported == 7)
    {
        assert(wrapper->RegisterAdaptersChangedEvent(&event, &cookie) == (ledger.common ? 100 : 107));
        assert(cookie == (ledger.common ? 40u : 47u));
        assert((ledger.lastForwarded == ledger.base) == ledger.common);
    }
    else
        assert(wrapper->RegisterAdaptersChangedEvent(&event, &cookie) == E_NOTIMPL && !cookie);
    CheckAlias(wrapper, "IDXGIFactory1", S_OK);
    CheckAlias(wrapper, "IDXGIFactory7", ledger.supported == 7 ? S_OK : E_NOINTERFACE);
    CheckLive(ledger, 7);
    assert(base->refs == (ledger.common ? ledger.supported + 1 : 1));
    assert(wrapper->Release() == 0);
    CheckReleased(ledger);
}

void TestReprojection(Ledger& ledger, IDXGISwapChain* base)
{
    ID3D12Device device;
    ID3D12CommandQueue queue(&device);
    auto* wrapper = new ReprojectionDXGISwapChain(base, &queue, nullptr, 0, false);
    RunSwapchain(wrapper, ledger, base);
    queue.complete = false;
    assert(wrapper->Release() == 0);
    CheckLive(ledger, 4);
    assert(!DeferredRelease::items.empty() && queue.refs == 2);
    DeferredRelease::Collect();
    CheckLive(ledger, 4);
    device.last->value = 1;
    DeferredRelease::Collect();
    assert(DeferredRelease::items.empty() && queue.refs == 1);
    CheckReleased(ledger);
}

int main(int argc, char** argv)
{
    assert(argc == 2);
    const std::string_view name = argv[1];
    if (name == "factory")
    {
        Ledger tearOffs {7}, common {7, true}, partial {4};
        TestFactory(tearOffs, new IDXGIFactory(tearOffs, 0));
        TestFactory(common, new IDXGIFactory7(common, 0));
        TestFactory(partial, new IDXGIFactory(partial, 0));
    }
    else
    {
        assert(name == "main" || name == "reprojection");
        const auto test = name == "main" ? TestMain : TestReprojection;
        Ledger tearOffs {4}, common {4, true}, partial {2};
        test(tearOffs, new IDXGISwapChain(tearOffs, 0));
        test(common, new IDXGISwapChain4(common, 0));
        test(partial, new IDXGISwapChain(partial, 0));
    }
}
