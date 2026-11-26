#pragma once
#include <d3d12.h>
#include <atomic>
#include <cstdint>
#include <mutex>

namespace DlssNr::Submission
{
// Logical expansion and temporal native execution must share one gate. A raw
// callback may enter logical expansion from a direct/passive submission; two
// different locks would invert their order across concurrent queue threads.
inline std::recursive_mutex g_submissionMutex104;

// When non-zero, CreateCommandList hooks must not wrap (continuation alloc inside Split).
inline thread_local int g_suppressProxyWrap = 0;

struct SuppressProxyWrap
{
    SuppressProxyWrap() { ++g_suppressProxyWrap; }
    ~SuppressProxyWrap() { --g_suppressProxyWrap; }
    SuppressProxyWrap(const SuppressProxyWrap&) = delete;
    SuppressProxyWrap& operator=(const SuppressProxyWrap&) = delete;
};

// Detours trampoline captured AFTER a successful attachment transaction.
// LogicalList must use this for producer/continuation submits so AmdBridge::Submitted
// does not re-enter and ClearPendingEnqueue before the HIP between-slot runs.
using PFN_RawExecuteCommandLists = void(WINAPI*)(ID3D12CommandQueue*, UINT, ID3D12CommandList* const*);
inline PFN_RawExecuteCommandLists g_rawExecuteCommandLists = nullptr;

// A second hook may forward the same native batch through a different array.
// Thread depth alone cannot identify that forwarding: a callback may also submit
// a different list, or the same list to another real queue. Keep that work visible.
class PhysicalSubmissionScope104
{
    inline static thread_local PhysicalSubmissionScope104* current = nullptr;
    PhysicalSubmissionScope104* previous;
    ID3D12CommandQueue* queue;
    UINT count;
    ID3D12CommandList* const* lists;
    bool depthSnapshotSuffix;

    bool Matches(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* batch) const
    {
        if (!q || !batch || !lists || queue != q || count != n) return false;
        UINT i = 0;
        while (i < n && lists[i] == batch[i]) ++i;
        return i == n;
    }

  public:
    static bool Contains(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* batch)
    {
        for (auto* held = current; held; held = held->previous)
            if (held->Matches(q,n,batch)) return true;
        return false;
    }
    static bool HasDepthSnapshotSuffix(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* batch)
    {
        for (auto* held = current; held; held = held->previous)
            if (held->depthSnapshotSuffix && held->Matches(q,n,batch)) return true;
        return false;
    }
    PhysicalSubmissionScope104(ID3D12CommandQueue* q, UINT n, ID3D12CommandList* const* batch,
                               bool hasDepthSnapshotSuffix = false)
        : previous(current), queue(q), count(n), lists(batch), depthSnapshotSuffix(hasDepthSnapshotSuffix)
    { current = this; }
    ~PhysicalSubmissionScope104() { current = previous; }
    PhysicalSubmissionScope104(const PhysicalSubmissionScope104&) = delete;
    PhysicalSubmissionScope104& operator=(const PhysicalSubmissionScope104&) = delete;
};

inline void NoteRawExecuteCommandLists(PFN_RawExecuteCommandLists fn) { g_rawExecuteCommandLists = fn; }

// Submission counts, not GPU completion or engine frame IDs. No per-frame logging here.
inline std::atomic<uint64_t> g_splitSubmissions { 0 };
inline std::atomic<uint64_t> g_continuationSubmissions { 0 };
inline std::atomic<uint64_t> g_submissionFailures { 0 };
inline std::atomic<uint64_t> g_unsplitProxySubmissions { 0 };

inline thread_local int g_logicalExecuteDepth = 0;

struct LogicalExecuteScope
{
    LogicalExecuteScope() { ++g_logicalExecuteDepth; }
    ~LogicalExecuteScope() { --g_logicalExecuteDepth; }
    LogicalExecuteScope(const LogicalExecuteScope&) = delete;
    LogicalExecuteScope& operator=(const LogicalExecuteScope&) = delete;
};

inline bool InsideLogicalExecute() { return g_logicalExecuteDepth > 0; }
} // namespace DlssNr::Submission
