#include "AmdMfgHost22.h"
#include "AmdMfgStats222.h"
#include <misc/IdentifyGpu.h>

// Keep selection fixed from swapchain creation to destruction. The game, SR,
// Vulkan and OpenFG continue using the normal FFX loader and its context map.
const FfxModule& FSRFG_Dx12::Api22() const
{
    static const FfxModule stock = []
    {
        FfxModule api {};
        api.CreateContext = &FfxApiProxy::D3D12_CreateContext;
        api.DestroyContext = &FfxApiProxy::D3D12_DestroyContext;
        api.Query = &FfxApiProxy::D3D12_Query;
        api.Configure = &FfxApiProxy::D3D12_Configure;
        api.Dispatch = &FfxApiProxy::D3D12_Dispatch;
        return api;
    }();
    return _amd22 ? *_amd22 : stock;
}

namespace LemmyAmd22
{
// Provider lifetime is process-wide. Only the OptiScaler thread logs, once per window.
// The callback and DXGI threads publish counters and never call back into the host.
static void Poll222(const FfxModule* provider, Sample222 phase)
{
    if (!provider)
        return;
    static Window222 window;
    const auto now = GetTickCount64();
    if (!window.Due(now, phase))
        return;

    const auto proc = KernelBaseProxy::GetProcAddress_();
    auto read = reinterpret_cast<Read222>(proc(provider->dll, "LemmyAmdRead222"));
    Report222 report {};
    if (!window.Poll(read, now, phase, report))
        return;
    LARGE_INTEGER frequency {};
    QueryPerformanceFrequency(&frequency);
    const auto& d = report.delta;
    LOG_INFO("LemmyAMD222 ms={} dispatch={} gen_requested={} gen_queued={} dispatch_failed={} real_ok={} single_ok={} "
             "first_ok={} extra_ok={} present_failed={} occluded={} other_status={} skipped={} proxy_ok={} "
             "proxy_not_ok={} proxy_timed={} proxy_cpu_ms={:.3f} real_hz={:.2f} present_hz={:.2f}",
             report.elapsedMs, d[Groups], d[RequestedGen], d[QueuedGen], d[DispatchFailed], report.Originals(),
             d[SingleOk], d[FirstOk], d[ExtraOk], d[Failed], d[Occluded], d[OtherStatus], d[Skipped], d[ProxyOk],
             d[ProxyNotOk], d[ProxyTimed], report.ProxyMs(frequency.QuadPart), report.Rate(report.Originals()),
             report.Rate(report.Originals() + report.Generated()));
}

// Run only during swapchain creation. Check the queue's actual adapter, not the
// menu's primary GPU. The DX11 host publishes Dx11wDx12 after this call returns.
static const FfxModule* Candidate221(IDXGIFactory* factory, ID3D12CommandQueue* queue)
{
    const auto& state = State::Instance();
    const bool route = state.swapchainInteropApi == SwapchainInteropApi::None ||
                       (state.amdFinal221 && (state.swapchainInteropApi == SwapchainInteropApi::Dx11wDx12 ||
                                              state.swapchainInteropApi == SwapchainInteropApi::Dx9wDx12));
    if (!factory || !queue || state.openFgActive || state.activeFgOutput != FGOutput::FSRFG ||
        state.activeFgInput != FGInput::Upscaler || !route || queue->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT)
        return nullptr;
    ScopedSkipSpoofingGlobal skipSpoofingGlobal {};
    Microsoft::WRL::ComPtr<ID3D12Device> device;
    Microsoft::WRL::ComPtr<ID3D12DXVKInteropDevice> vkd3dInterop;
    Microsoft::WRL::ComPtr<IDXGIFactory4> dxgi;
    Microsoft::WRL::ComPtr<IDXGIAdapter1> adapter;
    DXGI_ADAPTER_DESC1 desc {};
    if (FAILED(queue->GetDevice(IID_PPV_ARGS(&device))) ||
        SUCCEEDED(device->QueryInterface(IID_PPV_ARGS(&vkd3dInterop))) ||
        FAILED(factory->QueryInterface(IID_PPV_ARGS(&dxgi))) ||
        FAILED(dxgi->EnumAdapterByLuid(device->GetAdapterLuid(), IID_PPV_ARGS(&adapter))) ||
        FAILED(adapter->GetDesc1(&desc)) ||
        !LemmyAmd22::Eligible(LemmyAmd22::NativeWindows11(state.isRunningOnLinux), route,
                              state.activeFgInput == FGInput::Upscaler, desc.VendorId, desc.DeviceId,
                              state.amdFinal221))
    {
        return nullptr;
    }
    // Qualified by a private ABI export. Never load a similarly named DLL from PATH.
    static const FfxModule dedicated = []
    {
        FfxModule api {};
        const auto path = Util::DllPath().parent_path() / L"OptiScaler" / L"AmdMfg" / L"LemmyAmdMfg.dll";
        auto dll =
            LoadLibraryExW(path.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
        if (!dll)
            return api;
        const auto proc = KernelBaseProxy::GetProcAddress_();
        auto ready = reinterpret_cast<unsigned (*)()>(proc(dll, "LemmyAmdReady22"));
        api.CreateContext = reinterpret_cast<PfnFfxCreateContext>(proc(dll, "ffxCreateContext"));
        api.DestroyContext = reinterpret_cast<PfnFfxDestroyContext>(proc(dll, "ffxDestroyContext"));
        api.Configure = reinterpret_cast<PfnFfxConfigure>(proc(dll, "ffxConfigure"));
        api.Query = reinterpret_cast<PfnFfxQuery>(proc(dll, "ffxQuery"));
        api.Dispatch = reinterpret_cast<PfnFfxDispatch>(proc(dll, "ffxDispatch"));
        // After initialization the provider owns callbacks through process exit.
        if (ready && api.CreateContext && api.DestroyContext && api.Configure && api.Query && api.Dispatch &&
            proc(dll, "LemmyAmdMultiplier22") && proc(dll, "LemmyAmdGet221") && proc(dll, "LemmyAmdSet221") &&
            ready() == 22)
            api.dll = dll;
        return api;
    }();
    if (dedicated.dll)
    {
        uint64_t count = 0;
        ffxQueryDescGetVersions check {};
        check.header.type = FFX_API_QUERY_DESC_TYPE_GET_VERSIONS;
        check.createDescType = FFX_API_CREATE_CONTEXT_DESC_TYPE_FRAMEGENERATION;
        check.device = device.Get();
        check.outputCount = &count;
        if (dedicated.Query(nullptr, &check.header) == FFX_API_RETURN_OK && LemmyAmd22::ValidCount(count))
        {
            std::vector<uint64_t> ids(count);
            std::vector<const char*> names(count);
            check.versionIds = ids.data();
            check.versionNames = names.data();
            if (dedicated.Query(nullptr, &check.header) == FFX_API_RETURN_OK && count <= ids.size() &&
                LemmyAmd22::Select(ids.data(), names.data(), count, true, 0) >= 0)
            {
                return &dedicated;
            }
        }
    }
    return nullptr;
}

bool CanStart221(IDXGIFactory* factory, ID3D12CommandQueue* queue)
{
    if (!factory || !queue)
        return false;
    IDXGIFactory* realFactory = nullptr;
    ID3D12CommandQueue* realQueue = nullptr;
    if (!Util::CheckForRealObject(__FUNCTION__, factory, reinterpret_cast<IUnknown**>(&realFactory)))
        realFactory = factory;
    if (!Util::CheckForRealObject(__FUNCTION__, queue, reinterpret_cast<IUnknown**>(&realQueue)))
        realQueue = queue;
    return Candidate221(realFactory, realQueue) != nullptr;
}
} // namespace LemmyAmd22

void FSRFG_Dx12::BindAmdMfg22(IDXGIFactory* factory, ID3D12CommandQueue* queue)
{
    auto& state = State::Instance();
    if (!state.amdMfgRequested22 || _swapChainContext || _fgContext)
        return;
    state.amdMfgBound22.store(false);
    state.amdMfgReady22.store(false);
    state.amdGuides221.store(false);
    state.amdGet221.store(nullptr);
    state.amdSet221.store(nullptr);
    state.amdBatch221.store(nullptr);
    _amdBatch22.store(nullptr);
    _amd22 = LemmyAmd22::Candidate221(factory, queue);
    if (!_amd22)
    {
        LOG_WARN("AMD MFG provider unavailable, final image: {}", state.amdFinal221);
        return;
    }
    _version = feature_version { 4, 0, 2 };
    const auto proc = KernelBaseProxy::GetProcAddress_();
    auto batch = reinterpret_cast<unsigned (*)()>(proc(_amd22->dll, "LemmyAmdMultiplier22"));
    _amdBatch22.store(batch);
    state.amdBatch221.store(batch);
    state.amdGet221.store(reinterpret_cast<unsigned (*)()>(proc(_amd22->dll, "LemmyAmdGet221")));
    state.amdSet221.store(reinterpret_cast<unsigned (*)(unsigned)>(proc(_amd22->dll, "LemmyAmdSet221")));
    LemmyAmd22::Poll222(_amd22, LemmyAmd22::Sample222::Start);
    state.amdMfgBound22.store(true);
    LOG_INFO("AMD MFG 2.2.2: FSR 4.0.2, input {}, OptiScaler controls", state.amdFinal221 ? "final image" : "upscaler");
}
