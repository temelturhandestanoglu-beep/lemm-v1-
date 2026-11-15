// Compile the unmodified production translation unit against Win32 doubles. Real SDK
// cross-compilation separately checks ABI, SEH and architecture-specific CONTEXT fields.
#include "crashsnap-win-stubs/windows.h"
#include "crashsnap-win-stubs/dbghelp.h"
#include "crashsnap-win-stubs/psapi.h"
#include <array>
#include <chrono>
#include <condition_variable>
#include <cstring>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include <unistd.h>

extern "C" { IMAGE_DOS_HEADER __ImageBase; }

namespace WinFixture
{
using namespace std::chrono_literals;
thread_local bool inHandler = false;
thread_local unsigned handlerDepth = 0;
thread_local DWORD threadId = 42, lastError = 0;
std::atomic<PVECTORED_EXCEPTION_HANDLER> handler {};
std::atomic<LPTHREAD_START_ROUTINE> workerEntry {};
std::atomic<int> forbidden {}, dumpCalls {}, fileCalls {}, removeCalls {}, closedEvents {}, eventCalls {};
std::atomic<bool> workerCreated {}, workerEnded {}, workerWaiting {}, selfPinned {};
std::atomic<bool> dumpEntered {}, loadEntered {}, captureEntered {}, invokeReturned {};
std::atomic<bool> notifyEntered {};
std::atomic<bool> filterReentered {};
std::atomic<unsigned> nestedWaits {};
std::atomic<DWORD> handlerWait {};
bool failLoad = false, failThread = false, failEvent = false, failHandler = false, failPin = false;
bool failFile = false, failDump = false, timeoutHandler = false, faultInWorker = false;
bool faultInFilter = false;
bool blockLoad = false, blockDump = false, blockCapture = false, blockNotify = false;
std::mutex barrier;
std::condition_variable cv;
std::uintptr_t stackBase = 0;
std::size_t stackBytes = 0;
EXCEPTION_RECORD dumpedRecord {};
EXCEPTION_POINTERS* activePointers = nullptr;
CONTEXT dumpedContext {};
DWORD dumpedThread = 0;
bool dumpedChainCleared = false;
FILE* textCopy = nullptr;
std::wstring dumpPath, textPath;

struct Handle { enum Kind { Event, File, Thread } kind; explicit Handle(Kind k) : kind(k) {} virtual ~Handle() = default; };
struct Event : Handle {
    std::mutex mutex; std::condition_variable condition; bool manual, signaled;
    Event(bool m, bool s) : Handle(Handle::Event), manual(m), signaled(s) {}
};
struct Token : Handle { explicit Token(Kind k) : Handle(k) {} };
void Heavy() { if (inHandler) ++forbidden; }
void Require(bool ok, const char* why) { if (!ok) throw std::runtime_error(why); }
template<class F> void Until(F predicate) {
    const auto end = std::chrono::steady_clock::now()+2s;
    while (!predicate()) {
        if (std::chrono::steady_clock::now() >= end) throw std::runtime_error("fixture wait expired");
        std::this_thread::yield();
    }
}
void Release(bool& flag) { std::lock_guard lock(barrier); flag = false; cv.notify_all(); }
std::uintptr_t Base() { return reinterpret_cast<std::uintptr_t>(&__ImageBase); }
LONG Invoke(EXCEPTION_POINTERS* ptrs) {
    const auto previous = inHandler; inHandler = true; ++handlerDepth;
    const auto fn = handler.load(); const LONG result = fn ? fn(ptrs) : EXCEPTION_CONTINUE_SEARCH;
    --handlerDepth; inHandler = previous; return result;
}
std::string Text() {
    if (!textCopy) return {};
    std::rewind(textCopy); std::string value; char part[1024];
    while (const auto n = std::fread(part, 1, sizeof(part), textCopy)) value.append(part, n);
    return value;
}
struct Input {
    std::array<std::uintptr_t, 512> stack {};
    EXCEPTION_RECORD nested {}, record {};
    CONTEXT context {};
    EXCEPTION_POINTERS pointers { &record, &context };
    Input() {
        stack[0] = Base()+16; stack[1] = Base()+32;
        stackBase = reinterpret_cast<std::uintptr_t>(stack.data()); stackBytes = sizeof(stack);
        record.ExceptionCode = EXCEPTION_ACCESS_VIOLATION;
        record.ExceptionAddress = reinterpret_cast<void*>(Base()+8);
        record.ExceptionRecord = &nested; record.NumberParameters = 2;
        record.ExceptionInformation[0] = 8; record.ExceptionInformation[1] = 0x12345;
#if defined(_M_X64)
        context.Rsp = stackBase; context.Esp = 0;
#else
        context.Esp = stackBase; context.Rsp = 0;
#endif
        context.Rip = 0x112233; context.Eip = 0x445566;
        context.ContextFlags = 0x100043;
    }
};
}

