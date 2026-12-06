#include "pch.h"
// Lemmylevni 2.0 (GPL-3.0). See Backend.h.
#include "Backend.h"
#include "Runtime.h"
#include "../amd/ColorEncoding.h"
// The carrier is loaded at run time: its FFX entry points are taken by name, never imported.
#define FFX_API_ENTRY
#include "carrier/DanielNrFfxApi.h"
#include "carrier/sdk/upscalers/include/ffx_upscale.h"
#include "carrier/sdk/api/include/dx12/ffx_api_dx12.h"
#include <atomic>
#include <chrono>
#include <cmath>
#include <mutex>

namespace Daniel010
{
namespace
{
using Microsoft::WRL::ComPtr;
constexpr auto ReadState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
constexpr auto ImageFormat = DXGI_FORMAT_R16G16B16A16_FLOAT;
std::atomic<std::uint64_t> nextCookie { 0 };

template <class T> T Export(const char* name) { return reinterpret_cast<T>(CarrierExport(name)); }

void Transition(ID3D12GraphicsCommandList* list, ID3D12Resource* resource, D3D12_RESOURCE_STATES before,
                D3D12_RESOURCE_STATES after)
{
    if (!resource || before == after)
        return;
    D3D12_RESOURCE_BARRIER barrier {};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition = { resource, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, before, after };
    list->ResourceBarrier(1, &barrier);
}
} // namespace

struct Backend::Impl
{
    mutable std::mutex mutex;
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    PfnFfxCreateContext create = nullptr;
    PfnFfxDestroyContext destroy = nullptr;
    PfnFfxDispatch dispatch = nullptr;
    LemmyFfxCopyBindFn bind = nullptr;
    LemmyFfxCopyObserveFn observe = nullptr;
    LemmyFfxCopyRetainSourceFn retainSource = nullptr;
    ffxContext context = nullptr;
    ffxCreateContextDescUpscale upscale {};
    ffxCreateBackendDX12Desc backendDesc {};
    std::uint64_t contextId = 0;
    UINT width = 0, height = 0;
    ComPtr<ID3D12Resource> output, retained;
    std::unique_ptr<AmdPreSr::ColorEncoding> convert;
    std::atomic<bool> reset { true };
    bool broken = false, reported = false;
    std::chrono::steady_clock::time_point lastFrame {};
    std::string status = "Daniel 0.10: ilk kare bekleniyor";

    bool EnsureContext(UINT w, UINT h)
    {
        if (context && width == w && height == h)
            return true;
        // The Context waited for the previous frame: the old context has no work left on the GPU.
        if (context)
        {
            if (!destroy || destroy(&context, nullptr) != FFX_API_RETURN_OK)
            {
                broken = true;
                status = "Daniel 0.10: eski bağlam kapatılamadı; NR kapalı";
                return false;
            }
            context = nullptr;
            contextId = 0;
        }
        create = Export<PfnFfxCreateContext>("ffxCreateContext");
        destroy = Export<PfnFfxDestroyContext>("ffxDestroyContext");
        dispatch = Export<PfnFfxDispatch>("ffxDispatch");
        bind = Export<LemmyFfxCopyBindFn>("LemmylevniFfxCopyBind");
        observe = Export<LemmyFfxCopyObserveFn>("LemmylevniFfxCopyObserve");
        retainSource = Export<LemmyFfxCopyRetainSourceFn>("LemmylevniFfxCopyRetainSource");
        if (!create || !destroy || !dispatch || !bind || !observe || !retainSource)
        {
            broken = true;
            status = "Daniel 0.10: kopya taşıyıcısının işlevleri alınamadı";
            return false;
        }
        backendDesc = {};
        backendDesc.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12;
        backendDesc.device = device.Get();
        upscale = {};
        upscale.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE;
        upscale.header.pNext = &backendDesc.header;
        upscale.maxRenderSize = { w, h };
        upscale.maxUpscaleSize = { w, h };
        upscale.flags = 0;
        LemmyFfxCopyObservation observation;
        const auto created = create(&context, &upscale.header, nullptr);
        if (created != FFX_API_RETURN_OK || !context || observe(&context, &observation) != FFX_API_RETURN_OK ||
            observation.moduleId != 1 || !observation.contextId)
        {
            if (context)
                destroy(&context, nullptr);
            context = nullptr;
            broken = true;
            status = "Daniel 0.10: kopya taşıyıcısında FFX bağlamı kurulamadı (" + std::to_string(created) + ")";
            return false;
        }
        contextId = observation.contextId;
        width = w;
        height = h;
        reset = true;
        return true;
    }

