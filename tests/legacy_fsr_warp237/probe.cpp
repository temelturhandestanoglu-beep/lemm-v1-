// Native Windows/WARP execution of the complete production Stage and runtime.
// Only the vendor SDK boundary is synthetic. This does not load the AMD model,
// measure game FPS, or demonstrate temporal reconstruction quality.
#define WIN32_LEAN_AND_MEAN
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <d3d12.h>
#include <d3d12sdklayers.h>
#include <dxgi1_6.h>
#include <wrl/client.h>
#include <array>
#include <cstdio>
#include <cstring>
#include <memory>
#include <stdexcept>
#include <string>
#include <vector>
#include <dlssnr/amd/LegacyFsrStage.h>
#include <upscalers/legacy_fsr/runtime_dx12_141.hpp>
#include <upscalers/legacy_fsr/runtime_binding141.hpp>
#include "../../external/fsr-sdk-2.4.0-recording/api/include/dx12/ffx_api_dx12.h"

using Microsoft::WRL::ComPtr;
namespace F = AmdPresentExperimental::LegacyFsr;
namespace L = lemmylevni::legacy;
constexpr auto Read = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
constexpr auto Both = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
void Require(bool ok, const char* what) { if (!ok) throw std::runtime_error(what); }
void Check(HRESULT hr, const char* what) { if (FAILED(hr)) throw std::runtime_error(what); }
void Barrier(ID3D12GraphicsCommandList* c, ID3D12Resource* r, D3D12_RESOURCE_STATES a, D3D12_RESOURCE_STATES b)
{
    D3D12_RESOURCE_BARRIER v{}; v.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    v.Transition = {r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, a, b}; c->ResourceBarrier(1, &v);
}
template<class T> void SetColourState(T& in, D3D12_RESOURCE_STATES state)
{
    // Allows the identical fixture to compile against the original 2.3.6 source.
    if constexpr (requires { in.colourState; }) in.colourState = state;
}

