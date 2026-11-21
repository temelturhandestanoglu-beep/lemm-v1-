#include "backend.h"
#include "DanielRuntime.h"
#include <cstdio>
#include <cstring>
#include <memory>
#include <unordered_map>

void Require(bool ok, const char* reason)
{
    if (ok) return;
    std::fprintf(stderr, "validation failure: %s\n", reason);
    std::fflush(stderr);
    throw std::runtime_error(reason);
}
void Hr(HRESULT result, const char* operation)
{
    if (SUCCEEDED(result)) return;
    std::fprintf(stderr, "HRESULT failure: %s hr=0x%08x\n", operation, unsigned(result));
    std::fflush(stderr);
    throw std::runtime_error(std::format("{} hr=0x{:08x}", operation, unsigned(result)));
}
uintptr_t Identity(IUnknown* value)
{
    if (!value) return 0;
    ComPtr<IUnknown> unknown;
    Hr(value->QueryInterface(IID_PPV_ARGS(&unknown)), "QI(IUnknown)");
    return reinterpret_cast<uintptr_t>(unknown.Get());
}
D3D12_RESOURCE_BARRIER Transition(ID3D12Resource* resource, D3D12_RESOURCE_STATES pre, D3D12_RESOURCE_STATES post)
{
    D3D12_RESOURCE_BARRIER barrier{};
    barrier.Type = D3D12_RESOURCE_BARRIER_TYPE_TRANSITION;
    barrier.Transition = {resource, D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES, pre, post};
    return barrier;
}
void Clear(ID3D12GraphicsCommandList* list, D3D12_CPU_DESCRIPTOR_HANDLE rtv, unsigned r, unsigned g,
           unsigned b, const D3D12_RECT* rect)
{
    float color[] = {r / 255.f, g / 255.f, b / 255.f, 1.f};
    list->ClearRenderTargetView(rtv, color, rect ? 1 : 0, rect);
}
void ScenePosition(unsigned frame, int slot, unsigned w, unsigned h, LONG& x, LONG& y)
{
    x = 8 + (frame * 17u + (slot + 1) * 7u) % (w - 32);
    y = slot < 0 ? 20 : 55 + (frame * 7u + unsigned(slot) * 3u) % (h - 95);
}
void RenderSource(ID3D12GraphicsCommandList* list, D3D12_CPU_DESCRIPTOR_HANDLE rtv,
                  unsigned frame, unsigned generation, char chain, unsigned w, unsigned h)
{
    Clear(list, rtv, 12, 22, 32);
    D3D12_RECT stamp{1, 1, 5, 5};
    Clear(list, rtv, frame & 255, chain == 'A' ? 17 : 34, generation & 255, &stamp);
    LONG x, y;
    ScenePosition(frame, -1, w, h, x, y);
    D3D12_RECT shape{x, y, x + 14, y + 10};
    Clear(list, rtv, frame & 255, 142, 50, &shape);
}

