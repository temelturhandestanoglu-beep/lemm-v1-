#include "pch.h"
#include "DanielNrBackend.h"
#include "DanielFastDx12.h"
#include "DanielFastFrame.h"
#include "../amd/ColorEncoding.h"
#include "../submission/SubmissionTls.h"
#include <framegen/nvngx/DanielRuntime.h>
#include <framegen/nvngx/DanielRuntimeGpu.h>
// The core dynamically resolves entries on the owned carrier. Only the carrier exports them.
#define FFX_API_ENTRY
#include "../transport/DanielNrFfxApi.h"
#include "../transport/sdk/upscalers/include/ffx_upscale.h"
#include "../transport/sdk/api/include/dx12/ffx_api_dx12.h"
#include <atomic>
#include <chrono>
#include <cmath>
#include <mutex>
#include <optional>
#include <typeinfo>
namespace DanielRuntime::Gpu { void CancelNrList(ID3D12GraphicsCommandList*); }

namespace DlssNr::Backend
{
namespace
{
using Microsoft::WRL::ComPtr;
constexpr auto ReadState = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
constexpr auto ImageFormat = DXGI_FORMAT_R16G16B16A16_FLOAT;
std::atomic<void*> contextOwner { nullptr };
std::atomic<std::uint64_t> nextCookie { 0 };

template<class T> T CarrierExport(const char* name)
{
    return reinterpret_cast<T>(DanielRuntime::GetNrCarrierExport(name));
}
bool SameObject(IUnknown* first, IUnknown* second)
{
    if (first == second) return first != nullptr;
    ComPtr<IUnknown> a, b;
    return first && second && SUCCEEDED(first->QueryInterface(IID_PPV_ARGS(&a))) &&
           SUCCEEDED(second->QueryInterface(IID_PPV_ARGS(&b))) && a.Get() == b.Get();
}
bool OnDevice(ID3D12Device* device, ID3D12DeviceChild* child)
{
    ComPtr<ID3D12Device> actual;
    return child && SUCCEEDED(child->GetDevice(IID_PPV_ARGS(&actual))) && SameObject(actual.Get(), device);
}
void Transition(ID3D12GraphicsCommandList* list, ID3D12Resource* resource, D3D12_RESOURCE_STATES before,
                D3D12_RESOURCE_STATES after)
{
    if (!resource || before == after) return;
    D3D12_RESOURCE_BARRIER barrier {};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition = {resource, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, before, after};
    list->ResourceBarrier(1, &barrier);
}
bool Texture(ID3D12Resource* image, ID3D12Device* device, UINT w, UINT h)
{
    if (!OnDevice(device, image)) return false;
    const auto d = image->GetDesc();
    return d.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE2D && d.MipLevels == 1 && d.DepthOrArraySize == 1 &&
           d.SampleDesc.Count == 1 && !d.SampleDesc.Quality && d.Width >= w && d.Height >= h;
}
// A typed sRGB texture cannot generally take a raw UNORM view. Copy its encoded
// components unchanged to a compatible typeless allocation before numeric conversion.
DXGI_FORMAT StagingFormat(DXGI_FORMAT format)
{
    if (format == DXGI_FORMAT_R8G8B8A8_UNORM_SRGB) return DXGI_FORMAT_R8G8B8A8_TYPELESS;
    if (format == DXGI_FORMAT_B8G8R8A8_UNORM_SRGB) return DXGI_FORMAT_B8G8R8A8_TYPELESS;
    return DXGI_FORMAT_UNKNOWN;
}
bool ColourFormat(DXGI_FORMAT format)
{
    switch (format)
    {
    case DXGI_FORMAT_R8G8B8A8_UNORM: case DXGI_FORMAT_R8G8B8A8_TYPELESS: case DXGI_FORMAT_R8G8B8A8_UNORM_SRGB:
    case DXGI_FORMAT_B8G8R8A8_UNORM: case DXGI_FORMAT_B8G8R8A8_TYPELESS: case DXGI_FORMAT_B8G8R8A8_UNORM_SRGB:
    case DXGI_FORMAT_R10G10B10A2_UNORM: case DXGI_FORMAT_R16G16B16A16_FLOAT:
    case DXGI_FORMAT_R16G16B16A16_UNORM: case DXGI_FORMAT_R32G32B32A32_FLOAT: return true;
    default: return false;
    }
}
int FindList(ID3D12CommandList* list, UINT n, ID3D12CommandList* const* lists)
{
    if (list && lists)
        for (UINT i = 0; i < n; ++i)
            if (lists[i] == list) return static_cast<int>(i);
    return -1;
}
} // namespace

struct DanielNrBackend::Impl
{
    mutable std::recursive_mutex mutex;
    std::atomic<bool> exiting {false};
    ComPtr<ID3D12Device> device;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12Fence> fence;
    ComPtr<ID3D12GraphicsCommandList> recording;
    ComPtr<ID3D12Resource> colour, motion, depth, exposure, output, staging;
    std::unique_ptr<AmdPreSr::ColorEncoding> convert;
    DanielFast::Dx12 fast;
    std::chrono::steady_clock::time_point fastRetryAfter {};
    PfnFfxCreateContext create = nullptr;
    PfnFfxDestroyContext destroy = nullptr;
    PfnFfxDispatch dispatch = nullptr;
    LemmyFfxCopyBindFn bind = nullptr;
    LemmyFfxCopyObserveFn observe = nullptr;
    // Native hooks can retain the addresses of this context and public descriptors.
    ffxContext context = nullptr;
    ffxCreateContextDescUpscale upscale {};
    ffxCreateBackendDX12Desc backend {};
    std::uint64_t contextId = 0, nextFence = 0;
    NrFrameReceipt pending, last;
    bool broken = false, reset = true, stopped = false, destroyFailed = false, recreate = false, active = false;
    bool recordDeferred=false;
    const char* status = "Daniel NR: ilk taşıyıcı çağrısı bekleniyor";
    std::chrono::steady_clock::time_point lastFrame {}, retryAfter {};
    std::chrono::steady_clock::time_point prepareRetryAfter {};

