#include "seams.h"
#include "DanielSwapchainInterop.h"
#include <State.h>
#include <optional>
#include <chrono>
#ifndef USE_LOCAL_MUTEX
#error Build must exercise the real wrapper mutex
#endif

HRESULT ObservedEndpoint::Forward(UINT sync, UINT flags, const DXGI_PRESENT_PARAMETERS* p, bool present1)
{
    ++calls;
    lastBuffer = real->GetCurrentBackBufferIndex();
    lastFlags = flags;
    lastPresent1 = present1;
    const auto start = std::chrono::steady_clock::now();
    lastResult = present1 ? real->Present1(sync, flags, p) : real->Present(sync, flags);
    lastNativeUs = std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-start).count();
    postBuffer = real->GetCurrentBackBufferIndex();
    return lastResult;
}
HRESULT ObservedEndpoint::Present(UINT sync, UINT flags) { return Forward(sync, flags, nullptr, false); }
HRESULT ObservedEndpoint::Present1(UINT sync, UINT flags, const DXGI_PRESENT_PARAMETERS* p)
{
    return Forward(sync, flags, p, true);
}
static HRESULT LocalPresent(ObservedEndpoint& endpoint, UINT sync, UINT flags,
                            const DXGI_PRESENT_PARAMETERS* p, IUnknown*, HWND, bool, IDXGISwapChain*)
{
    ++endpoint.localCalls;
    return endpoint.Forward(sync, flags, p, p != nullptr);
}
namespace MenuOverlayDx { void SpaceFrameGenerationPresent(UINT) {} }
namespace FrameLimit { void sleep(bool) {} }
namespace IdentifyGpu { struct Gpu { bool dxgiIsDxvk = false; }; Gpu getPrimaryGpu() { return {}; } }
namespace InputCommon { bool can_limit_fps() { return true; } }
static bool IsCompositionWindow(HWND) { return false; }
static HWND FindCompositionWindow() { return nullptr; }
#include "ranges/present.inl"
#include "ranges/present1.inl"

namespace Util { bool CheckForRealObject(const char*, IUnknown*, IUnknown**) { return false; } }
struct ScopedSkipParentWrapping {};
#include "ranges/bind.inl"
static HRESULT o_CreateSwapChainForHwnd(IDXGIFactory4* factory, IUnknown* device, HWND hwnd,
    const DXGI_SWAP_CHAIN_DESC1* desc, const DXGI_SWAP_CHAIN_FULLSCREEN_DESC* fullscreen,
    IDXGIOutput* output, IDXGISwapChain1** chain)
{
    return factory->CreateSwapChainForHwnd(device, hwnd, desc, fullscreen, output, chain);
}
HRESULT CreateNative(IDXGIFactory4* realFactory, IUnknown* pDevice, HWND hWnd,
                     DXGI_SWAP_CHAIN_DESC1 localDesc, IDXGISwapChain1** ppSwapChain)
{
    HRESULT result = E_FAIL;
    DXGI_SWAP_CHAIN_FULLSCREEN_DESC localFullscreenDesc{};
    const DXGI_SWAP_CHAIN_FULLSCREEN_DESC* pFullscreenDesc = nullptr;
    IDXGIOutput* pRestrictToOutput = nullptr;
#include "ranges/factory.inl"
    return result;
}
