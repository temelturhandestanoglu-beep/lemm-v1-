#pragma once
#include "HostProgressState.h"
#include "CoreGuideDetails.h"
#include "FaultEvidenceOperations.h"
#include "SdkPresentDetails.h"
#include <optional>
#include <utility>

#if defined(_WIN32) && !defined(LMV_HOST_PROGRESS_TEST)
#include <windows.h>
#include <new>
#include <string>
#endif

namespace Lemmylevni::Diagnostics::HostProgress
{
// Only the authenticated presenting thread binds. Other threads, including NR
// preparation workers, see their own disabled binding without a publication race.
inline thread_local Shared* writerView = nullptr;
inline thread_local std::uint32_t writerProcess = 0, writerThread = 0;

struct PreserveLastError
{
#if defined(_WIN32) && !defined(LMV_HOST_PROGRESS_TEST)
    DWORD value = GetLastError();
    ~PreserveLastError() { SetLastError(value); }
#endif
};

#if defined(_WIN32) && !defined(LMV_HOST_PROGRESS_TEST)
class Mapping
{
    HANDLE handle = nullptr;
    Shared* view = nullptr;
  public:
    Mapping() = default;
    Mapping(const Mapping&) = delete;
    Mapping& operator=(const Mapping&) = delete;
    ~Mapping() { Reset(); }
    void Reset() noexcept
    {
        if (view && writerView == view)
        {
            writerView = nullptr;
            writerProcess = writerThread = 0;
        }
        if (view) UnmapViewOfFile(view);
        if (handle) CloseHandle(handle);
        view = nullptr; handle = nullptr;
    }
    Shared* View() const noexcept { return view; }
    bool Create(const wchar_t* name, std::uint32_t parent, std::uint64_t session) noexcept
    {
        Reset();
        if (!name || !*name || !parent || !session) return false;
        handle = CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, sizeof(Shared), name);
        const auto error = GetLastError();
        // Never attach to a stale or pre-created object selected by another process.
        if (!handle || error == ERROR_ALREADY_EXISTS) { Reset(); return false; }
        view = static_cast<Shared*>(MapViewOfFile(handle, FILE_MAP_READ | FILE_MAP_WRITE, 0, 0, sizeof(Shared)));
        if (!view) { Reset(); return false; }
        ::new (view) Shared;
        Initialize(*view, parent, session);
        return true;
    }
    bool Open(const wchar_t* name, std::uint32_t parent, std::uint32_t host) noexcept
    {
        Reset();
        if (!name || !*name) return false;
        handle = OpenFileMappingW(FILE_MAP_READ | FILE_MAP_WRITE, FALSE, name);
        if (!handle) return false;
        view = static_cast<Shared*>(MapViewOfFile(handle, FILE_MAP_READ | FILE_MAP_WRITE, 0, 0, sizeof(Shared)));
        if (!Valid(view, parent, host)) { Reset(); return false; }
        return true;
    }
    void SetHost(std::uint32_t host) noexcept
    {
        if (view) view->hostPid.store(host, std::memory_order_release);
    }
};
inline thread_local Mapping writerMapping;
inline std::atomic_bool attachClaimed {false};
inline std::uint64_t Now() noexcept { return GetTickCount64(); }
inline std::uint32_t CurrentThread() noexcept { return GetCurrentThreadId(); }
inline bool Attach(const wchar_t* name, std::uint32_t parent) noexcept
{
    // Even if called concurrently, only one thread/module binding can open a
    // writer view. Failed attachment is retryable; a successful one stays bound.
    bool free = false;
    if (!attachClaimed.compare_exchange_strong(free, true, std::memory_order_acq_rel)) return false;
    const auto process = GetCurrentProcessId(), thread = GetCurrentThreadId();
    if (!writerMapping.Open(name, parent, process))
    {
        attachClaimed.store(false, std::memory_order_release);
        return false;
    }
    auto* shared = writerMapping.View();
    std::uint32_t empty = 0;
    if (!shared->writerThread.compare_exchange_strong(empty, thread, std::memory_order_acq_rel) && empty != thread)
    {
        writerMapping.Reset();
        attachClaimed.store(false, std::memory_order_release);
        return false;
    }
    writerProcess = process; writerThread = thread; writerView = shared;
    FaultEvidence::BindBridge(Session(*shared),parent);
    return true;
}
#else
// CPU fixtures can bind the exact journal/Scope implementation without modeling
// Windows mapping. Ordinary non-Windows inclusion is a disabled boundary.
inline std::uint64_t testNow = 0;
inline std::uint32_t testThread = 0;
inline std::uint64_t Now() noexcept { return testNow; }
inline std::uint32_t CurrentThread() noexcept { return testThread; }
inline bool Attach(const wchar_t*, std::uint32_t) noexcept { return false; }
#if defined(LMV_HOST_PROGRESS_TEST)
inline void BindForTest(Shared* shared, std::uint32_t process, std::uint32_t thread) noexcept
{
    writerView = shared; writerProcess = process; writerThread = thread; testThread = thread;
}
#endif
#endif

