#include "pch.h"
#include <framegen/HostFgSwitchSettings.h>
#include <framegen/dlssg/DLSSG_Dx12.h>
#include <framegen/nvngx/Nvngx_FG.h>
#include <misc/QueueIdle.h>
#include <misc/HiddenWindow.h>
#include <framegen/xefg/XeFG_Dx12.h>
#include <misc/GpuFence.h>
#include <misc/GpuRetirement.h>
#include "dx11_with_dx12_sc.h"

#include <with_dx12/with_dx12.h>
#include <with_dx12/dx11_with_dx12_sync.h>

#include <hooks/FG_Hooks.h>
#include <hooks/DxgiFactory_Hooks.h>
#include <menu/menu_overlay_dx.h>
#include <menu/menu_common.h>

#include <hudfix/Hudfix_Dx11.h>
#include <resource_tracking/ResTrack_dx11.h>

#include <Util.h>
#include <Config.h>
#include <dlssnr/amd/PresentExperimental.h>
#include <dlssnr/amd/AmdBridge.h>
#include <dlssnr/backend/Selector.h>
#include <misc/IdentifyGpu.h>

#include <d3d11.h>
#include <d3d11_4.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <mutex>

#pragma intrinsic(_ReturnAddress)

static int scCount = 0;

namespace
{
std::mutex finalReleaseMutex;
Dx11wDx12SC* pendingFinalReleases = nullptr;
Dx11wDx12SC* quarantinedFinalReleases = nullptr;
bool finalReleaseBusy = false;
unsigned fgCreationCount = 0;

// A DX12 flip swapchain takes no sRGB format. The swapchain was created with the UNORM twin (DxgiFactory_Hooks), and a
// resize that passes the game's sRGB format again (Unity does) fails with E_INVALIDARG and leaves the old size.
DXGI_FORMAT FlipFormat(DXGI_FORMAT format)
{
    if (format == DXGI_FORMAT_R8G8B8A8_UNORM_SRGB)
        return DXGI_FORMAT_R8G8B8A8_UNORM;
    if (format == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB)
        return DXGI_FORMAT_B8G8R8A8_UNORM;
    return format;
}

template <typename T> void SafeRelease(T*& value)
{
    if (value != nullptr)
    {
        value->Release();
        value = nullptr;
    }
}

void SafeCloseHandle(HANDLE& value)
{
    if (value != nullptr)
    {
        CloseHandle(value);
        value = nullptr;
    }
}

bool WaitForQueueIdle(ID3D12CommandQueue* queue, ID3D12Fence* fence, HANDLE event, UINT64& serial)
{
 // Before the first Present no bridge submission exists and synchronization is not initialized.
 if(serial==0&&!fence&&!event)return true;
 if(!queue||!fence||!event||serial>=UINT64_MAX-1)return false;
 const auto target=++serial;
 return SUCCEEDED(queue->Signal(fence,target))&&GpuFence::Wait(fence,event,target,5000);
}

bool HostAnrCarrierReady()
{
    const auto& path = State::Instance().nvngxReplacement;
    if (!path) return false;
    const auto file = CreateFileW(path->c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                                   nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) return false;
    char signature[2] {};
    DWORD read = 0;
    LARGE_INTEGER size {};
    const bool readable = GetFileSizeEx(file, &size) && size.QuadPart > 64 &&
                          ReadFile(file, signature, sizeof(signature), &read, nullptr) &&
                          read == sizeof(signature) && signature[0] == 'M' && signature[1] == 'Z';
    CloseHandle(file);
    return readable;
}

void TransitionResource(ID3D12GraphicsCommandList* commandList, ID3D12Resource* resource,
                        D3D12_RESOURCE_STATES beforeState, D3D12_RESOURCE_STATES afterState)
{
    if (commandList == nullptr || resource == nullptr || beforeState == afterState)
        return;

    D3D12_RESOURCE_BARRIER barrier = {};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Flags = D3D12_RESOURCE_BARRIER_FLAG_NONE;
    barrier.Transition.pResource = resource;
    barrier.Transition.Subresource = D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES;
    barrier.Transition.StateBefore = beforeState;
    barrier.Transition.StateAfter = afterState;

    commandList->ResourceBarrier(1, &barrier);
}

UINT ResolveBufferCount(IDXGISwapChain* swapchain, IDXGISwapChain1* swapchain1)
{
    DXGI_SWAP_CHAIN_DESC desc = {};
    if (swapchain != nullptr && SUCCEEDED(swapchain->GetDesc(&desc)) && desc.BufferCount > 0)
        return desc.BufferCount;

    DXGI_SWAP_CHAIN_DESC1 desc1 = {};
    if (swapchain1 != nullptr && SUCCEEDED(swapchain1->GetDesc1(&desc1)) && desc1.BufferCount > 0)
        return desc1.BufferCount;

    return 2;
}

DXGI_FORMAT ResolveBufferFormat(IDXGISwapChain* swapchain, IDXGISwapChain1* swapchain1)
{
    DXGI_SWAP_CHAIN_DESC desc = {};
    if (swapchain != nullptr && SUCCEEDED(swapchain->GetDesc(&desc)) && desc.BufferDesc.Format != DXGI_FORMAT_UNKNOWN)
        return desc.BufferDesc.Format;

    DXGI_SWAP_CHAIN_DESC1 desc1 = {};
    if (swapchain1 != nullptr && SUCCEEDED(swapchain1->GetDesc1(&desc1)))
        return desc1.Format;

    return DXGI_FORMAT_UNKNOWN;
}

// XeFG's present thread holds the back buffer it is still presenting, and the XeFG resize hook drops every reference
// above one: the resize waits until XeFG lets go.
void WaitForFgBackBuffers(IDXGISwapChain* swapchain)
{
    for (int attempt = 0; attempt < 250; ++attempt)
    {
        bool busy = false;
        for (UINT i = 0; i < 8 && !busy; ++i)
        {
            ID3D12Resource* buffer = nullptr;
            if (FAILED(swapchain->GetBuffer(i, IID_PPV_ARGS(&buffer))))
                break;
            busy = buffer->Release() > 1;
        }
        if (!busy)
        {
            LOG_DEBUG("XeFG released its back buffers after about {} ms", attempt * 2);
            return;
        }
        Sleep(2);
    }
    LOG_WARN("XeFG still holds a back buffer after 500 ms");
}

bool IsSame(IDXGISwapChain* swapchain, UINT bufferCount, UINT width, UINT height, DXGI_FORMAT format, UINT flags)
{
    if (swapchain == nullptr)
        return false;

    DXGI_SWAP_CHAIN_DESC desc {};
    if (FAILED(swapchain->GetDesc(&desc)))
        return false;

    const UINT resolvedBufferCount = bufferCount != 0 ? bufferCount : desc.BufferCount;
    const UINT resolvedWidth = width != 0 ? width : desc.BufferDesc.Width;
    const UINT resolvedHeight = height != 0 ? height : desc.BufferDesc.Height;
    const DXGI_FORMAT resolvedFormat = format != DXGI_FORMAT_UNKNOWN ? format : desc.BufferDesc.Format;

    return resolvedBufferCount == desc.BufferCount && resolvedWidth == desc.BufferDesc.Width &&
           resolvedHeight == desc.BufferDesc.Height && resolvedFormat == desc.BufferDesc.Format && flags == desc.Flags;
}
} // namespace

Dx11wDx12SC::Dx11wDx12SC(IDXGISwapChain* real, IDXGISwapChain4* fgSC, ID3D11Device* pDevice, HWND hWnd, UINT flags)
    : _real(real), _fgSwapChain(fgSC), _dx11Device(pDevice), _handle(hWnd), _refcount(1)
{
    // Capture ownership before the first Present (which may never happen).
    _fg = fgSC ? State::Instance().currentFG : nullptr;
    _id = ++scCount;
    _lastFlags = flags;

    if (_real != nullptr)
    {
        _real->AddRef();
        _real->QueryInterface(IID_PPV_ARGS(&_real1));
        _real->QueryInterface(IID_PPV_ARGS(&_real2));
        _real->QueryInterface(IID_PPV_ARGS(&_real3));
        _real->QueryInterface(IID_PPV_ARGS(&_real4));
    }

    if (_fgSwapChain != nullptr)
    {
        _fgSwapChain->AddRef();
        DlssNr::LegacyFrame::CreatedColor(_fgSwapChain);
    }

    if (_dx11Device != nullptr)
    {
        _dx11Device->AddRef();
        auto device5Result = _dx11Device->QueryInterface(IID_PPV_ARGS(&_dx11Device5));
        if (FAILED(device5Result))
            LOG_WARN("ID3D11Device5 unavailable: {:X}", (UINT) device5Result);

        _dx11Device->GetImmediateContext(&_dx11Context);
        if (_dx11Context != nullptr)
        {
            auto context4Result = _dx11Context->QueryInterface(IID_PPV_ARGS(&_dx11Context4));
            if (FAILED(context4Result))
                LOG_WARN("ID3D11DeviceContext4 unavailable: {:X}", (UINT) context4Result);
        }
    }

    // Lemmylevni 1.3.1: the same detours report a 64-bit game's depth binds, draws and clears (Dx11SceneDepth).
    if (_dx11Device != nullptr &&
        ((State::Instance().activeFgInput == FGInput::Upscaler && !Config::Instance()->FGDisableHUDFix.value_or_default()) ||
         (!Dx11DepthCrossing::BridgeHost() && Config::Instance()->SceneDepth.value_or_default())))
    {
        ResTrack_Dx11::HookDevice(_dx11Device);
    }

    if (WithDx12::PrepareD3D12ForD3D11(_dx11Device, D3D_FEATURE_LEVEL_11_0))
    {
        _dx12Device = WithDx12::GetD3D12Device();
        _dx12CommandQueue = WithDx12::GetD3D12CommandQueue();
    }
    else
    {
        LOG_ERROR("failed to resolve D3D12 device/queue");
    }

    State::Instance().swapchainInteropApi = SwapchainInteropApi::Dx11wDx12;
    if (Config::Instance()->DlssNrPresent.value_or_default())
        State::Instance().swapchainApi = API::DX11;

    _RefreshCachedSwapchainDesc();

    LOG_INFO("Dx11wDx12SC {} created, real: {:X}, fg: {:X}, dx11: {:X}, dx12: {:X}, queue: {:X}", _id, (UINT64) _real,
             (UINT64) _fgSwapChain, (UINT64) _dx11Device, (UINT64) _dx12Device, (UINT64) _dx12CommandQueue);
}

