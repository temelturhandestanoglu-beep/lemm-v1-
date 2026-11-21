#pragma once
#include "shim/pch.h"
#include "OwnedMutex.h"

using CallerGetDevice = HRESULT (WINAPI*)(IDXGIDeviceSubObject*, const GUID*, void**);
namespace DanielRuntime { void PublishFixtureModule(HMODULE, size_t); }

// Non-owning, concrete native endpoint with a transparent call observer. The
// direct TEST branch and the LocalPresent branch both increment in Forward.
struct ObservedEndpoint {
    IDXGISwapChain3* real = nullptr;
    unsigned calls = 0, localCalls = 0, lastFlags = 0, lastBuffer = 0, postBuffer = 0;
    bool lastPresent1 = false;
    HRESULT lastResult = E_FAIL;
    long long lastNativeUs = 0;
    operator IDXGISwapChain3*() const { return real; }
    ObservedEndpoint* operator->() { return this; }
    HRESULT Present(UINT sync, UINT flags);
    HRESULT Present1(UINT sync, UINT flags, const DXGI_PRESENT_PARAMETERS* parameters);
    HRESULT Forward(UINT sync, UINT flags, const DXGI_PRESENT_PARAMETERS*, bool present1);
};
struct WrappedIDXGISwapChain4 {
    ObservedEndpoint& _real;
    ObservedEndpoint& _real1;
    IUnknown* _device;
    HWND _handle;
    bool _composition = false, _uwp = false;
    OwnedMutex _localMutex;
    HRESULT PresentImpl(UINT, UINT);
    HRESULT Present1Impl(UINT, UINT, const DXGI_PRESENT_PARAMETERS*);
};
HRESULT CreateNative(IDXGIFactory4*, IUnknown*, HWND, DXGI_SWAP_CHAIN_DESC1, IDXGISwapChain1**);
