#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <cstdio>
#include "xefg_swapchain_d3d12.h"
using Microsoft::WRL::ComPtr;
int wmain(int argc,wchar_t** argv){
    if(argc!=2)return 1;
    HMODULE lib=LoadLibraryExW(argv[1],nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    if(!lib){std::printf("load_error=%lu\n",GetLastError());return 2;}
    auto create=reinterpret_cast<decltype(&xefgSwapChainD3D12CreateContext)>(GetProcAddress(lib,"xefgSwapChainD3D12CreateContext"));
    auto props=reinterpret_cast<decltype(&xefgSwapChainGetProperties)>(GetProcAddress(lib,"xefgSwapChainGetProperties"));
    auto destroy=reinterpret_cast<decltype(&xefgSwapChainDestroy)>(GetProcAddress(lib,"xefgSwapChainDestroy"));
    if(!create || !props || !destroy)return 3;
    ComPtr<IDXGIFactory4> factory;
    if(FAILED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))))return 4;
    auto probe=[&](IDXGIAdapter1* adapter){
        DXGI_ADAPTER_DESC1 desc{};adapter->GetDesc1(&desc);
        ComPtr<ID3D12Device> device;
        auto hr=D3D12CreateDevice(adapter,D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&device));
        std::printf("adapter=%ls vendor=%04x software=%d d3d12=0x%08lx\n",desc.Description,desc.VendorId,!!(desc.Flags&DXGI_ADAPTER_FLAG_SOFTWARE),hr);
        if(FAILED(hr))return;
        xefg_swapchain_handle_t ctx=nullptr;
        auto result=create(device.Get(),&ctx);
        std::printf("XeFG_CreateContext=%d\n",int(result));fflush(stdout);
        if(result==XEFG_SWAPCHAIN_RESULT_SUCCESS && ctx){
            xefg_swapchain_properties_t p{};auto query=props(ctx,&p);
            std::printf("XeFG_GetProperties=%d max_interpolations=%u\n",int(query),p.maxSupportedInterpolations);
            destroy(ctx);
        }
    };
    for(UINT i=0;;++i){
        ComPtr<IDXGIAdapter1> ad;auto result=factory->EnumAdapters1(i,&ad);
        if(result==DXGI_ERROR_NOT_FOUND)break;
        if(FAILED(result))return 5;
        DXGI_ADAPTER_DESC1 desc{};ad->GetDesc1(&desc);
        if(!(desc.Flags&DXGI_ADAPTER_FLAG_SOFTWARE))probe(ad.Get());
    }
    ComPtr<IDXGIAdapter1> warp;
    if(FAILED(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp))))return 6;
    probe(warp.Get());
    return 0;
}
