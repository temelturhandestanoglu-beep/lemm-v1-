// Product DanielNrBackend and the product DLL are linked unchanged. The public
// host callback is a synthetic source substitution; no vendor host/model is loaded.
#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <array>
#include <vector>
#include <filesystem>
#include <string>
#include <stdexcept>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <dlssnr/backend/DanielNrBackend.h>
#include <framegen/nvngx/DanielRuntime.h>
#include <framegen/nvngx/DanielRuntimeGpu.h>
#include <dlssnr/amd/DepthSubmission.h>
#define FFX_API_ENTRY
#include <dlssnr/transport/DanielNrFfxApi.h>
#include <dlssnr/transport/sdk/upscalers/include/ffx_upscale.h>
#include <dlssnr/transport/sdk/api/include/dx12/ffx_api_dx12.h>

using Microsoft::WRL::ComPtr;
using DlssNr::Backend::DanielNrBackend;
constexpr unsigned W=32,H=24;
void Require(bool pass, const char* message) { if(!pass) throw std::runtime_error(message); }
void Check(HRESULT result,const char* op) { if(FAILED(result)) throw std::runtime_error(op); }
void Barrier(ID3D12GraphicsCommandList* l,ID3D12Resource* r,D3D12_RESOURCE_STATES a,D3D12_RESOURCE_STATES b) {
    if(a==b)return;D3D12_RESOURCE_BARRIER v{};v.Type=D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    v.Transition={r,D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,a,b};l->ResourceBarrier(1,&v);
}
std::vector<unsigned char> Pattern(unsigned seed) {
    // Literal finite half-float words, no shader/float conversion in the oracle.
    constexpr unsigned short v[]={0x0000,0x3400,0x3800,0x3a00,0x3c00,0x3bff};
    std::vector<unsigned char> out(W*H*8);
    for(unsigned y=0;y<H;++y)for(unsigned x=0;x<W;++x)for(unsigned c=0;c<4;++c) {
        const auto half=v[(x+3*y+2*c+seed)%6];const auto i=((y*W+x)*4+c)*2;
        out[i]=static_cast<unsigned char>(half);out[i+1]=static_cast<unsigned char>(half>>8);
    }return out;
}
struct Gpu {
    ComPtr<IDXGIFactory4> factory;ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;ComPtr<ID3D12CommandAllocator> allocator;
    ComPtr<ID3D12GraphicsCommandList> list;ComPtr<ID3D12Fence> fence;
    HANDLE event=nullptr;UINT64 serial=0;
    ~Gpu() { if(event) CloseHandle(event); }
    void Init() {
        Check(CreateDXGIFactory2(0,IID_PPV_ARGS(&factory)),"CreateDXGIFactory2");
        ComPtr<IDXGIAdapter> warp;Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&warp)),"EnumWarpAdapter");
        Check(D3D12CreateDevice(warp.Get(),D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&device)),"D3D12CreateDevice(WARP)");
        D3D12_COMMAND_QUEUE_DESC q{};q.Type=D3D12_COMMAND_LIST_TYPE_DIRECT;
        Check(device->CreateCommandQueue(&q,IID_PPV_ARGS(&queue)),"CreateCommandQueue");
        Check(device->CreateCommandAllocator(q.Type,IID_PPV_ARGS(&allocator)),"CreateCommandAllocator");
        Check(device->CreateCommandList(0,q.Type,allocator.Get(),nullptr,IID_PPV_ARGS(&list)),"CreateCommandList");
        Check(list->Close(),"initial close");Check(device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&fence)),"CreateFence");
        event=CreateEventW(nullptr,FALSE,FALSE,nullptr);Require(event!=nullptr,"CreateEvent");
    }
    void Begin() {Check(allocator->Reset(),"allocator reset");Check(list->Reset(allocator.Get(),nullptr),"list reset");}
    void Submit(DlssNr::Backend::DanielNrBackend* backend = nullptr) {
        Check(list->Close(),"list close");ID3D12CommandList* ls[]={list.Get()};Require(DanielRuntime::Gpu::ExecuteOwned(queue.Get(),1,ls),"owned submit failed");
        if (backend) backend->Submitted(queue.Get(), 1, ls);
        Check(queue->Signal(fence.Get(),++serial),"queue signal");Check(fence->SetEventOnCompletion(serial,event),"fence event");
        Require(WaitForSingleObject(event,10000)==WAIT_OBJECT_0,"fence timeout");
        Require(fence->GetCompletedValue()!=UINT64_MAX&&fence->GetCompletedValue()>=serial,"fence not completed");
    }
    ComPtr<ID3D12Resource> Buffer(UINT64 bytes,D3D12_HEAP_TYPE heap,D3D12_RESOURCE_STATES state) {
        D3D12_HEAP_PROPERTIES p{};p.Type=heap;
        D3D12_RESOURCE_DESC d{};d.Dimension=D3D12_RESOURCE_DIMENSION_BUFFER;d.Width=bytes;d.Height=1;d.DepthOrArraySize=1;d.MipLevels=1;
        d.SampleDesc.Count=1;d.Layout=D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        ComPtr<ID3D12Resource> r;Check(device->CreateCommittedResource(&p,D3D12_HEAP_FLAG_NONE,&d,state,nullptr,IID_PPV_ARGS(&r)),"buffer create");return r;
    }
    ComPtr<ID3D12Resource> Texture(unsigned w,unsigned h,DXGI_FORMAT fmt,unsigned pixelBytes,const std::vector<unsigned char>& data,D3D12_RESOURCE_STATES state) {
        Require(data.size()==static_cast<size_t>(w)*h*pixelBytes,"texture fixture size");
        D3D12_HEAP_PROPERTIES p{};p.Type=D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC d{};d.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE2D;d.Width=w;d.Height=h;d.DepthOrArraySize=1;d.MipLevels=1;
        d.Format=fmt;d.SampleDesc.Count=1;d.Flags=D3D12_RESOURCE_FLAG_NONE;
        ComPtr<ID3D12Resource> r;Check(device->CreateCommittedResource(&p,D3D12_HEAP_FLAG_NONE,&d,D3D12_RESOURCE_STATE_COPY_DEST,nullptr,IID_PPV_ARGS(&r)),"texture create");
        D3D12_PLACED_SUBRESOURCE_FOOTPRINT footprint{};UINT rows=0;UINT64 rowBytes=0,total=0;
        device->GetCopyableFootprints(&d,0,1,0,&footprint,&rows,&rowBytes,&total);
        auto upload=Buffer(total,D3D12_HEAP_TYPE_UPLOAD,D3D12_RESOURCE_STATE_GENERIC_READ);
        unsigned char* map=nullptr;D3D12_RANGE empty{};Check(upload->Map(0,&empty,reinterpret_cast<void**>(&map)),"upload map");
        for(unsigned y=0;y<h;++y)std::memcpy(map+footprint.Offset+y*footprint.Footprint.RowPitch,data.data()+size_t(y)*w*pixelBytes,size_t(w)*pixelBytes);
        upload->Unmap(0,nullptr);Begin();
        D3D12_TEXTURE_COPY_LOCATION from{},to{};from.pResource=upload.Get();from.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;from.PlacedFootprint=footprint;
        to.pResource=r.Get();to.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;list->CopyTextureRegion(&to,0,0,0,&from,nullptr);
        Barrier(list.Get(),r.Get(),D3D12_RESOURCE_STATE_COPY_DEST,state);Submit();return r;
    }
    void VerifyOutput(DlssNr::Backend::DanielNrBackend& backend,ID3D12Resource* target,const std::vector<unsigned char>& expected,const char* name) {
        const auto d=target->GetDesc();D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp{};UINT rows=0;UINT64 rowBytes=0,total=0;
        device->GetCopyableFootprints(&d,0,1,0,&fp,&rows,&rowBytes,&total);
        auto read=Buffer(total,D3D12_HEAP_TYPE_READBACK,D3D12_RESOURCE_STATE_COPY_DEST);
        Barrier(list.Get(),target,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION from{},to{};from.pResource=target;from.Type=D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        to.pResource=read.Get();to.Type=D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT;to.PlacedFootprint=fp;
        list->CopyTextureRegion(&to,0,0,0,&from,nullptr);
        Barrier(list.Get(),target,D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE);Submit(&backend);
        unsigned char* p=nullptr;D3D12_RANGE range{0,static_cast<SIZE_T>(total)};Check(read->Map(0,&range,reinterpret_cast<void**>(&p)),"readback map");
        bool equal=true;for(unsigned y=0;y<H;++y)if(std::memcmp(p+fp.Offset+y*fp.Footprint.RowPitch,expected.data()+size_t(y)*W*8,W*8))equal=false;
        D3D12_RANGE none{};read->Unmap(0,&none);
        std::printf("LEMMY_COPY_PROBE {\"event\":\"gpu_copy\",\"case\":\"%s\",\"byte_equal\":%s,\"fence_complete\":true,\"fence\":%llu}\n",name,equal?"true":"false",serial);
        Require(equal,"GPU output differs from exact source bytes");
    }
};

