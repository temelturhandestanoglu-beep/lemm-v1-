#include "pch.h"
#include "DanielRuntimeGpu.h"
#include "DanielRuntime.h"
#include <dlssnr/amd/DepthSubmission.h>
#include <dlssnr/submission/CommandListProxy.h>
#include <array>
#include <algorithm>
#include <atomic>
#include <mutex>
#include <new>
#include <vector>
#include <wrl/client.h>

namespace DlssNr::AmdBridge { bool EnsureSubmissionHook(ID3D12CommandQueue*, bool depthOnly); }

namespace DanielRuntime::Gpu
{
namespace
{
using Submit = void (*)(void*);
using Microsoft::WRL::ComPtr;
bool OrderBatch(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*, bool, Submit, void*);
constexpr GUID TimelineTag {0xaf011b80,0xf8dc,0x4e95,{0x88,0x48,0xbe,0xe7,0x47,0x11,0x76,0x51}};
constexpr UINT FgRole = 1, NrRole = 2;
struct IRecording;
struct Timeline
{
    ComPtr<IUnknown> identity;
    ComPtr<ID3D12CommandQueue> queue;
    ComPtr<ID3D12Fence> fence;
    UINT64 serial = 0;
    unsigned submissions = 0;
};
// Readiness is per public feature lifetime. A replaced handle can reuse the
// same address while an older attachment still owns incomplete GPU work.
struct StartupOutput {
    const void* handle=nullptr;
    IRecording* recording=nullptr;
    ComPtr<ID3D12Resource> image;
    ComPtr<ID3D12Fence> fence;
    UINT64 value=0;
    bool executing=false, ready=false;
};
struct State
{
    std::recursive_mutex mutex;
    ComPtr<IUnknown> identity;
    // Independent queues cannot signal increasing values on one shared fence:
    // a faster later queue would appear to complete an earlier pending queue.
    std::array<Timeline, 32> fg;
    Timeline nr;
    std::array<StartupOutput,16> outputs{};
    std::size_t untrackedOutputs=0;
    unsigned pendingFg = 0, pendingNr = 0;
    std::array<IRecording*, 8192> recordings {};
    std::atomic<bool> armed {false}, failed {false};
};
State& Get() { static auto* state = new State; return *state; }

struct IRecording : IUnknown
{
    virtual UINT STDMETHODCALLTYPE Role() const = 0;
    virtual bool STDMETHODCALLTYPE Pending() const = 0;
    virtual bool STDMETHODCALLTYPE Cancelled() const = 0;
    virtual bool STDMETHODCALLTYPE Submitted() = 0;
    virtual void STDMETHODCALLTYPE Cancel() = 0;
};
// The native list owns the cookie, never the reverse. Destruction cancels only
// its unsubmitted reservation; queue fences survive Reset/list destruction.
class Recording final : public IRecording
{
    std::atomic<ULONG> references {1};
    enum class Phase { Pending, Submitted, Cancelled };
    std::atomic<Phase> phase {Phase::Pending};
    const UINT role;
    const size_t slot;
    ~Recording() { Cancel(); Get().recordings[slot] = nullptr; }
  public:
    Recording(UINT value, size_t index) : role(value), slot(index)
    {
        auto& s = Get();
        s.recordings[slot] = this;
        ++(role == FgRole ? s.pendingFg : s.pendingNr);
    }
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iid, void** out) override
    {
        if (!out) return E_POINTER;
        *out = nullptr;
        if (iid != IID_IUnknown && iid != TimelineTag) return E_NOINTERFACE;
        *out = static_cast<IRecording*>(this); AddRef(); return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return references.fetch_add(1, std::memory_order_relaxed) + 1; }
    ULONG STDMETHODCALLTYPE Release() override
    {
        const auto left = references.fetch_sub(1, std::memory_order_acq_rel) - 1;
        if (!left) { std::lock_guard lock(Get().mutex); delete this; }
        return left;
    }
    UINT STDMETHODCALLTYPE Role() const override { return role; }
    bool STDMETHODCALLTYPE Pending() const override { return phase.load(std::memory_order_acquire) == Phase::Pending; }
    bool STDMETHODCALLTYPE Cancelled() const override { return phase.load(std::memory_order_acquire) == Phase::Cancelled; }
    bool STDMETHODCALLTYPE Submitted() override
    {
        auto& s = Get(); std::lock_guard lock(s.mutex);
        if (Cancelled()) return false;
        if (phase.exchange(Phase::Submitted, std::memory_order_acq_rel) == Phase::Pending)
            --(role == FgRole ? s.pendingFg : s.pendingNr);
        return true;
    }
    void STDMETHODCALLTYPE Cancel() override
    {
        auto& s = Get(); std::lock_guard lock(s.mutex);
        for(auto& out:s.outputs) if(out.recording==this && !out.executing){
            out.image.Reset();out.recording=nullptr;
        }
        if (phase.exchange(Phase::Cancelled, std::memory_order_acq_rel) == Phase::Pending)
            --(role == FgRole ? s.pendingFg : s.pendingNr);
    }
};
HRESULT Read(ID3D12CommandList* list, ComPtr<IRecording>& record)
{
    if (!list) return E_INVALIDARG;
    if (Get().failed.load(std::memory_order_acquire)) return E_FAIL;
    // Inspect the stored size before interpreting it as an interface. A short
    // raw value must never become a partially initialized COM pointer.
    UINT required = 0;
    const auto measured = list->GetPrivateData(TimelineTag, &required, nullptr);
    if (FAILED(measured)) return measured;
    if (required != sizeof(IUnknown*)) return E_INVALIDARG;
    IUnknown* stored = nullptr;
    UINT bytes = sizeof(IUnknown*);
    const auto hr = list->GetPrivateData(TimelineTag, &bytes, &stored);
    if (FAILED(hr)) return hr;
    if (bytes != sizeof(IUnknown*) || !stored) return E_INVALIDARG;
    auto& s = Get();
    const auto found = std::find_if(s.recordings.begin(), s.recordings.end(),
        [&](IRecording* candidate) { return candidate && static_cast<IUnknown*>(candidate) == stored; });
    if (found == s.recordings.end())
    {
        // Never interpret raw foreign bytes as a vtable. If a foreign interface
        // was returned, conservatively retain that one unknown reference. The
        // failed state prevents any later physical pointer read under this tag.
        s.failed.store(true, std::memory_order_release); return E_NOINTERFACE;
    }
    record.Attach(*found); // GetPrivateData retained this registered interface.
    return S_OK;
}
bool Completed(State& s, const Timeline& timeline)
{
    if (timeline.submissions) return false;
    if (!timeline.serial) return true;
    const auto done = timeline.fence->GetCompletedValue();
    if (done == UINT64_MAX) { s.failed.store(true, std::memory_order_release); return false; }
    return done >= timeline.serial;
}
bool FgCompleted(State& s)
{
    if (s.pendingFg) return false;
    for (const auto& timeline : s.fg)
        if (!Completed(s, timeline)) return false;
    return !s.failed.load(std::memory_order_acquire);
}
void NewRecording(ID3D12GraphicsCommandList* list)
{
    if (!list) return;
    auto& s = Get(); std::lock_guard lock(s.mutex);
    if (s.failed.load(std::memory_order_acquire))
    { list->SetPrivateData(TimelineTag, 0, nullptr); return; }
    ComPtr<IRecording> record;
    const auto hr = Read(list, record);
    if (hr == DXGI_ERROR_NOT_FOUND) return;
    if (record) record->Cancel();
    // Successful native Reset discards the recording, not its submitted GPU work.
    if (FAILED(list->SetPrivateData(TimelineTag, 0, nullptr)))
        s.failed.store(true, std::memory_order_release);
}
void OrderedPhysical(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* lists, Dx12SceneDepth::RawExecute raw)
{
    auto work = [&] { Dx12SceneDepth::SubmissionBook::Instance().Execute(q, n, lists, raw); };
    OrderBatch(q, n, lists, false, [](void* p) { (*static_cast<decltype(work)*>(p))(); }, &work);
}
bool Arm(ID3D12GraphicsCommandList* list, ID3D12CommandQueue* knownQueue, UINT role)
{
    if (!FgReady() || (role==NrRole && !NrReady())) return true;
    auto& s = Get();
    if (!list || list->GetType() != D3D12_COMMAND_LIST_TYPE_DIRECT || s.failed.load(std::memory_order_acquire)) return false;
    ComPtr<ID3D12Device> device;
    if (FAILED(list->GetDevice(IID_PPV_ARGS(&device))) || !device) return false;
    const auto identity = Dx12SceneDepth::Identity(device.Get());
    if (!identity) return false;
    if (knownQueue)
    {
        ComPtr<ID3D12Device> queueDevice;
        if (knownQueue->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT ||
            FAILED(knownQueue->GetDevice(IID_PPV_ARGS(&queueDevice))) || !queueDevice ||
            Dx12SceneDepth::Identity(queueDevice.Get()).Get() != identity.Get()) return false;
    }
    if (!s.armed.load(std::memory_order_acquire))
    {
        ComPtr<ID3D12CommandQueue> probe;
        ID3D12CommandQueue* queue = knownQueue;
        if (!queue)
        {
            D3D12_COMMAND_QUEUE_DESC desc {};
            desc.Type = D3D12_COMMAND_LIST_TYPE_DIRECT;
            if (FAILED(device->CreateCommandQueue(&desc, IID_PPV_ARGS(&probe)))) return false;
            queue = probe.Get();
        }
        // Never hold the submission/admission mutex while installing Detours.
        if (!Dx12SceneDepth::NativeQueue(queue) && !DlssNr::AmdBridge::EnsureSubmissionHook(queue, true)) return false;
        std::lock_guard lock(s.mutex);
        if (!s.armed.load(std::memory_order_relaxed))
        {
            s.identity = identity;
            Dx12SceneDepth::recordingResetObserver.store(NewRecording, std::memory_order_release);
            Dx12SceneDepth::SubmissionBook::physicalOrder.store(OrderedPhysical, std::memory_order_release);
            s.armed.store(true, std::memory_order_release);
        }
    }
    std::lock_guard lock(s.mutex);
    if (s.failed.load(std::memory_order_acquire) || s.identity.Get() != identity.Get() ||
        (knownQueue && !Dx12SceneDepth::NativeQueue(knownQueue))) return false;
    ComPtr<IRecording> prior;
    const auto known = Read(list, prior);
    if (known != DXGI_ERROR_NOT_FOUND && (FAILED(known) || !prior))
    { s.failed.store(true, std::memory_order_release); return false; }
    if (prior && (prior->Role() != role || prior->Cancelled())) return false;
    // Public SDK entry and physical NR submission both require observed FG
    // completion. Never wait on FG: it may await a future game/Present submit.
    if (role == NrRole)
    {
        const unsigned ownPending = prior && prior->Pending() ? 1 : 0;
        if (!FgCompleted(s) || s.pendingNr > ownPending || !Completed(s, s.nr)) return false;
    }
    else if (s.pendingNr || !Completed(s, s.nr)) return false;
    if (s.failed.load(std::memory_order_acquire)) return false;
    if (prior && prior->Pending()) return true;
    if (s.pendingFg + s.pendingNr >= 4096) return false;
    const auto free = std::find(s.recordings.begin(), s.recordings.end(), nullptr);
    if (free == s.recordings.end()) return false;
    ComPtr<Recording> record;
    record.Attach(new (std::nothrow) Recording(role, static_cast<size_t>(free - s.recordings.begin())));
    return record && SUCCEEDED(list->SetPrivateDataInterface(TimelineTag, record.Get()));
}
bool Initialize(Timeline& timeline, ID3D12CommandQueue* queue, IUnknown* identity, ID3D12Device* device)
{
    ComPtr<ID3D12Fence> fence;
    if (FAILED(device->CreateFence(0, D3D12_FENCE_FLAG_NONE, IID_PPV_ARGS(&fence)))) return false;
    timeline.fence = std::move(fence);
    timeline.queue = queue; timeline.identity = identity; timeline.serial = 0;
    return true;
}
Timeline* FgTimeline(State& s, ID3D12CommandQueue* q, IUnknown* identity, ID3D12Device* device)
{
    Timeline* reusable = nullptr;
    for (auto& timeline : s.fg)
    {
        if (timeline.identity.Get() == identity) return &timeline;
        if (!reusable && (!timeline.identity || Completed(s, timeline))) reusable = &timeline;
    }
    if (!reusable || s.failed.load(std::memory_order_acquire) || !Initialize(*reusable, q, identity, device)) return nullptr;
    return reusable;
}
bool OrderBatch(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* lists, bool owned, Submit submit, void* data)
{
    // Owned, direct and unarmed callbacks share the physical ingress order:
    // submission gate first, then this provider's metadata/timeline mutex.
    std::lock_guard submitLock(DlssNr::Submission::g_submissionMutex104);
    auto& s = Get();
    if (!s.armed.load(std::memory_order_acquire) || !q || !lists || !n) { submit(data); return true; }
    struct Forwarding
    {
        ID3D12CommandQueue* queue;
        IUnknown* identity;
        UINT count;
        ID3D12CommandList* const* lists;
        bool SameBatch(UINT size, ID3D12CommandList* const* batch) const
        {
            // Callers prove pointer or canonical queue identity first. The
            // depth producer's receipt stays on this outer queue interface.
            if (size != count && !(size == count + 1 &&
                DlssNr::Submission::PhysicalSubmissionScope104::HasDepthSnapshotSuffix(queue,size,batch))) return false;
            for (UINT i = 0; i < count; ++i) if (lists[i] != batch[i]) return false;
            if (size != count)
            {
                UINT bytes = 0;
                if (!batch[count] || batch[count]->GetPrivateData(TimelineTag, &bytes, nullptr) != DXGI_ERROR_NOT_FOUND)
                    return false;
            }
            return true; // The optional final list is the depth snapshot suffix.
        }
    };
    static thread_local const Forwarding* forwarding = nullptr;
    if (!owned && forwarding && forwarding->queue == q && forwarding->SameBatch(n, lists))
    { submit(data); return true; }
    std::lock_guard lock(s.mutex);
    if (s.failed.load(std::memory_order_acquire))
    {
        // Unmarked application work still forwards; no untrusted interface
        // pointer is read again after the first ambiguous metadata failure.
        for (UINT i = 0; i < n; ++i)
        {
            UINT size = 0;
            if (!lists[i] || lists[i]->GetPrivateData(TimelineTag, &size, nullptr) != DXGI_ERROR_NOT_FOUND) return false;
        }
        submit(data); return true;
    }
    UINT roles = 0; unsigned nrReservations = 0; bool opaque = false;
    std::vector<ComPtr<IRecording>> records;
    try
    {
        for (UINT i = 0; i < n; ++i)
        {
            ComPtr<IRecording> record;
            const auto hr = Read(lists[i], record);
            if (hr == DXGI_ERROR_NOT_FOUND) continue;
            if (FAILED(hr) || !record) { opaque = true; continue; }
            if (record->Cancelled()) return false;
            roles |= record->Role();
            if (record->Role() == NrRole && record->Pending()) ++nrReservations;
            records.push_back(std::move(record));
        }
    }
    catch (const std::bad_alloc&) { s.failed.store(true, std::memory_order_release); return false; }
    if (!roles && !opaque) { submit(data); return true; }
    ComPtr<ID3D12Device> device;
    if (FAILED(q->GetDevice(IID_PPV_ARGS(&device))) || !device ||
        Dx12SceneDepth::Identity(device.Get()).Get() != s.identity.Get())
    {
        if (roles || owned) return false;
        submit(data); return true;
    }
    const auto queueIdentity = Dx12SceneDepth::Identity(q);
    if (!queueIdentity || q->GetDesc().Type != D3D12_COMMAND_LIST_TYPE_DIRECT) return false;
    if (!owned && forwarding && forwarding->identity == queueIdentity.Get() && forwarding->SameBatch(n, lists))
    { submit(data); return true; }
    if (opaque)
    {
        // An ambiguous batch cannot prove absence of shared SDK work.
        // Later proven-unmarked application work continues through the gate.
        s.failed.store(true, std::memory_order_release);
        return false;
    }
    if (s.failed.load(std::memory_order_acquire) || (roles != FgRole && roles != NrRole)) return false;
    Timeline* timeline = nullptr;
    if (roles == NrRole)
    {
        if (!FgCompleted(s) || s.pendingNr != nrReservations || !Completed(s, s.nr)) return false;
        if (s.nr.identity.Get() != queueIdentity.Get() && !Initialize(s.nr, q, queueIdentity.Get(), device.Get()))
        { s.failed.store(true, std::memory_order_release); return false; }
        timeline = &s.nr;
    }
    else
    {
        // The only GPU dependency is FG replay after already-submitted NR.
        // FG queues remain independent of each other, including when NR is Off.
        if (!Completed(s, s.nr) && s.nr.identity.Get() != queueIdentity.Get() &&
            (s.failed.load(std::memory_order_acquire) || FAILED(q->Wait(s.nr.fence.Get(), s.nr.serial))))
        { s.failed.store(true, std::memory_order_release); return false; }
        timeline = FgTimeline(s, q, queueIdentity.Get(), device.Get());
    }
    if (!timeline || s.failed.load(std::memory_order_acquire) || timeline->serial >= UINT64_MAX - 1)
    { s.failed.store(true, std::memory_order_release); return false; }
    struct InSubmission
    {
        Timeline& timeline;
        const UINT64 reserved;
        explicit InSubmission(Timeline& value) : timeline(value), reserved(++value.serial) { ++timeline.submissions; }
        ~InSubmission() { --timeline.submissions; }
    } pending(*timeline);
    for (auto& record : records)
        if (!record->Submitted()) { s.failed.store(true, std::memory_order_release); return false; }
    // Pin the exact successful NGX output before a physical call that may
    // partially submit or throw. A later reset or teardown cannot release it.
    std::array<bool,16> started{};
    for(std::size_t i=0;i<s.outputs.size();++i){
        auto& out=s.outputs[i];
        if(out.recording && !out.executing && std::any_of(records.begin(),records.end(),
            [&](const auto& record){return record.Get()==out.recording;})){
            started[i]=true;out.executing=true;out.recording=nullptr;
        }
    }
    struct Forward
    {
        const Forwarding*& slot; const Forwarding* old;
        ~Forward() { slot = old; }
    } scope {forwarding, forwarding};
    const Forwarding current {q, queueIdentity.Get(), n, lists};
    forwarding = &current;
    try { submit(data); }
    catch (...) { s.failed.store(true, std::memory_order_release); throw; }
    // An inner batch can physically complete before this outer raw call reaches
    // the native queue. Its completed value must never cover our later work.
    // Keep the early reservation for NR dependencies, then issue a fresh marker
    // if a nested batch advanced this same canonical queue's timeline.
    if (timeline->serial != pending.reserved)
    {
        if (timeline->serial >= UINT64_MAX - 1)
        { s.failed.store(true, std::memory_order_release); return true; }
        ++timeline->serial;
    }
    if (FAILED(q->Signal(timeline->fence.Get(), timeline->serial)))
        s.failed.store(true, std::memory_order_release);
    else for(std::size_t i=0;i<started.size();++i)if(started[i]){
        s.outputs[i].fence=timeline->fence;s.outputs[i].value=timeline->serial;
    }
    // A post-submit Signal failure must never authorize a second Execute or
    // make the owner discard resources already used by the physical queue.
    return true;
}
} // namespace
void PollOutputs(State& s)
{
    for(auto& out:s.outputs) if(out.fence && out.value){
        const auto completed=out.fence->GetCompletedValue();
        if(completed==UINT64_MAX || completed<out.value)continue;
        out.ready=out.handle!=nullptr;out.executing=false;
        out.image.Reset();out.fence.Reset();out.value=0;
    }
}
void FeatureCreated(const void* handle)
{
    if(!handle)return;
    auto& s=Get();std::lock_guard lock(s.mutex);PollOutputs(s);
    for(auto& out:s.outputs)if(!out.handle && !out.executing && !out.recording){
        out={};out.handle=handle;return;
    }
    ++s.untrackedOutputs;
}
void FeatureReleased(const void* handle)
{
    auto& s=Get();std::lock_guard lock(s.mutex);
    for(auto& out:s.outputs)if(handle && out.handle==handle){
        out.handle=nullptr;out.ready=false;
        // A successful NGX release does not discard its application's recorded
        // list. Keep the resource until reset/destruction or actual completion.
        if(!out.executing && !out.recording)out={};
        return;
    }
    if(handle && s.untrackedOutputs)--s.untrackedOutputs;
}
void EvaluatedOutput(const void* handle,ID3D12GraphicsCommandList* list,ID3D12Resource* image)
{
    if(!handle || !list || !image)return;
    auto& s=Get();std::lock_guard lock(s.mutex);
    ComPtr<ID3D12Device> device;
    if(FAILED(image->GetDevice(IID_PPV_ARGS(&device))) || Dx12SceneDepth::Identity(device.Get()).Get()!=s.identity.Get())return;
    ComPtr<IRecording> record;
    if(FAILED(Read(list,record)) || !record || !record->Pending() || record->Role()!=FgRole)return;
    for(auto& out:s.outputs)if(out.handle==handle && !out.ready && !out.image){
        out.recording=record.Get();out.image=image;return;
    }
}
bool HasCompletedOutput()
{
    auto& s=Get();std::unique_lock lock(s.mutex,std::try_to_lock);
    if(!lock || s.failed.load(std::memory_order_acquire))return false;
    PollOutputs(s);
    // Streamline exposes the viewport to the presenter and the NGX handle
    // to the provider. Readiness from one feature cannot prove another.
    if(s.untrackedOutputs)return false;
    bool observed=false;
    for(const auto& out:s.outputs)if(out.handle){
        if(!out.ready)return false;
        observed=true;
    }
    return observed;
}
bool TrackFgList(ID3D12GraphicsCommandList* list) {
    // In an FG-only host the marker is observational. Preserve native FG if
    // tracking cannot be installed, and leave its public-output proof absent.
    return Arm(list,nullptr,FgRole) || !NrReady();
}
bool TrackNrList(ID3D12GraphicsCommandList* list, ID3D12CommandQueue* queue) { return Arm(list, queue, NrRole); }
void CancelNrList(ID3D12GraphicsCommandList* list)
{
    if (!list || !Get().armed.load(std::memory_order_acquire) || Get().failed.load(std::memory_order_acquire)) return;
    std::lock_guard lock(Get().mutex);
    ComPtr<IRecording> record;
    if (SUCCEEDED(Read(list, record)) && record && record->Role() == NrRole && record->Pending())
    {
        record->Cancel();
        if (FAILED(list->SetPrivateData(TimelineTag, 0, nullptr))) Get().failed.store(true, std::memory_order_release);
    }
}
bool ExecuteOwned(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* lists)
{
    if (!q || !n || !lists) return false;
    // A native queue must never receive the game's logical-list facade.
    for (UINT i = 0; i < n; ++i)
    {
        if (!lists[i]) return false;
        ComPtr<DlssNr::Submission::ILogicalCommandList> logical;
        const auto hr = lists[i]->QueryInterface(IID_PPV_ARGS(&logical));
        if (hr != E_NOINTERFACE || logical) return false;
    }
    const auto raw = Dx12SceneDepth::QueueRaw(q);
    if (!raw)
    {
        if (Get().armed.load(std::memory_order_acquire)) return false;
        q->ExecuteCommandLists(n, lists); return true;
    }
    auto submit = [&] {
        struct PhysicalForward
        {
            PhysicalForward() { ++Dx12SceneDepth::forwardingNative; }
            ~PhysicalForward() { --Dx12SceneDepth::forwardingNative; }
        } forward;
        Dx12SceneDepth::SubmissionBook::Instance().Execute(q, n, lists, raw);
    };
    return OrderBatch(q, n, lists, true, [](void* p){ (*static_cast<decltype(submit)*>(p))(); }, &submit);
}
} // namespace DanielRuntime::Gpu