HANDLE GetCurrentProcess() { return reinterpret_cast<HANDLE>(1); }
DWORD GetCurrentProcessId() { return 1234; }
DWORD GetCurrentThreadId() { return WinFixture::threadId; }
DWORD GetLastError() { return WinFixture::lastError; }
void SetLastError(DWORD value) { WinFixture::lastError = value; }
BOOL GetModuleHandleExW(DWORD flags, LPCWSTR address, HMODULE* out) {
    using namespace WinFixture; Heavy(); lastError = 0;
    if (flags & GET_MODULE_HANDLE_EX_FLAG_PIN) {
        if (failPin) return FALSE;
        selfPinned = true; *out = &__ImageBase; return TRUE;
    }
    const auto pc = reinterpret_cast<std::uintptr_t>(address);
    if (pc >= Base() && pc < Base()+4096) { *out = &__ImageBase; return TRUE; }
    return FALSE;
}
DWORD GetModuleFileNameW(HMODULE, wchar_t* out, DWORD cap) {
    WinFixture::Heavy(); const wchar_t* name = L"C:\\fixture.dll";
    if (cap <= std::wcslen(name)) return 0;
    std::wcscpy(out, name); return static_cast<DWORD>(std::wcslen(name));
}
BOOL GetModuleInformation(HANDLE, HMODULE, MODULEINFO* out, DWORD) {
    WinFixture::Heavy(); *out = { &__ImageBase, 4096, nullptr }; return TRUE;
}
DWORD GetTempPathW(DWORD cap, wchar_t* out) {
    WinFixture::Heavy(); if (cap < 6) return 6; std::wcscpy(out, L"/tmp/"); return 5;
}
SIZE_T VirtualQuery(const void* address, MEMORY_BASIC_INFORMATION* out, SIZE_T) {
    using namespace WinFixture; const auto at = reinterpret_cast<std::uintptr_t>(address);
    if (at >= stackBase && at < stackBase+stackBytes) {
        std::unique_lock lock(barrier); captureEntered = true; cv.notify_all();
        cv.wait(lock, [] { return !blockCapture; });
        *out = { reinterpret_cast<void*>(stackBase), nullptr, 0, stackBytes, MEM_COMMIT, PAGE_READWRITE, MEM_PRIVATE };
    } else {
        if (faultInFilter && !filterReentered.exchange(true)) Invoke(activePointers);
        *out = { const_cast<void*>(address), nullptr, 0, 4096, MEM_COMMIT, PAGE_READWRITE,
                 at == 0x400000 ? MEM_IMAGE : MEM_PRIVATE };
    }
    return sizeof(*out);
}
HMODULE LoadLibraryExW(LPCWSTR name, HANDLE, DWORD flags) {
    using namespace WinFixture; Heavy(); Require(std::wcscmp(name, L"dbghelp.dll") == 0, "unexpected DLL");
    Require(flags == LOAD_LIBRARY_SEARCH_SYSTEM32, "dbghelp must load from System32");
    std::unique_lock lock(barrier); loadEntered = true; cv.notify_all(); cv.wait(lock, [] { return !blockLoad; });
    return failLoad ? nullptr : reinterpret_cast<HMODULE>(2);
}
BOOL FreeLibrary(HMODULE) { WinFixture::Heavy(); return TRUE; }
FARPROC GetProcAddress(HMODULE, const char* name) {
    WinFixture::Heavy(); WinFixture::Require(std::strcmp(name, "MiniDumpWriteDump") == 0, "unexpected export");
    return reinterpret_cast<FARPROC>(&MiniDumpWriteDump);
}
PVOID AddVectoredExceptionHandler(ULONG, PVECTORED_EXCEPTION_HANDLER fn) {
    WinFixture::Heavy(); if (WinFixture::failHandler) return nullptr;
    WinFixture::handler = fn; return reinterpret_cast<void*>(3);
}
ULONG RemoveVectoredExceptionHandler(PVOID) {
    WinFixture::Heavy(); ++WinFixture::removeCalls; WinFixture::handler = nullptr; return 1;
}
HANDLE CreateEventW(void*, BOOL manual, BOOL signaled, LPCWSTR) {
    WinFixture::Heavy(); ++WinFixture::eventCalls;
    return WinFixture::failEvent ? nullptr : new WinFixture::Event(manual, signaled);
}
BOOL SetEvent(HANDLE handle) {
    if (WinFixture::inHandler) {
        std::unique_lock lock(WinFixture::barrier); WinFixture::notifyEntered = true;
        WinFixture::cv.notify_all(); WinFixture::cv.wait(lock, [] { return !WinFixture::blockNotify; });
        WinFixture::lastError = 0x99; // The real handler must preserve the caller's LastError.
    }
    if (!handle) return FALSE;
    auto* event = static_cast<WinFixture::Event*>(handle);
    std::lock_guard lock(event->mutex); event->signaled = true; event->condition.notify_all(); return TRUE;
}
DWORD WaitForSingleObject(HANDLE handle, DWORD milliseconds) {
    using namespace WinFixture;
    if (inHandler) {
        if (handlerDepth > 1) ++nestedWaits;
        handlerWait = milliseconds;
        Require(milliseconds != INFINITE && milliseconds <= 2000, "handler wait must be bounded");
        if (timeoutHandler) return WAIT_TIMEOUT;
    } else workerWaiting = true;
    auto* event = static_cast<Event*>(handle); if (!event) return WAIT_FAILED;
    std::unique_lock lock(event->mutex);
    if (milliseconds == INFINITE) event->condition.wait(lock, [&] { return event->signaled; });
    else if (!event->condition.wait_for(lock, std::chrono::milliseconds(milliseconds), [&] { return event->signaled; }))
        return WAIT_TIMEOUT;
    if (!event->manual) event->signaled = false;
    return WAIT_OBJECT_0;
}
HANDLE CreateThread(void*, SIZE_T, LPTHREAD_START_ROUTINE fn, void* argument, DWORD, DWORD*) {
    using namespace WinFixture; Heavy(); if (failThread) return nullptr;
    workerEntry = fn; workerCreated = true;
    std::thread([=] { threadId = 84; fn(argument); workerEnded = true; cv.notify_all(); }).detach();
    return new Token(Handle::Thread);
}
BOOL CloseHandle(HANDLE handle) {
    WinFixture::Heavy(); if (!handle || handle == INVALID_HANDLE_VALUE) return FALSE;
    auto* h = static_cast<WinFixture::Handle*>(handle);
    if (h->kind == WinFixture::Handle::Event) ++WinFixture::closedEvents;
    delete h; return TRUE;
}
HANDLE CreateFileW(LPCWSTR path, DWORD, DWORD, void*, DWORD, DWORD, HANDLE) {
    using namespace WinFixture; Heavy(); ++fileCalls; dumpPath = path;
    if (failFile) { lastError = ERROR_WRITE_FAULT; return INVALID_HANDLE_VALUE; }
    return new Token(Handle::File);
}
int _wfopen_s(FILE** out, const wchar_t* path, const wchar_t*) {
    using namespace WinFixture; Heavy(); textPath = path; *out = std::tmpfile();
    if (!*out) return 1;
    textCopy = fdopen(dup(fileno(*out)), "r"); return 0;
}
BOOL MiniDumpWriteDump(HANDLE, DWORD, HANDLE, MINIDUMP_TYPE, PMINIDUMP_EXCEPTION_INFORMATION info,
                       PMINIDUMP_USER_STREAM_INFORMATION, PMINIDUMP_CALLBACK_INFORMATION) {
    using namespace WinFixture; Heavy(); ++dumpCalls;
    if (faultInWorker) { Input nested; Invoke(&nested.pointers); }
    std::unique_lock lock(barrier); dumpEntered = true; cv.notify_all(); cv.wait(lock, [] { return !blockDump; });
    dumpedThread = info->ThreadId;
    dumpedRecord = *info->ExceptionPointers->ExceptionRecord;
    dumpedContext = *info->ExceptionPointers->ContextRecord;
    dumpedChainCleared = info->ExceptionPointers->ExceptionRecord->ExceptionRecord == nullptr;
    lastError = failDump ? ERROR_WRITE_FAULT : 0; return !failDump;
}

