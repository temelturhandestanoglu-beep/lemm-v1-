// Does the pinned, unmodified XeFG runtime accept D3D12 WARP? No hooks or hardware overrides.
#include <windows.h>
#include <wrl/client.h>
#include <xefg_swapchain_d3d12.h>
#include <cstdio>
#include <cstdlib>
#include <xell_d3d12.h>
#include <xefg_swapchain_debug.h>

static void logMessage(const char* message, xefg_swapchain_logging_level_t, void*)
{
    std::printf("XeFG SDK: %s\n", message);
}

using Microsoft::WRL::ComPtr;
#include "PresentObserver.h"

#ifdef HUD_LIVE_213
#include <algorithm>
#include <cstdint>
#define LOG_ERROR(msg, arg) std::fprintf(stderr, "%s\n", arg)
#include "hudlayer.inc"
#undef LOG_ERROR
#endif

// A synthetic rectangle moves 20 px/frame. Read back from the fixture swap chain.
// A successful SDK return alone does not prove that the midpoint reached the window.
static bool replay = false;
static UINT w = 640, h = 360, frames = 9, planes = 2;
static float focal = 0;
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
    rd.Width=w; rd.Height=h; rd.DepthOrArraySize=1; rd.MipLevels=1;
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
    // Replay fixture. Colour, motion and optional D32 planes are 4 bytes per pixel and tightly packed.
    ComPtr<ID3D12Resource> staging;
    std::ifstream input;
    const UINT64 plane = UINT64(w)*h*4;
    if (replay) {
        input.open("planes.bin",std::ios::binary);
        if (!input || (w*4)%256 || plane%512) return 36;
        D3D12_HEAP_PROPERTIES upload {D3D12_HEAP_TYPE_UPLOAD};
        D3D12_RESOURCE_DESC buf {};
        buf.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;
        buf.Width=plane*planes; buf.Height=buf.DepthOrArraySize=buf.MipLevels=buf.SampleDesc.Count=1;
        buf.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        if (FAILED(d->CreateCommittedResource(&upload,D3D12_HEAP_FLAG_NONE,&buf,D3D12_RESOURCE_STATE_GENERIC_READ,
                                              nullptr,IID_PPV_ARGS(&staging)))) return 37;
    }
#ifdef HUD_LIVE_213
    LemmyHud213::Layer overlay;
    // Fresh process with no selection models the initial menu state.
    bool active = !std::ifstream("off.test").good();
    bool cycle = std::ifstream("cycle.test").good();
    if (active) LemmyHud213::session.store(1);
    if ((LemmyHud213::session.load() & 1) &&
        xefgSwapChainSetUiCompositionState(ctx, XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_ENABLED) !=
        XEFG_SWAPCHAIN_RESULT_SUCCESS) return 41;