namespace Boundary
{
constexpr uint64_t Provider = 0x412237;
struct Context { ComPtr<ID3D12Device> device; ComPtr<ID3D12DescriptorHeap> heap, cpuHeap; };
unsigned creates = 0, destroys = 0, dispatches = 0, releases = 0;
bool failQuery = false, partialFailure = false, lastReset = false;
uint32_t expectedColourState = FFX_API_RESOURCE_STATE_COMPUTE_READ;
const ffxApiHeader* Find(const ffxApiHeader* h, uint64_t type)
{
    for (unsigned i = 0; h && i < 8; ++i, h = h->pNext) if (h->type == type) return h;
    return nullptr;
}
ffxReturnCode_t Create(ffxContext* out, ffxCreateContextDescHeader* h, const ffxAllocationCallbacks*)
{
    auto* backend = reinterpret_cast<const ffxCreateBackendDX12Desc*>(Find(h, FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12));
    if (!backend || !backend->device) return FFX_API_RETURN_ERROR_PARAMETER;
    auto context = std::make_unique<Context>(); context->device = backend->device;
    D3D12_DESCRIPTOR_HEAP_DESC hd{}; hd.Type = D3D12_DESCRIPTOR_HEAP_TYPE_CBV_SRV_UAV;
    hd.NumDescriptors = 1; hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_SHADER_VISIBLE;
    if (FAILED(context->device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&context->heap)))) return FFX_API_RETURN_ERROR;
    hd.Flags = D3D12_DESCRIPTOR_HEAP_FLAG_NONE;
    if (FAILED(context->device->CreateDescriptorHeap(&hd, IID_PPV_ARGS(&context->cpuHeap)))) return FFX_API_RETURN_ERROR;
    *out = context.release(); ++creates; return FFX_API_RETURN_OK;
}
ffxReturnCode_t Destroy(ffxContext* ctx, const ffxAllocationCallbacks*)
{
    delete static_cast<Context*>(*ctx); *ctx = nullptr; ++destroys; return FFX_API_RETURN_OK;
}
ffxReturnCode_t Query(ffxContext* ctx, ffxQueryDescHeader* h)
{
    if (h->type == FFX_API_QUERY_DESC_TYPE_GET_VERSIONS)
    {
        auto* q = reinterpret_cast<ffxQueryDescGetVersions*>(h);
        *q->outputCount = 1;
        if (q->versionIds) q->versionIds[0] = Provider;
        if (q->versionNames) q->versionNames[0] = "FSR 4.1.2";
        return FFX_API_RETURN_OK;
    }
    if (ctx && *ctx && h->type == FFX_API_QUERY_DESC_TYPE_GET_PROVIDER_VERSION)
    {
        if (failQuery) { failQuery = false; return FFX_API_RETURN_ERROR_RUNTIME_ERROR; }
        auto* q = reinterpret_cast<ffxQueryGetProviderVersion*>(h);
        q->versionId = Provider; q->versionName = "FSR 4.1.2"; return FFX_API_RETURN_OK;
    }
    return FFX_API_RETURN_ERROR_PARAMETER;
}
ffxReturnCode_t Dispatch(ffxContext* ctx, const ffxDispatchDescHeader* h)
{
    auto& d = *reinterpret_cast<const ffxDispatchDescUpscale*>(h);
    Require(d.color.state == expectedColourState, "SDK colour state differs from the actual input state");
    Require(d.jitterOffset.x == 0 && d.jitterOffset.y == 0, "invented legacy jitter");
    Require(d.motionVectorScale.x == 1 && d.motionVectorScale.y == 1, "unexpected motion units");
    auto* c = static_cast<ID3D12GraphicsCommandList*>(d.commandList);
    auto* input = static_cast<ID3D12Resource*>(d.color.resource);
    const auto state = expectedColourState == FFX_API_RESOURCE_STATE_COMPUTE_READ ? Read : Both;
    // Exercise the declared input state with actual D3D12 validation, without
    // pretending that this identity boundary performs AMD reconstruction.
    Barrier(c, input, state, D3D12_RESOURCE_STATE_COPY_SOURCE);
    Barrier(c, input, D3D12_RESOURCE_STATE_COPY_SOURCE, state);
    auto* output = static_cast<ID3D12Resource*>(d.output.resource);
    auto* owner = static_cast<Context*>(*ctx);
    D3D12_UNORDERED_ACCESS_VIEW_DESC uav{};
    uav.Format = DXGI_FORMAT_R16G16B16A16_FLOAT; uav.ViewDimension = D3D12_UAV_DIMENSION_TEXTURE2D;
    owner->device->CreateUnorderedAccessView(output, nullptr, &uav, owner->heap->GetCPUDescriptorHandleForHeapStart());
    owner->device->CreateUnorderedAccessView(output, nullptr, &uav, owner->cpuHeap->GetCPUDescriptorHandleForHeapStart());
    ID3D12DescriptorHeap* heaps[] = {owner->heap.Get()}; c->SetDescriptorHeaps(1, heaps);
    const float colour[] = {1.f, 0.f, 0.f, 1.f};
    c->ClearUnorderedAccessViewFloat(owner->heap->GetGPUDescriptorHandleForHeapStart(),
        owner->cpuHeap->GetCPUDescriptorHandleForHeapStart(), output, colour, 0, nullptr);
    lastReset = d.reset; ++dispatches;
    return partialFailure ? FFX_API_RETURN_ERROR_RUNTIME_ERROR : FFX_API_RETURN_OK;
}
}
namespace lemmylevni::legacy
{
bool RetainRuntimeDx12_141(RuntimeBinding141& binding)
{
    binding.module = reinterpret_cast<void*>(1);
    binding.create = reinterpret_cast<RawSdkProcedure141>(Boundary::Create);
    binding.destroy = reinterpret_cast<RawSdkProcedure141>(Boundary::Destroy);
    binding.query = reinterpret_cast<RawSdkProcedure141>(Boundary::Query);
    binding.dispatch = reinterpret_cast<RawSdkProcedure141>(Boundary::Dispatch);
    binding.release = [](void*) { ++Boundary::releases; };
    binding.createBytes = sizeof(ffxCreateContextDescUpscale);
    binding.dispatchBytes = sizeof(ffxDispatchDescUpscale);
    binding.providerBytes = sizeof(ffxQueryGetProviderVersion);
    binding.versionsBytes = sizeof(ffxQueryDescGetVersions);
    binding.backendBytes = sizeof(ffxCreateBackendDX12Desc);
    return true;
}
}

