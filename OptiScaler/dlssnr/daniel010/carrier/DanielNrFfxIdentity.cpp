#define WIN32_LEAN_AND_MEAN
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <wrl/client.h>
#include <mutex>
#include <new>
#include <set>
#include <utility>
#include <intrin.h>
#include <cmath>
#include "DanielNrCopyPolicy.h"
#include "DanielNrFfxApi.h"
#include "sdk/upscalers/include/ffx_upscale.h"
#include "sdk/api/include/dx12/ffx_api_dx12.h"

#ifndef LEMMY_COPY_MODULE_ID
#define LEMMY_COPY_MODULE_ID 1
#endif
using Microsoft::WRL::ComPtr;
namespace
{
constexpr std::uint64_t Version = 0x4c454d4d59000001ull;
constexpr char Name[] = "Lemmylevni public FFX identity copy adapter 2.3.6 (not AMD FSR)";
struct Context
{
    ComPtr<ID3D12Device> device;
    unsigned width = 0, height = 0;
    // This temporary reference covers the current recording only. Before rebinding,
    // the backend retains its own source reference through the submitted job's fence.
    ComPtr<ID3D12Resource> recordedSource;
    bool armed = false;
    ComPtr<IUnknown> expectedSource, expectedTarget;
    void* expectedList = nullptr;
    LemmyFfxCopyObservation observation;
};
std::mutex mutex;
std::set<Context*> live;
std::uint64_t nextId = 0;
Context* Owned(ffxContext* h)
{
    if (!h || !*h)
        return nullptr;
    auto* p = static_cast<Context*>(*h);
    return live.contains(p) ? p : nullptr;
}
// Only IUnknown has a stable COM identity across interfaces on the same resource.
ComPtr<IUnknown> ResourceIdentity(ID3D12Resource* resource)
{
    ComPtr<IUnknown> identity;
    if (!resource || FAILED(resource->QueryInterface(IID_PPV_ARGS(&identity))))
        return {};
    return identity;
}
bool SameDevice(ID3D12Device* wanted, ID3D12DeviceChild* child)
{
    ComPtr<ID3D12Device> actual;
    ComPtr<IUnknown> a, b;
    return child && SUCCEEDED(child->GetDevice(IID_PPV_ARGS(&actual))) &&
           SUCCEEDED(wanted->QueryInterface(IID_PPV_ARGS(&a))) && SUCCEEDED(actual->QueryInterface(IID_PPV_ARGS(&b))) &&
           a.Get() == b.Get();
}
bool State(std::uint32_t s, D3D12_RESOURCE_STATES& out)
{
    switch (s)
    {
    case FFX_API_RESOURCE_STATE_COMMON:
    case FFX_API_RESOURCE_STATE_PRESENT:
        out = D3D12_RESOURCE_STATE_COMMON;
        return true;
    case FFX_API_RESOURCE_STATE_UNORDERED_ACCESS:
        out = D3D12_RESOURCE_STATE_UNORDERED_ACCESS;
        return true;
    case FFX_API_RESOURCE_STATE_COMPUTE_READ:
        out = D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        return true;
    case FFX_API_RESOURCE_STATE_PIXEL_READ:
        out = D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE;
        return true;
    case FFX_API_RESOURCE_STATE_PIXEL_COMPUTE_READ:
        out = D3D12_RESOURCE_STATE_PIXEL_SHADER_RESOURCE | D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        return true;
    case FFX_API_RESOURCE_STATE_COPY_SRC:
        out = D3D12_RESOURCE_STATE_COPY_SOURCE;
        return true;
    case FFX_API_RESOURCE_STATE_COPY_DEST:
        out = D3D12_RESOURCE_STATE_COPY_DEST;
        return true;
    case FFX_API_RESOURCE_STATE_GENERIC_READ:
        out = D3D12_RESOURCE_STATE_COPY_SOURCE | D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
        return true;
    default:
        return false;
    }
}
void Barrier(ID3D12GraphicsCommandList* list, ID3D12Resource* r, D3D12_RESOURCE_STATES before,
             D3D12_RESOURCE_STATES after)
{
    if (before == after)
        return;
    D3D12_RESOURCE_BARRIER b {};
    b.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    b.Transition = { r, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, before, after };
    list->ResourceBarrier(1, &b);
}
LemmyFfxCopy::Shape Shape(const D3D12_RESOURCE_DESC& d)
{
    return { static_cast<unsigned>(d.Width),
             d.Height,
             static_cast<unsigned>(d.Format),
             d.MipLevels,
             d.DepthOrArraySize,
             d.SampleDesc.Count };
}
} // namespace