// 1.1.6 G4: the presenting thread's current phase inside this process, for the STALL line. Unlike writerView it
// needs no x86 host, so 64-bit D3D11/D3D12 games report it too. Only the thread bound by BindLocalThread (the one that
// reaches MenuCommon::Present) writes, from Scope entry and exit; the STALL watchdog only reads.
inline std::atomic<std::uint32_t> localPhase {0};
inline std::atomic<std::uint64_t> localPhaseAtMs {0};
inline std::atomic<std::uint32_t> localThread {0};
inline void BindLocalThread() noexcept { localThread.store(CurrentThread(), std::memory_order_relaxed); }
inline bool LocalWriter() noexcept
{
    const auto thread = localThread.load(std::memory_order_relaxed);
    return thread && thread == CurrentThread();
}

inline bool Current(Snapshot& value) noexcept
{
    return writerView && writerThread && CurrentThread() == writerThread &&
        Read(*writerView, value) && value.frame && value.thread == writerThread &&
        value.phase != Phase::Idle && value.phase != Phase::Complete;
}
inline FaultEvidence::Correlation JournalKey(const Snapshot& s) noexcept
{
    using C=FaultEvidence::Correlation;
    C c{}; c.valid=C::Session|C::Generation|C::Frame|C::Render|C::Present|C::Viewport;
    c.session=s.session; c.generation=s.generation; c.frame=s.frame;
    c.render=s.render; c.present=s.present; c.viewport=s.viewport; return c;
}
inline FaultEvidence::Correlation Capture() noexcept
{
    if(LmvEvidence::ownedKey)return LmvEvidence::Current();
    Snapshot s{};return Current(s)?JournalKey(s):FaultEvidence::Correlation{};
}
inline bool BeginFrame(std::uint64_t session, std::uint64_t generation, std::uint64_t frame,
                       std::uint64_t render, std::uint64_t present, std::uint32_t viewport,
                       std::uint64_t softDeadline) noexcept
{
    [[maybe_unused]] PreserveLastError preserve;
    if (!writerView || !writerThread || CurrentThread() != writerThread || !frame || !generation ||
        !render || !present || viewport != 1 || session != Session(*writerView)) return false;
    Snapshot value, previous;
    if (Read(*writerView, previous))
    {
        value.failurePhase = previous.failurePhase;
        value.failureCode = previous.failureCode;
        value.failureFrame = previous.failureFrame;
    }
    value.session = session; value.generation = generation; value.frame = frame;
    value.render = render; value.present = present; value.viewport = viewport;
    value.startedAt = value.enteredAt = Now(); value.softDeadline = softDeadline;
    value.thread = writerThread; value.phase = Phase::HostFrame;
    return Publish(*writerView, value, writerProcess, writerThread);
}
inline void FinishFrame(std::uint32_t result) noexcept
{
    [[maybe_unused]] PreserveLastError preserve;
    Snapshot value;
    if (!Current(value)) return;
    value.phase = Phase::Complete; value.detail = result;
    value.completedAt = value.enteredAt = Now();
    (void)Publish(*writerView, value, writerProcess, writerThread);
}
inline void MarkFailure(Phase phase, std::uint32_t code) noexcept
{
    [[maybe_unused]] PreserveLastError preserve;
    Snapshot value;
    const bool current=Current(value);
    auto d=LmvEvidence::Value(code);d.valid|=FaultEvidence::Details::Phase;d.phase=static_cast<unsigned>(phase);
    FaultEvidence::Observe(FaultEvidence::SiteId::HostFailure,FaultEvidence::EventKind::Failure,
        current?JournalKey(value):LmvEvidence::Current(),d,FaultEvidence::Outcome::Failed);
    if (!current) return;
    value.failurePhase = phase; value.failureCode = code; value.failureFrame = value.frame;
    (void)Publish(*writerView, value, writerProcess, writerThread);
}
class Scope
{
    Snapshot parent;
    Shared* view = nullptr;
    std::optional<LmvEvidence::Context> context;
    std::optional<FaultEvidence::Scope> mirror;
    bool localEntered = false;
    std::uint32_t localParent = 0;
    std::uint64_t localParentAt = 0;
    void Enter(Phase phase, std::uint32_t detail, bool inheritPhase, const void* object=nullptr, bool present=false) noexcept
    {
        [[maybe_unused]] PreserveLastError preserve;
        if (!inheritPhase && LocalWriter())
        {
            localParent = localPhase.load(std::memory_order_relaxed);
            localParentAt = localPhaseAtMs.load(std::memory_order_relaxed);
            localPhaseAtMs.store(Now(), std::memory_order_relaxed);
            localPhase.store(static_cast<std::uint32_t>(phase), std::memory_order_release);
            localEntered = true;
        }
        const bool current=Current(parent);
        if(FaultEvidence::Availability()==FaultEvidence::RecorderStatus::Ready){
            const bool owned=LmvEvidence::ownedKey;
            auto key=owned?LmvEvidence::Current():current?JournalKey(parent):FaultEvidence::Correlation{};
            context.emplace(key,owned);
            auto d=LmvEvidence::Object(object); d.valid|=FaultEvidence::Details::Detail;d.detail=detail;
            if(!inheritPhase || current){d.valid|=FaultEvidence::Details::Phase;d.phase=static_cast<unsigned>(inheritPhase?parent.phase:phase);}
            const bool lock=phase==Phase::CoreFgLock || phase==Phase::NrRenderLock || phase==Phase::NrInfoLock ||
                            phase==Phase::NrRecordLock || phase==Phase::NrSubmitLock;
            mirror.emplace(present?FaultEvidence::SiteId::OriginalPresent:FaultEvidence::SiteId::HostProgressScope,
                present?FaultEvidence::EvidenceClass::Present:lock?FaultEvidence::EvidenceClass::CpuLock:FaultEvidence::EvidenceClass::ApplicationWork,key,d);
        }
        if (!current) return;
        if (inheritPhase && parent.phase != Phase::CoreGuides &&
            (parent.detail & 0xffffff00u) != 0x47000000u) return;
        auto value = parent;
        value.phase = inheritPhase ? parent.phase : phase;
        value.detail = static_cast<std::uint32_t>(detail);
        value.enteredAt = Now();
        if (Publish(*writerView, value, writerProcess, writerThread)) view = writerView;
    }
  public:
    explicit Scope(Phase phase, CoreGuideDetail detail = CoreGuideDetail::None) noexcept
    {
        Enter(phase, static_cast<std::uint32_t>(detail), false);
    }
    explicit Scope(CoreGuideDetail detail) noexcept { Enter(Phase::Idle, static_cast<std::uint32_t>(detail), true); }
    Scope(SdkPresentDetail detail,const void* swapchain) noexcept { Enter(Phase::SdkPresent, detail.Raw(), false, swapchain, true); }
    void PresentReturned(std::uint32_t raw) noexcept {
        if(mirror)mirror->Returned(FaultEvidence::ResultDomain::HResult,raw,static_cast<std::int32_t>(raw)>=0);
    }
    Scope(const Scope&) = delete;
    Scope& operator=(const Scope&) = delete;
    ~Scope()
    {
        [[maybe_unused]] PreserveLastError preserve;
        if (localEntered && LocalWriter())
        {
            localPhaseAtMs.store(localParentAt, std::memory_order_relaxed);
            localPhase.store(localParent, std::memory_order_release);
        }
        if (!view || writerView != view) return;
        Snapshot value;
        if (!Current(value) || value.session != parent.session || value.generation != parent.generation ||
            value.frame != parent.frame || value.render != parent.render || value.present != parent.present ||
            value.viewport != parent.viewport || value.thread != parent.thread) return;
        value.phase = parent.phase;
        value.detail = parent.detail;
        value.enteredAt = parent.enteredAt;
        (void)Publish(*writerView, value, writerProcess, writerThread);
    }
};
template<class Function> auto OriginalPresent(SdkPresentDetail detail,const void* swapchain,Function&& function)
{
    Scope scope(detail,swapchain);
    const auto result=std::forward<Function>(function)();
    scope.PresentReturned(static_cast<std::uint32_t>(result));
    return result;
}
template<class Function> decltype(auto) Call(Phase phase, Function&& function)
{
    Scope scope(phase);
    return std::forward<Function>(function)();
}
template<class Function> decltype(auto) Call(Phase phase, CoreGuideDetail detail, Function&& function)
{
    Scope scope(phase, detail);
    return std::forward<Function>(function)();
}
template<class Function> decltype(auto) Call(CoreGuideDetail detail, Function&& function)
{
    Scope scope(detail);
    return std::forward<Function>(function)();
}

}