struct Gpu
{
    ComPtr<ID3D12Device> device; ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12CommandAllocator> allocator; ComPtr<ID3D12GraphicsCommandList> list;
    ComPtr<ID3D12Fence> fence; ComPtr<ID3D12InfoQueue> messages;
    HANDLE event = nullptr; uint64_t serial = 0; unsigned submissions = 0;
    ~Gpu() { if (event) CloseHandle(event); }
    void Init()
    {
        ComPtr<ID3D12Debug> debug;
        Check(D3D12GetDebugInterface(IID_PPV_ARGS(&debug)), "D3D12 debug layer unavailable");
        debug->EnableDebugLayer();
        ComPtr<IDXGIFactory4> factory; ComPtr<IDXGIAdapter> adapter;
        Check(CreateDXGIFactory2(0, IID_PPV_ARGS(&factory)), "DXGI factory");
        Check(factory->EnumWarpAdapter(IID_PPV_ARGS(&adapter)), "WARP adapter");
        Check(D3D12CreateDevice(adapter.Get(), D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)), "WARP device");
        Check(device.As(&messages), "D3D12 info queue");
        D3D12_COMMAND_QUEUE_DESC q{}; q.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
        Check(device->CreateCommandQueue(&q, IID_PPV_ARGS(&queue)), "queue");
        Check(device->CreateCommandAllocator(q.Type, IID_PPV_ARGS(&allocator)), "allocator");
        Check(device->CreateCommandList(0, q.Type, allocator.Get(), nullptr, IID_PPV_ARGS(&list)), "list");
        Check(list->Close(), "initial close");
        Check(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)), "fence");
        event = CreateEventW(nullptr, FALSE, FALSE, nullptr); Require(event != nullptr, "event");
    }
    void Drain()
    {
        Check(queue->Signal(fence.Get(), ++serial), "signal");
        Check(fence->SetEventOnCompletion(serial, event), "fence event");
        Require(WaitForSingleObject(event, 15000) == WAIT_OBJECT_0, "GPU timeout");
        Require(fence->GetCompletedValue() != UINT64_MAX && fence->GetCompletedValue() >= serial, "device removed/fence incomplete");
    }
    void Begin() { Check(allocator->Reset(), "allocator reset"); Check(list->Reset(allocator.Get(), nullptr), "list reset"); }
    void Submit(F::Stage* stage = nullptr)
    {
        Check(list->Close(), "list close"); ID3D12CommandList* lists[] = {list.Get()};
        queue->ExecuteCommandLists(1, lists); ++submissions;
        if (stage) stage->Finish(true);
        Drain();
    }
    void Discard(F::Stage& stage)
    {
        Check(list->Close(), "discard close"); stage.Finish(false);
    }
    ComPtr<ID3D12Resource> Buffer(uint64_t size, D3D12_HEAP_TYPE type, D3D12_RESOURCE_STATES state)
    {
        D3D12_HEAP_PROPERTIES heap{}; heap.Type = type;
        D3D12_RESOURCE_DESC d{}; d.Dimension = D3D12_RESOURCE_DIMENSION_BUFFER; d.Width = size;
        d.Height = 1; d.DepthOrArraySize = 1; d.MipLevels = 1; d.SampleDesc.Count = 1; d.Layout = D3D12_TEXTURE_LAYOUT_ROW_MAJOR;
        ComPtr<ID3D12Resource> out; Check(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d, state, nullptr,
            IID_PPV_ARGS(&out)), "buffer"); return out;
    }
    ComPtr<ID3D12Resource> Texture(unsigned w, unsigned h, DXGI_FORMAT format, const std::array<unsigned char, 4>& texel,
                                  D3D12_RESOURCE_STATES state, bool target = false, bool splitDepth = false)
    {
        D3D12_HEAP_PROPERTIES heap{}; heap.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC d{}; d.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D; d.Width = w; d.Height = h;
        d.DepthOrArraySize = 1; d.MipLevels = 1; d.SampleDesc.Count = 1; d.Format = format;
        if (target) d.Flags = D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET;
        ComPtr<ID3D12Resource> out; Check(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d,
            D3D12_RESOURCE_STATE_COPY_DEST, nullptr, IID_PPV_ARGS(&out)), "texture");
        D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp{}; UINT rows; UINT64 rowBytes, total;
        device->GetCopyableFootprints(&d, 0, 1, 0, &fp, &rows, &rowBytes, &total);
        auto upload = Buffer(total, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
        unsigned char* data = nullptr; D3D12_RANGE empty{};
        Check(upload->Map(0, &empty, reinterpret_cast<void**>(&data)), "upload map");
        for (unsigned y = 0; y < h; ++y) for (unsigned x = 0; x < w; ++x)
        {
            const std::array<unsigned char, 4> pixel = splitDepth
                ? (x < w/2 ? std::array<unsigned char, 4>{0,0,128,62} : std::array<unsigned char, 4>{0,0,64,63})
                : texel; // Literal IEEE float 0.25 in the left half, 0.75 in the right half.
            std::memcpy(data + fp.Offset + y * fp.Footprint.RowPitch + x * 4, pixel.data(), 4);
        }
        upload->Unmap(0, nullptr); Begin();
        D3D12_TEXTURE_COPY_LOCATION from{}, to{}; from.pResource = upload.Get();
        from.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT; from.PlacedFootprint = fp;
        to.pResource = out.Get(); to.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        list->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr);
        Barrier(list.Get(), out.Get(), D3D12_RESOURCE_STATE_COPY_DEST, state); Submit(); return out;
    }
    void Verify(ID3D12Resource* resource, D3D12_RESOURCE_STATES state, const std::array<unsigned char, 4>& expected,
                bool splitDepth = false)
    {
        auto d = resource->GetDesc(); D3D12_PLACED_SUBRESOURCE_FOOTPRINT fp{}; UINT rows; UINT64 rowBytes, total;
        device->GetCopyableFootprints(&d, 0, 1, 0, &fp, &rows, &rowBytes, &total);
        auto readback = Buffer(total, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST); Begin();
        Barrier(list.Get(), resource, state, D3D12_RESOURCE_STATE_COPY_SOURCE);
        D3D12_TEXTURE_COPY_LOCATION from{}, to{}; from.pResource = resource; from.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
        to.pResource = readback.Get(); to.Type = D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT; to.PlacedFootprint = fp;
        list->CopyTextureRegion(&to, 0, 0, 0, &from, nullptr);
        Barrier(list.Get(), resource, D3D12_RESOURCE_STATE_COPY_SOURCE, state); Submit();
        unsigned char* data = nullptr; D3D12_RANGE range{0, static_cast<SIZE_T>(total)};
        Check(readback->Map(0, &range, reinterpret_cast<void**>(&data)), "readback map");
        bool equal = true;
        for (unsigned y = 0; y < d.Height; ++y) for (unsigned x = 0; x < d.Width; ++x)
        {
            const std::array<unsigned char, 4> pixel = splitDepth
                ? (x < d.Width/2 ? std::array<unsigned char, 4>{0,0,128,62} : std::array<unsigned char, 4>{0,0,64,63})
                : expected;
            if (std::memcmp(data + fp.Offset + y * fp.Footprint.RowPitch + x * 4, pixel.data(), 4)) equal = false;
        }
        D3D12_RANGE empty{}; readback->Unmap(0, &empty); Require(equal, "GPU readback differs from literal pixel oracle");
    }
    void NoErrors()
    {
        unsigned errors = 0;
        for (uint64_t i = 0; i < messages->GetNumStoredMessages(); ++i)
        {
            SIZE_T bytes = 0; messages->GetMessage(i, nullptr, &bytes); std::vector<unsigned char> storage(bytes);
            auto* message = reinterpret_cast<D3D12_MESSAGE*>(storage.data());
            Check(messages->GetMessage(i, message, &bytes), "debug message");
            if (message->Severity <= D3D12_MESSAGE_SEVERITY_ERROR)
            { ++errors; std::printf("D3D12_ERROR %u %s\n", unsigned(message->ID), message->pDescription); }
        }
        messages->ClearStoredMessages(); Require(errors == 0, "D3D12 debug layer reported resource errors");
    }
};