#include "../OptiScaler/dlssnr/amd/CrashSnap.cpp"
#ifdef CRASHSNAP_LEGACY
namespace dlssnr::crashsnap { void DisableCrashSnap() {} }
BOOL OptiScalerIsCrashSnapWorkerStart(const void*) { return FALSE; }
#endif

int main(int argc, char** argv)
{
    using namespace WinFixture;
    try {
        Require(argc == 2, "scenario required"); const std::string scenario = argv[1]; Input input;
        activePointers = &input.pointers;
        if (scenario == "dbghelp_failure") failLoad = true;
        if (scenario == "thread_failure") failThread = true;
        if (scenario == "event_failure") failEvent = true;
        if (scenario == "handler_failure") failHandler = true;
        if (scenario == "pin_failure") failPin = true;
        if (scenario == "disk_failure") failFile = true;
        if (scenario == "dump_failure") failDump = true;
        if (scenario == "worker_fault") faultInWorker = true;
        if (scenario == "filter_reentry") { faultInFilter = true; input.record.ExceptionAddress = nullptr; }
        if (scenario == "before_ready") blockLoad = true;
        if (scenario == "stop_capture" || scenario == "concurrent_crash") blockCapture = true;
        if (scenario == "stop_publish") { blockNotify = true; timeoutHandler = true; }
        const bool delayed = scenario == "copied_context" || scenario == "second_crash" || scenario == "stop_write";
        if (delayed) { blockDump = true; timeoutHandler = true; }
        dlssnr::crashsnap::EnableCrashSnap();
        Require(!OptiScalerIsCrashSnapWorkerStart(nullptr) &&
                !OptiScalerIsCrashSnapWorkerStart(reinterpret_cast<const void*>(&GetCurrentThreadId)),
                "worker export must not exclude unrelated startup thread addresses");
        if (workerCreated)
            Require(OptiScalerIsCrashSnapWorkerStart(reinterpret_cast<const void*>(workerEntry.load())),
                    "worker export must match exactly the real CreateThread entry before readiness");
        if (failLoad || failThread || failEvent || failHandler || failPin) {
            Until([] { return !workerCreated || workerEnded; });
            Require(!handler, "startup failure must leave handler uninstalled");
            Require(dumpCalls == 0, "startup failure must not dump");
            dlssnr::crashsnap::DisableCrashSnap(); return 0;
        }
        if (scenario == "before_ready") {
            Until([] { return loadEntered.load(); });
            Require(!handler, "handler installed before worker dependencies ready");
            Require(Invoke(&input.pointers) == EXCEPTION_CONTINUE_SEARCH, "early exception disposition");
            dlssnr::crashsnap::DisableCrashSnap(); Release(blockLoad); Until([] { return workerEnded.load(); });
            Require(!handler && dumpCalls == 0, "shutdown during startup must not arm handler"); return 0;
        }
        Until([] { return handler && (!workerCreated || workerWaiting); });
        if (scenario == "stop_idle") {
            const auto dispatched = handler.load();
            const auto before = std::chrono::steady_clock::now(); dlssnr::crashsnap::DisableCrashSnap();
            Require(std::chrono::steady_clock::now()-before < 100ms, "stop hook must not join or wait");
            Until([] { return workerEnded.load(); });
            Require(!handler && selfPinned, "stop unregisters VEH while module remains safe for callbacks");
            Require(closedEvents == 0, "published event handles must outlive late handler callbacks");
            inHandler = true; const auto late = dispatched(&input.pointers); inHandler = false;
            Require(late == EXCEPTION_CONTINUE_SEARCH && dumpCalls == 0 && forbidden == 0,
                    "already-dispatched callback must safely return after worker exit"); return 0;
        }
        if (scenario == "filter") {
            input.record.ExceptionCode = 0xe06d7363;
            Invoke(&input.pointers); Require(dumpCalls == 0, "C++ control flow must not dump");
            input.record.ExceptionCode = EXCEPTION_ACCESS_VIOLATION;
            input.record.ExceptionAddress = reinterpret_cast<void*>(0x400000);
            Invoke(&input.pointers); Require(dumpCalls == 0, "other image exception must not dump");
            input.record.ExceptionAddress = nullptr;
        }
        if (scenario == "null_context") {
            Require(Invoke(nullptr) == EXCEPTION_CONTINUE_SEARCH, "null pointer disposition");
            EXCEPTION_POINTERS missing { &input.record, nullptr };
            Require(Invoke(&missing) == EXCEPTION_CONTINUE_SEARCH, "null context disposition");
            Require(dumpCalls == 0, "incomplete exception cannot publish a snapshot");
            dlssnr::crashsnap::DisableCrashSnap(); Until([] { return workerEnded.load(); }); return 0;
        }
        if (scenario == "concurrent_crash") {
            std::atomic<bool> start {};
            std::atomic<unsigned> returned {}, wrongDisposition {};
            std::vector<std::thread> faults;
            for (unsigned i = 0; i < 12; ++i) faults.emplace_back([&, i] {
                threadId = 100+i;
                while (!start.load()) std::this_thread::yield();
                if (Invoke(&input.pointers) != EXCEPTION_CONTINUE_SEARCH) ++wrongDisposition;
                ++returned;
            });
            start = true;
            Until([] { return captureEntered.load(); });
            Until([&] { return returned.load() == 11; }); // Only the winning capture may wait.
            Release(blockCapture);
            for (auto& fault : faults) fault.join();
            Until([] { return workerEnded.load(); });
            Require(wrongDisposition == 0 && dumpCalls == 1 && forbidden == 0,
                    "concurrent faults must yield one owner/writer and no synchronous I/O");
            Require(dumpedThread >= 100 && dumpedThread < 112, "winning thread identity must be retained");
            return 0;
        }
        std::atomic<LONG> disposition { -1 };
        std::atomic<DWORD> restoredError {};
        std::thread fault([&] {
            threadId = 77; lastError = 0xa55a;
            disposition = Invoke(&input.pointers); restoredError = lastError; invokeReturned = true;
        });
        if (scenario == "stop_capture") {
            Until([] { return captureEntered.load(); });
            dlssnr::crashsnap::DisableCrashSnap();
            Require(!workerEnded, "stop cannot tear down an in-progress snapshot publication");
            Release(blockCapture);
        }
        if (scenario == "stop_publish") {
            Until([] { return notifyEntered.load(); });
            dlssnr::crashsnap::DisableCrashSnap(); Until([] { return workerEnded.load(); });
            Require(closedEvents == 0, "published event must survive a suspended handler notification");
            Release(blockNotify);
        }
        if (delayed) {
            Until([] { return dumpEntered.load(); });
            Until([] { return invokeReturned.load(); });
            input.context.Rip = input.context.Eip = 0xdeadbeef;
            input.record.ExceptionInformation[1] = 0xdeadbeef;
            input.record.ExceptionAddress = nullptr;
            if (scenario == "second_crash") {
                Require(Invoke(&input.pointers) == EXCEPTION_CONTINUE_SEARCH, "second exception disposition");
                Require(dumpCalls == 1, "second crash must not enter writer");
            }
            if (scenario == "stop_write") {
                dlssnr::crashsnap::DisableCrashSnap();
                Require(!workerEnded && closedEvents == 0, "stop cannot release a live writer or callback handles");
            }
            Release(blockDump);
        }
        fault.join();
        Require(disposition == EXCEPTION_CONTINUE_SEARCH, "handler must not consume exceptions");
        Require(restoredError == 0xa55a, "handler changed the fault thread's LastError");
        Require(forbidden == 0, "handler performed file, loader, allocation or dump work synchronously");
        Require(nestedWaits == 0, "reentry while inspecting exception metadata entered a second blocking handler");
        Until([] { return workerEnded.load(); });
        if (scenario == "stop_capture" || scenario == "stop_publish") {
            Require(dumpCalls == 0, "cancelled snapshot must not be written"); return 0;
        }
        Require(selfPinned, "worker/VEH code must remain mapped across FreeLibrary and timeout");
        Require(handlerWait > 0 && handlerWait <= 2000, "fault-thread wait must be finite");
        Require(closedEvents == 0, "late handler must not see a closed or reused event");
        if (failFile) Require(dumpCalls == 0, "failed dump open cannot call MiniDumpWriteDump");
        else {
            Require(dumpCalls == 1 && dumpedThread == 77, "dump must name captured fault thread, once");
            Require(dumpedRecord.ExceptionInformation[1] == 0x12345, "exception record was borrowed");
            Require(dumpedContext.Rip == 0x112233 && dumpedContext.Eip == 0x445566, "context was borrowed or truncated");
            Require(dumpedContext.ContextFlags == 0x100003, "copied CONTEXT must not advertise borrowed XSTATE storage");
            Require(dumpedChainCleared, "exception chain must not retain a transient pointer");
        }
        if (failFile || failDump) Require(Text().find("dump_error=29") != std::string::npos, "dump error code was not captured immediately");
        Require(textPath.find(L"1234") != std::wstring::npos && dumpPath.find(L"1234") != std::wstring::npos,
                "separate helper/game processes must not overwrite each other's crash files");
        Require(Text().find("stack_capture_words=512") != std::string::npos,
                "snapshot must use the matching architecture's stack register");
#if defined(_M_X64)
        Require(Text().find("arch=x64") != std::string::npos, "x64 architecture note");
#else
        Require(Text().find("arch=x86") != std::string::npos, "x86 architecture note");
#endif
        return 0;
    } catch (const std::exception& e) { std::fprintf(stderr, "%s\n", e.what()); return 1; }
}