    bool FitOutput(UINT w, UINT h)
    {
        if (output && output->GetDesc().Width == w && output->GetDesc().Height == h)
            return true;
        output.Reset();
        D3D12_HEAP_PROPERTIES heap {};
        heap.Type = D3D12_HEAP_TYPE_DEFAULT;
        D3D12_RESOURCE_DESC d {};
        d.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        d.Width = w;
        d.Height = h;
        d.DepthOrArraySize = 1;
        d.MipLevels = 1;
        d.Format = ImageFormat;
        d.SampleDesc.Count = 1;
        d.Flags = D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
        return SUCCEEDED(device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d, ReadState, nullptr,
                                                         IID_PPV_ARGS(&output)));
    }
};

Backend::Backend(ID3D12Device* device, ID3D12CommandQueue* queue) : impl(std::make_unique<Impl>())
{
    impl->device = device;
    impl->queue = queue;
    if (!device || !queue || queue->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT)
    {
        impl->broken = true;
        impl->status = "Daniel 0.10: DIRECT kuyruk yok";
    }
}

// The host has no unload contract and a context may still be referenced by it: nothing is destroyed here.
Backend::~Backend() { (void) impl.release(); }

ID3D12Resource* Backend::Record(ID3D12GraphicsCommandList* list, const AmdPreSr::Frame& f)
{
    auto& s = *impl;
    std::lock_guard guard(s.mutex);
    s.retained.Reset();
    if (s.broken)
        return nullptr;
    if (!NrReady())
    {
        StartAsync();
        s.status = Daniel010::Status();
        if (CurrentPhase() == Phase::Failed && !s.reported)
        {
            s.reported = true;
            LOG_WARN("{}", s.status);
        }
        return nullptr;
    }
    if (!list || list->GetType() != D3D12_COMMAND_LIST_TYPE_DIRECT || !f.colour || !f.width || !f.height ||
        f.width > 16384 || f.height > 16384)
    {
        s.status = "Daniel 0.10: kare desteklenmiyor";
        return nullptr;
    }
    std::unique_lock api(ApiMutex(), std::try_to_lock);
    if (!api.owns_lock())
        return nullptr;
    try
    {
        if (!s.EnsureContext(f.width, f.height) || !s.FitOutput(f.width, f.height))
            return nullptr;
        ID3D12Resource* source = f.colour;
        const auto desc = f.colour->GetDesc();
        if (desc.Format != ImageFormat || desc.Width != f.width || desc.Height != f.height)
        {
            if (!s.convert)
                s.convert = std::make_unique<AmdPreSr::ColorEncoding>(s.device.Get());
            // Mode 1 keeps the numbers as they are: no transfer function, no tone map, no resampling.
            source = s.convert->Run(list, f.colour, f.colourState, f.width, f.height, 1, false);
        }
        const auto cookie = ++nextCookie;
        if (s.bind(&s.context, cookie, source, s.output.Get(), list) != FFX_API_RETURN_OK)
        {
            s.status = "Daniel 0.10: taşıyıcı bağlantıyı reddetti";
            return nullptr;
        }
        Transition(list, s.output.Get(), ReadState, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        ffxDispatchDescUpscale d {};
        d.header.type = FFX_API_DISPATCH_DESC_TYPE_UPSCALE;
        d.commandList = list;
        d.color = ffxApiGetResourceDX12(source);
        d.output = ffxApiGetResourceDX12(s.output.Get(), FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);
        d.depth = ffxApiGetResourceDX12(f.depth != f.colour ? f.depth : nullptr);
        d.motionVectors = ffxApiGetResourceDX12(f.motion != f.colour ? f.motion : nullptr);
        d.exposure = ffxApiGetResourceDX12(nullptr);
        d.renderSize = d.upscaleSize = { f.width, f.height };
        d.motionVectorScale = { f.motionScaleX, f.motionScaleY };
        d.jitterOffset = { f.jitterX, f.jitterY };
        d.preExposure = std::isfinite(f.preExposure) && f.preExposure > 0 ? f.preExposure : 1;
        const auto now = std::chrono::steady_clock::now();
        d.frameTimeDelta = s.lastFrame.time_since_epoch().count()
                               ? std::chrono::duration<float, std::milli>(now - s.lastFrame).count()
                               : 0;
        d.reset = f.reset || s.reset.exchange(false);
        d.cameraNear = .1f;
        d.cameraFar = 1000.f;
        d.cameraFovAngleVertical = 1;
        d.viewSpaceToMetersFactor = 1;
        const auto dispatched = s.dispatch(&s.context, &d.header);
        // The output goes back to its resting state whatever the dispatch did, so the next frame's barriers hold.
        Transition(list, s.output.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, ReadState);
        LemmyFfxCopyObservation o;
        const auto observed = dispatched == FFX_API_RETURN_OK ? s.observe(&s.context, &o) : FFX_API_RETURN_ERROR;
        if (dispatched != FFX_API_RETURN_OK || observed != FFX_API_RETURN_OK || o.moduleId != 1 ||
            o.frameCookie != cookie || o.contextId != s.contextId || o.width != f.width || o.height != f.height ||
            o.lastResult != FFX_API_RETURN_OK || !o.copyRecorded)
        {
            // Whatever the host recorded runs with the list; Daniel 0.10 stays off for the session after this.
            s.broken = true;
            s.status =
                "Daniel 0.10: dispatch doğrulanamadı (" + std::to_string(dispatched) + "); bu oturumda NR kapalı";
            LOG_WARN("{}", s.status);
            return nullptr;
        }
        void* retained = nullptr;
        if (s.retainSource(&s.context, s.contextId, cookie, list, &retained) != FFX_API_RETURN_OK || !retained)
        {
            s.broken = true;
            s.status = "Daniel 0.10: hostun kaynağı tutulamadı; bu oturumda NR kapalı";
            LOG_WARN("{}", s.status);
            return nullptr;
        }
        // The host's substituted image is read by the carrier's copy: kept until the next frame, which the Context
        // starts only after this one finished on the GPU.
        s.retained.Attach(static_cast<ID3D12Resource*>(retained));
        s.lastFrame = now;
        // Without the host's substitution the output is only a copy of the frame: no NR to show.
        if (!o.sourceSubstituted || !IsHostCaller(reinterpret_cast<const void*>(o.dispatchCaller)))
        {
            s.status = "Daniel 0.10: host bu karede NR uygulamadı";
            return nullptr;
        }
        s.status = "Daniel 0.10: NR çalışıyor (NeuralHub v0.10.0-pre.1)";
        return s.output.Get();
    }
    catch (const std::exception& e)
    {
        s.status = std::string("Daniel 0.10: ") + e.what();
        return nullptr;
    }
}

void Backend::InvalidateHistory() { impl->reset = true; }

bool Backend::Failed() const
{
    std::lock_guard guard(impl->mutex);
    return impl->broken || CurrentPhase() == Phase::Failed;
}

std::string Backend::Status() const
{
    {
        std::lock_guard guard(impl->mutex);
        if (impl->broken)
            return impl->status;
    }
    // Until the host has started (or after it failed to), the runtime's own line says why there is no NR.
    if (!NrReady())
        return Daniel010::Status();
    std::lock_guard guard(impl->mutex);
    return impl->status;
}
} // namespace Daniel010
