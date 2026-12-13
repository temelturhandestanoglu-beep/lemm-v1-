// Does the pinned, unmodified XeFG runtime accept D3D12 WARP? No hooks or hardware overrides.
#include <windows.h>
#include <wrl/client.h>
#include <xefg_swapchain_d3d12.h>
#include <cstdio>
#include <xell_d3d12.h>
#include <xefg_swapchain_debug.h>

static void logMessage(const char* message, xefg_swapchain_logging_level_t, void*)
{
    std::printf("XeFG SDK: %s\n", message);
}

using Microsoft::WRL::ComPtr;

// A synthetic rectangle moves 20 px/frame. Only check the lab window's middle row.
// A successful SDK return alone does not prove that the midpoint reached the window.
static int present(HWND window, ID3D12Device* d, ID3D12CommandQueue* q, IDXGISwapChain3* chain,
                   xefg_swapchain_handle_t ctx, xell_context_handle_t ll)
{
    ComPtr<ID3D12CommandAllocator> alloc;
    ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12Fence> fence;
    ComPtr<ID3D12DescriptorHeap> heap;
    D3D12_DESCRIPTOR_HEAP_DESC hd {D3D12_DESCRIPTOR_HEAP_TYPE_RTV,3};
    if (FAILED(d->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT, IID_PPV_ARGS(&alloc))) ||
        FAILED(d->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,alloc.Get(),nullptr,IID_PPV_ARGS(&list))) ||
        FAILED(list->Close()) || FAILED(d->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence))) ||
        FAILED(d->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&heap)))) return 10;
    ComPtr<ID3D12Resource> guide[2];
    D3D12_HEAP_PROPERTIES hp {D3D12_HEAP_TYPE_DEFAULT};
    D3D12_RESOURCE_DESC rd {};
    rd.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;
    rd.Width=640; rd.Height=360; rd.DepthOrArraySize=1; rd.MipLevels=1;
    rd.SampleDesc.Count=1; rd.Flags=D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;
    auto rt=heap->GetCPUDescriptorHandleForHeapStart();
    auto stride=d->GetDescriptorHandleIncrementSize(D3D12_DESCRIPTOR_HEAP_TYPE_RTV);
    for (int m=0;m<2;++m)
    {
        rd.Format=m?DXGI_FORMAT_R32_FLOAT:DXGI_FORMAT_R16G16_FLOAT;
        if (FAILED(d->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&rd,D3D12_RESOURCE_STATE_RENDER_TARGET,
                                              nullptr,IID_PPV_ARGS(&guide[m])))) return 11;
        d->CreateRenderTargetView(guide[m].Get(),nullptr,{rt.ptr+stride*(m+1)});
    }
    HANDLE completed=CreateEventW(nullptr,FALSE,FALSE,nullptr);
    if (!completed) return 12;
    std::printf("XeFG set count=%d\n",int(xefgSwapChainSetNumInterpolatedFrames(ctx,1)));
    auto mark=[&](UINT i,auto marker) { if(ll) xellAddMarkerData(ll,i,marker); };
    auto change=[&](ID3D12Resource* r,D3D12_RESOURCE_STATES before,D3D12_RESOURCE_STATES after) {
        D3D12_RESOURCE_BARRIER b {};
        b.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
        b.Transition={r,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,before,after};
        list->ResourceBarrier(1,&b);
    };
    const auto write=D3D12_RESOURCE_STATE_RENDER_TARGET, read=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
    unsigned pairs=0,midpoints=0;
    for (UINT i=1;i<=12;++i)
    {
        MSG msg;
        while (PeekMessageW(&msg,nullptr,0,0,PM_REMOVE)) { TranslateMessage(&msg); DispatchMessageW(&msg); }
        if (i==7)
            std::printf("XeFG show only generated=%d\n",int(xefgSwapChainEnableDebugFeature(ctx,
                        XEFG_SWAPCHAIN_DEBUG_FEATURE_SHOW_ONLY_INTERPOLATION,1,nullptr)));
        if (ll) xellSleep(ll,i);
        mark(i,XELL_SIMULATION_START);
        mark(i,XELL_SIMULATION_END);
        mark(i,XELL_RENDERSUBMIT_START);
        ComPtr<ID3D12Resource> back;
        if (FAILED(chain->GetBuffer(chain->GetCurrentBackBufferIndex(),IID_PPV_ARGS(&back))) ||
            FAILED(alloc->Reset()) || FAILED(list->Reset(alloc.Get(),nullptr))) return 13;
        d->CreateRenderTargetView(back.Get(),nullptr,rt);
        change(back.Get(),D3D12_RESOURCE_STATE_PRESENT,write);
        const int x=40+20*int(i);
        const D3D12_RECT box {x,70,x+128,290};
        float bg[3][4]={{.04f,.08f,.16f,1},{0,0,0,0},{.8f}};
        float fg[3][4]={{.92f,.2f,.10f,1},{-20,0,0,0},{.2f}};
        for (int m=0;m<3;++m)
        {
            if (m && i>1) change(guide[m-1].Get(),read,write);
            D3D12_CPU_DESCRIPTOR_HANDLE dst {rt.ptr+stride*m};
            list->ClearRenderTargetView(dst,bg[m],0,nullptr);
            list->ClearRenderTargetView(dst,fg[m],1,&box);
            if (m) change(guide[m-1].Get(),write,read);
        }
        change(back.Get(),write,D3D12_RESOURCE_STATE_PRESENT);
        for(int m=0;m<2;++m) {
            xefg_swapchain_d3d12_resource_data_t info {};
            info.type=m?XEFG_SWAPCHAIN_RES_DEPTH:XEFG_SWAPCHAIN_RES_MOTION_VECTOR;
            info.validity=XEFG_SWAPCHAIN_RV_ONLY_NOW;
            info.resourceSize={640,360}; info.pResource=guide[m].Get(); info.incomingState=read;
            if (xefgSwapChainD3D12TagFrameResource(ctx,list.Get(),i,&info)<0) return 14;
        }
        xefg_swapchain_frame_constant_data_t c {};
        for(int j=0;j<16;j+=5) c.viewMatrix[j]=c.projectionMatrix[j]=1;
        c.motionVectorScaleX=c.motionVectorScaleY=1;
        c.frameRenderTime=16.67f;
        c.resetHistory=i==1;
        if(xefgSwapChainTagFrameConstants(ctx,i,&c)<0 || xefgSwapChainSetPresentId(ctx,i)<0 ||
           FAILED(list->Close())) return 15;
        ID3D12CommandList* lists[]={list.Get()};
        q->ExecuteCommandLists(1,lists);
        mark(i,XELL_RENDERSUBMIT_END);
        mark(i,XELL_PRESENT_START);
        HRESULT hr=chain->Present(1,0);
        mark(i,XELL_PRESENT_END);
        xefg_swapchain_present_status_t status {};
        auto code=xefgSwapChainGetLastPresentStatus(ctx,&status);
        std::printf("XeFG i=%u hr=0x%08lx status=%d result=%d count=%u enabled=%u\n",i,
                    (unsigned long)hr,int(code),int(status.frameGenResult),status.framesPresented,status.isFrameGenEnabled);
        if(FAILED(hr) || FAILED(q->Signal(fence.Get(),i)) || FAILED(fence->SetEventOnCompletion(i,completed)) ||
           WaitForSingleObject(completed,30000)!=WAIT_OBJECT_0) return 16;
        if (code>=0 && status.frameGenResult>=0 && status.framesPresented==2) ++pairs;
        Sleep(90);
        HDC dc=GetDC(window);
        int first=-1,n=0;
        if (dc) {
            for (int col=0;col<640;++col) {
                auto pixel=GetPixel(dc,col,180);
                if (pixel!=CLR_INVALID && GetRValue(pixel)>140 && GetGValue(pixel)<110 && GetBValue(pixel)<100) {
                    if(first<0) first=col;
                    ++n;
                }
            }
            ReleaseDC(window,dc);
        }
        std::printf("Lab row x=%d width=%d expectedSource=%d expectedMid=%d\n",first,n,x,x-10);
        if(i>6 && code>=0 && status.frameGenResult>=0 && first>=x-13 && first<=x-7 && n>110 && n<146)
            ++midpoints;
    }
    CloseHandle(completed);
    std::printf("XeFG pairs=%u midpoints=%u\n",pairs,midpoints);
    return 0;
}