    Impl(ID3D12Device* d, ID3D12CommandQueue* q) : device(d), queue(q)
    {
        if (!device || !queue || queue->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT || !OnDevice(d, q) ||
            FAILED(d->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence))))
        {
            broken = true;
            status = "Daniel NR: DIRECT kuyruk/cihaz/fence doğrulanamadı";
        }
    }
    void ReleaseInputs()
    {
        recording.Reset(); colour.Reset(); motion.Reset(); depth.Reset(); exposure.Reset();
        pending = {};
    }
    void Poll()
    {
        if (!pending.queueSubmitted || !pending.fenceValue || broken) return;
        const auto completed = fence->GetCompletedValue();
        if (completed == UINT64_MAX)
        {
            broken = true;
            status = "Daniel NR: GPU cihazı kaybedildi; kaynaklar tutuluyor";
            return;
        }
        if (pending.CoveredBy(completed))
        {
            if (last.cookie == pending.cookie) last.fenceCompleted = true;
            ReleaseInputs();
        }
    }
    bool DestroyContext()
    {
        if (destroyFailed) return false;
        if (context && (!destroy || destroy(&context, nullptr) != FFX_API_RETURN_OK))
        {
            broken = true; destroyFailed = true;
            status = "Daniel NR: bağlam kapatılamadı; kaynaklar tutuluyor";
            return false;
        }
        context = nullptr; contextId = 0; reset = true; recreate = false;
        fast.Release(); output.Reset(); staging.Reset();
        return true;
    }
    bool EnsureContext(UINT w, UINT h, bool inverted, NrFrameReceipt* diagnostic = nullptr)
    {
        // The two placements may have different backend facades. Transfer ownership
        // only after the old context's queue fence, even if that facade is no
        // longer recording frames and therefore cannot poll its own fence.
        auto* previous = static_cast<Impl*>(contextOwner.load());
        if (previous && previous != this)
        {
            std::unique_lock lock(previous->mutex, std::try_to_lock);
            if (!lock.owns_lock()) return false;
            previous->Poll();
            // A live owner on another actual device cannot be evicted by a
            // candidate which merely reached preparation first.
            if(previous->active && !SameObject(previous->device.Get(),device.Get()))return false;
            if (previous->recording || !previous->DestroyContext())
            {
                status = "Daniel NR: önceki bağlamın GPU kaydı bekleniyor";
                return false;
            }
        }
        contextOwner.store(this);
        const uint32_t flags = inverted ? FFX_UPSCALE_ENABLE_DEPTH_INVERTED : 0;
        if (context && !recreate && upscale.maxRenderSize.width == w && upscale.maxRenderSize.height == h &&
            upscale.flags == flags) return true;
        if (!DestroyContext()) {
            if (diagnostic) diagnostic->SetError(status);
            return false;
        }
        create = CarrierExport<PfnFfxCreateContext>("ffxCreateContext");
        destroy = CarrierExport<PfnFfxDestroyContext>("ffxDestroyContext");
        dispatch = CarrierExport<PfnFfxDispatch>("ffxDispatch");
        bind = CarrierExport<LemmyFfxCopyBindFn>("LemmylevniFfxCopyBind");
        observe = CarrierExport<LemmyFfxCopyObserveFn>("LemmylevniFfxCopyObserve");
        if (!create || !destroy || !dispatch || !bind || !observe) {
            if (diagnostic) diagnostic->SetError("Taşıyıcıda gerekli public FFX işlevi bulunamadı");
            return false;
        }
        backend = {}; backend.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12; backend.device = device.Get();
        upscale = {}; upscale.header.type = FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE;
        upscale.header.pNext = &backend.header; upscale.maxRenderSize = {w, h}; upscale.maxUpscaleSize = {w, h};
        upscale.flags = flags;
        LemmyFfxCopyObservation observation;
        const auto created = create(&context, &upscale.header, nullptr);
        const bool canObserve = created == FFX_API_RETURN_OK && context;
        const auto observed = canObserve ? observe(&context, &observation) : NrFrameReceipt::NotCalled;
        if (!canObserve || observed != FFX_API_RETURN_OK || observation.moduleId != 1 || !observation.contextId)
        {
            if (diagnostic) {
                if (created != FFX_API_RETURN_OK) diagnostic->SetCode("ffxCreateContext", "FFX", created);
                else if (!context) diagnostic->SetError("Taşıyıcı boş bağlam döndürdü");
                else if (observed != FFX_API_RETURN_OK) diagnostic->SetCode("LemmylevniFfxCopyObserve(context)", "FFX", observed);
                else diagnostic->SetError("Taşıyıcı bağlam kimliği eşleşmedi");
            }
            DestroyContext();
            status = "Daniel NR: public FFX bağlamı doğrulanamadı";
            return false;
        }
        contextId = observation.contextId;
        return true;
    }
    bool Fit(ComPtr<ID3D12Resource>& image, DXGI_FORMAT format, UINT w, UINT h, bool uav,
             NrFrameReceipt* diagnostic = nullptr)
    {
        if (image && image->GetDesc().Format == format && image->GetDesc().Width == w &&
            image->GetDesc().Height == h) return true;
        D3D12_HEAP_PROPERTIES heap {};
        heap.Type = D3D12_HEAP_TYPE_DEFAULT;
        heap.CreationNodeMask = heap.VisibleNodeMask = 1;
        D3D12_RESOURCE_DESC d {};
        d.Dimension = D3D12_RESOURCE_DIMENSION_TEXTURE2D;
        d.Width = w; d.Height = h; d.DepthOrArraySize = 1; d.MipLevels = 1;
        d.Format = format; d.SampleDesc.Count = 1;
        d.Flags = uav ? D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS : D3D12_RESOURCE_FLAG_NONE;
        const auto hr = device->CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &d, ReadState, nullptr,
                                                        IID_PPV_ARGS(image.ReleaseAndGetAddressOf()));
        if (FAILED(hr) && diagnostic) diagnostic->SetCode("CreateCommittedResource", "HRESULT", static_cast<uint32_t>(hr));
        return SUCCEEDED(hr);
    }
    ID3D12Resource* PrepareColour(ID3D12GraphicsCommandList* list, const AmdPreSr::Frame& f, DXGI_FORMAT stageFormat)
    {
        ID3D12Resource* source = f.colour;
        auto state = f.colourState;
        if (stageFormat != DXGI_FORMAT_UNKNOWN)
        {
            Transition(list, source, state, D3D12_RESOURCE_STATE_COPY_SOURCE);
            Transition(list, staging.Get(), ReadState, D3D12_RESOURCE_STATE_COPY_DEST);
            D3D12_TEXTURE_COPY_LOCATION from {}, to {};
            from.pResource = source; to.pResource = staging.Get();
            from.Type = to.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
            const D3D12_BOX box {0, 0, 0, f.width, f.height, 1};
            list->CopyTextureRegion(&to, 0, 0, 0, &from, &box);
            Transition(list, staging.Get(), D3D12_RESOURCE_STATE_COPY_DEST, ReadState);
            Transition(list, source, D3D12_RESOURCE_STATE_COPY_SOURCE, state);
            source = staging.Get(); state = ReadState;
        }
        if (source->GetDesc().Format == ImageFormat && source->GetDesc().Width == f.width &&
            source->GetDesc().Height == f.height)
        {
            Transition(list, source, state, ReadState);
            return source;
        }
        // Mode 1 preserves numeric RGB and alpha. No resampling, tone map or transfer function.
        return convert->Run(list, source, state, f.width, f.height, 1, false);
    }
    bool OwnsList(ID3D12CommandList* list) const { return list && recording.Get() == list; }
    void Publish() { last = pending; }
};