Dx11wDx12SC::~Dx11wDx12SC()
{
    if (!_finalReleaseDetached) MenuOverlayDx::CleanupRenderTarget(true, _handle);
    _ReleaseInteropObjects();

    SafeRelease(_real4);
    SafeRelease(_real3);
    SafeRelease(_real2);
    SafeRelease(_real1);
    SafeRelease(_fgSwapChain);
    SafeRelease(_real);
    SafeRelease(_dx11Context4);
    SafeRelease(_dx11Context);
    SafeRelease(_dx11Device5);
    SafeRelease(_dx11Device);
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::QueryInterface(REFIID riid, void** ppvObject)
{
    LOG_TRACE("Caller: {}", Util::WhoIsTheCaller(_ReturnAddress()));

    if (ppvObject == nullptr)
        return E_POINTER;

    *ppvObject = nullptr;

    if (riid == __uuidof(IUnknown) || riid == __uuidof(IDXGIObject) || riid == __uuidof(IDXGIDeviceSubObject) ||
        riid == __uuidof(IDXGISwapChain))
    {
        AddRef();
        *ppvObject = static_cast<IDXGISwapChain*>(this);
        return S_OK;
    }

    if (riid == __uuidof(IDXGISwapChain1))
    {
        if (_real1 == nullptr)
            return E_NOINTERFACE;

        AddRef();
        *ppvObject = static_cast<IDXGISwapChain1*>(this);
        return S_OK;
    }

    if (riid == __uuidof(IDXGISwapChain2))
    {
        if (_real2 == nullptr)
            return E_NOINTERFACE;

        AddRef();
        *ppvObject = static_cast<IDXGISwapChain2*>(this);
        return S_OK;
    }

    if (riid == __uuidof(IDXGISwapChain3))
    {
        if (_real3 == nullptr)
            return E_NOINTERFACE;

        AddRef();
        *ppvObject = static_cast<IDXGISwapChain3*>(this);
        return S_OK;
    }

    if (riid == __uuidof(IDXGISwapChain4))
    {
        if (_real4 == nullptr && _fgSwapChain == nullptr)
            return E_NOINTERFACE;

        AddRef();
        *ppvObject = static_cast<IDXGISwapChain4*>(this);
        return S_OK;
    }

    if (riid == __uuidof(Dx11wDx12SC))
    {
        AddRef();
        *ppvObject = this;
        return S_OK;
    }

    return E_NOINTERFACE;
}

ULONG STDMETHODCALLTYPE Dx11wDx12SC::AddRef()
{
    auto count = InterlockedIncrement(&_refcount);
    LOG_TRACE("Count: {}, caller: {}", count, Util::WhoIsTheCaller(_ReturnAddress()));
    return count;
}

bool Dx11wDx12SC::RetirePendingReleases()
{
    Dx11wDx12SC* pending = nullptr;
    {
        std::lock_guard lock(finalReleaseMutex);
        if (finalReleaseBusy || fgCreationCount) return false;
        if (!pendingFinalReleases) return true;
        finalReleaseBusy = true;
        std::swap(pending, pendingFinalReleases);
    }
    // SDK teardown may join a presentation worker. Never hold the gate mutex
    // over SDK calls; reentrant creation observes finalReleaseBusy and fails.
    Dx11wDx12SC* retained = nullptr;
    while (pending)
    {
        auto* wrapper = pending;
        pending = wrapper->_nextFinalRelease;
        wrapper->_nextFinalRelease = nullptr;
        if (!wrapper->_FinishFinalRelease())
        {
            wrapper->_nextFinalRelease = retained;
            retained = wrapper;
        }
    }
    std::lock_guard lock(finalReleaseMutex);
    while (retained)
    {
        auto* wrapper = retained;
        retained = wrapper->_nextFinalRelease;
        wrapper->_nextFinalRelease = pendingFinalReleases;
        pendingFinalReleases = wrapper;
    }
    finalReleaseBusy = false;
    return !pendingFinalReleases;
}

bool Dx11wDx12SC::BeginFGCreation()
{
    if (!RetirePendingReleases()) return false;
    std::lock_guard lock(finalReleaseMutex);
    if (finalReleaseBusy || fgCreationCount || pendingFinalReleases) return false;
    ++fgCreationCount;
    return true;
}

void Dx11wDx12SC::EndFGCreation()
{
    std::lock_guard lock(finalReleaseMutex);
    if (fgCreationCount) --fgCreationCount;
}

bool Dx11wDx12SC::_FinishFinalRelease()
{
    if (_finalReleaseFailed) return false;
    auto& state = State::Instance();
    const bool ownsProvider = (!_fg || state.currentFG == _fg) &&
                              (!state.currentFGSwapchain || state.currentFGSwapchain == _fgSwapChain);
    const bool ownsWrapper = state.currentSwapchain == this || state.currentWrappedSwapchain == this;
    if (state.currentSwapchain == this) state.currentSwapchain = nullptr;
    if (state.currentWrappedSwapchain == this) state.currentWrappedSwapchain = nullptr;
    if (ownsProvider && ownsWrapper)
    {
        if (state.currentRealSwapchain == _real) state.currentRealSwapchain = nullptr;
        if (state.currentD3D11Device == _dx11Device) state.currentD3D11Device = nullptr;
    }
    // Providers have global menu/hook cleanup side effects. An old wrapper must
    // never retire a replacement provider, even when its HWND happens to match.
    if ((_fg && state.currentFG != _fg) ||
        (!_fg && state.currentFGSwapchain && state.currentFGSwapchain != _fgSwapChain))
    {
        _finalReleaseFailed = true;
        LOG_WARN("Bridge final release retained: provider ownership changed");
        if (state.currentFG && state.currentFG != _fg && state.currentFGSwapchain &&
            state.currentFGSwapchain != _fgSwapChain)
        {
            // A different provider already published its own context. Preserve
            // the unprovable old SDK lifetime without disabling the healthy one.
            std::lock_guard lock(finalReleaseMutex);
            _nextFinalRelease = quarantinedFinalReleases;
            quarantinedFinalReleases = this;
            return true;
        }
        return false;
    }
    if (ownsProvider && !_finalReleasePrepared)
    {
        if (Dx11DepthCrossing::BridgeHost())
            if (auto stale = HostFgSwitch::Control.Observe(0, 0)) HostFgSwitch::RestoreSettings(stale->before);
        _finalReleaseImage = AmdPresentExperimental::IsTarget();
        if (_finalReleaseImage)
        {
            const auto guides = AmdPresentExperimental::LastGuides();
            _finalReleaseMotion = guides.motion;
            _finalReleaseDepth = guides.depth;
        }
        _finalReleasePrepared = true;
    }
    if (!_WaitForCopyQueueIdle())
    {
        UINT64 target = std::max(_lastInteropCopyFenceValue, _copyFenceValue);
        for (auto value : _copyAllocatorFenceValues) target = std::max(target, value);
        if (GpuFence::Read(_copyFence, target) != GpuFence::State::Removed) return false;
        // A removed device cannot execute any more copies; it is safe to release
        // resources, but it must not be reported as successful GPU completion.
        _copyFenceValue = _lastInteropCopyFenceValue = 0;
        for (auto& value : _copyAllocatorFenceValues) value = 0;
    }
    // Never dereference a raw provider identity carried across a blocking wait
    // unless it still belongs to this wrapper. Host retirement also holds the
    // creation gate, but revalidate before touching any SDK-owned state.
    if (_fg && state.currentFG != _fg)
    {
        _finalReleaseFailed = true;
        return false;
    }
    // A creation that was already in progress may have retired the old SDK
    // context and published another swapchain on the same reusable provider.
    // Its menu, scene tracking and interop state belong to the new wrapper.
    if (_fg && state.currentFGSwapchain && state.currentFGSwapchain != _fgSwapChain)
    {
        _finalReleaseDetached = true;
        FGHooks::ClearDx12InteropPresentSC(_fgSwapChain);
        delete this;
        return true;
    }
    if (_fg && _fg->Mutex.getOwner() == 1) return false;
    if (_finalReleaseImage)
    {
        MenuOverlayDx::HoldForResize(true);
        MenuOverlayDx::CleanupRenderTarget(false, _handle);
    }
    else state.swapchainInteropApi = SwapchainInteropApi::None;

    // XeFG requires our last swapchain reference to go before context destroy.
    // Keep the whole wrapper (including its blitter and guide resources) until
    // the copy is proved complete, rather than batching only the source COM refs.
    FGHooks::ClearDx12InteropPresentSC(_fgSwapChain);
    if (state.currentFGSwapchain == _fgSwapChain) state.currentFGSwapchain = nullptr;
    SafeRelease(_fgSwapChain);
    if (_fg && _fg->SwapchainContext())
    {
        _fg->Deactivate();
        if (!_fg->ReleaseSwapchain(_handle))
        {
            _finalReleaseFailed = true;
            LOG_WARN("Bridge final release retained: SDK swapchain retirement failed");
            return false;
        }
    }
    if (_finalReleaseImage) state.swapchainInteropApi = SwapchainInteropApi::None;
    Dx11SceneDepth::Instance().EndFor(_dx11Device);
    ResTrack_Dx11::OnDeviceReleased(_dx11Device);
    const bool finalImage = _finalReleaseImage;
    delete this;
    if (finalImage) MenuOverlayDx::HoldForResize(false);
    return true;
}

ULONG STDMETHODCALLTYPE Dx11wDx12SC::Release()
{
    const ULONG ret = InterlockedDecrement(&_refcount);
    LOG_TRACE("Count: {}, caller: {}", ret, Util::WhoIsTheCaller(_ReturnAddress()));
    if (ret != 0) return ret;
    {
        std::lock_guard lock(finalReleaseMutex);
        // A concurrent creation already owns the provider. Do not enter SDK
        // teardown from a worker callback while that creation is in progress.
        if (finalReleaseBusy || fgCreationCount)
        {
            _nextFinalRelease = pendingFinalReleases;
            pendingFinalReleases = this;
            return 0;
        }
        finalReleaseBusy = true;
    }
    const bool retired = _FinishFinalRelease();
    std::lock_guard lock(finalReleaseMutex);
    if (!retired)
    {
        _nextFinalRelease = pendingFinalReleases;
        pendingFinalReleases = this;
    }
    finalReleaseBusy = false;
    return 0;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::SetPrivateData(REFGUID Name, UINT DataSize, const void* pData)
{
    return _real != nullptr ? _real->SetPrivateData(Name, DataSize, pData) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::SetPrivateDataInterface(REFGUID Name, const IUnknown* pUnknown)
{
    return _real != nullptr ? _real->SetPrivateDataInterface(Name, pUnknown) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetPrivateData(REFGUID Name, UINT* pDataSize, void* pData)
{
    return _real != nullptr ? _real->GetPrivateData(Name, pDataSize, pData) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetParent(REFIID riid, void** ppParent)
{
    return _real != nullptr ? _real->GetParent(riid, ppParent) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetDevice(REFIID riid, void** ppDevice)
{
    return _real != nullptr ? _real->GetDevice(riid, ppDevice) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::Present(UINT SyncInterval, UINT Flags)
{
    if (_hostNativeFallback) return _PresentHostNative(SyncInterval, Flags);
    if (_real == nullptr || _fgSwapChain == nullptr)
        return DXGI_ERROR_DEVICE_REMOVED;

    if (_fg == nullptr)
        _fg = State::Instance().currentFG;

    if ((Flags & DXGI_PRESENT_TEST) != 0)
        return _real->Present(SyncInterval, Flags);

    // Lemmylevni: each of these is one of the game's D3D11 frames (the 32-bit bridge's host or a 64-bit D3D11 game);
    // the menu itself runs on the D3D12 swapchain's presents, which with XeFG are its output (FPS overlay).
    MenuCommon::BridgeGamePresent();

    const bool dx11HudfixPresent = Config::Instance()->FGHUDFix.value_or_default() &&
                                   State::Instance().activeFgInput == FGInput::Upscaler &&
                                   State::Instance().swapchainInteropApi == SwapchainInteropApi::Dx11wDx12;
    if (dx11HudfixPresent)
    {
        ResTrack_Dx11::ClearPossibleHudless();
        Hudfix_Dx11::PresentStart();
    }

    // A step of the crossing that fails drops this frame, not the game: DXGI_ERROR_DEVICE_REMOVED made games quit on a
    // transition. The D3D11 swapchain presents, to its hidden window, so the game's Present succeeds while the screen
    // keeps the last frame; a D3D12 swapchain left at another size is resized again every tenth frame. After 30 in a
    // row the error goes back as before.
    const auto presentReal = [&](const char* step)
    {
        AmdPresentExperimental::Bypass(_fgSwapChain);
        if (dx11HudfixPresent)
            Hudfix_Dx11::PresentEnd();
        if (++_presentFallbacks > 30)
        {
            if (_presentFallbacks == 31)
                LOG_ERROR("Dx11wDx12SC: {} failed for 30 frames; returning DXGI_ERROR_DEVICE_REMOVED", step);
            return DXGI_ERROR_DEVICE_REMOVED;
        }
        LOG_WARN("Dx11wDx12SC: {} failed ({} in a row); presenting the hidden D3D11 swapchain", step,
                 _presentFallbacks);
        if (_fgSizeDiffers && _presentFallbacks % 10 == 1 && _ResizeFgToReal())
            LOG_INFO("Dx11wDx12SC: the D3D12 swapchain has the game's size again");
        return _real->Present(SyncInterval, Flags);
    };

    if (!_InitInteropObjects())
        return presentReal("interop setup");

    auto dx11Index = _GetDx11BackBufferIndexForPresent();

    if (!_RequestSharedBackBuffer(dx11Index))
        return presentReal("shared backbuffer");

    if (!_CopyDx11BackBufferToShared(dx11Index))
        return presentReal("D3D11 copy");

    // In the 32-bit bridge's host the depth buffer bound now is the game's scene depth: it crosses with the frame,
    // ahead of the fence signal below that the D3D12 side waits on, for the final-image guides. Lemmylevni 1.3.1: in a
    // 64-bit D3D11 game Dx11SceneDepth's copy of its scene depth crosses the same way.
    ID3D12Resource* realDepth = nullptr;
    if (!_fgSizeDiffers && AmdPresentExperimental::IsTarget() &&
        (_fg || Config::Instance()->DlssNrEnabled.value_or_default() || Config::Instance()->LegacyFsrNative.value_or_default()))
    {
        // The plain NR presenter has no FG object, but owns the same bridge
        // queue used below by MenuOverlayDx::Present. Capture for that owner.
        auto fgQueue = _fg ? _fg->GetCommandQueue() : _dx12CommandQueue;
        ComPtr<ID3D12Device> fgDevice;
        DXGI_SWAP_CHAIN_DESC1 fgDesc {};
        const bool crossing = fgQueue != nullptr && SUCCEEDED(fgQueue->GetDevice(IID_PPV_ARGS(&fgDevice))) &&
                              SUCCEEDED(_fgSwapChain->GetDesc1(&fgDesc));
        // The depth has the game's size; under FSR upscaling that is not the D3D12 swapchain's.
        UINT depthWidth = fgDesc.Width, depthHeight = fgDesc.Height;
        if (_upscaleActive && _upscale)
        {
            depthWidth = _upscale->RenderWidth();
            depthHeight = _upscale->RenderHeight();
        }
        if (Dx11DepthCrossing::BridgeHost())
        {
            if (crossing)
                realDepth = _depthCrossing.Capture(_dx11Device5, _dx11Context4, fgDevice.Get(), depthWidth,
                                                   depthHeight, Config::Instance()->FGXeFGDepthInverted.value_or_default());
        }
        else if (Config::Instance()->SceneDepth.value_or_default() && crossing)
        {
            auto& sceneDepth = Dx11SceneDepth::Instance();
            sceneDepth.Follow(_dx11Device, _dx11Context, depthWidth, depthHeight);
            const auto frame = sceneDepth.Present(_dx11Context);
            if (frame.view)
                realDepth = _depthCrossing.CaptureView(
                    _dx11Device5, _dx11Context4, fgDevice.Get(), depthWidth, depthHeight, frame.view,
                    frame.multisampled, frame.reversed != Config::Instance()->FGXeFGDepthInverted.value_or_default());
        }
        else
            Dx11SceneDepth::Instance().EndFor(_dx11Device);
    }

    if (!_WaitDx11ThenDx12())
        return presentReal("D3D11 to D3D12 wait");

    if (!_CopyDx11SharedToDx12FGBackBuffer(dx11Index))
        return presentReal("D3D12 copy");

    if (!_WaitForInteropCopyOnPresentQueue())
        return presentReal("present queue wait");
    _presentFallbacks = 0;

    const bool fgHookedPresenter =
        State::Instance().currentFGSwapchain == _fgSwapChain && !FGHooks::IsDx12InteropPresentSC(_fgSwapChain);

    // With NR off the optical flow still runs while XeFG is on: it is XeFG's only motion.
    const bool neural = Config::Instance()->DlssNrEnabled.value_or_default();
    // FSR needs the same frame and guides even when NR and frame generation are both off.
    const bool fsr = Config::Instance()->LegacyFsrNative.value_or_default();
    // Entered with NR and frame generation both off as well: EvaluateState below is what turns XeFG off (as on D3D12),
    // and skipping it left XeFG generating, and the pacing hooks on, after Active was unticked.
    const bool dlssg = State::Instance().activeFgOutput == FGOutput::DLSSG;
    Lemmylevni::FrameProvenance::Token deliveredFrame{};
    UINT64 deliveryId=0;
    bool attemptedOwnedRender = false;
    if (fgHookedPresenter && _fg && (State::Instance().activeFgOutput == FGOutput::XeFG || dlssg) &&
        !State::Instance().currentFeature &&
        AmdPresentExperimental::IsTarget() && (fsr || DlssNr::Backend::PresentRuntimeSupported()))
    {
        bool ready = false;
        AmdPresentExperimental::Guides guides;
        if (neural || fsr ||
            (Config::Instance()->FGEnabled.value_or_default() && State::Instance().activeFgInput == FGInput::Upscaler))
        {
            auto settings = DlssNr::AmdBridge::SettingsFromConfig(*Config::Instance(),
                                                                  Config::Instance()->AmdNrScale.value_or_default());
            settings.spinDraw = 0;
            // NR runs on the queue the frame generation swapchain was made with, after its wait for the copy above:
            // XeFG takes the frame and the guides in that queue's order, so the frames it generates carry NR. The
            // copy queue is not ordered with XeFG's work.
            attemptedOwnedRender = true;
            if (_upscaleActive && _upscale)
                AmdPresentExperimental::LegacyFsr::PendingSource = { _upscale->Canvas(), _upscale->RenderWidth(),
                                                                     _upscale->RenderHeight(), _upscale->NrFirst() };
            ready = AmdPresentExperimental::Render(_fgSwapChain, _fg->GetCommandQueue(), Util::DllPath().parent_path(),
                                                   settings, &guides, neural, true,
                                                   DlssNr::LegacyFrame::FrameUse::Automatic, realDepth);
            AmdPresentExperimental::LegacyFsr::PendingSource = {};
            // The depth texture is drawn again only after this frame's guides have read it.
            if (realDepth)
                _depthCrossing.Used(_fg->GetCommandQueue());
            static unsigned unavailableFrames = 0;
            if (ready || !Config::Instance()->FGEnabled.value_or_default())
                unavailableFrames = 0;
            else if (++unavailableFrames == 1 || unavailableFrames % 120 == 0)
                LOG_WARN("XeFG final-image guides unavailable: {}", AmdPresentExperimental::Status());
        }
        // Lemmylevni (1.2 behaviour, from source): a frame whose guides failed only the safety check (scene cut, low
        // confidence) keeps XeFG running on them instead of switching it off and on, which reset its pacing several
        // times a second. Frames without valid motion still switch it off.
        const bool usable = ready || (guides.lowConfidence && guides.motion && guides.depth);
        if (_fg && State::Instance().activeFgInput == FGInput::Upscaler)
        {
            _fg->FinalImageHistory().Observe(guides.reset || guides.lowConfidence || !usable ||
                                             !Config::Instance()->FGEnabled.value_or_default() ||
                                             _fg->IsPaused() || !_fg->IsActive());
            if (Config::Instance()->FGEnabled.value_or_default())
            {
                deliveryId=_fg->StartNewFrame();
                // XeFG paces with this, as on the D3D9 route. The time between Presents holds XeFG's own wait and
                // grows without end (Cities: Skylines held at 23 fps from 79).
                if (_presentReturnedMs > 0)
                    _fg->SetFrameTimeDelta(std::clamp(Util::MillisecondsNow() - _presentReturnedMs, 1.0, 100.0));
            }
            if (!usable && _fg->IsActive())
                _fg->Deactivate();
            FG_Constants constants {};
            // Native 1x, non-dilated optical-flow guides. DisplayResolutionMVs
            // also tells the ANR/Streamline path that dilation was already done.
            if (guides.depthReversed)
                constants.flags |= FG_Flags::InvertedDepth;
            DXGI_SWAP_CHAIN_DESC desc {};
            _fgSwapChain->GetDesc(&desc);
            constants.displayWidth = usable ? guides.width : desc.BufferDesc.Width;
            constants.displayHeight = usable ? guides.height : desc.BufferDesc.Height;
            if (usable || !_fg->FrameGenerationContext() || !Config::Instance()->FGEnabled.value_or_default())
                _fg->EvaluateState(_dx12Device, constants);
            if (usable && _fg->IsActive() && !_fg->IsPaused())
            {
                // As on D3D12: OptiScaler spaces XeFG's presents and the pacing hooks only forward. Their period, fed
                // back as XeFG's frame time, held the game at it above 2X (Cities: Skylines, 68 fps to 18). Streamline
                // paces DLSSG's presents itself.
                if (!dlssg)
                    MenuOverlayDx::SpaceFrameGeneration();
                _fg->SetCameraValues(0.1f, 1000.0f, 1.5707963f, float(guides.width) / float(guides.height));
                _fg->SetMVScale(1.0f, 1.0f);
                _fg->SetJitter(0.0f, 0.0f);
                // Keep the provider/context alive but do not interpolate across
                // a source discontinuity or a guide frame rejected by safety.
                const bool historyReset = _fg->FinalImageHistory().Prepare(_fg->FrameCount(), _fg->GetIndex());
                _fg->SetReset(guides.reset || guides.lowConfidence || historyReset);
                _fg->SetInterpolationRect(guides.width, guides.height);
                Dx12Resource resource {};
                resource.width = guides.width;
                resource.height = guides.height;
                resource.state = D3D12_RESOURCE_STATE_COMMON;
                resource.validity = FG_ResourceValidity::UntilPresent;
                resource.type = FG_ResourceType::Velocity;
                resource.resource = guides.motion.Get();
                const bool motionTagged = _fg->SetResource(&resource);
                resource.type = FG_ResourceType::Depth;
                resource.resource = guides.depth.Get();
                const bool depthTagged = _fg->SetResource(&resource);
                if (motionTagged && depthTagged) {
                    deliveredFrame=guides.provenance;
                    Lemmylevni::FrameProvenance::Published.Handoff(deliveredFrame,deliveryId,GetTickCount64());
                }
                if (!motionTagged || !depthTagged)
                {
                    LOG_WARN("Final-image NR: XeFG rejected motion or depth guides");
                    if (auto* xefg = dynamic_cast<XeFG_Dx12*>(_fg); !xefg || !xefg->RecoverableAdmission())
            _fg->Deactivate();
                }
            }
        }
    }

    // The game-facing DX11 swapchain is never presented in this wrapper.
    // For a plain external DX12 presenter, draw Opti's overlay here.
    // For a real FG swapchain, FGHooks::FGPresent/LocalPresent owns overlay/present-side work;
    // drawing it here would double-enter the overlay path before the FG present hook.
    if (!fgHookedPresenter)
    {
        MenuOverlayDx::Present(_fgSwapChain, SyncInterval, Flags, nullptr, _dx12CommandQueue, _handle, false, _fgSwapChain, realDepth);
        if (realDepth)
            _depthCrossing.Used(_dx12CommandQueue);
    }
    else if (!attemptedOwnedRender)
        AmdPresentExperimental::Bypass(_fgSwapChain);

    LOG_DEBUG("frame {}, dx11Index {}, real3Index {}, fakeIndex {}, bufferCount {}", State::Instance().frameCount,
              dx11Index, _real3 != nullptr ? _real3->GetCurrentBackBufferIndex() : 0xFFFFFFFF, _currentFakeIndex,
              _bufferCount);

    // Some memes with Vk swapchains on Lunyx and overlays
    if (_real != nullptr && !State::Instance().isRunningOnLinux)
    {
        // A zero sync interval alone can still block on this hidden queue. The visible
        // FG swapchain owns presentation; a busy hidden chain must not delay it.
        const UINT realFlags = Flags | DXGI_PRESENT_DO_NOT_WAIT;
        auto realPresentResult = _real->Present(0, realFlags);

        // Backpressure on the hidden chain is expected. Do not retry it or flush
        // a warning per frame; retain diagnostics for actual presentation failures.
        if (FAILED(realPresentResult) && realPresentResult != DXGI_ERROR_WAS_STILL_DRAWING)
            LOG_WARN("hidden real DX11 Present failed: {:X}", (UINT) realPresentResult);
    }

    auto result = _fgSwapChain->Present(SyncInterval, Flags);
    Lemmylevni::FrameProvenance::Published.Present(deliveredFrame,GetTickCount64(),SUCCEEDED(result));
    _presentReturnedMs = Util::MillisecondsNow();

    if (dx11HudfixPresent)
        Hudfix_Dx11::PresentEnd();

    if (dx11HudfixPresent)
        Hudfix_Dx11::PresentEnd();

    if (SUCCEEDED(result))
        _AdvanceFakeBackBufferIndex();
    else
    {
        LOG_ERROR("fg Present failed: {:X}", (UINT) result);
        if (_dx12Device != nullptr && (result == DXGI_ERROR_DEVICE_REMOVED || result == DXGI_ERROR_DEVICE_RESET ||
                                       result == DXGI_ERROR_DEVICE_HUNG))
            Util::GetDeviceRemovedReason(_dx12Device);
    }

    return result;
}

bool Dx11wDx12SC::_PrepareHostNativeFallback()
{
    if (_hostFallbackPrepared) return true;
    DXGI_SWAP_CHAIN_DESC desc {};
    RECT client {};
    DWORD pid = 0;
    wchar_t windowClass[64] {};
    if (!Dx11DepthCrossing::BridgeHost() || !_real || FAILED(_real->GetDesc(&desc)) ||
        !desc.OutputWindow || desc.OutputWindow != g_hiddenSwapchainWindow || desc.OutputWindow == _handle ||
        !GetClassNameW(desc.OutputWindow, windowClass, 64) ||
        wcscmp(windowClass, kHiddenSwapchainWindowClass) != 0 ||
        !IsWindow(desc.OutputWindow) || !IsWindow(_handle) || !GetClientRect(_handle, &client) ||
        client.right <= 0 || client.bottom <= 0) return false;
    GetWindowThreadProcessId(desc.OutputWindow, &pid);
    if (pid != GetCurrentProcessId()) return false;
    _hostFallbackWindow = desc.OutputWindow;
    _hostFallbackParent = ::GetParent(_hostFallbackWindow);
    _hostFallbackStyle = GetWindowLongPtrW(_hostFallbackWindow, GWL_STYLE);
    _hostFallbackExStyle = GetWindowLongPtrW(_hostFallbackWindow, GWL_EXSTYLE);
    if (!GetWindowRect(_hostFallbackWindow, &_hostFallbackRect)) return false;
    _hostFallbackPrepared = true;
    SetLastError(0);
    const auto oldParent = SetParent(_hostFallbackWindow, _handle);
    if (!oldParent && GetLastError() != 0) { _RestoreHostHiddenWindow(); return false; }
    SetLastError(0);
    const auto style = SetWindowLongPtrW(_hostFallbackWindow, GWL_STYLE, (_hostFallbackStyle & ~WS_POPUP) | WS_CHILD);
    if (!style && GetLastError() != 0) { _RestoreHostHiddenWindow(); return false; }
    SetLastError(0);
    const auto exStyle = SetWindowLongPtrW(_hostFallbackWindow, GWL_EXSTYLE,
                                         _hostFallbackExStyle | WS_EX_NOACTIVATE | WS_EX_TRANSPARENT);
    if ((!exStyle && GetLastError() != 0) ||
        !SetPropW(_hostFallbackWindow, L"OptiScalerHostNativeFallback", reinterpret_cast<HANDLE>(1)) ||
        !SetWindowPos(_hostFallbackWindow, HWND_TOP, 0, 0, client.right, client.bottom,
                      SWP_NOACTIVATE | SWP_HIDEWINDOW | SWP_FRAMECHANGED))
    { _RestoreHostHiddenWindow(); return false; }
    return ::GetParent(_hostFallbackWindow) == _handle;
}

void Dx11wDx12SC::_RestoreHostHiddenWindow()
{
    if (!_hostFallbackPrepared || !IsWindow(_hostFallbackWindow)) return;
    ShowWindow(_hostFallbackWindow, SW_HIDE);
    RemovePropW(_hostFallbackWindow, L"OptiScalerHostNativeFallback");
    SetParent(_hostFallbackWindow, _hostFallbackParent);
    SetWindowLongPtrW(_hostFallbackWindow, GWL_STYLE, _hostFallbackStyle);
    SetWindowLongPtrW(_hostFallbackWindow, GWL_EXSTYLE, _hostFallbackExStyle);
    SetWindowPos(_hostFallbackWindow, nullptr, _hostFallbackRect.left, _hostFallbackRect.top,
                  _hostFallbackRect.right - _hostFallbackRect.left, _hostFallbackRect.bottom - _hostFallbackRect.top,
                  SWP_NOACTIVATE | SWP_NOZORDER | SWP_HIDEWINDOW | SWP_FRAMECHANGED);
    _hostFallbackPrepared = false;
}

bool Dx11wDx12SC::_EnableHostNativeFallback()
{
    RECT client {};
    DWORD pid = 0;
    if (!_hostFallbackPrepared || !IsWindow(_hostFallbackWindow) ||
        ::GetParent(_hostFallbackWindow) != _handle || !GetClientRect(_handle, &client) ||
        client.right <= 0 || client.bottom <= 0) return false;
    GetWindowThreadProcessId(_hostFallbackWindow, &pid);
    return pid == GetCurrentProcessId() &&
           SetWindowPos(_hostFallbackWindow, HWND_TOP, 0, 0, client.right, client.bottom,
                        SWP_NOACTIVATE | SWP_SHOWWINDOW) && IsWindowVisible(_hostFallbackWindow);
}

HRESULT Dx11wDx12SC::_PresentHostNative(UINT interval, UINT flags)
{
    if (!_real || !_EnableHostNativeFallback()) return DXGI_ERROR_INVALID_CALL;
    // This is the real D3D11 swapchain, on the verified, now-visible host window.
    // Its actual HRESULT reaches Host::Frame and the producer's acknowledgement.
    const auto result = _real->Present(interval, flags);
    if (!_hostNativePresented || FAILED(result))
        LOG_INFO("HOST-FG-LIVE native D3D11 Present={:X}, window={:X}; FG and D3D12 NR unavailable",
                 (UINT)result, (size_t)_hostFallbackWindow);
    _hostNativePresented = SUCCEEDED(result);
    return result;
}

// Called only by the patched x86 helper after Present and its shared-copy query.
// The game's device and the host's D3D11 wrapper never change during this operation.
uint32_t Dx11wDx12SC::HostPresentBoundary(uint64_t generation)
{
    using namespace HostFgSwitch;
    auto& state = State::Instance();
    if (_hostNativeFallback) return uint32_t(Control.GetStatus());
    if (!Dx11DepthCrossing::BridgeHost() || state.currentWrappedSwapchain != this ||
        state.swapchainInteropApi != SwapchainInteropApi::Dx11wDx12 || state.externalFrameGeneration)
        return uint32_t(Status::Idle);
    if (auto stale = Control.Observe(reinterpret_cast<uintptr_t>(this), generation))
        RestoreSettings(stale->before);
    auto request = Control.Take();
    if (!request) return uint32_t(Control.GetStatus());
    if (request->owner != reinterpret_cast<uintptr_t>(this) || request->generation != generation ||
        request->before != Current() || request->before != Selected() || !Supported(request->requested))
    {
        RestoreSettings(request->before);
        Control.Finish(*request, Status::Stale);
        return uint32_t(Status::Stale);
    }

    const auto before = request->before;
    auto* previous = state.currentFG;
    const bool wasActive = previous && previous->IsActive();
    const auto guides = AmdPresentExperimental::LastGuides(); // retained until SDK retirement completes
    DXGI_SWAP_CHAIN_DESC1 desc {};
    DXGI_SWAP_CHAIN_FULLSCREEN_DESC fullscreen {};
    ComPtr<IDXGIFactory2> factory;
    std::unique_lock<std::shared_mutex> nativePresent(Dx11wDx12Sync::PresentResizeMutex(), std::defer_lock);
    bool heldMenu = false, retireDamaged = false;
    // Each provider name can be initialized once in this host's NGX singleton.
    static std::string initializedAnr;
    if (initializedAnr.empty() && before.replacement == uint32_t(FGNvngxReplacement::Custom) &&
        StreamlineProxy::IsD3D12Inited()) initializedAnr = before.custom;

    const auto restoreWrapper = [&] {
        state.currentSwapchain = this;
        state.currentWrappedSwapchain = this;
        state.currentRealSwapchain = _real;
        state.currentFGSwapchain = _fgSwapChain;
        _fg = state.currentFG;
        _presentReturnedMs = 0;
        _fgSizeDiffers = false;
        state.fgChanged = true;
        state.fgResetCapturedResources = true;
        state.fgOnlyUseCapturedResources = false;
    };
    const auto prepare = [&] {
        if (!_fgSwapChain || !_dx12Device || !_dx12CommandQueue ||
            FAILED(_fgSwapChain->GetDesc1(&desc)) ||
            FAILED(_real->GetParent(IID_PPV_ARGS(&factory)))) return false;
        _fgSwapChain->GetFullscreenDesc(&fullscreen);
        fullscreen.Windowed = TRUE; // the host surface is always the producer's child window
        if (!_PrepareHostNativeFallback()) return false;
        if (FAILED(MenuOverlayDx::PrepareRenderTargetCleanup(false))) return false;
        MenuOverlayDx::HoldForResize(true); heldMenu = true;
        if (auto* sl = dynamic_cast<DLSSG_Dx12*>(previous)) {
            if (!sl->SuspendForHostSwitch()) return false;
        } else if (previous) {
            previous->Deactivate();
            if (previous->IsActive()) return false;
        }
        // Do not wait indefinitely for an SDK present thread. A busy boundary
        // leaves the previous provider intact and the user can explicitly retry.
        const auto deadline = GetTickCount64() + 1000;
        while (!nativePresent.try_lock()) {
            if (GetTickCount64() >= deadline) return false;
            Sleep(1);
        }
        if (!_WaitForCopyQueueIdle()) return false;
        QueueIdleSet queues;
        queues.Add(_dx12CommandQueue);
        if (previous && previous->GetCommandQueue()) queues.Add(previous->GetCommandQueue());
        if (FAILED(queues.Wait(5000))) return false;
        if (FAILED(MenuOverlayDx::CleanupRenderTarget(false, _handle))) return false;

        // Bootstrap uses the requested ANR routing only while all host submissions
        // are quiescent. The previous active tuple is restored before retirement.
        SetActive(request->requested);
        RestoreSettings(request->requested);
        bool ready = false;
        if (request->requested.output == uint32_t(FGOutput::XeFG))
            ready = XeFGProxy::InitXeFG();
        else if (initializedAnr.empty() || initializedAnr == request->requested.custom)
        {
            state.nvngxReplacement.reset();
            Config::Instance()->CheckUpscalerFiles();
            ready = HostAnrCarrierReady() && StreamlineProxy::LoadStreamline() && StreamlineProxy::InitWithD3D12(_dx12Device) &&
                    Nvngx_FG::isDx12Available() && state.activeFgNvngx == FGNvngxReplacement::Custom &&
                    state.activeFgNvngxCustom == request->requested.custom;
            if (ready) initializedAnr = request->requested.custom;
        }
        SetActive(before);
        RestoreSettings(before);
        return ready;
    };
    const auto retire = [&] {
        if (!BeginFGCreation()) return false;
        struct RetirementScope { ~RetirementScope() { Dx11wDx12SC::EndFGCreation(); } } retirement;
        auto* fg = state.currentFG;
        if (auto* sl = dynamic_cast<DLSSG_Dx12*>(fg); sl && !sl->FreeForHostSwitch()) return false;
        // Only the producer calls the outer provider swapchain. All its calls
        // returned before this export; native callbacks have crossed the barrier.
        if (!FGHooks::ResetHostFGHooks()) return false;
        if (nativePresent.owns_lock()) nativePresent.unlock();
        // Let an SDK's internal presentation worker finish during destruction;
        // the menu stays held and the previous state/guides remain valid.
        FGHooks::ClearDx12InteropPresentSC(_fgSwapChain);
        state.currentFGSwapchain = nullptr;
        SafeRelease(_fgSwapChain);
        if (fg)
        {
            const bool released = fg->Hwnd() ? fg->ReleaseSwapchain(fg->Hwnd()) : fg->Shutdown();
            if (!released)
            {
                if (auto* xe = dynamic_cast<XeFG_Dx12*>(fg); xe && xe->SwapchainContext() &&
                    XeFGProxy::D3D12GetSwapChainPtr()(static_cast<xefg_swapchain_handle_t>(xe->SwapchainContext()),
                                                   IID_PPV_ARGS(&_fgSwapChain)) == XEFG_SWAPCHAIN_RESULT_SUCCESS)
                    FGHooks::SetFGSwapchain(_fgSwapChain, _handle);
                retireDamaged = !_fgSwapChain || !FGHooks::HasFGHooks();
                restoreWrapper();
                return false;
            }
            state.currentFG = nullptr; _fg = nullptr;
            delete fg;
        }
        return true;
    };
    const auto create = [&](const Selection& selection, bool plain) {
        SetActive(selection);
        RestoreSettings(selection);
        auto createDesc = desc;
        ComPtr<IDXGISwapChain1> candidate;
        HRESULT result = E_FAIL;
        {
            DxgiFactoryHooks::ScopedSkipFGSCCreation skipFG;
            if (plain) {
                ScopedSkipParentWrapping skipWrapping;
                result = factory->CreateSwapChainForHwnd(_dx12CommandQueue, _handle, &createDesc,
                                                         &fullscreen, nullptr, &candidate);
            } else {
                result = FGHooks::CreateSwapChainForHwnd(factory.Get(), _dx12CommandQueue, _handle, &createDesc,
                                                        &fullscreen, nullptr, &candidate);
            }
        }
        // Retain even a failed hook-registration result so cleanup can retire the
        // actual created swapchain before rollback touches the same HWND.
        if (candidate) candidate->QueryInterface(IID_PPV_ARGS(&_fgSwapChain));
        if (plain && _fgSwapChain) FGHooks::SetDx12InteropPresentSC(_fgSwapChain, _handle);
        restoreWrapper();
        const bool created = SUCCEEDED(result) && _fgSwapChain &&
                             (plain || (_fg && _fg->Hwnd() == _handle && FGHooks::HasFGHooks()));
        if (created) DlssNr::LegacyFrame::CreatedColor(_fgSwapChain);
        return created;
    };
    const auto cleanup = [&] {
        if (!BeginFGCreation()) return false;
        struct RetirementScope { ~RetirementScope() { Dx11wDx12SC::EndFGCreation(); } } retirement;
        // Candidate creation has not submitted a frame. Still retire the SDK
        // context explicitly; a failed Destroy prevents another allocation.
        if (!FGHooks::ResetHostFGHooks()) return false;
        FGHooks::ClearDx12InteropPresentSC(_fgSwapChain);
        state.currentFGSwapchain = nullptr;
        SafeRelease(_fgSwapChain);
        if (auto* fg = state.currentFG) {
            if (!fg->Shutdown()) return false;
            state.currentFG = nullptr; _fg = nullptr;
            delete fg;
        }
        return true;
    };
    auto plainSelection = before;
    plainSelection.output = uint32_t(FGOutput::NoFG);
    plainSelection.replacement = uint32_t(FGNvngxReplacement::None);
    plainSelection.custom.clear();
    const auto status = Transition(prepare, retire,
        [&] { return create(request->requested, false); }, cleanup,
        [&] { return create(before, false); }, [&] { return create(plainSelection, true); });
    auto reported = status;
    if (nativePresent.owns_lock()) nativePresent.unlock();
    if (status != Status::Applied)
    {
        RestoreSettings(before);
        if (status == Status::Kept) {
            SetActive(before);
            if (!retireDamaged && wasActive && state.currentFG) state.currentFG->Activate();
            if (retireDamaged) reported = Status::Failed;
        }
    }
    if (reported == Status::Failed)
    {
        // Never manufacture DEVICE_REMOVED for a failed provider transition.
        // The original D3D11 presenter is independent of the SDK's HWND binding.
        // Keep a failed SDK alive, disable further transitions, and use that
        // already-existing host window for visible native presentation.
        _hostUnsafeProvider = state.currentFG;
        _hostUnsafeChain = _fgSwapChain;
        state.currentFG = nullptr; _fg = nullptr; _fgSwapChain = nullptr;
        SetActive(plainSelection);
        Control.Observe(0, 0);
        // A terminal native route never re-enters the null-D3D12 DEVICE_REMOVED
        // guard. Actual window/Present errors retain their real HRESULT.
        _hostNativeFallback = true;
        const bool visible = _EnableHostNativeFallback();
        if (visible) reported = Status::NativeFallback;
        // The producer's guides may still be referenced by the failed SDK.
        (void)new AmdPresentExperimental::Guides(guides);
        LOG_ERROR("HOST-FG-LIVE native D3D11 recovery: visible={} FG=disabled NR-D3D12=unavailable; unsafe SDK retained, further switches blocked", visible);
    }
    else
        _RestoreHostHiddenWindow();
    // Only a successfully created and hooked presenter persists the new choice.
    // A subsequent real frame/SDK counter determines whether it is generating.
    const bool saved = status == Status::Applied && Config::Instance()->SaveIni();
    if (heldMenu) MenuOverlayDx::HoldForResize(false);
    restoreWrapper();
    state.fgSettingsChanged = Current() != Selected();
    Control.Finish(*request, reported);
    LOG_INFO("HOST-FG-LIVE serial={} pid={} generation={} wrapper={:X} provider={} chain={:X} status={} iniSaved={}",
             request->serial, GetCurrentProcessId(), generation, (size_t)this,
             magic_enum::enum_name(state.activeFgOutput), (size_t)_fgSwapChain, uint32_t(reported), saved);
    return uint32_t(reported);
}

extern "C" __declspec(dllexport) uint32_t OptiScalerHostPresentBoundary(IUnknown* wrapper, uint64_t generation)
{
    if (!wrapper || !Dx11DepthCrossing::BridgeHost()) return 0;
    ComPtr<Dx11wDx12SC> bridge;
    if (FAILED(wrapper->QueryInterface(IID_PPV_ARGS(&bridge)))) return 0;
    return bridge->HostPresentBoundary(generation);
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetBuffer(UINT Buffer, REFIID riid, void** ppSurface)
{
    return _real != nullptr ? _real->GetBuffer(Buffer, riid, ppSurface) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::SetFullscreenState(BOOL Fullscreen, IDXGIOutput* pTarget)
{
    LOG_DEBUG("Dx11wDx12SC SetFullscreenState: {}, target: {:X}, caller: {}", Fullscreen, (size_t) pTarget,
              Util::WhoIsTheCaller(_ReturnAddress()));

    State::Instance().realExclusiveFullscreen = Fullscreen;

    if (_fgSwapChain != nullptr)
        return _fgSwapChain->SetFullscreenState(Fullscreen, pTarget);

    return _real != nullptr ? _real->SetFullscreenState(Fullscreen, pTarget) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetFullscreenState(BOOL* pFullscreen, IDXGIOutput** ppTarget)
{
    if (_fgSwapChain != nullptr)
        return _fgSwapChain->GetFullscreenState(pFullscreen, ppTarget);

    return _real != nullptr ? _real->GetFullscreenState(pFullscreen, ppTarget) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetDesc(DXGI_SWAP_CHAIN_DESC* pDesc)
{
    if (_real == nullptr)
        return DXGI_ERROR_DEVICE_REMOVED;

    auto result = _real->GetDesc(pDesc);
    if (SUCCEEDED(result) && pDesc != nullptr)
        pDesc->OutputWindow = _handle;

    return result;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::ResizeBuffers(UINT BufferCount, UINT Width, UINT Height, DXGI_FORMAT NewFormat,
                                                     UINT SwapChainFlags)
{
    if (_hostNativeFallback)
        return _real ? _real->ResizeBuffers(BufferCount, Width, Height, NewFormat, SwapChainFlags) : DXGI_ERROR_INVALID_CALL;
    LOG_DEBUG("Dx11wDx12SC ResizeBuffers: count {}, size {}x{}, format {}, flags {:X}", BufferCount, Width, Height,
              (UINT) NewFormat, SwapChainFlags);
    NewFormat = FlipFormat(NewFormat);

    const HRESULT menuPrepared = MenuOverlayDx::PrepareRenderTargetCleanup(!AmdPresentExperimental::IsTarget());
    if (FAILED(menuPrepared))
        return menuPrepared;

    const bool skipFgResize = IsSame(_fgSwapChain, BufferCount, Width, Height, NewFormat, SwapChainFlags);
    const bool synchronizeXeFGPresent = skipFgResize && State::Instance().activeFgOutput == FGOutput::XeFG &&
                                        State::Instance().swapchainInteropApi == SwapchainInteropApi::Dx11wDx12;

    std::unique_lock<std::shared_mutex> presentResizeLock(Dx11wDx12Sync::PresentResizeMutex(), std::defer_lock);
    if (synchronizeXeFGPresent)
    {
        auto fg = State::Instance().currentFG;
        if (fg != nullptr && fg->FrameGenerationContext() != nullptr && fg->IsActive())
        {
            State::Instance().fgChanged = true;
            fg->UpdateTarget();
            fg->Deactivate();
        }

        LOG_DEBUG("Waiting for XeFG native presents before equivalent ResizeBuffers");
        presentResizeLock.lock();
        LOG_DEBUG("XeFG native present barrier acquired");
    }

    if (!_WaitForCopyQueueIdle())
        return GpuFence::Read(_copyFence, _copyFenceValue) == GpuFence::State::Removed ? DXGI_ERROR_DEVICE_REMOVED : DXGI_ERROR_WAS_STILL_DRAWING;

    if (synchronizeXeFGPresent && !WaitForQueueIdle(_dx12CommandQueue, _copyFence, _copyFenceEvent, _copyFenceValue))
    {
        return GpuFence::Read(_copyFence, _copyFenceValue) == GpuFence::State::Removed ? DXGI_ERROR_DEVICE_REMOVED : DXGI_ERROR_WAS_STILL_DRAWING;
    }

    // With final-image NR, XeFG draws the menu from its own thread and reads NR's motion and depth until its resize
    // has drained it: only the back buffers are released first, and the menu stays off until both swapchains are
    // resized.
    const bool finalImage = AmdPresentExperimental::IsTarget();
    const auto guides = finalImage ? AmdPresentExperimental::LastGuides() : AmdPresentExperimental::Guides {};
    if (finalImage)
        MenuOverlayDx::HoldForResize(true);
    const HRESULT menuCleanup = MenuOverlayDx::CleanupRenderTarget(!finalImage, _handle);
    if (FAILED(menuCleanup))
    {
        if (finalImage)
            MenuOverlayDx::HoldForResize(false);
        return menuCleanup;
    }
    _ReleaseInteropBackBuffers();
    if (finalImage && _fgSwapChain != nullptr)
        WaitForFgBackBuffers(_fgSwapChain);

    HRESULT realResult = _real != nullptr ? _real->ResizeBuffers(BufferCount, Width, Height, NewFormat, SwapChainFlags)
                                          : DXGI_ERROR_DEVICE_REMOVED;

    HRESULT fgResult = DXGI_ERROR_DEVICE_REMOVED;
    if (SUCCEEDED(realResult) && _fgSwapChain != nullptr)
    {
        if (skipFgResize)
        {
            LOG_DEBUG("Skipping FG ResizeBuffers");
            fgResult = S_OK;
        }
        else
        {
            fgResult = _fgSwapChain->ResizeBuffers(BufferCount, Width, Height, NewFormat, SwapChainFlags);
        }
    }

    LOG_DEBUG("Dx11wDx12SC ResizeBuffers results: real {:X}, fg {:X}", (UINT) realResult, (UINT) fgResult);
    if (finalImage)
    {
        MenuOverlayDx::CleanupRenderTarget(true, _handle);
        MenuOverlayDx::HoldForResize(false);
    }

    // The game's buffers have their new count whether the D3D12 swapchain followed or not. A D3D12 resize that failed
    // is tried once more with that swapchain's own flags and format; if that fails too the game gets the error.
    if (SUCCEEDED(realResult))
    {
        _RefreshCachedSwapchainDesc();
        // The producer can have new buffers even when the visible resize was skipped.
        DlssNr::LegacyFrame::ResizeColor(_fgSwapChain);
    }
    if (SUCCEEDED(realResult) && FAILED(fgResult) && _fgSwapChain != nullptr)
    {
        LOG_WARN("Dx11wDx12SC: the D3D12 swapchain's ResizeBuffers failed: {:X}; trying once more", (UINT) fgResult);
        if (_ResizeFgToReal())
            fgResult = S_OK;
    }

    if (SUCCEEDED(realResult) && SUCCEEDED(fgResult))
    {

        if (Config::Instance()->IsFGEnabled())
        {
            State::Instance().fgResetCapturedResources = true;
            State::Instance().fgOnlyUseCapturedResources = false;
            State::Instance().fgChanged = true;
        }

        State::Instance().scChanged = true;
        State::Instance().SCAllowTearing = (SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING) != 0;

        if (State::Instance().currentFeature == nullptr)
        {
            State::Instance().screenWidth = static_cast<float>(Width);
            State::Instance().screenHeight = static_cast<float>(Height);
            State::Instance().lastMipBias = 100.0f;
            State::Instance().lastMipBiasMax = -100.0f;
        }
    }

    return FAILED(realResult) ? realResult : fgResult;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::ResizeTarget(const DXGI_MODE_DESC* pNewTargetParameters)
{
    return _fgSwapChain != nullptr
               ? _fgSwapChain->ResizeTarget(pNewTargetParameters)
               : (_real != nullptr ? _real->ResizeTarget(pNewTargetParameters) : DXGI_ERROR_DEVICE_REMOVED);
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetContainingOutput(IDXGIOutput** ppOutput)
{
    return _fgSwapChain != nullptr
               ? _fgSwapChain->GetContainingOutput(ppOutput)
               : (_real != nullptr ? _real->GetContainingOutput(ppOutput) : DXGI_ERROR_DEVICE_REMOVED);
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetFrameStatistics(DXGI_FRAME_STATISTICS* pStats)
{
    return _fgSwapChain != nullptr ? _fgSwapChain->GetFrameStatistics(pStats)
                                   : (_real != nullptr ? _real->GetFrameStatistics(pStats) : DXGI_ERROR_DEVICE_REMOVED);
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetLastPresentCount(UINT* pLastPresentCount)
{
    return _fgSwapChain != nullptr
               ? _fgSwapChain->GetLastPresentCount(pLastPresentCount)
               : (_real != nullptr ? _real->GetLastPresentCount(pLastPresentCount) : DXGI_ERROR_DEVICE_REMOVED);
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetDesc1(DXGI_SWAP_CHAIN_DESC1* pDesc)
{
    return _real1 != nullptr ? _real1->GetDesc1(pDesc) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetFullscreenDesc(DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pDesc)
{
    if (_fgSwapChain != nullptr)
        return _fgSwapChain->GetFullscreenDesc(pDesc);

    return _real1 != nullptr ? _real1->GetFullscreenDesc(pDesc) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetHwnd(HWND* pHwnd)
{
    if (pHwnd == nullptr)
        return DXGI_ERROR_INVALID_CALL;

    *pHwnd = _handle;
    return S_OK;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetCoreWindow(REFIID refiid, void** ppUnk)
{
    return _real1 != nullptr ? _real1->GetCoreWindow(refiid, ppUnk) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::Present1(UINT SyncInterval, UINT Flags,
                                                const DXGI_PRESENT_PARAMETERS* pPresentParameters)
{
    UNREFERENCED_PARAMETER(pPresentParameters);
    return Present(SyncInterval, Flags);
}

BOOL STDMETHODCALLTYPE Dx11wDx12SC::IsTemporaryMonoSupported(void)
{
    return _real1 != nullptr ? _real1->IsTemporaryMonoSupported() : FALSE;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetRestrictToOutput(IDXGIOutput** ppRestrictToOutput)
{
    return _real1 != nullptr ? _real1->GetRestrictToOutput(ppRestrictToOutput) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::SetBackgroundColor(const DXGI_RGBA* pColor)
{
    return _real1 != nullptr ? _real1->SetBackgroundColor(pColor) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetBackgroundColor(DXGI_RGBA* pColor)
{
    return _real1 != nullptr ? _real1->GetBackgroundColor(pColor) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::SetRotation(DXGI_MODE_ROTATION Rotation)
{
    return _real1 != nullptr ? _real1->SetRotation(Rotation) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetRotation(DXGI_MODE_ROTATION* pRotation)
{
    return _real1 != nullptr ? _real1->GetRotation(pRotation) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::SetSourceSize(UINT Width, UINT Height)
{
    return _real2 != nullptr ? _real2->SetSourceSize(Width, Height) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetSourceSize(UINT* pWidth, UINT* pHeight)
{
    return _real2 != nullptr ? _real2->GetSourceSize(pWidth, pHeight) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::SetMaximumFrameLatency(UINT MaxLatency)
{
    if (_fgSwapChain != nullptr)
        return _fgSwapChain->SetMaximumFrameLatency(MaxLatency);

    return _real2 != nullptr ? _real2->SetMaximumFrameLatency(MaxLatency) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetMaximumFrameLatency(UINT* pMaxLatency)
{
    if (_fgSwapChain != nullptr)
        return _fgSwapChain->GetMaximumFrameLatency(pMaxLatency);

    return _real2 != nullptr ? _real2->GetMaximumFrameLatency(pMaxLatency) : DXGI_ERROR_DEVICE_REMOVED;
}

HANDLE STDMETHODCALLTYPE Dx11wDx12SC::GetFrameLatencyWaitableObject(void)
{
    if (_fgSwapChain != nullptr)
        return _fgSwapChain->GetFrameLatencyWaitableObject();

    return _real2 != nullptr ? _real2->GetFrameLatencyWaitableObject() : nullptr;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::SetMatrixTransform(const DXGI_MATRIX_3X2_F* pMatrix)
{
    return _real2 != nullptr ? _real2->SetMatrixTransform(pMatrix) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::GetMatrixTransform(DXGI_MATRIX_3X2_F* pMatrix)
{
    return _real2 != nullptr ? _real2->GetMatrixTransform(pMatrix) : DXGI_ERROR_DEVICE_REMOVED;
}

UINT STDMETHODCALLTYPE Dx11wDx12SC::GetCurrentBackBufferIndex(void)
{
    if (_real3 != nullptr)
        return _real3->GetCurrentBackBufferIndex();

    return _currentFakeIndex;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::CheckColorSpaceSupport(DXGI_COLOR_SPACE_TYPE ColorSpace,
                                                              UINT* pColorSpaceSupport)
{
    if (_fgSwapChain != nullptr)
        return _fgSwapChain->CheckColorSpaceSupport(ColorSpace, pColorSpaceSupport);

    return _real3 != nullptr ? _real3->CheckColorSpaceSupport(ColorSpace, pColorSpaceSupport)
                             : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::SetColorSpace1(DXGI_COLOR_SPACE_TYPE ColorSpace)
{
    if (_fgSwapChain != nullptr)
        return _fgSwapChain->SetColorSpace1(ColorSpace);

    return _real3 != nullptr ? _real3->SetColorSpace1(ColorSpace) : DXGI_ERROR_DEVICE_REMOVED;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::ResizeBuffers1(UINT BufferCount, UINT Width, UINT Height, DXGI_FORMAT Format,
                                                      UINT SwapChainFlags, const UINT* pCreationNodeMask,
                                                      IUnknown* const* ppPresentQueue)
{
    if (_hostNativeFallback)
        return _real3 ? _real3->ResizeBuffers1(BufferCount, Width, Height, Format, SwapChainFlags,
                                              pCreationNodeMask, ppPresentQueue)
                      : ResizeBuffers(BufferCount, Width, Height, Format, SwapChainFlags);
    LOG_DEBUG("Dx11wDx12SC ResizeBuffers1: count {}, size {}x{}, format {}, flags {:X}", BufferCount, Width, Height,
              (UINT) Format, SwapChainFlags);
    Format = FlipFormat(Format);

    if (_real3 == nullptr)
        return ResizeBuffers(BufferCount, Width, Height, Format, SwapChainFlags);

    const HRESULT menuPrepared = MenuOverlayDx::PrepareRenderTargetCleanup(!AmdPresentExperimental::IsTarget());
    if (FAILED(menuPrepared))
        return menuPrepared;

    const bool skipFgResize = IsSame(_fgSwapChain, BufferCount, Width, Height, Format, SwapChainFlags);
    const bool synchronizeXeFGPresent = skipFgResize && State::Instance().activeFgOutput == FGOutput::XeFG &&
                                        State::Instance().swapchainInteropApi == SwapchainInteropApi::Dx11wDx12;

    std::unique_lock<std::shared_mutex> presentResizeLock(Dx11wDx12Sync::PresentResizeMutex(), std::defer_lock);
    if (synchronizeXeFGPresent)
    {
        auto fg = State::Instance().currentFG;
        if (fg != nullptr && fg->FrameGenerationContext() != nullptr && fg->IsActive())
        {
            State::Instance().fgChanged = true;
            fg->UpdateTarget();
            fg->Deactivate();
        }

        LOG_DEBUG("Waiting for XeFG native presents before equivalent ResizeBuffers1");
        presentResizeLock.lock();
        LOG_DEBUG("XeFG native present barrier acquired");
    }

    if (!_WaitForCopyQueueIdle())
        return GpuFence::Read(_copyFence, _copyFenceValue) == GpuFence::State::Removed ? DXGI_ERROR_DEVICE_REMOVED : DXGI_ERROR_WAS_STILL_DRAWING;

    if (synchronizeXeFGPresent && !WaitForQueueIdle(_dx12CommandQueue, _copyFence, _copyFenceEvent, _copyFenceValue))
    {
        return GpuFence::Read(_copyFence, _copyFenceValue) == GpuFence::State::Removed ? DXGI_ERROR_DEVICE_REMOVED : DXGI_ERROR_WAS_STILL_DRAWING;
    }

    // With final-image NR, XeFG draws the menu from its own thread and reads NR's motion and depth until its resize
    // has drained it: only the back buffers are released first, and the menu stays off until both swapchains are
    // resized.
    const bool finalImage = AmdPresentExperimental::IsTarget();
    const auto guides = finalImage ? AmdPresentExperimental::LastGuides() : AmdPresentExperimental::Guides {};
    if (finalImage)
        MenuOverlayDx::HoldForResize(true);
    const HRESULT menuCleanup = MenuOverlayDx::CleanupRenderTarget(!finalImage, _handle);
    if (FAILED(menuCleanup))
    {
        if (finalImage)
            MenuOverlayDx::HoldForResize(false);
        return menuCleanup;
    }
    _ReleaseInteropBackBuffers();
    if (finalImage && _fgSwapChain != nullptr)
        WaitForFgBackBuffers(_fgSwapChain);

    HRESULT realResult = DXGI_ERROR_DEVICE_REMOVED;
    if (_real3 != nullptr)
        realResult = _real3->ResizeBuffers1(BufferCount, Width, Height, Format, SwapChainFlags, pCreationNodeMask,
                                            ppPresentQueue);
    else if (!finalImage)
        realResult = ResizeBuffers(BufferCount, Width, Height, Format, SwapChainFlags);
    else if (_real != nullptr)
        realResult = _real->ResizeBuffers(BufferCount, Width, Height, Format, SwapChainFlags);

    HRESULT fgResult = DXGI_ERROR_DEVICE_REMOVED;
    if (SUCCEEDED(realResult) && _fgSwapChain != nullptr)
    {
        // The game's ppPresentQueue is not valid for the DX12 FG swapchain. Use ResizeBuffers for phase 1.
        if (skipFgResize)
        {
            LOG_DEBUG("Skipping FG ResizeBuffers1");
            fgResult = S_OK;
        }
        else
        {
            fgResult = _fgSwapChain->ResizeBuffers(BufferCount, Width, Height, Format, SwapChainFlags);
        }
    }

    LOG_DEBUG("Dx11wDx12SC ResizeBuffers1 results: real {:X}, fg {:X}", (UINT) realResult, (UINT) fgResult);
    if (finalImage)
    {
        MenuOverlayDx::CleanupRenderTarget(true, _handle);
        MenuOverlayDx::HoldForResize(false);
    }

    // The game's buffers have their new count whether the D3D12 swapchain followed or not. A D3D12 resize that failed
    // is tried once more with that swapchain's own flags and format; if that fails too the game gets the error.
    if (SUCCEEDED(realResult))
    {
        _RefreshCachedSwapchainDesc();
        // The producer can have new buffers even when the visible resize was skipped.
        DlssNr::LegacyFrame::ResizeColor(_fgSwapChain);
    }
    if (SUCCEEDED(realResult) && FAILED(fgResult) && _fgSwapChain != nullptr)
    {
        LOG_WARN("Dx11wDx12SC: the D3D12 swapchain's ResizeBuffers failed: {:X}; trying once more", (UINT) fgResult);
        if (_ResizeFgToReal())
            fgResult = S_OK;
    }

    if (SUCCEEDED(realResult) && SUCCEEDED(fgResult))
    {

        if (Config::Instance()->IsFGEnabled())
        {
            State::Instance().fgResetCapturedResources = true;
            State::Instance().fgOnlyUseCapturedResources = false;
            State::Instance().fgChanged = true;
        }

        State::Instance().scChanged = true;
        State::Instance().SCAllowTearing = (SwapChainFlags & DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING) != 0;
    }

    return FAILED(realResult) ? realResult : fgResult;
}

HRESULT STDMETHODCALLTYPE Dx11wDx12SC::SetHDRMetaData(DXGI_HDR_METADATA_TYPE Type, UINT Size, void* pMetaData)
{
    if (_fgSwapChain != nullptr)
        return _fgSwapChain->SetHDRMetaData(Type, Size, pMetaData);

    return _real4 != nullptr ? _real4->SetHDRMetaData(Type, Size, pMetaData) : DXGI_ERROR_DEVICE_REMOVED;
}

bool Dx11wDx12SC::_InitInteropObjects()
{
    if (_interopInitialized)
    {
        _RefreshCachedSwapchainDesc();

        if (_bufferCount == 0)
        {
            LOG_ERROR("InitInteropObjects resolved zero backbuffers");
            return false;
        }

        if (_sharedDx11BackBufferCopies.size() != _bufferCount)
            _sharedDx11BackBufferCopies.resize(_bufferCount, nullptr);

        if (_openedDx11BackBuffers.size() != _bufferCount)
            _openedDx11BackBuffers.resize(_bufferCount, nullptr);

        if (_sharedBackBufferHandles.size() != _bufferCount)
            _sharedBackBufferHandles.resize(_bufferCount, nullptr);

        if (_openedDx11BackBufferStates.size() != _bufferCount)
            _openedDx11BackBufferStates.resize(_bufferCount, D3D12_RESOURCE_STATE_COMMON);

        return true;
    }

    if (_dx11Device == nullptr || _dx11Device5 == nullptr || _dx11Context4 == nullptr || _dx12Device == nullptr ||
        _dx12CommandQueue == nullptr)
    {
        LOG_ERROR("interop objects missing: dx11 {}, dx11-5 {}, ctx4 {}, dx12 {}, queue {}", (UINT64) _dx11Device,
                  (UINT64) _dx11Device5, (UINT64) _dx11Context4, (UINT64) _dx12Device, (UINT64) _dx12CommandQueue);
        return false;
    }

    HRESULT result = S_OK;

    const UINT copyAllocatorCount = std::max<UINT>(_bufferCount != 0 ? _bufferCount : 3, 3);

    if (_copyAllocators.size() != copyAllocatorCount)
    {
        for (auto& allocator : _copyAllocators)
            SafeRelease(allocator);

        _copyAllocators.assign(copyAllocatorCount, nullptr);
    }

    if (_copyAllocatorFenceValues.size() != copyAllocatorCount)
        _copyAllocatorFenceValues.assign(copyAllocatorCount, 0);

    if (_copyCommandLists.size() != copyAllocatorCount)
    {
        for (auto& commandList : _copyCommandLists)
            SafeRelease(commandList);

        _copyCommandLists.assign(copyAllocatorCount, nullptr);
    }

    for (UINT i = 0; i < copyAllocatorCount; ++i)
    {
        if (_copyAllocators[i] != nullptr)
            continue;

        result = _dx12Device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&_copyAllocators[i]));
        if (FAILED(result))
        {
            LOG_ERROR("CreateCommandAllocator[{}] failed: {:X}", i, (UINT) result);
            return false;
        }
    }

    for (UINT i = 0; i < copyAllocatorCount; ++i)
    {
        if (_copyCommandLists[i] != nullptr)
            continue;

        result = _dx12Device->CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, _copyAllocators[i], nullptr,
                                                IID_PPV_ARGS(&_copyCommandLists[i]));
        if (FAILED(result))
        {
            LOG_ERROR("CreateCommandList failed: {:X}", (UINT) result);
            return false;
        }

        _copyCommandLists[i]->Close();
    }

    if (_copyFence == nullptr)
    {
        result = _dx12Device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&_copyFence));
        if (FAILED(result))
        {
            LOG_ERROR("Create copy fence failed: {:X}", (UINT) result);
            return false;
        }
    }

    if (_copyFenceEvent == nullptr)
    {
        _copyFenceEvent = CreateEvent(nullptr, FALSE, FALSE, nullptr);
        if (_copyFenceEvent == nullptr)
        {
            LOG_ERROR("CreateEvent for copy fence failed");
            return false;
        }
    }

    if (_dx11Fence == nullptr)
    {
        result = _dx11Device5->CreateFence(0, D3D11_FENCE_FLAG_SHARED, IID_PPV_ARGS(&_dx11Fence));
        if (FAILED(result))
        {
            LOG_ERROR("D3D11 CreateFence failed: {:X}", (UINT) result);
            return false;
        }
    }

    if (_sharedFenceHandle == nullptr)
    {
        result = _dx11Fence->CreateSharedHandle(nullptr, GENERIC_ALL, nullptr, &_sharedFenceHandle);
        if (FAILED(result))
        {
            LOG_ERROR("CreateSharedHandle for D3D11 fence failed: {:X}", (UINT) result);
            return false;
        }
    }

    if (_dx12SharedFence == nullptr)
    {
        result = _dx12Device->OpenSharedHandle(_sharedFenceHandle, IID_PPV_ARGS(&_dx12SharedFence));
        if (FAILED(result))
        {
            LOG_ERROR("OpenSharedHandle for D3D12 fence failed: {:X}", (UINT) result);
            return false;
        }
    }

    _RefreshCachedSwapchainDesc();

    if (_bufferCount == 0)
    {
        LOG_ERROR("InitInteropObjects resolved zero backbuffers");
        return false;
    }

    _sharedDx11BackBufferCopies.assign(_bufferCount, nullptr);
    _openedDx11BackBuffers.assign(_bufferCount, nullptr);
    _sharedBackBufferHandles.assign(_bufferCount, nullptr);
    _openedDx11BackBufferStates.assign(_bufferCount, D3D12_RESOURCE_STATE_COMMON);

    _interopInitialized = true;
    return true;
}

bool Dx11wDx12SC::_RequestSharedBackBuffer(UINT index)
{
    if (_real == nullptr || _dx11Device == nullptr || _dx12Device == nullptr)
        return false;

    if (_bufferCount == 0)
        _RefreshCachedSwapchainDesc();

    if (index >= _bufferCount)
    {
        LOG_ERROR("backbuffer index {} out of range {}", index, _bufferCount);
        return false;
    }

    if (_sharedDx11BackBufferCopies.size() <= index)
        _sharedDx11BackBufferCopies.resize(_bufferCount, nullptr);

    if (_openedDx11BackBuffers.size() <= index)
        _openedDx11BackBuffers.resize(_bufferCount, nullptr);

    if (_sharedBackBufferHandles.size() <= index)
        _sharedBackBufferHandles.resize(_bufferCount, nullptr);

    if (_openedDx11BackBufferStates.size() <= index)
        _openedDx11BackBufferStates.resize(_bufferCount, D3D12_RESOURCE_STATE_COMMON);

    if (_openedDx11BackBuffers[_currentFakeIndex] != nullptr)
        return true;

    // Read Dx11 sc backbuffer
    ID3D11Texture2D* sourceTexture = nullptr;
    auto result = _real->GetBuffer(index, IID_PPV_ARGS(&sourceTexture));
    if (FAILED(result) || sourceTexture == nullptr)
    {
        LOG_ERROR("GetBuffer({}) failed: {:X}", index, (UINT) result);
        return false;
    }

    // Create shared copy
    IDXGIResource1* dxgiResource = nullptr;
    if (_sharedBackBufferHandles[_currentFakeIndex] == nullptr)
    {
        D3D11_TEXTURE2D_DESC desc = {};
        sourceTexture->GetDesc(&desc);
        desc.Usage = D3D11_USAGE_DEFAULT;
        desc.CPUAccessFlags = 0;
        desc.MiscFlags = D3D11_RESOURCE_MISC_SHARED | D3D11_RESOURCE_MISC_SHARED_NTHANDLE;

        result = _dx11Device->CreateTexture2D(&desc, nullptr, &_sharedDx11BackBufferCopies[_currentFakeIndex]);
        if (FAILED(result) || _sharedDx11BackBufferCopies[_currentFakeIndex] == nullptr)
        {
            LOG_ERROR("CreateTexture2D shadow buffer {} failed: {:X}", _currentFakeIndex, (UINT) result);
            sourceTexture->Release();
            return false;
        }

        result = _sharedDx11BackBufferCopies[_currentFakeIndex]->QueryInterface(IID_PPV_ARGS(&dxgiResource));
        if (FAILED(result) || dxgiResource == nullptr)
        {
            LOG_ERROR("shadow IDXGIResource1 query {} failed: {:X}", _currentFakeIndex, (UINT) result);
            sourceTexture->Release();
            return false;
        }

        result = dxgiResource->CreateSharedHandle(nullptr, DXGI_SHARED_RESOURCE_READ, nullptr,
                                                  &_sharedBackBufferHandles[_currentFakeIndex]);
        dxgiResource->Release();

        if (FAILED(result) || _sharedBackBufferHandles[_currentFakeIndex] == nullptr)
        {
            LOG_ERROR("shadow CreateSharedHandle {} failed: {:X}", _currentFakeIndex, (UINT) result);
            sourceTexture->Release();
            return false;
        }
    }

    // Dx12 handle to Dx11 shared texture
    result = _dx12Device->OpenSharedHandle(_sharedBackBufferHandles[_currentFakeIndex],
                                           IID_PPV_ARGS(&_openedDx11BackBuffers[_currentFakeIndex]));
    sourceTexture->Release();

    if (FAILED(result) || _openedDx11BackBuffers[_currentFakeIndex] == nullptr)
    {
        LOG_ERROR("OpenSharedHandle for backbuffer {} failed: {:X}", _currentFakeIndex, (UINT) result);
        return false;
    }

    _openedDx11BackBufferStates[_currentFakeIndex] = D3D12_RESOURCE_STATE_COMMON;
    return true;
}

bool Dx11wDx12SC::_CopyDx11BackBufferToShared(UINT index)
{
    if (_currentFakeIndex >= _sharedDx11BackBufferCopies.size() ||
        _sharedDx11BackBufferCopies[_currentFakeIndex] == nullptr)
    {
        return false;
    }

    if (_dx11Context == nullptr || _real == nullptr)
        return false;

    ID3D11Texture2D* sourceTexture = nullptr;
    auto result = _real->GetBuffer(index, IID_PPV_ARGS(&sourceTexture));
    if (FAILED(result) || sourceTexture == nullptr)
    {
        LOG_ERROR("GetBuffer for shadow copy {} failed: {:X}", index, (UINT) result);
        return false;
    }

    LOG_DEBUG("Copying DX11 backbuffer {} sourceTexture: {:X} to shadow copy {:X}", index, (size_t) sourceTexture,
              (size_t) _sharedDx11BackBufferCopies[_currentFakeIndex]);

    _dx11Context->CopyResource(_sharedDx11BackBufferCopies[_currentFakeIndex], sourceTexture);
    sourceTexture->Release();
    return true;
}

bool Dx11wDx12SC::_WaitDx11ThenDx12()
{
    if (_dx11Context4 == nullptr || _dx11Fence == nullptr || _dx12CommandQueue == nullptr ||
        _dx12SharedFence == nullptr)
        return false;

    const auto waitValue = _sharedFenceValue++;

    auto result = _dx11Context4->Signal(_dx11Fence, waitValue);
    if (FAILED(result))
    {
        LOG_ERROR("DX11 Signal failed: {:X}", (UINT) result);
        return false;
    }

    _dx11Context4->Flush();

    // Important:
    // Do not block the FG/present queue on the D3D11 shared fence.
    // Isolate the cross-API wait on the interop copy queue.
    result = _dx12CommandQueue->Wait(_dx12SharedFence, waitValue);
    if (FAILED(result))
    {
        LOG_ERROR("interop copy queue Wait on D3D11 fence failed: {:X}", (UINT) result);
        return false;
    }

    return true;
}

bool Dx11wDx12SC::_WaitForCopyAllocator(UINT slot)
{
 if(slot>=_copyAllocatorFenceValues.size())return false;
 auto target=_copyAllocatorFenceValues[slot];
 return target==0||GpuFence::Wait(_copyFence,_copyFenceEvent,target,5000);
}

// The size the D3D12 swapchain should have: the game's own, or the window's when FSR upscaling applies (option on,
// final-image path, window larger than the game's frame, same shape within 1%).
bool Dx11wDx12SC::_UpscaleTarget(UINT realWidth, UINT realHeight, UINT& width, UINT& height)
{
    width = realWidth;
    height = realHeight;
    const auto config = Config::Instance();
    if (_upscaleFailed || !config->LegacyFsrNative.value_or_default() || !config->LegacyFsrUpscale.value_or_default() ||
        !AmdPresentExperimental::IsTarget() || _handle == nullptr || realWidth == 0 || realHeight == 0)
        return false;
    RECT client {};
    if (!GetClientRect(_handle, &client))
        return false;
    const UINT64 w = static_cast<UINT64>(client.right - client.left), h = static_cast<UINT64>(client.bottom - client.top);
    // Why the layout is or is not taken, once per change of the sizes: the first thing a test log must show.
    static UINT64 logged = 0;
    const UINT64 key = (w << 48) ^ (h << 32) ^ (UINT64(realWidth) << 16) ^ realHeight;
    const auto say = [&](const char* verdict)
    {
        if (key == logged) return;
        logged = key;
        LOG_INFO("FSR upscaling: window {}x{}, game {}x{}: {}", w, h, realWidth, realHeight, verdict);
    };
    if (w > 16384 || h > 16384 || w * 100 < UINT64(realWidth) * 102 || h < realHeight)
    {
        say("same size or smaller window, no upscaling");
        return false;
    }
    const UINT64 x = w * realHeight, y = UINT64(realWidth) * h;
    if ((x > y ? x - y : y - x) * 100 > y)
    {
        say("different shape (more than 1%), no upscaling");
        return false;
    }
    say("upscaling to the window's size");
    width = static_cast<UINT>(w);
    height = static_cast<UINT>(h);
    return true;
}

bool Dx11wDx12SC::_CopyDx11SharedToDx12FGBackBuffer(UINT dx11Index)
{
    if (_copyAllocators.empty() || _copyCommandLists.empty() || _dx12CommandQueue == nullptr || _copyFence == nullptr ||
        _fgSwapChain == nullptr || _currentFakeIndex >= _openedDx11BackBuffers.size() ||
        _openedDx11BackBuffers[_currentFakeIndex] == nullptr)
    {
        return false;
    }

    const UINT copySlot = _currentFakeIndex;
    auto allocator = _copyAllocators[copySlot];

    if (allocator == nullptr)
        return false;

    if (!_WaitForCopyAllocator(copySlot))
        return false;

    auto result = allocator->Reset();
    if (FAILED(result))
    {
        LOG_ERROR("copy allocator[{}] reset failed: {:X}", copySlot, (UINT) result);
        return false;
    }

    result = _copyCommandLists[copySlot]->Reset(allocator, nullptr);
    if (FAILED(result))
    {
        LOG_ERROR("copy command list reset failed: {:X}", (UINT) result);
        return false;
    }

    UINT fgIndex = _fgSwapChain->GetCurrentBackBufferIndex();
    LOG_DEBUG("dx11Index {}, fgIndex {}", dx11Index, fgIndex);

    ID3D12Resource* fgBackBuffer = nullptr;
    result = _fgSwapChain->GetBuffer(fgIndex, IID_PPV_ARGS(&fgBackBuffer));
    if (FAILED(result) || fgBackBuffer == nullptr)
    {
        LOG_ERROR("FG GetBuffer({}) failed: {:X}", fgIndex, (UINT) result);
        _copyCommandLists[copySlot]->Close();
        return false;
    }

    // After a D3D12 resize that failed the two swapchains differ, and CopyResource between them is invalid: in size,
    // or in format when the game's resize changed it (HDR on) and the D3D12 one did not follow.
    const auto fgDesc = fgBackBuffer->GetDesc();
    const auto sharedDesc = _openedDx11BackBuffers[copySlot]->GetDesc();
    UINT targetWidth = 0, targetHeight = 0;
    bool upscale = _UpscaleTarget(static_cast<UINT>(sharedDesc.Width), sharedDesc.Height, targetWidth, targetHeight);
    _fgSizeDiffers = fgDesc.Width != targetWidth || fgDesc.Height != targetHeight ||
                     fgDesc.Format != FlipFormat(sharedDesc.Format);
    if (!_fgSizeDiffers && upscale)
    {
        ComPtr<ID3D12Device> blitDevice;
        if (!_upscale)
            _upscale = std::make_unique<LegacyUpscale::Blit>();
        if (FAILED(fgBackBuffer->GetDevice(IID_PPV_ARGS(&blitDevice))) ||
            !_upscale->Ensure(blitDevice.Get(), targetWidth, targetHeight, fgDesc.Format,
                              static_cast<UINT>(sharedDesc.Width), sharedDesc.Height,
                              Config::Instance()->LegacyFsrNrFirst.value_or_default()))
        {
            // Back to the game's own size for good; the next frames resize the swapchain back.
            LOG_WARN("FSR upscaling: no canvas for {}x{}; the game's size is kept. {}", targetWidth, targetHeight,
                     _upscale ? _upscale->Error() : std::string());
            _upscaleFailed = true;
            _fgSizeDiffers = true;
            upscale = false;
        }
    }
    if ((upscale && !_fgSizeDiffers) != _upscaleActive)
        LOG_INFO("FSR upscaling layout {}: game {}x{}, D3D12 swapchain {}x{}", upscale && !_fgSizeDiffers ? "on" : "off",
                 sharedDesc.Width, sharedDesc.Height, fgDesc.Width, fgDesc.Height);
    _upscaleActive = upscale && !_fgSizeDiffers;
    if (_fgSizeDiffers)
    {
        fgBackBuffer->Release();
        _copyCommandLists[copySlot]->Close();
        return false;
    }

    auto sourceBefore = _openedDx11BackBufferStates[copySlot];

    TransitionResource(_copyCommandLists[copySlot], _openedDx11BackBuffers[copySlot], sourceBefore,
                       D3D12_RESOURCE_STATE_COPY_SOURCE);
    TransitionResource(_copyCommandLists[copySlot], fgBackBuffer, D3D12_RESOURCE_STATE_PRESENT,
                       D3D12_RESOURCE_STATE_COPY_DEST);

    if (_upscaleActive)
        _upscale->Record(_copyCommandLists[copySlot], _openedDx11BackBuffers[copySlot], fgBackBuffer);
    else
        _copyCommandLists[copySlot]->CopyResource(fgBackBuffer, _openedDx11BackBuffers[copySlot]);

    TransitionResource(_copyCommandLists[copySlot], fgBackBuffer, D3D12_RESOURCE_STATE_COPY_DEST,
                       D3D12_RESOURCE_STATE_PRESENT);
    TransitionResource(_copyCommandLists[copySlot], _openedDx11BackBuffers[copySlot], D3D12_RESOURCE_STATE_COPY_SOURCE,
                       sourceBefore);

    _openedDx11BackBufferStates[copySlot] = D3D12_RESOURCE_STATE_COMMON;

    fgBackBuffer->Release();

    result = _copyCommandLists[copySlot]->Close();
    if (FAILED(result))
    {
        LOG_ERROR("copy command list close failed: {:X}", (UINT) result);
        return false;
    }

    ID3D12CommandList* lists[] = { _copyCommandLists[copySlot] };
    _dx12CommandQueue->ExecuteCommandLists(1, lists);

    const auto signalValue = ++_copyFenceValue;

    _copyAllocatorFenceValues[copySlot] = signalValue; // Already submitted, even if Signal fails.
    result = _dx12CommandQueue->Signal(_copyFence, signalValue);
    if (FAILED(result))
    {
        LOG_ERROR("interop copy fence signal failed: {:X}", (UINT) result);
        return false;
    }

    _lastInteropCopyFenceValue = signalValue;

    return true;
}

bool Dx11wDx12SC::_WaitForInteropCopyOnPresentQueue()
{
    if (_copyFence == nullptr)
        return false;

    if (_lastInteropCopyFenceValue == 0)
        return true;

    auto presentQueue = _fg != nullptr ? _fg->GetCommandQueue() : nullptr;

    if (presentQueue == nullptr || presentQueue == _dx12CommandQueue)
        return true;

    auto result = presentQueue->Wait(_copyFence, _lastInteropCopyFenceValue);
    if (FAILED(result))
    {
        LOG_ERROR("present queue Wait on interop copy fence failed: {:X}", (UINT) result);
        return false;
    }

    return true;
}

bool Dx11wDx12SC::_WaitForCopyQueueIdle()
{
 UINT64 target=std::max(_lastInteropCopyFenceValue,_copyFenceValue);
 for(auto v:_copyAllocatorFenceValues)target=std::max(target,v);
 if(!target)return true;
 if(!GpuFence::Wait(_copyFence,_copyFenceEvent,target,5000))return false;
 for(auto& v:_copyAllocatorFenceValues)v=0;
 _lastInteropCopyFenceValue=0;
 return true;
}

void Dx11wDx12SC::_ReleaseInteropBackBuffers()
{
    _interopInitialized = false;

    for (auto& resource : _openedDx11BackBuffers)
        SafeRelease(resource);

    for (auto& texture : _sharedDx11BackBufferCopies)
        SafeRelease(texture);

    for (auto& handle : _sharedBackBufferHandles)
        SafeCloseHandle(handle);

    _openedDx11BackBufferStates.clear();
    _openedDx11BackBuffers.clear();
    _sharedDx11BackBufferCopies.clear();
    _sharedBackBufferHandles.clear();
}

void Dx11wDx12SC::_ReleaseInteropObjects()
{
    if (!_WaitForCopyQueueIdle())
    {
        UINT64 target=std::max(_copyFenceValue,_lastInteropCopyFenceValue);
        for(auto v:_copyAllocatorFenceValues)target=std::max(target,v);
        auto* batch=new GpuRetirement::Batch(_copyFence,target);
        batch->Keep(_dx12CommandQueue);batch->Keep(_real);batch->Keep(_fgSwapChain);
        batch->Keep(_dx11Device);batch->Keep(_dx11Context);
        for(auto& v:_openedDx11BackBuffers)batch->Take(v);
        for(auto& v:_sharedDx11BackBufferCopies)batch->Take(v);
        for(auto& v:_sharedBackBufferHandles)batch->TakeHandle(v);
        batch->Take(_dx12SharedFence);batch->Take(_dx11Fence);
        batch->TakeHandle(_dx11FenceEvent);batch->TakeHandle(_sharedFenceHandle);
        for(auto& v:_copyCommandLists)batch->Take(v);
        for(auto& v:_copyAllocators)batch->Take(v);
        batch->Take(_copyFence);batch->TakeHandle(_copyFenceEvent);
        _openedDx11BackBuffers.clear();_sharedDx11BackBufferCopies.clear();_sharedBackBufferHandles.clear();
        _openedDx11BackBufferStates.clear();_copyCommandLists.clear();_copyAllocators.clear();_copyAllocatorFenceValues.clear();
        _copyFenceValue=_lastInteropCopyFenceValue=0;_interopInitialized=false;
        batch->Schedule();return;
    }
    _ReleaseInteropBackBuffers();

    _lastInteropCopyFenceValue = 0;

    SafeRelease(_dx12SharedFence);
    SafeRelease(_dx11Fence);
    SafeCloseHandle(_dx11FenceEvent);
    SafeCloseHandle(_sharedFenceHandle);

    for (auto& cmdList : _copyCommandLists)
        SafeRelease(cmdList);

    _copyCommandLists.clear();

    for (auto& allocator : _copyAllocators)
        SafeRelease(allocator);

    _copyAllocators.clear();
    _copyAllocatorFenceValues.clear();

    SafeRelease(_copyFence);
    SafeCloseHandle(_copyFenceEvent);
    _copyFenceValue = 0;

    _interopInitialized = false;
}

// The D3D12 swapchain to the game's buffer size, keeping its own count, format and flags, with what ResizeBuffers
// releases first. After a resize of it that failed, or a Present that found it at another size.
bool Dx11wDx12SC::_ResizeFgToReal()
{
    DXGI_SWAP_CHAIN_DESC real {}, fg {};
    if (_real == nullptr || _fgSwapChain == nullptr || FAILED(_real->GetDesc(&real)) ||
        FAILED(_fgSwapChain->GetDesc(&fg)))
        return false;
    if (!_WaitForCopyQueueIdle())
        return false;
    const bool finalImage = AmdPresentExperimental::IsTarget();
    const auto guides = finalImage ? AmdPresentExperimental::LastGuides() : AmdPresentExperimental::Guides {};
    if (finalImage)
        MenuOverlayDx::HoldForResize(true);
    const HRESULT menuCleanup = MenuOverlayDx::CleanupRenderTarget(!finalImage, _handle);
    if (FAILED(menuCleanup))
    {
        if (finalImage)
            MenuOverlayDx::HoldForResize(false);
        return false;
    }
    _ReleaseInteropBackBuffers();
    WaitForFgBackBuffers(_fgSwapChain);
    UINT targetWidth = 0, targetHeight = 0;
    _UpscaleTarget(real.BufferDesc.Width, real.BufferDesc.Height, targetWidth, targetHeight);
    HRESULT result = _fgSwapChain->ResizeBuffers(0, targetWidth, targetHeight,
                                                 FlipFormat(real.BufferDesc.Format), fg.Flags);
    if (FAILED(result) && (targetWidth != real.BufferDesc.Width || targetHeight != real.BufferDesc.Height))
    {
        // The window's size was refused: FSR upscaling is given up for this swapchain, the game's size is used.
        LOG_WARN("FSR upscaling: resize to {}x{} failed ({:X}); the game's size is kept", targetWidth, targetHeight,
                 (UINT) result);
        _upscaleFailed = true;
        targetWidth = real.BufferDesc.Width;
        targetHeight = real.BufferDesc.Height;
        result = _fgSwapChain->ResizeBuffers(0, targetWidth, targetHeight, FlipFormat(real.BufferDesc.Format), fg.Flags);
    }
    if (finalImage)
    {
        MenuOverlayDx::CleanupRenderTarget(true, _handle);
        MenuOverlayDx::HoldForResize(false);
    }
    if (FAILED(result))
    {
        LOG_WARN("Dx11wDx12SC: the D3D12 swapchain's resize to {}x{} failed: {:X}", real.BufferDesc.Width,
                 real.BufferDesc.Height, (UINT) result);
        return false;
    }
    DlssNr::LegacyFrame::ResizeColor(_fgSwapChain);
    _fgSizeDiffers = false;
    State::Instance().scChanged = true;
    return true;
}

void Dx11wDx12SC::_RefreshCachedSwapchainDesc()
{
    _bufferCount = ResolveBufferCount(_real, _real1);
    _bufferFormat = ResolveBufferFormat(_real, _real1);
    // A resize to fewer buffers must not leave the index past the last one.
    _currentFakeIndex = _bufferCount > 0 ? _currentFakeIndex % _bufferCount : 0;
}

UINT Dx11wDx12SC::_GetDx11BackBufferIndexForPresent() const
{
    if (_real3 != nullptr)
        return _real3->GetCurrentBackBufferIndex();

    return _bufferCount > 0 ? _currentFakeIndex : 0;
}

void Dx11wDx12SC::_AdvanceFakeBackBufferIndex() { _currentFakeIndex = (_currentFakeIndex + 1) % _bufferCount; }