Receipt lastPacket;
unsigned backendCalls = 0;
namespace {
std::unordered_map<const NVSDK_NGX_Handle*, Context*> features;

Result NVSDK_CONV Init(unsigned long long, const wchar_t*, ID3D12Device* d,
                       const NVSDK_NGX_FeatureCommonInfo*, NVSDK_NGX_Version) { return d ? Success : NVSDK_NGX_Result_Fail; }
Result NVSDK_CONV Capabilities(NVSDK_NGX_Parameter** out)
{
    auto p = std::make_unique<Parameters>();
    p->Set("FrameGeneration.Available", 1);
    p->Set("DLSSG.MultiFrameCountMax", 5);
    *out = p.release();
    return Success;
}
Result NVSDK_CONV Destroy(NVSDK_NGX_Parameter* p) { delete static_cast<Parameters*>(p); return Success; }
Result NVSDK_CONV GetInt(NVSDK_NGX_Parameter* p, const char* k, int* v) { return p->Get(k, v); }
Result NVSDK_CONV GetVoid(NVSDK_NGX_Parameter* p, const char* k, void** v) { return p->Get(k, v); }
Result NVSDK_CONV Scratch(NVSDK_NGX_Feature, const NVSDK_NGX_Parameter*, size_t* out) { *out = 0; return Success; }
Result NVSDK_CONV Create(ID3D12GraphicsCommandList* list, NVSDK_NGX_Feature, NVSDK_NGX_Parameter* p, NVSDK_NGX_Handle** out)
{
    void* context = nullptr;
    Require(list && p->Get("GameSim.Context", &context) == Success && context, "missing creation context");
    static unsigned serial = 0;
    *out = new NVSDK_NGX_Handle{++serial};
    features.emplace(*out, static_cast<Context*>(context));
    return Success;
}
Result NVSDK_CONV Release(NVSDK_NGX_Handle* h)
{
    Require(features.erase(h) == 1, "unknown feature released");
    delete h;
    return Success;
}
Result NVSDK_CONV Shutdown(ID3D12Device*) { return Success; }

Result NVSDK_CONV Evaluate(ID3D12GraphicsCommandList* list, const NVSDK_NGX_Handle* feature,
                           NVSDK_NGX_Parameter* p, PFN_NVSDK_NGX_ProgressCallback)
{
    ++backendCalls;
    auto& ctx = *features.at(feature);
    auto& receipt = lastPacket;
    receipt = {};
    ID3D12Resource *src = nullptr, *dst = nullptr;
    Require(p->Get("DLSSG.Backbuffer", &src) == Success && src &&
            p->Get("DLSSG.OutputInterpolated", &dst) == Success && dst &&
            p->Get("DLSSG.MultiFrameCount", &receipt.count) == Success &&
            p->Get("DLSSG.MultiFrameIndex", &receipt.slot) == Success &&
            p->Get("Width", &receipt.width) == Success && p->Get("Height", &receipt.height) == Success &&
            p->Get("GameSim.Frame", &receipt.frame) == Success &&
            p->Get("GameSim.Generation", &receipt.generation) == Success, "NGX packet missing input");
    ComPtr<ID3D12CommandQueue> queue;
    Hr(ctx.getDevice(ctx.chain, &__uuidof(ID3D12CommandQueue),
                     reinterpret_cast<void**>(queue.GetAddressOf())), "FixtureGetDevice(DIRECT)");
    receipt.source = Identity(src);
    receipt.target = Identity(dst);
    receipt.list = Identity(list);
    receipt.queue = Identity(queue.Get());
    receipt.handle = reinterpret_cast<uintptr_t>(feature);
    ComPtr<ID3D12Resource> backBuffer;
    Hr(ctx.chain->GetBuffer(ctx.chain->GetCurrentBackBufferIndex(), IID_PPV_ARGS(&backBuffer)), "GetBuffer packet");
    const auto sd = src->GetDesc(), dd = dst->GetDesc();
    Require(list == ctx.list && receipt.source == Identity(ctx.source) &&
            receipt.target != receipt.source && receipt.target == Identity(backBuffer.Get()) &&
            receipt.queue == Identity(ctx.queue) && queue->GetDesc().Type == D3D12_COMMAND_LIST_TYPE_DIRECT &&
            receipt.generation == ctx.gate.Generation() && sd.Width == receipt.width && dd.Width == sd.Width &&
            sd.Height == receipt.height && dd.Height == sd.Height && receipt.count >= 1 &&
            receipt.count <= 5 && receipt.slot < receipt.count, "NGX packet identity/dimensions/index");
    if (!ctx.gate.Ready()) return NVSDK_NGX_Result_FAIL_NotInitialized;
    if (ctx.inject) return NVSDK_NGX_Result_FAIL_PlatformError;
    auto toCopy = Transition(dst, D3D12_RESOURCE_STATE_RENDER_TARGET, D3D12_RESOURCE_STATE_COPY_DEST);
    list->ResourceBarrier(1, &toCopy);
    list->CopyResource(dst, src);
    auto toRender = Transition(dst, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_RENDER_TARGET);
    list->ResourceBarrier(1, &toRender);
    LONG x, y;
    ScenePosition(receipt.frame, receipt.slot, receipt.width, receipt.height, x, y);
    D3D12_RECT rect{x, y, x + 14, y + 10};
    Clear(list, ctx.targetRtv, receipt.frame & 255, 149 + receipt.slot, 34 + receipt.slot, &rect);
    return Success;
}
}
namespace DanielRuntime {
bool IsStarted() { return true; }
bool EnsureStarted() { return true; }
bool IsAvailable() { return true; }
std::string_view StartedVersion() { return "owned-game-simulation"; }
void SetProviderStatus(const std::string&) {}
FARPROC GetExport(const char* name)
{
#define EXPORT(Key, Fn) if (std::strcmp(name, Key) == 0) return reinterpret_cast<FARPROC>(&Fn)
    EXPORT("NVSDK_NGX_D3D12_Init", Init);
    EXPORT("NVSDK_NGX_D3D12_GetCapabilityParameters", Capabilities);
    EXPORT("NVSDK_NGX_D3D12_DestroyParameters", Destroy);
    EXPORT("NVSDK_NGX_Parameter_GetI", GetInt);
    EXPORT("NVSDK_NGX_Parameter_GetVoidPointer", GetVoid);
    EXPORT("NVSDK_NGX_D3D12_GetScratchBufferSize", Scratch);
    EXPORT("NVSDK_NGX_D3D12_CreateFeature", Create);
    EXPORT("NVSDK_NGX_D3D12_EvaluateFeature", Evaluate);
    EXPORT("NVSDK_NGX_D3D12_ReleaseFeature", Release);
    EXPORT("NVSDK_NGX_D3D12_Shutdown1", Shutdown);
#undef EXPORT
    return nullptr;
}
}