extern "C" __declspec(dllexport) const char* LemmylevniFfxCopyIdentity() { return Name; }
extern "C" __declspec(dllexport) std::uint32_t LemmylevniFfxCopyBind(ffxContext* h, std::uint64_t cookie, void* source,
                                                                     void* target, void* list)
{
    std::lock_guard lock(mutex);
    auto* c = Owned(h);
    if (!c)
        return FFX_API_RETURN_ERROR_PARAMETER;
    c->armed = false;
    c->expectedSource.Reset();
    c->expectedTarget.Reset();
    c->observation.dispatchCaller = 0;
    c->observation.frameCookie = 0;
    c->observation.copyRecorded = 0;
    c->observation.sourceSubstituted = 0;
    if (!cookie || !list)
        return FFX_API_RETURN_ERROR_PARAMETER;
    auto src = ResourceIdentity(static_cast<ID3D12Resource*>(source));
    auto dst = ResourceIdentity(static_cast<ID3D12Resource*>(target));
    if (!src || !dst || src.Get() == dst.Get())
        return FFX_API_RETURN_ERROR_PARAMETER;
    c->recordedSource.Reset();
    c->expectedSource = std::move(src);
    c->expectedTarget = std::move(dst);
    c->armed = true;
    c->expectedList = list;
    c->observation.frameCookie = cookie;
    return FFX_API_RETURN_OK;
}
extern "C" __declspec(dllexport) std::uint32_t LemmylevniFfxCopyObserve(ffxContext* h, LemmyFfxCopyObservation* out)
{
    std::lock_guard lock(mutex);
    auto* c = Owned(h);
    if (!c || !out || out->size != sizeof(*out) || out->abi != 2)
        return FFX_API_RETURN_ERROR_PARAMETER;
    *out = c->observation;
    return FFX_API_RETURN_OK;
}
extern "C" __declspec(dllexport) std::uint32_t
LemmylevniFfxCopyRetainSource(ffxContext* h, std::uint64_t contextId, std::uint64_t cookie, void* list, void** out)
{
    if (!out)
        return FFX_API_RETURN_ERROR_PARAMETER;
    *out = nullptr;
    std::lock_guard lock(mutex);
    auto* c = Owned(h);
    if (!c || !contextId || !cookie || !list || c->observation.contextId != contextId ||
        c->observation.frameCookie != cookie || c->expectedList != list || !c->observation.copyRecorded ||
        c->observation.lastResult != FFX_API_RETURN_OK || !c->recordedSource)
        return FFX_API_RETURN_ERROR_PARAMETER;
    auto* source = c->recordedSource.Get();
    source->AddRef();
    *out = source;
    return FFX_API_RETURN_OK;
}
extern "C" ffxReturnCode_t ffxCreateContext(ffxContext* h, ffxCreateContextDescHeader* head,
                                            const ffxAllocationCallbacks* mem)
{
    if (!h || *h || !head || mem)
        return FFX_API_RETURN_ERROR_PARAMETER;
    const ffxCreateContextDescUpscale* upscale = nullptr;
    ID3D12Device* device = nullptr;
    unsigned count = 0;
    for (auto* p = head; p; p = p->pNext)
    {
        if (++count > 8)
            return FFX_API_RETURN_ERROR_PARAMETER;
        if (p->type == FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE)
        {
            if (upscale)
                return FFX_API_RETURN_ERROR_PARAMETER;
            upscale = reinterpret_cast<const ffxCreateContextDescUpscale*>(p);
        }
        else if (p->type == FFX_API_CREATE_CONTEXT_DESC_TYPE_BACKEND_DX12)
        {
            if (device)
                return FFX_API_RETURN_ERROR_PARAMETER;
            device = reinterpret_cast<const ffxCreateBackendDX12Desc*>(p)->device;
        }
        else if (p->type == FFX_API_DESC_TYPE_OVERRIDE_VERSION)
        {
            if (reinterpret_cast<const ffxOverrideVersion*>(p)->versionId != Version)
                return FFX_API_RETURN_NO_PROVIDER;
        }
        else if (p->type != FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE_VERSION)
            return FFX_API_RETURN_ERROR_UNKNOWN_DESCTYPE;
    }
    if (!upscale || !device || !upscale->maxRenderSize.width || !upscale->maxRenderSize.height ||
        upscale->maxRenderSize.width != upscale->maxUpscaleSize.width ||
        upscale->maxRenderSize.height != upscale->maxUpscaleSize.height || upscale->maxRenderSize.width > 16384 ||
        upscale->maxRenderSize.height > 16384)
        return FFX_API_RETURN_ERROR_PARAMETER;
    try
    {
        std::lock_guard lock(mutex);
        auto* c = new Context;
        c->device = device;
        c->width = upscale->maxRenderSize.width;
        c->height = upscale->maxRenderSize.height;
        c->observation.contextId = ++nextId;
        c->observation.moduleId = LEMMY_COPY_MODULE_ID;
        try
        {
            live.insert(c);
        }
        catch (...)
        {
            delete c;
            throw;
        }
        *h = c;
        return FFX_API_RETURN_OK;
    }
    catch (...)
    {
        return FFX_API_RETURN_ERROR_MEMORY;
    }
}
extern "C" ffxReturnCode_t ffxDestroyContext(ffxContext* h, const ffxAllocationCallbacks* mem)
{
    std::lock_guard lock(mutex);
    auto* c = Owned(h);
    if (!c || mem)
        return FFX_API_RETURN_ERROR_PARAMETER;
    live.erase(c);
    delete c;
    *h = nullptr;
    return FFX_API_RETURN_OK;
}
extern "C" ffxReturnCode_t ffxConfigure(ffxContext* h, const ffxConfigureDescHeader* d)
{
    if (!d)
        return FFX_API_RETURN_ERROR_PARAMETER;
    if (!h &&
        (d->type == FFX_API_CONFIGURE_DESC_TYPE_GLOBALDEBUG1 || d->type == FFX_API_CONFIGURE_DESC_TYPE_GLOBALDEBUG))
        return FFX_API_RETURN_OK;
    return FFX_API_RETURN_ERROR_UNKNOWN_DESCTYPE;
}
extern "C" ffxReturnCode_t ffxQuery(ffxContext* h, ffxQueryDescHeader* d)
{
    if (!d)
        return FFX_API_RETURN_ERROR_PARAMETER;
    std::lock_guard lock(mutex);
    if (d->type == FFX_API_QUERY_DESC_TYPE_GET_VERSIONS)
    {
        auto* q = reinterpret_cast<ffxQueryDescGetVersions*>(d);
        if (!q->outputCount || q->createDescType != FFX_API_CREATE_CONTEXT_DESC_TYPE_UPSCALE)
            return FFX_API_RETURN_ERROR_PARAMETER;
        const auto capacity = *q->outputCount;
        *q->outputCount = 1;
        if (capacity)
        {
            if (q->versionIds)
                q->versionIds[0] = Version;
            if (q->versionNames)
                q->versionNames[0] = Name;
        }
        return FFX_API_RETURN_OK;
    }
    if (d->type == FFX_API_QUERY_DESC_TYPE_GET_PROVIDER_VERSION)
    {
        auto* q = reinterpret_cast<ffxQueryGetProviderVersion*>(d);
        q->versionId = 0;
        q->versionName = nullptr;
        if (!Owned(h))
            return FFX_API_RETURN_ERROR_PARAMETER;
        q->versionId = Version;
        q->versionName = Name;
        return FFX_API_RETURN_OK;
    }
    return FFX_API_RETURN_ERROR_UNKNOWN_DESCTYPE;
}
extern "C" ffxReturnCode_t ffxDispatch(ffxContext* h, const ffxDispatchDescHeader* head)
{
    std::lock_guard lock(mutex);
    auto* c = Owned(h);
    if (!c || !head)
        return FFX_API_RETURN_ERROR_PARAMETER;
    auto fail = [&](ffxReturnCode_t v)
    {
        c->observation.lastResult = v;
        return v;
    };
    if (head->type != FFX_API_DISPATCH_DESC_TYPE_UPSCALE || head->pNext)
        return fail(FFX_API_RETURN_ERROR_UNKNOWN_DESCTYPE);
    const auto& d = *reinterpret_cast<const ffxDispatchDescUpscale*>(head);
    if (!c->armed || d.commandList != c->expectedList)
        return fail(FFX_API_RETURN_ERROR_PARAMETER);
    c->observation.dispatchCaller = reinterpret_cast<std::uintptr_t>(_ReturnAddress());
    c->armed = false;
    ++c->observation.dispatches;
    c->observation.copyRecorded = 0;
    auto* list = static_cast<ID3D12GraphicsCommandList*>(d.commandList);
    auto* source = static_cast<ID3D12Resource*>(d.color.resource);
    auto* target = static_cast<ID3D12Resource*>(d.output.resource);
    auto boundSource = std::move(c->expectedSource), boundTarget = std::move(c->expectedTarget);
    auto sourceIdentity = ResourceIdentity(source), targetIdentity = ResourceIdentity(target);
    if (!sourceIdentity || !targetIdentity || targetIdentity.Get() != boundTarget.Get() ||
        sourceIdentity.Get() == targetIdentity.Get())
        return fail(FFX_API_RETURN_ERROR_PARAMETER);
    if (d.enableSharpening || d.sharpness != 0 || !std::isfinite(d.jitterOffset.x) ||
        !std::isfinite(d.jitterOffset.y) || !SameDevice(c->device.Get(), list) ||
        !SameDevice(c->device.Get(), source) || !SameDevice(c->device.Get(), target) ||
        list->GetType() != D3D12_COMMAND_LIST_TYPE_DIRECT)
        return fail(FFX_API_RETURN_ERROR_PARAMETER);
    const auto a = source->GetDesc(), b = target->GetDesc();
    if (a.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D || b.Dimension != D3D12_RESOURCE_DIMENSION_TEXTURE2D ||
        a.Width > UINT32_MAX || b.Width > UINT32_MAX || a.Format != DXGI_FORMAT_R16G16B16A16_FLOAT ||
        d.renderSize.width > c->width || d.renderSize.height > c->height ||
        LemmyFfxCopy::Admit(Shape(a), Shape(b), d.renderSize.width, d.renderSize.height, d.upscaleSize.width,
                            d.upscaleSize.height) != LemmyFfxCopy::Admission::Copy)
        return fail(FFX_API_RETURN_ERROR_PARAMETER);
    D3D12_RESOURCE_STATES beforeSource, beforeTarget;
    if (!State(d.color.state, beforeSource) || !State(d.output.state, beforeTarget))
        return fail(FFX_API_RETURN_ERROR_PARAMETER);
    c->observation.sourceSubstituted = sourceIdentity.Get() != boundSource.Get();
    c->observation.width = d.renderSize.width;
    c->observation.height = d.renderSize.height;
#ifndef LEMMY_COPY_MUTANT_NO_COPY
    c->recordedSource = source;
    Barrier(list, source, beforeSource, D3D12_RESOURCE_STATE_COPY_SOURCE);
    Barrier(list, target, beforeTarget, D3D12_RESOURCE_STATE_COPY_DEST);
    D3D12_TEXTURE_COPY_LOCATION from {}, to {};
    from.pResource = source;
    from.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
    to.pResource = target;
    to.Type = D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX;
    const D3D12_BOX box { 0, 0, 0, d.renderSize.width, d.renderSize.height, 1 };
    list->CopyTextureRegion(&to, 0, 0, 0, &from, &box);
    Barrier(list, target, D3D12_RESOURCE_STATE_COPY_DEST, beforeTarget);
    Barrier(list, source, D3D12_RESOURCE_STATE_COPY_SOURCE, beforeSource);
    c->observation.copyRecorded = 1;
    ++c->observation.copiesRecorded;
#endif
    return fail(FFX_API_RETURN_OK);
}
