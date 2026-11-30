// Deterministic Win32/pipe boundary for the real dx9wire Exchange and Bridge.
// Production transport validation, deadlines and retirement are unchanged.
#pragma once
#include <algorithm>
#include <atomic>
#include <condition_variable>
#include <cstdint>
#include <cstring>
#include <memory>
#include <mutex>
#include <thread>
#include <vector>
using DWORD = uint32_t;
using BOOL = int;
using HANDLE = void*;
using VOID = void;
using PTP_CALLBACK_INSTANCE = void*;
#define CALLBACK
#define INVALID_HANDLE_VALUE ((HANDLE)(intptr_t)-1)
constexpr BOOL TRUE = 1, FALSE = 0;
constexpr DWORD INFINITE = ~0u, WAIT_OBJECT_0 = 0, WAIT_TIMEOUT = 258, WAIT_FAILED = ~0u;
constexpr DWORD DUPLICATE_SAME_ACCESS = 2, DUPLICATE_CLOSE_SOURCE = 1;
constexpr DWORD ERROR_IO_PENDING = 997, ERROR_IO_INCOMPLETE = 996, ERROR_OPERATION_ABORTED = 995;
constexpr DWORD ERROR_TIMEOUT = 1460, ERROR_BROKEN_PIPE = 109, ERROR_INVALID_DATA = 13, ERROR_NOT_ENOUGH_MEMORY = 8;
struct OVERLAPPED { HANDLE hEvent = nullptr; };
namespace Fixture {
struct Event { std::atomic_bool set {false}; };
inline Event pipe, peer, shared, section;
inline std::vector<std::unique_ptr<Event>> events;
inline thread_local uint64_t now = 1000;
inline thread_local DWORD error = 0;
inline thread_local bool workerThread = false;
inline std::vector<unsigned char> input, output;
inline size_t cursor = 0;
inline void (*onWrite)() = nullptr;
inline std::thread worker;
inline std::mutex lock;
inline std::condition_variable changed;
inline bool failNextSubmission = false, deferNextSubmission = false;
inline bool parkRead = false, parked = false, resumed = false;
inline unsigned submissions = 0, failedSubmissions = 0, kills = 0;
inline uint64_t resumedAt = 0;
inline void Park() {
    std::unique_lock guard(lock);
    parked = true;
    changed.notify_all();
    changed.wait(guard, [] { return resumed; });
    now = resumedAt;
}
inline void FinishDeferred(uint64_t tick) {
    { std::lock_guard guard(lock); resumed = true; resumedAt = tick; }
    changed.notify_all();
    if (worker.joinable()) worker.join();
    now = tick;
}
}
inline DWORD GetLastError() { return Fixture::error; }
inline void SetLastError(DWORD value) { Fixture::error = value; }
inline uint64_t GetTickCount64() { return Fixture::now; }
inline HANDLE GetCurrentProcess() { return &Fixture::peer; }
inline BOOL DuplicateHandle(HANDLE, HANDLE source, HANDLE, HANDLE* out, DWORD, BOOL, DWORD) {
    *out = source; return TRUE;
}
inline HANDLE CreateEventW(void*, BOOL, BOOL, void*) {
    Fixture::events.push_back(std::make_unique<Fixture::Event>());
    return Fixture::events.back().get();
}
inline BOOL CloseHandle(HANDLE) { return TRUE; }
inline BOOL ResetEvent(HANDLE handle) { static_cast<Fixture::Event*>(handle)->set = false; return TRUE; }
inline BOOL SetEvent(HANDLE handle) { static_cast<Fixture::Event*>(handle)->set = true; return TRUE; }
inline DWORD WaitForSingleObject(HANDLE handle, DWORD timeout) {
    if (static_cast<Fixture::Event*>(handle)->set) return WAIT_OBJECT_0;
    if (!Fixture::workerThread && Fixture::worker.joinable() && timeout) {
        std::unique_lock guard(Fixture::lock);
        Fixture::changed.wait(guard, [] { return Fixture::parked; });
        if (static_cast<Fixture::Event*>(handle)->set) return WAIT_OBJECT_0;
    }
    Fixture::now += timeout;
    return WAIT_TIMEOUT;
}
inline BOOL PeekNamedPipe(HANDLE, void*, DWORD, DWORD*, DWORD*, DWORD*) { return TRUE; }
inline BOOL GetExitCodeThread(HANDLE, DWORD* code) { *code = 1; return TRUE; }
inline BOOL ReadFile(HANDLE, void* data, DWORD bytes, DWORD* read, OVERLAPPED*) {
    if (Fixture::workerThread && Fixture::parkRead) {
        Fixture::parkRead = false;
        Fixture::Park();
    }
    *read = std::min<DWORD>(bytes, 16);
    if (Fixture::cursor + *read > Fixture::input.size()) { SetLastError(ERROR_BROKEN_PIPE); return FALSE; }
    std::memcpy(data, Fixture::input.data() + Fixture::cursor, *read);
    Fixture::cursor += *read;
    return TRUE;
}
inline BOOL WriteFile(HANDLE, const void* data, DWORD bytes, DWORD* written, OVERLAPPED*) {
    *written = std::min<DWORD>(bytes, 16);
    const auto* at = static_cast<const unsigned char*>(data);
    Fixture::output.insert(Fixture::output.end(), at, at + *written);
    if (Fixture::onWrite) Fixture::onWrite();
    return TRUE;
}
inline DWORD WaitForMultipleObjects(DWORD, const HANDLE*, BOOL, DWORD timeout) {
    Fixture::now += timeout; return WAIT_TIMEOUT;
}
inline BOOL CancelIoEx(HANDLE, OVERLAPPED*) { return TRUE; }
inline BOOL GetOverlappedResult(HANDLE, OVERLAPPED*, DWORD*, BOOL) { SetLastError(ERROR_IO_INCOMPLETE); return FALSE; }
inline BOOL GetExitCodeProcess(HANDLE, DWORD* code) { *code = Fixture::peer.set ? 7 : 259; return TRUE; }
inline BOOL TerminateProcess(HANDLE, DWORD) { ++Fixture::kills; Fixture::peer.set = true; return TRUE; }
inline BOOL TrySubmitThreadpoolCallback(void (*run)(void*, void*), void* object, void*) {
    ++Fixture::submissions;
    if (Fixture::failNextSubmission) {
        Fixture::failNextSubmission = false; ++Fixture::failedSubmissions; return FALSE;
    }
    if (Fixture::deferNextSubmission) {
        Fixture::deferNextSubmission = false;
        Fixture::parkRead = true;
        const auto tick = Fixture::now;
        Fixture::worker = std::thread([=] {
            Fixture::workerThread = true; Fixture::now = tick; run(nullptr, object);
        });
    } else run(nullptr, object);
    return TRUE;
}