struct Frame
{
    ComPtr<ID3D12Resource> colour, depth, motion, target; F::Inputs in{};
    Frame(Gpu& gpu, unsigned w, unsigned h, bool upscale, DXGI_FORMAT format = DXGI_FORMAT_R8G8B8A8_UNORM)
    {
        colour = gpu.Texture(w, h, format, {0, 255, 0, 255}, upscale ? Both : Read);
        depth = gpu.Texture(w, h, DXGI_FORMAT_R32_FLOAT, {0, 0, 0, 63}, Read, false, upscale);
        motion = gpu.Texture(w, h, DXGI_FORMAT_R16G16_FLOAT, {0, 60, 0, 188}, Read); // literal FP16 (1,-1)
        if (upscale) target = gpu.Texture(2*w, 2*h, format, {0, 0, 255, 255}, D3D12_RESOURCE_STATE_COMMON, true);
        in.cmd = gpu.list.Get(); in.device = gpu.device.Get(); in.queue = gpu.queue.Get(); in.fence = gpu.fence.Get();
        in.colour = colour.Get(); in.depth = depth.Get(); in.motion = motion.Get(); in.target = target.Get();
        in.width = upscale ? 2*w : w; in.height = upscale ? 2*h : h;
        in.renderWidth = w; in.renderHeight = h; in.format = format;
        in.requested = true; in.legacyOrigin = true; in.realDepth = true; in.flowValid = true;
        in.stream = 1; in.generation = 1; in.nowMs = 16.7;
        SetColourState(in, upscale ? Both : Read);
    }
    void Next() { in.nowMs += 16.7; }
};
void Pass(const char* name)
{
    std::printf("LEMMY_FSR237 {\"case\":\"%s\",\"passed\":true,\"runtime\":\"Windows D3D12 WARP\",\"vendor_sdk\":\"synthetic boundary\",\"physical_gpu\":false}\n", name);
}
void CloseStage(Gpu& gpu, F::Stage& stage, Frame& frame)
{
    frame.in.requested = false; frame.Next(); Require(!stage.Record(frame.in), "off records FSR");
    gpu.Drain(); frame.Next(); Require(!stage.Record(frame.in), "off retry records FSR"); gpu.Drain();
}
int main()
{
    try
    {
        Gpu gpu; gpu.Init();
        {
            F::Stage stage; Frame frame(gpu, 64, 48, false);
            Boundary::expectedColourState = FFX_API_RESOURCE_STATE_COMPUTE_READ;
            gpu.Begin(); Require(stage.Record(frame.in), "native Stage record"); Require(stage.Pending(), "record has no receipt");
            gpu.Submit(&stage); gpu.Verify(frame.colour.Get(), Read, {255, 0, 0, 255}); gpu.NoErrors();
            Pass("native-resolution-full-production-draw"); CloseStage(gpu, stage, frame);
        }
        {
            F::Stage stage; Frame frame(gpu, 64, 48, true);
            Boundary::expectedColourState = FFX_API_RESOURCE_STATE_PIXEL_COMPUTE_READ;
            gpu.Begin(); Require(stage.Record(frame.in), "NR-first Stage record"); gpu.Submit(&stage);
            gpu.Verify(frame.target.Get(), D3D12_RESOURCE_STATE_COMMON, {255, 0, 0, 255});
            Require(stage.FullDepth() && stage.FullMotion(), "upscaled guides absent");
            gpu.Verify(stage.FullDepth(), D3D12_RESOURCE_STATE_COMMON, {}, true);
            gpu.Verify(stage.FullMotion(), D3D12_RESOURCE_STATE_COMMON, {0, 64, 0, 192}); gpu.NoErrors(); // FP16 (2,-2)
            Pass("nr-first-combined-state-and-guide-rescale");

            // A rejected B frame still uses the shared draw cache for the spatial
            // fallback. Returning to the existing A SDK context must bind A's
            // PSO and output descriptors again before using them.
            Frame alternate(gpu, 64, 48, true, DXGI_FORMAT_B8G8R8A8_UNORM);
            alternate.in.realDepth = false; alternate.in.nowMs = frame.in.nowMs + 16.7;
            gpu.Begin(); Require(!stage.Record(alternate.in), "missing-depth alternate format accepted");
            Require(stage.Stretch(alternate.in), "alternate-format fallback failed"); gpu.Submit();
            gpu.Verify(alternate.target.Get(), D3D12_RESOURCE_STATE_COMMON, {0, 255, 0, 255}); gpu.NoErrors();
            // A fresh blue destination makes a missing second draw observable.
            frame.target = gpu.Texture(128, 96, DXGI_FORMAT_R8G8B8A8_UNORM, {0, 0, 255, 255},
                                       D3D12_RESOURCE_STATE_COMMON, true);
            frame.in.target = frame.target.Get();
            frame.in.nowMs = alternate.in.nowMs + 16.7; gpu.Begin();
            Require(stage.Record(frame.in), "original-format context did not recover its draw cache"); gpu.Submit(&stage);
            gpu.Verify(frame.target.Get(), D3D12_RESOURCE_STATE_COMMON, {255, 0, 0, 255}); gpu.NoErrors();
            Pass("fallback-format-roundtrip-rebinds-sdr-output");

            const auto beforeQuery = Boundary::dispatches; Boundary::failQuery = true; frame.Next(); gpu.Begin();
            Require(!stage.Record(frame.in), "query failure accepted");
            Require(!stage.DiscardList() && !stage.Pending(), "pre-dispatch failure poisoned an untouched list");
            Require(Boundary::dispatches == beforeQuery, "dispatch followed failed provider query");
            Require(stage.Stretch(frame.in), "query fallback stretch unavailable"); gpu.Submit();
            gpu.Verify(frame.target.Get(), D3D12_RESOURCE_STATE_COMMON, {0, 255, 0, 255}); gpu.NoErrors();
            Pass("provider-query-failure-keeps-safe-spatial-fallback");
            frame.Next(); gpu.Begin(); Require(stage.Record(frame.in), "transient query failure latched FSR off");
            Require(Boundary::lastReset, "query gap reused unbroken history"); gpu.Submit(&stage);
            gpu.Verify(frame.target.Get(), D3D12_RESOURCE_STATE_COMMON, {255, 0, 0, 255}); gpu.NoErrors();
            Pass("provider-query-next-frame-recovers-with-reset");

            const auto submitted = gpu.submissions; Boundary::partialFailure = true; frame.Next(); gpu.Begin();
            Require(!stage.Record(frame.in) && stage.DiscardList(), "partial SDK failure not marked for discard");
            Require(stage.Pending(), "partial dispatch receipt absent"); gpu.Discard(stage);
            Require(gpu.submissions == submitted && !stage.Pending(), "partial list was submitted or remains pending");
            Boundary::partialFailure = false; frame.Next(); gpu.Begin();
            Require(!stage.Record(frame.in), "partial failure latch ignored");
            Require(!stage.DiscardList(), "old partial-list flag poisoned the new clean list");
            Require(stage.Stretch(frame.in), "latched FSR broke spatial fallback"); gpu.Submit();
            gpu.Verify(frame.target.Get(), D3D12_RESOURCE_STATE_COMMON, {0, 255, 0, 255}); gpu.NoErrors();
            Pass("partial-sdk-list-discard-and-clean-next-frame");
            CloseStage(gpu, stage, frame); frame.in.requested = true; frame.Next(); gpu.Begin();
            Require(stage.Record(frame.in), "off-on did not recover FSR"); Require(Boundary::lastReset, "reopened context not reset");
            gpu.Submit(&stage); gpu.Verify(frame.target.Get(), D3D12_RESOURCE_STATE_COMMON, {255, 0, 0, 255}); gpu.NoErrors();
            Pass("explicit-off-on-recovers-context");

            Frame resized(gpu, 48, 36, true); resized.in.generation = 2; resized.in.nowMs = frame.in.nowMs + 16.7;
            gpu.Begin(); Require(stage.Record(resized.in), "resized record failed");
            Require(Boundary::lastReset, "resized context retained history"); gpu.Submit(&stage);
            gpu.Verify(resized.target.Get(), D3D12_RESOURCE_STATE_COMMON, {255, 0, 0, 255});
            gpu.Verify(stage.FullDepth(), D3D12_RESOURCE_STATE_COMMON, {}, true); gpu.NoErrors();
            Pass("resize-recreates-context-and-guides");
            resized.in.realDepth = false; resized.Next(); const auto count = Boundary::dispatches;
            gpu.Begin(); Require(!stage.Record(resized.in) && !stage.DiscardList(), "missing real depth accepted");
            Require(stage.Stretch(resized.in), "missing-depth fallback failed"); gpu.Submit();
            Require(Boundary::dispatches == count, "fake depth reached FSR");
            gpu.Verify(resized.target.Get(), D3D12_RESOURCE_STATE_COMMON, {0, 255, 0, 255}); gpu.NoErrors();
            Pass("missing-real-depth-preserves-spatial-frame"); CloseStage(gpu, stage, resized);
        }
        gpu.Drain(); gpu.NoErrors();
        Require(Boundary::creates == Boundary::destroys, "SDK contexts leaked after explicit retirement");
        Require(Boundary::releases == Boundary::creates, "runtime module owners leaked");
        Require(L::RuntimeDx12_141::QuarantinedOwners() == 0, "normal tested retirement quarantined an owner");
        Pass("explicit-retirement-releases-contexts-and-module-owners");
        std::printf("LEMMY_FSR237_SUMMARY {\"passed\":true,\"cases\":10,\"dispatches\":%u,\"contexts_created\":%u,\"contexts_destroyed\":%u,\"debug_layer\":true,\"physical_gpu\":false,\"amd_inference\":false}\n",
                    Boundary::dispatches, Boundary::creates, Boundary::destroys);
        return 0;
    }
    catch (const std::exception& error)
    {
        std::printf("LEMMY_FSR237_FAILURE %s\n", error.what()); return 1;
    }
}