int main()
{
    setvbuf(stdout, nullptr, _IONBF, 0);
    ComPtr<IDXGIFactory4> factory;
    ComPtr<IDXGIAdapter1> adapter;
    ComPtr<ID3D12Device> device;
    if (FAILED(CreateDXGIFactory1(IID_PPV_ARGS(&factory))) ||
        FAILED(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter))) ||
        FAILED(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device))))
        return 2;
    DXGI_ADAPTER_DESC1 desc {};
    if (FAILED(adapter->GetDesc1(&desc)) || !(desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE))
        return 3;
    xefg_swapchain_version_t version {};
    if (xefgSwapChainGetVersion(&version) != XEFG_SWAPCHAIN_RESULT_SUCCESS)
        return 4;
    std::printf("WARP adapter=%04x:%04x XeFG version=%u.%u.%u\n", desc.VendorId, desc.DeviceId,
                unsigned(version.major), unsigned(version.minor), unsigned(version.patch));
    std::fflush(stdout);
    xefg_swapchain_handle_t ctx = nullptr;
    const auto create = xefgSwapChainD3D12CreateContext(device.Get(), &ctx);
    std::printf("XeFG CreateContext=%d handle=%d\n", int(create), ctx != nullptr);
    if (create == XEFG_SWAPCHAIN_RESULT_ERROR_UNSUPPORTED_DEVICE ||
        create == XEFG_SWAPCHAIN_RESULT_ERROR_UNSUPPORTED_DRIVER)
    {
        std::puts("XeFG rejected WARP before any swap chain or interpolation");
        return 0;
    }
    if (create < 0 || !ctx)
        return 5;
    xefgSwapChainSetLoggingCallback(ctx, XEFG_SWAPCHAIN_LOGGING_LEVEL_DEBUG, logMessage, nullptr);
    xell_context_handle_t latency = nullptr;
    auto latencyResult = xellD3D12CreateContext(device.Get(), &latency);
    std::printf("XeLL CreateContext=%d handle=%d\n", int(latencyResult), latency != nullptr);
    if (latency)
        std::printf("XeFG attach XeLL=%d\n", int(xefgSwapChainSetLatencyReduction(ctx, latency)));
    xefg_swapchain_properties_t properties {};
    auto result = xefgSwapChainGetProperties(ctx, &properties);
    std::printf("XeFG GetProperties=%d maxInterpolated=%u\n", int(result), properties.maxSupportedInterpolations);
    xefg_swapchain_d3d12_init_params_t params {};
    params.maxInterpolatedFrames = 1;
    params.initFlags = XEFG_SWAPCHAIN_INIT_FLAG_HIGH_RES_MV;
    result = xefgSwapChainD3D12GetProperties(ctx, &params, 2560, 1440, DXGI_FORMAT_R8G8B8A8_UNORM, &properties);
    std::printf("XeFG D3D12GetProperties 1440p=%d\n", int(result));
    std::fflush(stdout);
    result = xefgSwapChainD3D12BuildPipelines(ctx, nullptr, 1, params.initFlags);
    std::printf("XeFG BuildPipelines=%d\n", int(result));
    ComPtr<ID3D12CommandQueue> queue;
    D3D12_COMMAND_QUEUE_DESC queueDesc {};
    if (FAILED(device->CreateCommandQueue(&queueDesc, IID_PPV_ARGS(&queue))))
        return 7;
    HWND window = CreateWindowExW(0, L"STATIC", L"XeFG lab", WS_POPUP | WS_VISIBLE, 0, 0, 640, 360,
                                  nullptr, nullptr, GetModuleHandleW(nullptr), nullptr);
    if (!window)
        return 8;
    DXGI_SWAP_CHAIN_DESC1 desc1 {};
    desc1.Width = 640;
    desc1.Height = 360;
    desc1.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    desc1.SampleDesc.Count = 1;
    desc1.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    desc1.BufferCount = 3;
    desc1.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
    ComPtr<IDXGISwapChain1> raw;
    auto hr = factory->CreateSwapChainForHwnd(queue.Get(), window, &desc1, nullptr, nullptr, &raw);
    std::printf("DXGI raw swapchain=0x%08lx\n", (unsigned long) hr);
    if (FAILED(hr))
        return 9;
    // Ownership passes to XeFG as in the pinned SDK sample.
    params.pApplicationSwapChain = raw.Detach();
    result = xefgSwapChainD3D12InitFromSwapChain(ctx, queue.Get(), &params);
    std::printf("XeFG InitFromSwapChain=%d\n", int(result));
    int outcome = 17;
    if (result >= 0)
    {
        ComPtr<IDXGISwapChain3> proxy;
        result = xefgSwapChainD3D12GetSwapChainPtr(ctx, IID_PPV_ARGS(&proxy));
        std::printf("XeFG proxy=%d handle=%d\n", int(result), proxy != nullptr);
        if (proxy)
        {
            if (latency) {
                xell_sleep_params_t sleep {};
                sleep.bLowLatencyMode=1;
                std::printf("XeLL mode=%d\n",int(xellSetSleepMode(latency,&sleep)));
            }
            auto enabled = xefgSwapChainSetEnabled(ctx, 1);
            std::printf("XeFG enabled=%d\n", int(enabled));
            if (enabled >= 0)
                outcome = present(window, device.Get(), queue.Get(), proxy.Get(), ctx, latency);
        }
    }
    const auto destroyed = xefgSwapChainDestroy(ctx);
    if (latency)
        xellDestroyContext(latency);
    DestroyWindow(window);
    return destroyed < 0 ? 6 : outcome;
}