#endif
    // ui.bin (research): one R8G8B8A8 plane per frame, colour times alpha and alpha, handed over as the UI texture.
    std::ifstream uiInput;
    ComPtr<ID3D12Resource> uiPlane, uiStaging;
    if (replay) uiInput.open("ui.bin",std::ios::binary);
    const bool withUi = replay && uiInput.good();
    if (withUi) {
        D3D12_RESOURCE_DESC ud=rd;
        ud.Format=DXGI_FORMAT_R8G8B8A8_UNORM; ud.Flags=D3D12_RESOURCE_FLAG_NONE;
        D3D12_HEAP_PROPERTIES upload {D3D12_HEAP_TYPE_UPLOAD};
        D3D12_RESOURCE_DESC buf {};
        buf.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;
        buf.Width=plane; buf.Height=buf.DepthOrArraySize=buf.MipLevels=buf.SampleDesc.Count=1;
        buf.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        if (FAILED(d->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&ud,read,nullptr,IID_PPV_ARGS(&uiPlane))) ||
            FAILED(d->CreateCommittedResource(&upload,D3D12_HEAP_FLAG_NONE,&buf,D3D12_RESOURCE_STATE_GENERIC_READ,
                                              nullptr,IID_PPV_ARGS(&uiStaging))) ||
            xefgSwapChainSetUiCompositionState(ctx, XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_ENABLED) !=
                XEFG_SWAPCHAIN_RESULT_SUCCESS) return 45;
    }
    unsigned pairs=0;
    for (UINT i=1;i<=(replay?frames:12u);++i)
    {
        MSG msg;
        while (PeekMessageW(&msg,nullptr,0,0,PM_REMOVE)) { TranslateMessage(&msg); DispatchMessageW(&msg); }
        if (!replay && i==7)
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
        if (replay) {
            void* ptr=nullptr;
            D3D12_RANGE none {0,0};
            if (FAILED(staging->Map(0,&none,&ptr))) return 38;
            input.read(static_cast<char*>(ptr),plane*planes);
            staging->Unmap(0,nullptr);
            if(!input) return 39;
            for(UINT k=0;k<planes;k++) {
                auto* dst=k?guide[k-1].Get():back.Get();
                change(dst,k?(i==1?write:read):D3D12_RESOURCE_STATE_PRESENT,D3D12_RESOURCE_STATE_COPY_DEST);
                D3D12_TEXTURE_COPY_LOCATION src {}, to {};
                src.pResource=staging.Get(); src.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
                src.PlacedFootprint={plane*k,{dst->GetDesc().Format,w,h,1,w*4}};
                to.pResource=dst; to.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
                list->CopyTextureRegion(&to,0,0,0,&src,nullptr);
                change(dst,D3D12_RESOURCE_STATE_COPY_DEST,k?read:D3D12_RESOURCE_STATE_PRESENT);
            }
            if (planes == 2) {
                if(i>1) change(guide[1].Get(),read,write);
                const float flat[4]={.5f,0,0,0};
                list->ClearRenderTargetView({rt.ptr+stride*2},flat,0,nullptr);
                change(guide[1].Get(),write,read);
            }
        } else {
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
        }
        for(int m=0;m<2;++m) {
            xefg_swapchain_d3d12_resource_data_t info {};
            info.type=m?XEFG_SWAPCHAIN_RES_DEPTH:XEFG_SWAPCHAIN_RES_MOTION_VECTOR;
            info.validity=XEFG_SWAPCHAIN_RV_ONLY_NOW;
            info.resourceSize={w,h}; info.pResource=guide[m].Get(); info.incomingState=read;
            if (xefgSwapChainD3D12TagFrameResource(ctx,list.Get(),i,&info)<0) return 14;
        }
        if (withUi) {
            void* ptr=nullptr;
            D3D12_RANGE none {0,0};
            if (FAILED(uiStaging->Map(0,&none,&ptr))) return 46;
            uiInput.read(static_cast<char*>(ptr),plane);
            uiStaging->Unmap(0,nullptr);
            if (!uiInput) return 47;
            change(uiPlane.Get(),read,D3D12_RESOURCE_STATE_COPY_DEST);
            D3D12_TEXTURE_COPY_LOCATION src {}, to {};
            src.pResource=uiStaging.Get(); src.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;
            src.PlacedFootprint={0,{DXGI_FORMAT_R8G8B8A8_UNORM,w,h,1,w*4}};
            to.pResource=uiPlane.Get(); to.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
            list->CopyTextureRegion(&to,0,0,0,&src,nullptr);
            change(uiPlane.Get(),D3D12_RESOURCE_STATE_COPY_DEST,read);
            xefg_swapchain_d3d12_resource_data_t info {};
            info.type=XEFG_SWAPCHAIN_RES_UI; info.validity=XEFG_SWAPCHAIN_RV_ONLY_NOW;
            info.resourceSize={w,h}; info.pResource=uiPlane.Get(); info.incomingState=read;
            if (xefgSwapChainD3D12TagFrameResource(ctx,list.Get(),i,&info)<0) return 48;
        }
#ifdef HUD_LIVE_213
        if (cycle && i == 4)
        {
            LemmyHud213::session.fetch_add(1);
            if (xefgSwapChainSetUiCompositionState(ctx, XEFG_SWAPCHAIN_UI_COMPOSITION_STATE_DISABLED) !=
                XEFG_SWAPCHAIN_RESULT_SUCCESS) return 44;
        }
        if (LemmyHud213::session.load() & 1)
        {
            if (i == 1 && !overlay.Init(d,back->GetDesc())) return 42;
            if (!overlay.Record(list.Get(),back.Get(),i,1,i==1,[&](auto* cmd, UINT id, auto* layer) {
                    return xefgSwapChainD3D12TagFrameResource(ctx,cmd,id,layer);
                })) return 43;
        }
#endif
        xefg_swapchain_frame_constant_data_t c {};
        for(int j=0;j<16;j+=5) c.viewMatrix[j]=c.projectionMatrix[j]=1;
        if (focal > 0)
        {
            // Match a left-handed D3D projection with near 0.1 and far 1000.
            // The final-colour bridge has no view transform for either arm.
            c.projectionMatrix[0] = 2 * focal / float(w);
            c.projectionMatrix[5] = 2 * focal / float(h);
            c.projectionMatrix[10] = 1000.f / 999.9f;
            c.projectionMatrix[11] = 1;
            c.projectionMatrix[14] = -0.1f * c.projectionMatrix[10];
            c.projectionMatrix[15] = 0;
        }
        c.motionVectorScaleX=c.motionVectorScaleY=1;
        c.frameRenderTime=std::getenv("XEFG_FRAME_MS") ? float(std::atof(std::getenv("XEFG_FRAME_MS"))) : 16.67f;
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
           WaitForSingleObject(completed,120000)!=WAIT_OBJECT_0) return 16;
        if (code>=0 && status.frameGenResult>=0 && status.framesPresented==2) ++pairs;
    }
    CloseHandle(completed);
    std::printf("XeFG pairs=%u\n",pairs);
    return 0;
}

int main(int argc,char** argv)
{
    replay = argc==2 && std::string(argv[1])=="replay";
    if (replay) { w=2560; h=1440; }
    if (argc == 6 && std::string(argv[1]) == "study")
    {
        replay = true;
        w = std::stoul(argv[2]);
        h = std::stoul(argv[3]);
        frames = std::stoul(argv[4]);
        focal = std::stof(argv[5]);
        planes = 3;
        if (!((w == 2560 && h == 1440) || (w == 3840 && h == 2160)) || frames < 2 ||
            frames > 20 || !(focal > 0)) return 40;
    }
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
    result = xefgSwapChainD3D12GetProperties(ctx, &params, w, h, DXGI_FORMAT_R8G8B8A8_UNORM, &properties);
    std::printf("XeFG D3D12GetProperties=%d\n", int(result));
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
    desc1.Width = w;
    desc1.Height = h;
    desc1.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
    desc1.SampleDesc.Count = 1;
    desc1.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
    desc1.BufferCount = 3;
    desc1.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
    ComPtr<IDXGIFactory2> observed;
    observed.Attach(new LabFactory(factory.Get()));
    result = xefgSwapChainD3D12InitFromSwapChainDesc(ctx,window,&desc1,nullptr,queue.Get(),observed.Get(),&params);
    std::printf("XeFG InitFromSwapChainDesc=%d\n", int(result));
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
