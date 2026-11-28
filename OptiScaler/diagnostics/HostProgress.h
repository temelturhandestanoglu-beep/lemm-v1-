#pragma once
#include "HostProgressState.h"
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

inline bool Current(Snapshot& value) noexcept
{
    return writerView && writerThread && CurrentThread() == writerThread &&
        Read(*writerView, value) && value.frame && value.thread == writerThread &&
        value.phase != Phase::Idle && value.phase != Phase::Complete;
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
    if (!Current(value)) return;
    value.failurePhase = phase; value.failureCode = code; value.failureFrame = value.frame;
    (void)Publish(*writerView, value, writerProcess, writerThread);
}
class Scope
{
    Phase previous = Phase::Idle;
    std::uint64_t session = 0, frame = 0;
  public:
    explicit Scope(Phase phase) noexcept
    {
        [[maybe_unused]] PreserveLastError preserve;
        Snapshot value;
        if (!Current(value)) return;
        previous = value.phase; session = value.session; frame = value.frame;
        value.phase = phase; value.enteredAt = Now();
        if (!Publish(*writerView, value, writerProcess, writerThread)) frame = 0;
    }
    Scope(const Scope&) = delete;
    Scope& operator=(const Scope&) = delete;
    ~Scope()
    {
        [[maybe_unused]] PreserveLastError preserve;
        if (!frame) return;
        Snapshot value;
        if (!Current(value) || value.frame != frame || value.session != session) return;
        value.phase = previous; value.enteredAt = Now();
        (void)Publish(*writerView, value, writerProcess, writerThread);
    }
};
template<class Function> decltype(auto) Call(Phase phase, Function&& function)
{
    Scope scope(phase);
    return std::forward<Function>(function)();
}
}
