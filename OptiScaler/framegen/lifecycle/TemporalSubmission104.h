#pragma once
#include <framegen/lifecycle/FrameLifecycleDx12.h>
#include <algorithm>
#include <dlssnr/submission/SubmissionTls.h>

namespace FrameLifecycle::Dx12
{
inline constexpr GUID TemporalRecordingGuid104 =
    {0xe543b524, 0x9c36, 0x4deb, {0x9a, 0x2a, 0x7d, 0xb0, 0x04, 0x1a, 0x04, 0x01}};

inline std::mutex temporalTagsMutex104;
inline std::array<const IUnknown*, 2048> temporalTags104 {};
inline bool KnownTemporalTag104(const IUnknown* tag)
{
    std::lock_guard lock(temporalTagsMutex104);
    return tag && std::find(temporalTags104.begin(), temporalTags104.end(), tag) != temporalTags104.end();
}

// Admission and the actual-submit scratch have the same bound. No intercepted
// game batch allocates an array proportional to its command-list count.
inline constexpr unsigned TemporalContextCapacity104 = 64;
inline std::atomic<unsigned> temporalContextCount104 {0};
inline std::recursive_mutex& temporalSubmitMutex104 = DlssNr::Submission::g_submissionMutex104;
struct TemporalActive104
{
    ID3D12CommandQueue* queue = nullptr;
    TemporalActive104* previous = nullptr;
    bool proven = true;
};

struct TemporalContext104
{
    bool admitted = false;
    std::shared_ptr<Timeline> timeline; // allocated before any game recording
    FencePoint preceding;
    ComPtr<ID3D12CommandQueue> precedingQueue;
    TemporalActive104* active = nullptr; // protected by temporalSubmitMutex104
    bool broken = false; // never advance a fence across an unproven queue transition
    std::atomic<bool> recovery {false};
    TemporalContext104()
    {
        auto count = temporalContextCount104.load(std::memory_order_relaxed);
        while (count < TemporalContextCapacity104)
            if (temporalContextCount104.compare_exchange_weak(count, count + 1, std::memory_order_acq_rel))
            { admitted = true; break; }
    }
    virtual ~TemporalContext104()
    {
        if (admitted) temporalContextCount104.fetch_sub(1, std::memory_order_release);
    }
    void Recover()
    {
        if (!recovery.exchange(true, std::memory_order_acq_rel))
        {
            try { LOG_WARN("Temporal synchronization is unproven; retaining recorded work and using real-frame fallback for new evaluations"); }
            catch (...) {} // diagnostics must not prevent the one real submission
        }
    }
    FencePoint Signal(ID3D12CommandQueue* queue)
    {
        if (broken || !queue || !timeline || !timeline->fence || timeline->last >= UINT64_MAX - 1 ||
            timeline->fence->GetCompletedValue() == UINT64_MAX) return {};
        const auto value = ++timeline->last;
        // The private fence already exists. A transient native failure gets one
        // bounded retry; no global timeline/fence allocation occurs in Execute.
        if (FAILED(queue->Signal(timeline->fence.Get(), value)) &&
            FAILED(queue->Signal(timeline->fence.Get(), value))) return {};
        return {timeline, value};
    }
    bool OrderAfter(ID3D12CommandQueue* queue, const FencePoint& point,
                    std::chrono::steady_clock::time_point deadline)
    {
        if (broken) return false;
        if (point && SUCCEEDED(queue->Wait(point.Fence(), point.value))) return true;
        Recover();
        if (!point) { broken = true; return false; }
        // Error recovery only. Poll the retained fence until the shared 2 ms
        // deadline; no pending event registration outlives a failed wait.
        auto state = point.State();
        while (state == GpuFence::State::Pending && std::chrono::steady_clock::now() < deadline)
        {
            std::this_thread::yield(); state = point.State();
        }
        const bool complete = state == GpuFence::State::Complete;
        if (!complete) broken = true;
        return complete;
    }
};

class TemporalRecording104 : public IUnknown
{
    std::atomic<ULONG> references {1};
    bool registered = false;
  public:
    const std::uintptr_t identity;
    const std::uint64_t generation;
    const RecordingUse103 recording;
    const std::shared_ptr<TemporalContext104> context;
    TemporalRecording104(std::uintptr_t id, std::uint64_t gen, RecordingUse103 use,
                         std::shared_ptr<TemporalContext104> owner)
        : identity(id), generation(gen), recording(std::move(use)), context(std::move(owner))
    {
        if (!context || !context->admitted) return;
        std::lock_guard lock(temporalTagsMutex104);
        const auto empty = std::find(temporalTags104.begin(), temporalTags104.end(), nullptr);
        if (empty != temporalTags104.end()) { *empty = this; registered = true; }
    }
    virtual ~TemporalRecording104()
    {
        std::lock_guard lock(temporalTagsMutex104);
        for (auto& tag : temporalTags104) if (tag == this) { tag = nullptr; break; }
    }
    bool Registered() const { return registered; }
    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID iid, void** result) override
    {
        if (!result) return E_POINTER;
        *result = nullptr;
        if (iid != IID_IUnknown) return E_NOINTERFACE;
        *result = static_cast<IUnknown*>(this); AddRef(); return S_OK;
    }
    ULONG STDMETHODCALLTYPE AddRef() override { return ++references; }
    ULONG STDMETHODCALLTYPE Release() override
    {
        const auto remaining = --references;
        if (!remaining) delete this;
        return remaining;
    }
    bool Current() const { return Uses().CaptureRecording(identity, generation) == recording; }
};

