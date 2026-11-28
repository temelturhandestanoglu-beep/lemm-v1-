#pragma once
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <type_traits>

// Observation only. Nothing in this journal grants permission to reuse a frame,
// skip a fence, accept an ACK or extend a deadline.
namespace Lemmylevni::Diagnostics::HostProgress
{
enum class Phase : std::uint32_t
{
    Idle, HostFrame, HostInputCopy, HostBeginFrame, HostPresent, HostEndFrame,
    HostCopyDrain, HostBoundary, HostOverlay, HostReply, Complete,
    CorePrepare, CoreHiddenPresent, CoreGuides, CoreMotion, CoreDepth,
    CoreEvaluate, CoreOverlay, CoreVisiblePresent, CoreFgLock,
    SdkEnable, SdkPresent, SdkStatus,
    NrRenderLock, NrInfoLock, NrRecordLock, NrSubmitLock, NrEnqueue, NrInfo,
    NrFinishConsumer, NrConsumerExecute, NrRetire, NrSignal, NrFrameWait,
    NrGuideExport, NrPrepare, NrException
};

inline const char* Name(Phase phase) noexcept
{
    switch (phase)
    {
#define LMV_PHASE_NAME(value) case Phase::value: return #value
        LMV_PHASE_NAME(Idle); LMV_PHASE_NAME(HostFrame); LMV_PHASE_NAME(HostInputCopy);
        LMV_PHASE_NAME(HostBeginFrame); LMV_PHASE_NAME(HostPresent); LMV_PHASE_NAME(HostEndFrame);
        LMV_PHASE_NAME(HostCopyDrain); LMV_PHASE_NAME(HostBoundary); LMV_PHASE_NAME(HostOverlay);
        LMV_PHASE_NAME(HostReply); LMV_PHASE_NAME(Complete); LMV_PHASE_NAME(CorePrepare);
        LMV_PHASE_NAME(CoreHiddenPresent); LMV_PHASE_NAME(CoreGuides); LMV_PHASE_NAME(CoreMotion);
        LMV_PHASE_NAME(CoreDepth); LMV_PHASE_NAME(CoreEvaluate); LMV_PHASE_NAME(CoreOverlay);
        LMV_PHASE_NAME(CoreVisiblePresent); LMV_PHASE_NAME(CoreFgLock); LMV_PHASE_NAME(SdkEnable);
        LMV_PHASE_NAME(SdkPresent); LMV_PHASE_NAME(SdkStatus); LMV_PHASE_NAME(NrRenderLock);
        LMV_PHASE_NAME(NrInfoLock); LMV_PHASE_NAME(NrRecordLock); LMV_PHASE_NAME(NrSubmitLock);
        LMV_PHASE_NAME(NrEnqueue); LMV_PHASE_NAME(NrInfo); LMV_PHASE_NAME(NrFinishConsumer);
        LMV_PHASE_NAME(NrConsumerExecute); LMV_PHASE_NAME(NrRetire); LMV_PHASE_NAME(NrSignal);
        LMV_PHASE_NAME(NrFrameWait); LMV_PHASE_NAME(NrGuideExport); LMV_PHASE_NAME(NrPrepare);
        LMV_PHASE_NAME(NrException);
#undef LMV_PHASE_NAME
    }
    return "Unknown";
}

struct Snapshot
{
    std::uint64_t session = 0, generation = 0, frame = 0, render = 0, present = 0;
    std::uint64_t startedAt = 0, enteredAt = 0, softDeadline = 0, completedAt = 0;
    Phase phase = Phase::Idle;
    std::uint32_t viewport = 0, detail = 0, thread = 0;
    Phase failurePhase = Phase::Idle;
    std::uint32_t failureCode = 0;
    std::uint64_t failureFrame = 0;
};

// Only fixed-width, always-lock-free 32-bit atomics cross the x86/x64 boundary.
// A single authenticated host thread writes. Every word is atomic, including
// payload words: bounded concurrent reads never introduce a C++ data race.
using Word = std::atomic<std::uint32_t>;
static_assert(Word::is_always_lock_free && sizeof(Word) == 4 && alignof(Word) == 4);
struct alignas(64) Shared
{
    Word magic {0}, version {0}, bytes {0}, parentPid {0}, hostPid {0}, writerThread {0}, published {0};
    Word sessionLow {0}, sessionHigh {0};
    Word reserved[7] {};
    Word slots[2][32] {};
};
inline constexpr std::uint32_t Magic = 0x32504748u, Version = 1;
static_assert(std::is_standard_layout_v<Shared> && sizeof(Shared) == 320);
static_assert(offsetof(Shared, slots) == 64 && alignof(Shared) == 64);

inline std::uint64_t Join(std::uint32_t low, std::uint32_t high) noexcept
{
    return std::uint64_t(low) | (std::uint64_t(high) << 32);
}
inline std::uint64_t Session(const Shared& shared) noexcept
{
    return Join(shared.sessionLow.load(std::memory_order_seq_cst),
                shared.sessionHigh.load(std::memory_order_seq_cst));
}
inline bool Valid(const Shared* shared, std::uint32_t parent, std::uint32_t host,
                  std::uint64_t session = 0) noexcept
{
    return shared && shared->magic.load(std::memory_order_seq_cst) == Magic &&
        shared->version.load(std::memory_order_seq_cst) == Version &&
        shared->bytes.load(std::memory_order_seq_cst) == sizeof(Shared) &&
        shared->parentPid.load(std::memory_order_seq_cst) == parent && parent &&
        shared->hostPid.load(std::memory_order_seq_cst) == host && host &&
        Session(*shared) && (!session || Session(*shared) == session);
}
inline void Encode(Word* words, const Snapshot& value) noexcept
{
    const std::uint64_t pairs[] {value.session, value.generation, value.frame, value.render,
        value.present, value.startedAt, value.enteredAt, value.softDeadline, value.completedAt,
        value.failureFrame};
    for (unsigned i = 0; i < 10; ++i)
    {
        words[2*i].store(static_cast<std::uint32_t>(pairs[i]), std::memory_order_seq_cst);
        words[2*i+1].store(static_cast<std::uint32_t>(pairs[i] >> 32), std::memory_order_seq_cst);
    }
    words[20].store(static_cast<std::uint32_t>(value.phase), std::memory_order_seq_cst);
    words[21].store(value.viewport, std::memory_order_seq_cst);
    words[22].store(value.detail, std::memory_order_seq_cst);
    words[23].store(value.thread, std::memory_order_seq_cst);
    words[24].store(static_cast<std::uint32_t>(value.failurePhase), std::memory_order_seq_cst);
    words[25].store(value.failureCode, std::memory_order_seq_cst);
}
inline Snapshot Decode(const Word* words) noexcept
{
    Snapshot result;
    std::uint64_t* pairs[] {&result.session, &result.generation, &result.frame, &result.render,
        &result.present, &result.startedAt, &result.enteredAt, &result.softDeadline, &result.completedAt,
        &result.failureFrame};
    for (unsigned i = 0; i < 10; ++i)
        *pairs[i] = Join(words[2*i].load(std::memory_order_seq_cst),
                         words[2*i+1].load(std::memory_order_seq_cst));
    result.phase = static_cast<Phase>(words[20].load(std::memory_order_seq_cst));
    result.viewport = words[21].load(std::memory_order_seq_cst);
    result.detail = words[22].load(std::memory_order_seq_cst);
    result.thread = words[23].load(std::memory_order_seq_cst);
    result.failurePhase = static_cast<Phase>(words[24].load(std::memory_order_seq_cst));
    result.failureCode = words[25].load(std::memory_order_seq_cst);
    return result;
}
inline void Initialize(Shared& shared, std::uint32_t parent, std::uint64_t session) noexcept
{
    shared.parentPid.store(parent, std::memory_order_seq_cst);
    shared.version.store(Version, std::memory_order_seq_cst);
    shared.bytes.store(sizeof(Shared), std::memory_order_seq_cst);
    shared.sessionLow.store(static_cast<std::uint32_t>(session), std::memory_order_seq_cst);
    shared.sessionHigh.store(static_cast<std::uint32_t>(session >> 32), std::memory_order_seq_cst);
    Snapshot initial; initial.session = session;
    Encode(shared.slots[1], initial);
    shared.published.store(1, std::memory_order_seq_cst);
    shared.magic.store(Magic, std::memory_order_seq_cst);
}

inline bool Read(const Shared& shared, Snapshot& out) noexcept
{
    // No waiting or unbounded seqlock retry. If the host is killed midway through
    // an inactive-slot write, published still identifies the previous full slot.
    for (unsigned attempt = 0; attempt < 3; ++attempt)
    {
        const auto before = shared.published.load(std::memory_order_seq_cst);
        if (!before) return false;
        const auto value = Decode(shared.slots[before & 1u]);
        std::atomic_thread_fence(std::memory_order_seq_cst);
        if (before == shared.published.load(std::memory_order_seq_cst))
        {
            out = value;
            return value.session == Session(shared);
        }
    }
    return false;
}
inline bool Publish(Shared& shared, const Snapshot& value, std::uint32_t process,
                    std::uint32_t thread) noexcept
{
    if (!process || !thread || shared.hostPid.load(std::memory_order_seq_cst) != process ||
        shared.writerThread.load(std::memory_order_seq_cst) != thread || value.thread != thread ||
        value.session != Session(shared)) return false;
    auto next = shared.published.load(std::memory_order_seq_cst) + 1u;
    if (!next) next = 2u; // preserve parity when the sequence wraps; zero means unpublished
    Encode(shared.slots[next & 1u], value);
    shared.published.store(next, std::memory_order_seq_cst);
    return true;
}
}