namespace Fixture
{
enum class Mode { Original, Substitute, Convert, Partial, Stale, Foreign };
Mode mode = Mode::Original;
HMODULE carrier = nullptr;
ID3D12Resource* alternate = nullptr;
unsigned dispatches = 0;
float fastStrength=1.f;
unsigned requestGeneration=1;
bool switchDuringDispatch=false;
PfnFfxDispatch originalDispatch;
LemmyFfxCopyObserveFn originalObserve;
ffxReturnCode_t Dispatch(ffxContext* ctx, const ffxDispatchDescHeader* desc)
{
    ++dispatches;
    if (switchDuringDispatch) {
        // The real INI publication interleaving is exercised by fast_request_aba.
        // Simulate its two transitions at the actual backend dispatch boundary.
        requestGeneration+=2;
        switchDuringDispatch=false;
    }
    auto d = *reinterpret_cast<const ffxDispatchDescUpscale*>(desc);
    Require(d.renderSize.width == W && d.upscaleSize.width == W && d.renderSize.height == H &&
            d.upscaleSize.height == H && !d.enableSharpening && !d.sharpness, "carrier scaled or sharpened");
    if (mode == Mode::Convert)
    {
        auto* cmd = static_cast<ID3D12GraphicsCommandList*>(d.commandList);
        auto* prepared = static_cast<ID3D12Resource*>(d.color.resource);
        Require(prepared->GetDesc().Format == DXGI_FORMAT_R16G16B16A16_FLOAT, "format not normalized");
        constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        Barrier(cmd, prepared, read, D3D12_RESOURCE_STATE_COPY_SOURCE);
        Barrier(cmd, alternate, read, D3D12_RESOURCE_STATE_COPY_DEST);
        cmd->CopyResource(alternate, prepared);
        Barrier(cmd, alternate, D3D12_RESOURCE_STATE_COPY_DEST, read);
        Barrier(cmd, prepared, D3D12_RESOURCE_STATE_COPY_SOURCE, read);
    }
    if(mode != Mode::Original) d.color = ffxApiGetResourceDX12(alternate);
    const auto result = originalDispatch(ctx, &d.header);
    return mode == Mode::Partial ? static_cast<ffxReturnCode_t>(FFX_API_RETURN_ERROR) : result;
}
std::uint32_t Observe(ffxContext* ctx, LemmyFfxCopyObservation* out)
{
    const auto result = originalObserve(ctx, out);
    if (mode == Mode::Stale && out->copyRecorded) --out->frameCookie;
    if (mode == Mode::Foreign && out->copyRecorded)
        out->dispatchCaller = reinterpret_cast<std::uintptr_t>(GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "Sleep"));
    return result;
}
} // namespace Fixture
namespace DlssNr::AmdBridge
{
// Test harness calls the actual PhysicalExecute boundary explicitly. No Detour is
// installed and there is no application code or vendor library in this process.
bool EnsureSubmissionHook(ID3D12CommandQueue* q, bool)
{
    Dx12SceneDepth::amdQueueHook.Bind((*reinterpret_cast<void***>(q))[10], Dx12SceneDepth::VirtualExecute, true);
    return true;
}
}
namespace DanielRuntime
{
std::recursive_mutex& ApiMutex() { static std::recursive_mutex mutex; return mutex; }
void SetNrRetirementObserver(void (*)()) {}
void NrContextCreated() {}
void NrContextDestroyed() {}
bool NrReady() { return true; }
bool FgReady() { return true; }
bool IsHostCaller(const void* address)
{
    HMODULE module = nullptr;
    return GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                             reinterpret_cast<LPCWSTR>(address), &module) && module == GetModuleHandleW(nullptr);
}
Shared::FastRequest CommittedNrFastRequest() { return {Fixture::fastStrength,Fixture::requestGeneration}; }
bool NrSettingsRestartNeeded() { return false; }
bool NrCarrierHooksReady() { return true; }
std::string NrStatus() { return "fixture"; }
FARPROC GetNrCarrierExport(const char* name)
{
    if(std::strcmp(name, "ffxDispatch") == 0) return reinterpret_cast<FARPROC>(Fixture::Dispatch);
    if(std::strcmp(name, "LemmylevniFfxCopyObserve") == 0) return reinterpret_cast<FARPROC>(Fixture::Observe);
    return GetProcAddress(Fixture::carrier, name);
}
}