inline ComPtr<TemporalRecording104> TemporalTag104(ID3D12CommandList* list)
{
    ComPtr<TemporalRecording104> result;
    if (!list) return result;
    IUnknown* tag = nullptr; UINT size = sizeof(tag);
    if (SUCCEEDED(list->GetPrivateData(TemporalRecordingGuid104, &size, &tag)) && tag)
    {
        // SetPrivateData may store arbitrary bytes, not an AddRef'd interface.
        // Unknown pointers are quarantined without any virtual call/Release.
        if (size != sizeof(tag) || !KnownTemporalTag104(tag)) return result;
        auto* typed = static_cast<TemporalRecording104*>(tag);
        if (typed->Current()) result.Attach(typed);
        else typed->Release();
    }
    return result;
}

// GPU checkpoint transfers are part of the original AE recording. Preserve its
// whole Execute array exactly, including depth suffixes and resource decay.
// Successful synchronization orders real native submissions, including a raw
// callback that submits another temporal recording before OR after its parent.
// A terminal native synchronization failure is explicitly unproven: forward the
// game exactly once, retain resources, and decline future AE evaluations. It
// cannot promise safe cross-queue reuse after the driver's proof primitives fail.
template<class Forward>
bool ExecuteTemporal104(ID3D12CommandQueue* queue, UINT count,
                        ID3D12CommandList* const* lists, Forward&& forward)
{
    if (!queue || !lists || !count) { forward(queue, count, lists); return true; }
    ComPtr<TemporalRecording104> first;
    for (UINT i = 0; i < count && !first; ++i) first = TemporalTag104(lists[i]);
    if (!first) { forward(queue, count, lists); return true; }
    // One recursive lock avoids A->B / B->A lock inversion across contexts.
    std::lock_guard lock(temporalSubmitMutex104);
    struct Entry
    {
        ComPtr<TemporalRecording104> tag;
        TemporalActive104 scope;
        ~Entry() { if (tag) tag->context->active = scope.previous; }
    };
    std::array<Entry, TemporalContextCapacity104> entries {};
    std::size_t used = 0;
    for (UINT i = 0; i < count; ++i)
    {
        auto tag = TemporalTag104(lists[i]);
        if (!tag) continue;
        std::size_t index = 0;
        while (index < used && entries[index].tag->context != tag->context) ++index;
        if (index != used) continue;
        // Every tagged context owns one of the same 64 admission reservations.
        // Distinct live contexts therefore cannot exceed the scratch capacity.
        auto& entry = entries[used++];
        entry.tag = std::move(tag); entry.scope.queue = queue;
        entry.scope.previous = entry.tag->context->active;
        entry.tag->context->active = &entry.scope;
    }
    const auto deadline = std::chrono::steady_clock::now() + std::chrono::milliseconds(2);
    for (std::size_t i = 0; i < used; ++i)
    {
        auto& entry = entries[i]; auto& context = *entry.tag->context;
        if (auto* parent = entry.scope.previous)
        {
            entry.scope.proven = parent->proven;
            if (parent->queue != queue)
            {
                // Marker covers exactly the parent work already enqueued. If
                // parent raw has not yet run it covers only earlier queue work.
                context.preceding = context.Signal(parent->queue);
                context.precedingQueue = parent->queue;
                if (!context.OrderAfter(queue, context.preceding, deadline))
                    entry.scope.proven = parent->proven = false;
            }
        }
        else if (context.precedingQueue && context.precedingQueue.Get() != queue)
        {
            if (!context.preceding) context.preceding = context.Signal(context.precedingQueue.Get());
            entry.scope.proven = context.OrderAfter(queue, context.preceding, deadline);
        }
    }
    try { forward(queue, count, lists); }
    catch (...)
    {
        for (std::size_t i = 0; i < used; ++i)
        { entries[i].tag->context->broken = true; entries[i].tag->context->Recover(); }
        throw;
    }
    bool proven = true;
    for (std::size_t i = 0; i < used; ++i)
    {
        auto& entry = entries[i]; auto& context = *entry.tag->context;
        context.preceding = context.Signal(queue); context.precedingQueue = queue;
        if (!context.preceding) { entry.scope.proven = false; context.Recover(); }
        if (auto* parent = entry.scope.previous)
        {
            // This wait is before a not-yet-forwarded parent, or after a parent
            // already forwarded. Both actual native orders remain coherent.
            if (parent->queue != queue && !context.OrderAfter(parent->queue, context.preceding, deadline))
                entry.scope.proven = parent->proven = false;
            if (!entry.scope.proven) parent->proven = false;
        }
        proven = proven && entry.scope.proven;
    }
    return proven;
}
}
