// Windows-only fault integration fixture. Each child has its own device and independent watchdog.
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>
#include <string>
#include "../../OptiScaler/framegen/lifecycle/FrameBundle.h"

using Microsoft::WRL::ComPtr;
using namespace FrameLifecycle;
using Clock = std::chrono::steady_clock;

static void check(bool ok, const char* label)
{
    if (!ok) throw std::runtime_error(label);
}
static void hr(HRESULT value, const char* label)
{
    if (FAILED(value)) {
        std::fprintf(stderr, "%s HRESULT=0x%08lx\n", label, static_cast<unsigned long>(value));
        throw std::runtime_error(label);
    }
}
static void drain(ID3D12Fence* fence, UINT64 value)
{
    auto event = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    check(event != nullptr, "CreateEvent");
    hr(fence->SetEventOnCompletion(value, event), "SetEventOnCompletion");
    auto status = WaitForSingleObject(event, 4000);
    CloseHandle(event);
    check(status == WAIT_OBJECT_0 && fence->GetCompletedValue() != UINT64_MAX, "fence completion");
}
static std::uintptr_t ptr(const void* p) { return reinterpret_cast<std::uintptr_t>(p); }

int main(int argc, char** argv)
{
    if (argc != 3) return 64;
    const std::string backend = argv[1], scenario = argv[2];
    const int delay = std::atoi(argv[2]);
    if ((backend != "warp" && backend != "physical") ||
        (scenario != "resize" && delay != 50 && delay != 100 && delay != 250 && delay != 1000)) return 64;
    try {
        ComPtr<ID3D12DeviceRemovedExtendedDataSettings> dred;
        hr(D3D12GetDebugInterface(IID_PPV_ARGS(&dred)), "pre-device DRED");
        dred->SetAutoBreadcrumbsEnablement(D3D12_DRED_ENABLEMENT_FORCED_ON);
        dred->SetPageFaultEnablement(D3D12_DRED_ENABLEMENT_FORCED_ON);
        ComPtr<IDXGIFactory4> factory;
        hr(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)), "CreateDXGIFactory2");
        ComPtr<IDXGIAdapter1> adapter;
        DXGI_ADAPTER_DESC1 adapterDesc{};
        if (backend == "warp") hr(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)), "EnumWarpAdapter");
        else {
            for (UINT i = 0;; ++i) {
                HRESULT ret = factory->EnumAdapters1(i, adapter.ReleaseAndGetAddressOf());
                if (ret == DXGI_ERROR_NOT_FOUND) break;
                hr(ret, "EnumAdapters1");
                hr(adapter->GetDesc1(&adapterDesc), "GetDesc1");
                if (!(adapterDesc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) &&
                    std::wstring(adapterDesc.Description).find(L"9070 XT") != std::wstring::npos &&
                    adapterDesc.VendorId == 0x1002) break;
                adapter.Reset();
            }
        }
        check(adapter.Get() != nullptr, "required adapter unavailable");
        hr(adapter->GetDesc1(&adapterDesc), "GetDesc1");
        check(bool(adapterDesc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) == (backend=="warp"), "adapter classification");
        char name[512]{};
        WideCharToMultiByte(CP_UTF8, 0, adapterDesc.Description, -1, name, sizeof(name), nullptr, nullptr);
        std::printf("adapter=%s backend=%s vendor=%04x device=%04x luid=%08lx:%08lx DRED=pre-device\n",
                    name, backend.c_str(), adapterDesc.VendorId, adapterDesc.DeviceId,
                    static_cast<unsigned long>(adapterDesc.AdapterLuid.HighPart),adapterDesc.AdapterLuid.LowPart);
        std::fflush(stdout);
        ComPtr<ID3D12Device> device;
        hr(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "D3D12CreateDevice");
        ComPtr<ID3D12CommandQueue> producer, consumer;
        D3D12_COMMAND_QUEUE_DESC qdesc{};
        hr(device->CreateCommandQueue(&qdesc, IID_PPV_ARGS(&producer)), "producer queue");
        hr(device->CreateCommandQueue(&qdesc, IID_PPV_ARGS(&consumer)), "consumer queue");
        ComPtr<ID3D12Fence> gate, done, presented;
        hr(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&gate)), "gate fence");
        hr(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&done)), "producer fence");
        hr(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&presented)), "consumer fence");
        HWND window = CreateWindowExW(0,L"STATIC",L"Lemmylevni stability fixture",WS_OVERLAPPEDWINDOW,
                    100, 100, 220, 160, nullptr,nullptr,GetModuleHandleW(nullptr),nullptr);
        check(window != nullptr, "CreateWindow");
        ShowWindow(window,SW_SHOWNOACTIVATE);
        DXGI_SWAP_CHAIN_DESC1 desc{};
        desc.Width=160;desc.Height=96;desc.Format=DXGI_FORMAT_R8G8B8A8_UNORM;desc.SampleDesc.Count=1;
        desc.BufferUsage=DXGI_USAGE_RENDER_TARGET_OUTPUT;desc.BufferCount=2;desc.SwapEffect=DXGI_SWAP_EFFECT_FLIP_DISCARD;
        ComPtr<IDXGISwapChain1> chain;
        hr(factory->CreateSwapChainForHwnd(consumer.Get(),window,&desc,nullptr,nullptr,&chain),"CreateSwapChainForHwnd");
        OwnerRegistry<1> owners;
        const auto owner=owners.Claim(ptr(chain.Get()),ptr(consumer.Get()),1);
        check(owner.has_value(),"owner claim");
        UINT64 nextPresentFence=2;
        double lastPresentMs=0;
        auto present=[&] {
            ComPtr<IDXGISwapChain3> current;
            hr(chain.As(&current),"current chain");
            ComPtr<ID3D12Resource> image;
            hr(chain->GetBuffer(current->GetCurrentBackBufferIndex(),IID_PPV_ARGS(&image)),"current backbuffer");
            ComPtr<ID3D12CommandAllocator> frameAllocator;
            ComPtr<ID3D12GraphicsCommandList> frameList;
            hr(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&frameAllocator)),"frame allocator");
            hr(device->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,frameAllocator.Get(),nullptr,IID_PPV_ARGS(&frameList)),"frame list");
            D3D12_DESCRIPTOR_HEAP_DESC heapDesc{};heapDesc.Type=D3D12_DESCRIPTOR_HEAP_TYPE_RTV;heapDesc.NumDescriptors=1;
            ComPtr<ID3D12DescriptorHeap> frameViews;
            hr(device->CreateDescriptorHeap(&heapDesc,IID_PPV_ARGS(&frameViews)),"frame descriptor");
            auto view=frameViews->GetCPUDescriptorHandleForHeapStart();device->CreateRenderTargetView(image.Get(),nullptr,view);
            D3D12_RESOURCE_BARRIER barrier{};barrier.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
            barrier.Transition={image.Get(),D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,D3D12_RESOURCE_STATE_PRESENT,D3D12_RESOURCE_STATE_RENDER_TARGET};
            frameList->ResourceBarrier(1,&barrier);
            const float color[]={nextPresentFence%2 ? 0.2f : 0.6f,0.3f,0.4f,1};
            frameList->ClearRenderTargetView(view,color,0,nullptr);
            std::swap(barrier.Transition.StateBefore,barrier.Transition.StateAfter);frameList->ResourceBarrier(1,&barrier);
            hr(frameList->Close(),"frame close");
            ID3D12CommandList* submitted[]={frameList.Get()};
            consumer->ExecuteCommandLists(1,submitted);
            check(owners.EnterPresent(ptr(chain.Get()),ptr(consumer.Get())),"owner enter");
            auto presentStart=Clock::now();
            hr(chain->Present(0,0),"real Present");
            lastPresentMs=std::chrono::duration<double,std::milli>(Clock::now()-presentStart).count();
            owners.LeavePresent(ptr(chain.Get()),ptr(consumer.Get()));
            hr(consumer->Signal(presented.Get(),nextPresentFence),"frame completion");
            drain(presented.Get(),nextPresentFence++);
        };
        if (scenario=="resize") {
            ComPtr<ID3D12Resource> held;
            hr(chain->GetBuffer(0,IID_PPV_ARGS(&held)),"GetBuffer");
            // This documented DXGI error is defined. No pending GPU work or invalid command list.
            HRESULT retained=chain->ResizeBuffers(0,192,120,DXGI_FORMAT_UNKNOWN,0);
            check(retained==DXGI_ERROR_INVALID_CALL,"F11 retained reference should reject ResizeBuffers");
            check(owners.Snapshot(ptr(chain.Get()))->generation==owner->generation,"generation published on failure");
            held.Reset();
            hr(chain->ResizeBuffers(0,192,120,DXGI_FORMAT_UNKNOWN,0),"ResizeBuffers after release");
            check(owners.Renew(ptr(chain.Get()),ptr(consumer.Get())),"F04 renew");
            present();
            std::printf("PASS F11 retained=0x%08lx recovered=1 presents=1\n",static_cast<unsigned long>(retained));
        } else {
            ComPtr<ID3D12CommandAllocator> alloc;
            ComPtr<ID3D12GraphicsCommandList> list;
            hr(device->CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT,IID_PPV_ARGS(&alloc)),"allocator");
            hr(device->CreateCommandList(0,D3D12_COMMAND_LIST_TYPE_DIRECT,alloc.Get(),nullptr,IID_PPV_ARGS(&list)),"list");
            D3D12_HEAP_PROPERTIES heap{};heap.Type=D3D12_HEAP_TYPE_DEFAULT;heap.CreationNodeMask=heap.VisibleNodeMask=1;
            D3D12_RESOURCE_DESC tex{};tex.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;tex.Width=64;tex.Height=64;
            tex.DepthOrArraySize=tex.MipLevels=tex.SampleDesc.Count=1;tex.Format=desc.Format;tex.Flags=D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;
            ComPtr<ID3D12Resource> target;
            hr(device->CreateCommittedResource(&heap,D3D12_HEAP_FLAG_NONE,&tex,D3D12_RESOURCE_STATE_RENDER_TARGET,
                                               nullptr,IID_PPV_ARGS(&target)),"real target");
            D3D12_DESCRIPTOR_HEAP_DESC hd{};hd.Type=D3D12_DESCRIPTOR_HEAP_TYPE_RTV;hd.NumDescriptors=1;
            ComPtr<ID3D12DescriptorHeap> views;
            hr(device->CreateDescriptorHeap(&hd,IID_PPV_ARGS(&views)),"descriptor heap");
            auto rtv=views->GetCPUDescriptorHandleForHeapStart();
            device->CreateRenderTargetView(target.Get(),nullptr,rtv);
            constexpr float clear[]={0.25f,0.5f,0.75f,1};
            list->ClearRenderTargetView(rtv,clear,0,nullptr);
            hr(list->Close(),"Close");
            // CPU-only gate, independent of consumer. Every submitted list/allocator/view stays alive.
            hr(producer->Wait(gate.Get(),1),"queue gate");
            ID3D12CommandList* lists[]={list.Get()};
            producer->ExecuteCommandLists(1,lists);
            hr(producer->Signal(done.Get(),1),"post-submit signal");
            const FrameIdentity frame{owner->session,41,41,owner->generation,0};
            ResourceReceipt r{};r.identity=frame;r.resource=ptr(target.Get());r.producerQueue=ptr(producer.Get());
            r.completionFence=ptr(done.Get());r.completionValue=1;r.resourceGeneration=r.descriptorGeneration=1;
            r.stateKnown=r.submitted=true;r.trackedState=r.expectedState=D3D12_RESOURCE_STATE_RENDER_TARGET;
            UseContext use{ptr(consumer.Get()),done->GetCompletedValue(),1,1,true};
            auto start=Clock::now();
            check(Validate(frame,r,use)==Rejection::ProducerPending,"F05 pending");
            auto stale=r;--stale.descriptorGeneration;
            check(Validate(frame,stale,use)==Rejection::DescriptorStale,"F06 descriptor stale");
            RetirementQueue<1> reuse;
            unsigned resets=0;
            check(reuse.Add(ptr(done.Get()),1,[&]{hr(alloc->Reset(),"safe Reset");++resets;}),"retirement enqueue");
            auto poll=[&]{reuse.Poll([](std::uintptr_t f){return reinterpret_cast<ID3D12Fence*>(f)->GetCompletedValue();});};
            poll();
            check(resets==0 && reuse.Pending()==1,"F12 early reset not rejected");
            auto admissionMs=std::chrono::duration<double,std::milli>(Clock::now()-start).count();
            present(); // independent chain forwards a real frame while producer is still held
            const double fallbackPresentMs=lastPresentMs;
            check(done->GetCompletedValue()==0,"gate unexpectedly opened");
            Sleep(delay);
            const double heldMs=std::chrono::duration<double,std::milli>(Clock::now()-start).count();
            hr(gate->Signal(1),"CPU release gate");
            drain(done.Get(),1);poll();
            use.completedValue=done->GetCompletedValue();
            check(resets==1 && Validate(frame,r,use)==Rejection::None,"producer recovery");
            // A fresh frame re-records a real clear on the independent consumer queue after safe reset.
            hr(list->Reset(alloc.Get(),nullptr),"reopen list");
            list->ClearRenderTargetView(rtv,clear,0,nullptr);hr(list->Close(),"close next");
            consumer->ExecuteCommandLists(1,lists);
            hr(consumer->Signal(presented.Get(),nextPresentFence),"consumer signal");
            drain(presented.Get(),nextPresentFence++);
            present();
            check(admissionMs<100 && fallbackPresentMs<100,"admission or fallback Present exceeded 100ms");
            std::printf("PASS F05 F06 F12 requestedDelayMs=%d heldMs=%.3f admissionMs=%.3f fallbackPresentMs=%.3f resets=1 presents=2\n",
                        delay,heldMs,admissionMs,fallbackPresentMs);
        }
        hr(consumer->Signal(presented.Get(),nextPresentFence),"final signal");drain(presented.Get(),nextPresentFence++);
        hr(device->GetDeviceRemovedReason(),"device status");
        chain.Reset();DestroyWindow(window);
        return 0;
    } catch (const std::exception& e) { std::fprintf(stderr,"FAIL %s\n",e.what()); return 1; }
}