int wmain(int argc, wchar_t** argv)
{
    try
    {
        using namespace Fixture;
        Require(argc == 2, "expected exact carrier DLL path");
        carrier = LoadLibraryExW(std::filesystem::absolute(argv[1]).c_str(), nullptr,
                                 LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
        Require(carrier != nullptr, "load built carrier");
        originalDispatch = reinterpret_cast<PfnFfxDispatch>(GetProcAddress(carrier, "ffxDispatch"));
        originalObserve = reinterpret_cast<LemmyFfxCopyObserveFn>(GetProcAddress(carrier, "LemmylevniFfxCopyObserve"));
        Require(originalDispatch && originalObserve, "carrier exports");
        Gpu gpu; gpu.Init();
        constexpr auto read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        auto half = gpu.Texture(W,H,DXGI_FORMAT_R16G16B16A16_FLOAT,8,Pattern(0),read);
        auto alt = gpu.Texture(W,H,DXGI_FORMAT_R16G16B16A16_FLOAT,8,Pattern(1),read);
        alternate = alt.Get();
        std::vector<unsigned char> packed(W*H*4), expected(W*H*8);
        // Literal {0, 1} channel values probe conversion, including BGRA ordering and alpha.
        for(unsigned j=0;j<W*H;++j)
            for(unsigned c=0;c<4;++c)
            {
                const bool set = ((j+c*3)%7) < 3;
                packed[j*4+(c==0?2:c==2?0:c)] = set ? 255 : 0;
                expected[j*8+c*2] = 0; expected[j*8+c*2+1] = set ? 0x3c : 0;
            }
        auto bgra=gpu.Texture(W,H,DXGI_FORMAT_B8G8R8A8_UNORM,4,packed,read);
        DanielNrBackend backend(gpu.device.Get(), gpu.queue.Get(), {});
        AmdPreSr::Frame f; f.colour=half.Get(); f.width=W; f.height=H;
        f.identity={FrameLifecycle::NewSession(),1,0,1,0};f.nrEpoch=1;
        AmdPreSr::Settings settings;
        const auto cold=backend.PrepareAsync(f,f.nrEpoch);
        Require(cold==DlssNr::Backend::Live::Preparation::Deferred,"cold native workspace reported immediate completion");
        const auto deadline=GetTickCount64()+10000;
        while(backend.PrepareAsync(f,f.nrEpoch)==DlssNr::Backend::Live::Preparation::Deferred && GetTickCount64()<deadline)Sleep(1);
        Require(backend.PrepareAsync(f,f.nrEpoch)==DlssNr::Backend::Live::Preparation::Ready,"cold workspace did not finish");
        Require(backend.Prepare(f)==DlssNr::Backend::Live::Preparation::Ready &&
                backend.Prepare(f)==DlssNr::Backend::Live::Preparation::Ready,
                "validated carrier/resources did not prepare without a neural output probe");
        Require(!dispatches && !backend.LastReceipt().cookie && !backend.LastReceipt().HasPublicOutput(),
                "preparation entered vendor dispatch or fabricated an NR output receipt");
        gpu.Begin();
        Require(backend.Record(gpu.list.Get(), f, settings)==nullptr && !dispatches,
                "game-owned generic list entered public dispatch");
        Require(!backend.RecordOwned(gpu.list.Get(),f,settings) && !backend.MustDiscard(gpu.list.Get()),
                "unchanged source mistaken for filtered output");
        Require(backend.LastReceipt().copyRecorded && !backend.LastReceipt().HasPublicOutput(), "warmup receipt");
        gpu.Submit(&backend);
        Require(backend.LastReceipt().fenceCompleted, "warmup completion");
        mode=Mode::Substitute; gpu.Begin();
        auto* answer=backend.RecordOwned(gpu.list.Get(),f,settings);
        const auto record=backend.LastReceipt();
        Require(answer && record.HasPublicOutput() && !record.queueSubmitted, "substitution receipt");
        gpu.VerifyOutput(backend,answer,Pattern(1),"substitution");
        const auto submitted=backend.LastReceipt();
        Require(submitted.fenceCompleted && submitted.SubmittedOutput(f.identity,f.nrEpoch,
            reinterpret_cast<std::uintptr_t>(answer),reinterpret_cast<std::uintptr_t>(gpu.list.Get()),
            reinterpret_cast<std::uintptr_t>(gpu.queue.Get())),"substitution fence");
        auto* plain=answer;
        fastStrength=2.5f;
        gpu.Begin();
        answer=backend.RecordOwned(gpu.list.Get(),f,settings);
        Require(answer==plain,"unknown encoding must retain regular output");
        gpu.VerifyOutput(backend,answer,Pattern(1),"fast unsupported transfer bypass");
        f.danielEncodedSdr=true;
        switchDuringDispatch=true;
        gpu.Begin();
        answer=backend.RecordOwned(gpu.list.Get(),f,settings);
        Require(answer==plain,"request changed during dispatch but optional filter ran");
        gpu.VerifyOutput(backend,answer,Pattern(1),"fast ABA bypass");
        const auto beforeFast=dispatches;
        gpu.Begin();
        answer=backend.RecordOwned(gpu.list.Get(),f,settings);
        Require(answer && answer!=plain && answer!=f.colour && dispatches==beforeFast+1,"fast separate output/one dispatch");
        gpu.Submit(&backend);
        Require(backend.LastReceipt().fenceCompleted,"fast retirement");
        // Hand the prior fast output back as the next frame's source. Its entry
        // state and bytes must survive. The optional target cannot alias it.
        f.colour=answer;
        gpu.Begin();
        auto* next=backend.RecordOwned(gpu.list.Get(),f,settings);
        Require(next==plain && next!=f.colour, "cached fast output aliased current input");
        gpu.VerifyOutput(backend,next,Pattern(1),"fast input alias bypass");
        // Seed the previous Fast result with exact known bytes, then use it
        // as a guide in a non-default state. Reads and barriers must survive.
        gpu.Begin();
        Barrier(gpu.list.Get(),answer,read,D3D12_RESOURCE_STATE_COPY_DEST);
        Barrier(gpu.list.Get(),half.Get(),read,D3D12_RESOURCE_STATE_COPY_SOURCE);
        gpu.list->CopyResource(answer,half.Get());
        Barrier(gpu.list.Get(),half.Get(),D3D12_RESOURCE_STATE_COPY_SOURCE,read);
        Barrier(gpu.list.Get(),answer,D3D12_RESOURCE_STATE_COPY_DEST,read);
        gpu.Submit();
        f.colour=half.Get();
        constexpr auto guideState=D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
        for (unsigned role=0;role<3;++role) {
            f.motion=role==0 ? answer : nullptr; f.depth=role==1 ? answer : nullptr;
            f.exposure=role==2 ? answer : nullptr;
            f.motionState=f.depthState=f.exposureState=guideState;
            gpu.Begin();
            Barrier(gpu.list.Get(),answer,read,guideState);
            next=backend.RecordOwned(gpu.list.Get(),f,settings);
            Require(next==plain && next!=answer,"fast overwrote a guide");
            Barrier(gpu.list.Get(),answer,guideState,read);
            gpu.VerifyOutput(backend,answer,Pattern(0),"old fast output used as guide: bytes intact");
        }
        f.motion=f.depth=f.exposure=nullptr;
        f.motionState=f.depthState=f.exposureState=read;
        fastStrength=1.f;
        f.colour=bgra.Get(); mode=Mode::Convert; gpu.Begin();
        answer=backend.RecordOwned(gpu.list.Get(),f,settings);
        Require(answer && backend.LastReceipt().cookie!=record.cookie,"new cookie");
        gpu.VerifyOutput(backend,answer,expected,"BGRA conversion");

        auto previousGeneration = backend.LastReceipt().contextGeneration;
        for (auto bad : {Mode::Partial, Mode::Stale, Mode::Foreign})
        {
            mode=bad; gpu.Begin();
            Require(!backend.RecordOwned(gpu.list.Get(),f,settings) && backend.MustDiscard(gpu.list.Get()),
                    "partial/stale list admitted");
            ID3D12CommandList* lists[]={gpu.list.Get()};
            Require(backend.PendingListIndex(1,lists)<0 && !backend.LastReceipt().HasPublicOutput(),
                    "partially recorded command list eligible to submit");
            const auto discardedGeneration = backend.LastReceipt().contextGeneration;
            if (bad != Mode::Partial) Require(discardedGeneration != previousGeneration,"discarded context reused");
            previousGeneration = discardedGeneration;
            Check(gpu.list->Close(),"discard close"); // Deliberately do not execute this list.
            backend.DiscardRecorded(gpu.list.Get());
            Require(!backend.LastReceipt().cookie && !backend.MustDiscard(gpu.list.Get()),"discard receipt survived");
            const auto beforeRetry = dispatches;
            gpu.Begin();
            Require(!backend.RecordOwned(gpu.list.Get(),f,settings) && dispatches==beforeRetry,"missing error backoff");
            Check(gpu.list->Close(),"backoff close");
            Sleep(1100);
        }
        // Real two-queue contract: NR never waits on incomplete FG. Only FG
        // replay may wait on an NR batch that has already been submitted.
        ComPtr<ID3D12CommandQueue> fgQueue;
        D3D12_COMMAND_QUEUE_DESC qd {};
        Check(gpu.device->CreateCommandQueue(&qd,IID_PPV_ARGS(&fgQueue)), "FG queue");
        ComPtr<ID3D12CommandAllocator> fgAllocator;
        ComPtr<ID3D12GraphicsCommandList> fgList;
        Check(gpu.device->CreateCommandAllocator(qd.Type,IID_PPV_ARGS(&fgAllocator)),"FG allocator");
        Check(gpu.device->CreateCommandList(0,qd.Type,fgAllocator.Get(),nullptr,IID_PPV_ARGS(&fgList)),"FG list");
        Require(DanielRuntime::Gpu::TrackFgList(fgList.Get()), "FG tag");
        Check(fgList->Close(), "FG close");
        ComPtr<ID3D12Fence> crossGate, finished, primed;
        Check(gpu.device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&crossGate)), "cross gate");
        Check(gpu.device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&finished)), "cross finish");
        Check(gpu.device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&primed)), "FG prime fence");
        auto fg = [&] {
            ID3D12CommandList* lists[]={fgList.Get()};
            Dx12SceneDepth::PhysicalExecute(fgQueue.Get(),1,lists,Dx12SceneDepth::VirtualExecute);
        };
        auto nr = [&] {
            gpu.Begin(); Require(backend.RecordOwned(gpu.list.Get(),f,settings)!=nullptr,"cross NR record");
            Require(backend.LastReceipt().contextGeneration != previousGeneration,"stale context reused after failure");
            Check(gpu.list->Close(),"cross NR close"); ID3D12CommandList* lists[]={gpu.list.Get()};
            Require(DanielRuntime::Gpu::ExecuteOwned(gpu.queue.Get(),1,lists),"cross NR submit");
            backend.Submitted(gpu.queue.Get(),1,lists);
        };
        fg(); Check(fgQueue->Signal(primed.Get(),1),"prime FG signal");
        Check(primed->SetEventOnCompletion(1,gpu.event),"prime FG event");
        Require(WaitForSingleObject(gpu.event,10000)==WAIT_OBJECT_0,"prime FG completion");
        mode=Mode::Substitute;
        Check(gpu.queue->Wait(crossGate.Get(),1),"hold NR queue");
        nr(); fg();
        Check(fgQueue->Signal(finished.Get(),1),"FG replay signal");
        Check(finished->SetEventOnCompletion(1,gpu.event),"FG replay event");
        const DWORD early=WaitForSingleObject(gpu.event,250);
        Check(crossGate->Signal(1),"release NR queue");
        Require(early==WAIT_TIMEOUT,"FG replay overtook submitted NR");
        Require(WaitForSingleObject(gpu.event,10000)==WAIT_OBJECT_0,"NR-to-FG retirement");
        Require(backend.LastReceipt().fenceCompleted,"NR memory fence");

        Check(fgQueue->Wait(crossGate.Get(),2),"hold FG queue");fg();
        gpu.Begin();
        Require(!backend.RecordOwned(gpu.list.Get(),f,settings),"NR must skip incomplete FG");
        Check(gpu.list->Close(),"skipped NR close");backend.DiscardRecorded(gpu.list.Get());
        Check(gpu.queue->Signal(finished.Get(),2),"independent NR queue signal");
        Check(finished->SetEventOnCompletion(2,gpu.event),"independent NR queue event");
        const DWORD independent=WaitForSingleObject(gpu.event,250);
        Check(crossGate->Signal(2),"release FG queue");
        Require(independent==WAIT_OBJECT_0,"skipped NR installed a GPU dependency on FG");
        Check(fgQueue->Signal(finished.Get(),3),"FG completion signal");
        Check(finished->SetEventOnCompletion(3,gpu.event),"FG completion event");
        Require(WaitForSingleObject(gpu.event,10000)==WAIT_OBJECT_0,"FG completion");
        nr();
        Check(gpu.queue->Signal(finished.Get(),4),"retried NR signal");
        Check(finished->SetEventOnCompletion(4,gpu.event),"retried NR event");
        Require(WaitForSingleObject(gpu.event,10000)==WAIT_OBJECT_0 && backend.LastReceipt().fenceCompleted,
                "temporary FG contention poisoned NR retry");
        // Hold the DIRECT queue behind an unsignalled fence. The allocator/list and
        // all resources remain live until the covering signal runs.
        fastStrength=2.f;
        mode=Mode::Substitute; gpu.Begin(); answer=backend.RecordOwned(gpu.list.Get(),f,settings);
        Require(answer!=nullptr,"record after partial discard");
        ComPtr<ID3D12Fence> gate; Check(gpu.device->CreateFence(0,D3D12_FENCE_FLAG_NONE,IID_PPV_ARGS(&gate)),"gate");
        Check(gpu.queue->Wait(gate.Get(),1),"queue wait"); Check(gpu.list->Close(),"gate close");
        ID3D12CommandList* lists[]={gpu.list.Get()};
        Require(DanielRuntime::Gpu::ExecuteOwned(gpu.queue.Get(),1,lists),"gate NR submit");
        backend.Submitted(gpu.queue.Get(),1,lists);
        Require(backend.LastReceipt().queueSubmitted && !backend.LastReceipt().fenceCompleted && !backend.Shutdown(),
                "released in-flight resources");
        Check(gate->Signal(1),"gate release"); Check(gpu.queue->Signal(gpu.fence.Get(),++gpu.serial),"final signal");
        Check(gpu.fence->SetEventOnCompletion(gpu.serial,gpu.event),"final event");
        Require(WaitForSingleObject(gpu.event,10000)==WAIT_OBJECT_0 && backend.LastReceipt().fenceCompleted,
                "fence retirement");
        // The proposed queue change was abandoned after its busy Shutdown. A
        // frame returning to the original queue must still enter its context.
        gpu.Begin();
        answer=backend.RecordOwned(gpu.list.Get(),f,settings);
        Require(answer && backend.LastReceipt().HasPublicOutput(),"refused queue migration stopped original queue");
        gpu.Submit(&backend);
        Require(backend.Shutdown() && backend.Shutdown(),"successful idempotent shutdown");
        std::puts("PASS product Daniel NR recording, public copy, exact GPU bytes, discard and fence ownership");
        return 0;
    }
    catch(const std::exception& e) { std::fprintf(stderr,"FAIL %s\n",e.what()); return 1; }
}
