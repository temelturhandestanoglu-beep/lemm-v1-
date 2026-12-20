#include "AmdMfgHost22.h"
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

void FSRFG_Dx12::BindAmdMfg22(IDXGIFactory* factory, ID3D12CommandQueue* queue)
{
    auto& state = State::Instance();
    if (!state.amdMfgRequested22 || _swapChainContext || _fgContext)
        return;
    _amd22 = nullptr;
    state.amdMfgReady22.store(false);
    _amdBatch22.store(nullptr);
    state.amdMfgBound22.store(false);
    if (!factory || !queue || state.openFgActive || state.activeFgOutput != FGOutput::FSRFG ||
        state.activeFgInput != FGInput::Upscaler || state.swapchainInteropApi != SwapchainInteropApi::None)
    {
        LOG_WARN("AMD MFG requires native DX12 and upscaler input, keeping stock FSR FG");
        return;
    }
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
        !LemmyAmd22::Eligible(LemmyAmd22::NativeWindows11(state.isRunningOnLinux),
                              state.swapchainInteropApi == SwapchainInteropApi::None,
                              state.activeFgInput == FGInput::Upscaler, desc.VendorId, desc.DeviceId))
    {
        LOG_WARN("AMD MFG unavailable for this OS/adapter, keeping stock FSR FG");
        return;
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
            proc(dll, "LemmyAmdMultiplier22") && ready() == 22)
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
                _amd22 = &dedicated;
                _version = feature_version { 4, 0, 2 };
                _amdBatch22.store(reinterpret_cast<unsigned (*)()>(
                    KernelBaseProxy::GetProcAddress_()(dedicated.dll, "LemmyAmdMultiplier22")));
                state.amdMfgBound22.store(true);
                LOG_INFO("AMD MFG 2.2: private FSR 4.0.2 provider, native RDNA 4, Home for 2x-6x / DFG");
                return;
            }
        }
    }
    LOG_WARN("AMD MFG unavailable: missing private module or ML provider, keeping stock FSR FG");
}