DanielNrBackend::DanielNrBackend(ID3D12Device* device, ID3D12CommandQueue* queue, const std::filesystem::path&)
    : impl(std::make_unique<Impl>(device, queue)) {}
DanielNrBackend::~DanielNrBackend()
{
    // Includes abandoned/possibly submitted lists with no usable fence. The process
    // owns that bounded allocation until exit; destroying it here could free live GPU memory.
    if (!Shutdown()) (void)impl.release();
}
bool DanielNrBackend::Quiescent()
{
    std::lock_guard lock(impl->mutex);impl->Poll();
    return !impl->recording && !impl->broken && !impl->exiting;
}
void DanielNrBackend::SetActive(bool active)
{
    std::lock_guard lock(impl->mutex);impl->active=active;
}
bool DanielNrBackend::Rebind(ID3D12CommandQueue* queue)
{
    auto& s=*impl;std::lock_guard lock(s.mutex);s.Poll();
    if(SameObject(s.queue.Get(),queue))return !s.stopped && !s.broken;
    if(s.recording || s.broken || s.stopped || !queue ||
        queue->GetDesc().Type!=D3D12_COMMAND_LIST_TYPE_DIRECT || !OnDevice(s.device.Get(),queue))return false;
    std::unique_lock api(DanielRuntime::ApiMutex(),std::try_to_lock);
    if(!api.owns_lock() || !s.DestroyContext())return false;
    s.queue=queue;return true;
}
Live::Preparation DanielNrBackend::Prepare(const AmdPreSr::Frame& frame)
{
    using Result=Live::Preparation;
    auto& s=*impl;std::lock_guard lock(s.mutex);s.Poll();
    if(s.broken || s.stopped || s.exiting || !frame.width || !frame.height ||
        frame.width>16384 || frame.height>16384)return Result::Failed;
    if(s.recording || !DanielRuntime::NrReady())return Result::Deferred;
    std::unique_lock api(DanielRuntime::ApiMutex(),std::try_to_lock);
    if(!api.owns_lock())return Result::Deferred;
    if(!DanielRuntime::NrCarrierHooksReady())return Result::Failed;
    if(!Texture(frame.colour,s.device.Get(),frame.width,frame.height) ||
        !ColourFormat(frame.colour->GetDesc().Format))
    {
        s.status="Daniel NR: renk dokusu/boyut/cihaz desteklenmiyor";
        return Result::Failed;
    }
    if(std::chrono::steady_clock::now()<s.prepareRetryAfter)return Result::Deferred;
    // Only expensive context/resource preparation failures start this delay.
    // Changing source identity/layout does not bypass the per-backend bound;
    // a new valid layout waits at most the remaining 500 ms. Successful cached
    // preparation remains immediately available while the old owner drains.
    auto failed=[&]{
        s.prepareRetryAfter=std::chrono::steady_clock::now()+std::chrono::milliseconds(500);
        return Result::Failed;
    };
    // Preparation can run before the game's source recording is submitted.
    // A vendor dispatch is not a reversible readiness query: the pinned host
    // advances process-level GPU progress/history and records its completion
    // marker on that list. The public carrier destroy API provides no rollback
    // contract for that work.
    // Prepare only the validated carrier/resources here. Public substitution,
    // copy and completion are acknowledged by the actual owned submission.
    s.last={};
    const auto desc=frame.colour->GetDesc();
    auto stageFormat=StagingFormat(desc.Format);
    if(desc.Flags&D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE)
        stageFormat=stageFormat!=DXGI_FORMAT_UNKNOWN?stageFormat:desc.Format;
    try
    {
        if(!s.EnsureContext(frame.width,frame.height,frame.depthInverted))return failed();
        if(!s.Fit(s.output,ImageFormat,frame.width,frame.height,true) ||
            (stageFormat!=DXGI_FORMAT_UNKNOWN && !s.Fit(s.staging,stageFormat,frame.width,frame.height,false)))
        {
            s.status="Daniel NR: taşıyıcı kaynakları hazırlanamadı";
            return failed();
        }
        if((desc.Format!=ImageFormat || desc.Width!=frame.width || desc.Height!=frame.height) && !s.convert)
            s.convert=std::make_unique<AmdPreSr::ColorEncoding>(s.device.Get());
        s.prepareRetryAfter={};
        s.status="Daniel NR: taşıyıcı hazır, gerçek kayıt bekleniyor";
        return Result::Ready;
    }
    catch(const std::exception&)
    {
        s.status="Daniel NR: taşıyıcı kaynakları hazırlanamadı";
        return failed();
    }
}
ID3D12Resource* DanielNrBackend::Record(ID3D12GraphicsCommandList*, const AmdPreSr::Frame&, const AmdPreSr::Settings&)
{
    std::lock_guard guard(impl->mutex);
    impl->last = {};
    return nullptr;
}
ID3D12Resource* DanielNrBackend::RecordOwned(ID3D12GraphicsCommandList* list, const AmdPreSr::Frame& f,
                                              const AmdPreSr::Settings&)
{
    auto& s = *impl;
    if (s.exiting.load(std::memory_order_acquire)) return nullptr;
    std::lock_guard guard(s.mutex);
    s.Poll();
    s.recordDeferred=false;
    s.last = {}; // Every call owns its result; an earlier frame cannot authorize this one.
    s.last.listIdentity = reinterpret_cast<std::uintptr_t>(list);
    s.last.queueIdentity = reinterpret_cast<std::uintptr_t>(s.queue.Get());
    s.last.colourIdentity = reinterpret_cast<std::uintptr_t>(f.colour);
    s.last.colourState = f.colourState;
    s.last.renderWidth = f.width;
    s.last.renderHeight = f.height;
    s.last.stage = NrRecordStage::RuntimeReady;
    if (s.stopped || s.broken || !DanielRuntime::NrReady() ||
        std::chrono::steady_clock::now() < s.retryAfter) return nullptr;
    if (s.recording)
    {
        s.last.stage = NrRecordStage::WaitPriorSubmission;
        s.recordDeferred=true;
        s.status = "Daniel NR: önceki komut listesinin gönderimi/fence bekleniyor";
        return nullptr;
    }
    s.last.stage = NrRecordStage::AcquireCarrier;
    std::unique_lock api(DanielRuntime::ApiMutex(), std::try_to_lock);
    if (!api.owns_lock() || !DanielRuntime::NrCarrierHooksReady())
    {
        s.recordDeferred=!api.owns_lock();
        s.status = "Daniel NR: public taşıyıcı hazır değil veya host meşgul";
        return nullptr;
    }
    s.last.stage = NrRecordStage::ValidateResources;
    bool owned = false;
    auto recordException = [&](const char* detail, const char* type) {
        auto& receipt = owned ? s.pending : s.last;
        receipt.SetError(detail, type);
        if (owned) { receipt.mustDiscard = true; s.Publish(); }
        s.status = "Daniel NR: kaynak hazırlama veya kayıt başarısız";
    };
    try
    {
        if (!list || list->GetType() != D3D12_COMMAND_LIST_TYPE_DIRECT || !OnDevice(s.device.Get(), list) ||
            !f.width || !f.height || f.width > 16384 || f.height > 16384 || !f.colour)
        {
            s.status = "Daniel NR: komut listesi/renk dokusu/boyut/cihaz desteklenmiyor";
            s.last.SetError(s.status);
            return nullptr;
        }
        const auto desc = f.colour->GetDesc();
        s.last.allocationWidth = desc.Width; s.last.allocationHeight = desc.Height;
        s.last.format = desc.Format; s.last.flags = desc.Flags; s.last.sampleCount = desc.SampleDesc.Count;
        if (!Texture(f.colour, s.device.Get(), f.width, f.height) || !ColourFormat(desc.Format))
        {
            s.status = "Daniel NR: renk dokusu/boyut/cihaz desteklenmiyor";
            s.last.SetError(s.status);
            return nullptr;
        }
        auto stageFormat = StagingFormat(desc.Format);
        if (desc.Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE)
            stageFormat = stageFormat != DXGI_FORMAT_UNKNOWN ? stageFormat : desc.Format;
        const bool convert = desc.Format != ImageFormat || desc.Width != f.width || desc.Height != f.height;
        s.last.stage = NrRecordStage::ResolveQueue;
        if (!DanielRuntime::Gpu::TrackNrList(list, s.queue.Get()))
        {
            s.recordDeferred=true;
            s.status = "Daniel NR: ortak NR/FG kuyruk sırası doğrulanamadı";
            return nullptr;
        }
        struct Reservation {Impl& state;ID3D12GraphicsCommandList* list;
            ~Reservation(){if(!state.recording)DanielRuntime::Gpu::CancelNrList(list);}} reservation{s,list};
        s.last.stage = NrRecordStage::PrepareContext;
        if (!s.EnsureContext(f.width, f.height, f.depthInverted, &s.last)) return nullptr;
        s.last.contextGeneration = s.contextId;
        s.last.stage = NrRecordStage::PrepareOutput;
        if (!s.Fit(s.output, ImageFormat, f.width, f.height, true, &s.last)) return nullptr;
        if (stageFormat != DXGI_FORMAT_UNKNOWN) {
            s.last.stage = NrRecordStage::PrepareStaging;
            if (!s.Fit(s.staging, stageFormat, f.width, f.height, false, &s.last)) return nullptr;
        }
        if (convert && !s.convert) {
            s.last.stage = NrRecordStage::CreateConversion;
            s.convert = std::make_unique<AmdPreSr::ColorEncoding>(s.device.Get());
        }
        s.recording = list;
        owned = true;
        s.pending = s.last;
        s.pending.cookie = ++nextCookie;
        s.pending.mustDiscard = true;
        s.pending.stage = NrRecordStage::PrepareGuides;
        s.colour = f.colour;
        // Do not describe low-resolution/mismatched guides as full-size guides.
        // The host receives null descriptors for absent inputs exactly as supplied.
        auto guide = [&](ID3D12Resource* r, UINT w, UINT h) -> ID3D12Resource* {
            if (!r || r == f.colour || !Texture(r, s.device.Get(), w, h) ||
                (r->GetDesc().Flags & D3D12_RESOURCE_FLAG_DENY_SHADER_RESOURCE)) return nullptr;
            return r;
        };
        s.motion = guide(f.motion, f.width, f.height);
        s.depth = f.depth == f.motion ? nullptr : guide(f.depth, f.width, f.height);
        s.exposure = f.exposure == f.motion || f.exposure == f.depth ? nullptr : guide(f.exposure, 1, 1);
        s.pending.stage = NrRecordStage::PrepareColour;
        auto* source = s.PrepareColour(list, f, stageFormat);
        s.pending.stage = NrRecordStage::Bind;
        const auto bound = s.bind(&s.context, s.pending.cookie, source, s.output.Get(), list);
        if (bound != FFX_API_RETURN_OK)
        {
            s.pending.SetCode("LemmylevniFfxCopyBind", "FFX", bound);
            s.status = "Daniel NR: taşıyıcı kayıt bağlantısı reddedildi"; s.Publish(); return nullptr;
        }
        s.pending.stage = NrRecordStage::TransitionInputs;
        Transition(list, s.motion.Get(), f.motionState, ReadState);
        Transition(list, s.depth.Get(), f.depthState, ReadState);
        Transition(list, s.exposure.Get(), f.exposureState, ReadState);
        Transition(list, s.output.Get(), ReadState, D3D12_RESOURCE_STATE_UNORDERED_ACCESS);
        s.pending.stage = NrRecordStage::PrepareDispatch;
        ffxDispatchDescUpscale d {};
        d.header.type = FFX_API_DISPATCH_DESC_TYPE_UPSCALE;
        d.commandList = list; d.color = ffxApiGetResourceDX12(source);
        d.output = ffxApiGetResourceDX12(s.output.Get(), FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);
        d.depth = ffxApiGetResourceDX12(s.depth.Get());
        d.motionVectors = ffxApiGetResourceDX12(s.motion.Get());
        d.exposure = ffxApiGetResourceDX12(s.exposure.Get());
        d.renderSize = d.upscaleSize = {f.width, f.height};
        d.motionVectorScale = {f.motionScaleX, f.motionScaleY};
        d.jitterOffset = {f.jitterX, f.jitterY};
        d.preExposure = std::isfinite(f.preExposure) && f.preExposure > 0 ? f.preExposure : 1;
        const auto now = std::chrono::steady_clock::now();
        d.frameTimeDelta = s.lastFrame.time_since_epoch().count() ?
            std::chrono::duration<float, std::milli>(now - s.lastFrame).count() : 0;
        d.reset = f.reset || s.reset;
        d.cameraNear = .1f; d.cameraFar = 1000.f; d.cameraFovAngleVertical = 1; d.viewSpaceToMetersFactor = 1;
        const auto startRequest = DanielRuntime::CommittedNrFastRequest();
        s.pending.stage = NrRecordStage::Dispatch;
        s.pending.dispatchState = NrDispatchState::Entered;
        s.pending.ReturnedDispatch(s.dispatch(&s.context, &d.header));
        if (!s.pending.apiAccepted)
        {
            s.status = "Daniel NR: taşıyıcı dispatch çağrısını reddetti";
            s.pending.SetError(s.status);
            s.Publish(); return nullptr;
        }
        s.pending.stage = NrRecordStage::Observe;
        LemmyFfxCopyObservation o;
        const auto observed = s.observe(&s.context, &o);
        if (observed != FFX_API_RETURN_OK || o.moduleId != 1 ||
            !s.pending.Matches(o.frameCookie, o.contextId, reinterpret_cast<std::uintptr_t>(list),
                               reinterpret_cast<std::uintptr_t>(s.queue.Get())) ||
            (o.sourceSubstituted && !DanielRuntime::IsHostCaller(reinterpret_cast<const void*>(o.dispatchCaller))) ||
            o.width != f.width || o.height != f.height || o.lastResult != FFX_API_RETURN_OK || !o.copyRecorded)
        {
            s.status = "Daniel NR: public kayıt eksik; liste atılmalı";
            if (observed != FFX_API_RETURN_OK) s.pending.SetCode("LemmylevniFfxCopyObserve", "FFX", observed);
            else if (o.lastResult != FFX_API_RETURN_OK) s.pending.SetCode("observation.lastResult", "FFX", o.lastResult);
            else s.pending.SetError("Kaynak, bağlam, çağıran, boyut veya kopya doğrulanamadı");
            s.Publish(); return nullptr;
        }
        s.pending.stage = NrRecordStage::TransitionOutputs;
        Transition(list, s.output.Get(), D3D12_RESOURCE_STATE_UNORDERED_ACCESS, ReadState);
        Transition(list, s.exposure.Get(), ReadState, f.exposureState);
        Transition(list, s.depth.Get(), ReadState, f.depthState);
        Transition(list, s.motion.Get(), ReadState, f.motionState);
        s.pending.copyRecorded = true; s.pending.sourceSubstituted = o.sourceSubstituted != 0;
        s.pending.mustDiscard = false; s.lastFrame = now; s.reset = false;
        s.status = s.pending.HasPublicOutput() ? "Daniel NR: host kaynak değişimi ve kopya kaydedildi"
                                              : "Daniel NR: host kaynak değişimi bekleniyor";
        auto* result = s.pending.HasPublicOutput() ? s.output.Get() : nullptr;
        s.pending.stage = NrRecordStage::OptionalFilter;
        const auto request = DanielRuntime::CommittedNrFastRequest();
        if (request.strength > 1.f)
        {
            const char* detail = "Son kayıtta aynı kare için Daniel çıktısı doğrulanamadı.";
            if (result && !request.Covers(startRequest))
                detail = "Geçiş isteği bu kayıt sırasında değişti; hızlı filtre sonraki kareyi bekliyor.";
            else if (result && DanielFast::AliasesFrame(s.fast.Target(), f, source, result, SameObject))
                detail = "Hızlı filtre hedefi bu karede girdi olarak kullanıldı; Daniel çıktısı korundu.";
            else if (DanielFast::Eligible(s.pending, f.danielEncodedSdr, request.strength))
            {
                // Setup returns before recording any optional commands on failure.
                // The backend owns all intermediate allocations while recording is pending.
                auto* enhanced = now >= s.fastRetryAfter
                    ? s.fast.Record(s.device.Get(), list, source, result, f.width, f.height, request.strength) : nullptr;
                if (enhanced) {
                    result = enhanced;
                    detail = "Son doğrulanmış karede hızlı filtre komutları kaydedildi.";
                } else {
                    if (now >= s.fastRetryAfter) s.fastRetryAfter = now + std::chrono::seconds(2);
                    detail = "Son karede hızlı filtre hazırlanamadı; tek geçiş istenen Daniel çıktısı korundu.";
                }
            }
            else if (result)
                detail = "Son karede SDR renk kodlaması doğrulanamadı; tek geçiş istenen Daniel çıktısı korundu.";
            s.status = detail;
            DanielRuntime::Shared::lastFastRecording.store(detail);
        }
        else s.fast.Release();
        s.pending.stage = NrRecordStage::RestoreColour;
        if (source == f.colour) Transition(list, f.colour, ReadState, f.colourState);
        s.pending.stage = NrRecordStage::Complete;
        s.Publish();
        return result;
    }
    catch (const std::exception& e) { recordException(e.what(), typeid(e).name()); }
    catch (...) { recordException("bilinmeyen C++ istisnası", "bilinmeyen"); }
    return nullptr;
}
NrFrameReceipt DanielNrBackend::LastReceipt() const
{
    std::lock_guard guard(impl->mutex); impl->Poll(); return impl->last;
}
bool DanielNrBackend::MustDiscard(ID3D12CommandList* list) const
{
    std::lock_guard guard(impl->mutex); return impl->OwnsList(list) && impl->pending.mustDiscard;
}
void DanielNrBackend::DiscardRecorded(ID3D12CommandList* list)
{
    std::lock_guard guard(impl->mutex);
    if (impl->OwnsList(list) && !impl->pending.queueSubmitted)
    {
        DanielRuntime::Gpu::CancelNrList(impl->recording.Get());
        // The vendor may have advanced CPU-side resource/history state even
        // though none of its GPU commands were executed. Recreate after discard.
        if (impl->pending.mustDiscard)
        {
            impl->retryAfter = std::chrono::steady_clock::now() + std::chrono::seconds(1);
            impl->status = "Daniel NR: eksik kayıt atıldı; bağlam yeniden kurulacak";
        }
        impl->recreate = true;
        impl->ReleaseInputs(); impl->last = {}; impl->reset = true;
    }
}
int DanielNrBackend::PendingListIndex(UINT n, ID3D12CommandList* const* lists) const
{
    std::lock_guard guard(impl->mutex);
    if (impl->pending.queueSubmitted || impl->pending.mustDiscard) return -1;
    return FindList(impl->recording.Get(), n, lists);
}
void DanielNrBackend::Submitting(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*) {}
void DanielNrBackend::Submitted(ID3D12CommandQueue* queue, UINT n, ID3D12CommandList* const* lists)
{
    auto& s = *impl; std::lock_guard guard(s.mutex);
    if (s.pending.queueSubmitted || FindList(s.recording.Get(), n, lists) < 0) return;
    s.pending.queueSubmitted = true;
    if (s.pending.mustDiscard || !SameObject(queue, s.queue.Get()) || s.nextFence >= UINT64_MAX - 1 ||
        FAILED(queue->Signal(s.fence.Get(), ++s.nextFence)))
    {
        s.broken = true;
        s.status = "Daniel NR: gönderim/fence doğrulanamadı; kaynaklar tutuluyor";
    }
    else s.pending.fenceValue = s.nextFence;
    if (s.last.cookie == s.pending.cookie) s.Publish();
}
void DanielNrBackend::TraceBoundary(const std::string&) {}
bool DanielNrBackend::Shutdown()
{
    auto& s = *impl;
    if (s.exiting.load(std::memory_order_acquire)) return false;
    std::lock_guard guard(s.mutex);
    s.Poll();
    if (s.recording) return false; // Caller may retry after its queue drains.
    std::unique_lock api(DanielRuntime::ApiMutex(), std::try_to_lock);
    if (!api.owns_lock() || !s.DestroyContext()) return false;
    s.stopped = true; // A refused migration leaves the original queue usable.
    void* expected = &s;
    contextOwner.compare_exchange_strong(expected, nullptr);
    // Deferred application callbacks may still reference this stopped facade.
    // Once its covering fence and context teardown succeeded they need no GPU objects.
    s.convert.reset(); s.fence.Reset(); s.queue.Reset(); s.device.Reset();
    return true;
}
void DanielNrBackend::OnProcessExit()
{
    // Do not enter the host or release resources from a process-detach hook.
    impl->exiting.store(true, std::memory_order_release);
}
void DanielNrBackend::InvalidateHistory() { std::lock_guard guard(impl->mutex); impl->reset = true; }
std::string DanielNrBackend::Status() const { return RuntimeStatus(); }
std::string DanielNrBackend::RuntimeStatus() const
{
    std::lock_guard guard(impl->mutex); return DanielRuntime::NrReady() ? impl->status : DanielRuntime::NrStatus();
}
bool DanielNrBackend::GraphicsRestartNeeded(UINT) const { return DanielRuntime::NrSettingsRestartNeeded(); }
} // namespace DlssNr::Backend
