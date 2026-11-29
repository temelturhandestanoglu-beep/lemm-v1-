// One best-effort crash report per process. The VEH only captures a bounded,
// owned snapshot, wakes an existing worker and waits at most kFaultWaitMs.
// Every exception continues through the game's normal exception handling.
#define NOMINMAX
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include "../../diagnostics/FaultEvidenceOperations.h"
#include <dbghelp.h>
#include <psapi.h>
#include <cstdio>
#include <cwchar>
#include <cstdint>
#include <atomic>
#include <bit>
#include "CrashSnap.h"
#include "CrashSnapHandoff.h"

extern "C" IMAGE_DOS_HEADER __ImageBase;

namespace dlssnr::crashsnap
{
namespace
{
constexpr DWORD kFaultWaitMs = 1500;
constexpr std::size_t kStackWords = 512;

struct Snapshot
{
    EXCEPTION_RECORD record {};
    CONTEXT context {};
    DWORD threadId = 0;
    std::uintptr_t stackPointer = 0;
    std::uintptr_t stack[kStackWords] {};
    std::size_t stackCount = 0;
};

using DumpFn = BOOL(WINAPI*)(HANDLE, DWORD, HANDLE, MINIDUMP_TYPE, PMINIDUMP_EXCEPTION_INFORMATION,
                            PMINIDUMP_USER_STREAM_INFORMATION, PMINIDUMP_CALLBACK_INFORMATION);

SnapshotHandoff<Snapshot> s_handoff;
std::atomic<HANDLE> s_request { nullptr };
std::atomic<DWORD> s_workerId { 0 };
std::atomic_flag s_handlerActive = ATOMIC_FLAG_INIT;
HANDLE s_done = nullptr;
std::uintptr_t s_moduleBegin = 0, s_moduleEnd = 0;
wchar_t s_textPath[MAX_PATH * 2] {}, s_dumpPath[MAX_PATH * 2] {};
DumpFn s_writeDump = nullptr; // Used only by the worker after initialization.
static_assert(std::atomic<HANDLE>::is_always_lock_free && std::atomic<DWORD>::is_always_lock_free);

bool IsCandidate(EXCEPTION_POINTERS* ptrs) noexcept
{
    __try
    {
        if (!ptrs || !ptrs->ExceptionRecord || !ptrs->ContextRecord)
            return false;
        const DWORD code = ptrs->ExceptionRecord->ExceptionCode;
        if (code != 0xC0000005 && code != 0xC0000409 && code != 0xC0000417 && code != 0x80000003)
            return false;
        const auto pc = reinterpret_cast<std::uintptr_t>(ptrs->ExceptionRecord->ExceptionAddress);
        if (pc >= s_moduleBegin && pc < s_moduleEnd)
            return true;
        if (code != EXCEPTION_ACCESS_VIOLATION)
            return false;
        // Detect null/stale calls without consulting the loader from a faulting
        // thread. MEM_IMAGE faults in other modules remain the game's concern.
        MEMORY_BASIC_INFORMATION region {};
        return !VirtualQuery(reinterpret_cast<const void*>(pc), &region, sizeof(region)) || region.Type != MEM_IMAGE;
    }
    __except (EXCEPTION_EXECUTE_HANDLER)
    {
        return false;
    }
}

bool CaptureSnapshot(EXCEPTION_POINTERS* ptrs, DWORD threadId, Snapshot& out) noexcept
{
    __try
    {
        out.record = *ptrs->ExceptionRecord;
        out.record.ExceptionRecord = nullptr; // A chained record belongs to the faulting stack.
        if (out.record.NumberParameters > 15)
            out.record.NumberParameters = 15;
        out.context = *ptrs->ContextRecord;
        // CONTEXT_EX/XSTATE trails the caller's CONTEXT; that allocation is not
        // part of this fixed copy. Preserve the architecture and ordinary flags.
        out.context.ContextFlags &= ~(CONTEXT_XSTATE & 0x0000FFFFUL);
        out.threadId = threadId;
#if defined(_M_X64)
        out.stackPointer = static_cast<std::uintptr_t>(out.context.Rsp);
#elif defined(_M_IX86)
        out.stackPointer = static_cast<std::uintptr_t>(out.context.Esp);
#else
#error CrashSnap needs an explicit CONTEXT implementation for this architecture
#endif
        out.stackCount = 0;
    }
    __except (EXCEPTION_EXECUTE_HANDLER)
    {
        return false;
    }

    // Capture only committed, readable words in the current region. The bounded
    // SEH read also tolerates another thread unmapping it after VirtualQuery.
    __try
    {
        MEMORY_BASIC_INFORMATION region {};
        if (!out.stackPointer || !VirtualQuery(reinterpret_cast<const void*>(out.stackPointer), &region, sizeof(region)) ||
            region.State != MEM_COMMIT || (region.Protect & (PAGE_GUARD | PAGE_NOACCESS)))
            return true;
        const auto base = reinterpret_cast<std::uintptr_t>(region.BaseAddress);
        if (out.stackPointer < base || out.stackPointer - base >= region.RegionSize)
            return true;
        const auto available = (region.RegionSize - (out.stackPointer - base)) / sizeof(std::uintptr_t);
        const auto count = available < kStackWords ? available : kStackWords;
        const auto* stack = reinterpret_cast<const std::uintptr_t*>(out.stackPointer);
        while (out.stackCount < count)
        {
            out.stack[out.stackCount] = stack[out.stackCount];
            ++out.stackCount;
        }
    }
    __except (EXCEPTION_EXECUTE_HANDLER)
    {
        // The record/context and any words already copied remain useful.
    }
    return true;
}

FILE* OpenStackText(const Snapshot& snapshot)
{
    FILE* file = nullptr;
    if (_wfopen_s(&file, s_textPath, L"w") != 0 || !file)
        return nullptr;
#if defined(_M_X64)
    constexpr const char* architecture = "x64";
#else
    constexpr const char* architecture = "x86";
#endif
    std::fprintf(file, "code=%08lx at=%p thread=%lu arch=%s\nstack_capture_words=%zu\n",
                 static_cast<unsigned long>(snapshot.record.ExceptionCode), snapshot.record.ExceptionAddress,
                 static_cast<unsigned long>(snapshot.threadId), architecture, snapshot.stackCount);
    unsigned found = 0;
    for (std::size_t i = 0; i < snapshot.stackCount && found < 24; ++i)
    {
        HMODULE module = nullptr;
        // A reference protects each module while its filename is inspected.
        if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS,
                                reinterpret_cast<LPCWSTR>(snapshot.stack[i]), &module))
            continue;
        wchar_t name[MAX_PATH] {};
        GetModuleFileNameW(module, name, MAX_PATH);
        name[MAX_PATH - 1] = 0;
        const wchar_t* tail = std::wcsrchr(name, L'\\');
        std::fprintf(file, "[sp+%03zx] %ls+0x%llx\n", i * sizeof(std::uintptr_t), tail ? tail + 1 : name,
                     static_cast<unsigned long long>(snapshot.stack[i] - reinterpret_cast<std::uintptr_t>(module)));
        FreeLibrary(module);
        ++found;
    }
    std::fprintf(file, "dump_state=pending\n");
    std::fflush(file); // Preserve the small note even if DbgHelp later stalls.
    return file;
}

DWORD WriteDump(Snapshot& snapshot)
{
    const HANDLE file = CreateFileW(s_dumpPath, GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE){
        const auto error=GetLastError();
        LmvEvidence::Observe(LmvEvidence::Site::DumpCreate,LmvEvidence::EventKind::Failure,{},LmvEvidence::Value(snapshot.threadId),
            LmvEvidence::Outcome::Failed,LmvEvidence::ResultDomain::Win32,error);
        return error;
    }
    EXCEPTION_POINTERS pointers { &snapshot.record, &snapshot.context };
    MINIDUMP_EXCEPTION_INFORMATION info { snapshot.threadId, &pointers, FALSE };
    const auto type = static_cast<MINIDUMP_TYPE>(MiniDumpNormal | MiniDumpWithUnloadedModules);
    LmvEvidence::Scope dump(LmvEvidence::Site::DumpWrite,LmvEvidence::EvidenceClass::FileIo,{},LmvEvidence::Value(snapshot.threadId));
    const BOOL written = s_writeDump(GetCurrentProcess(), GetCurrentProcessId(), file, type, &info, nullptr, nullptr);
    const DWORD error = written ? ERROR_SUCCESS : GetLastError();
    LmvEvidence::Details d{};if(!written){d.valid=d.AuxiliaryError;d.auxiliaryError=error;}
    dump.Returned(LmvEvidence::ResultDomain::Boolean,written!=0,written!=0,&d);
    CloseHandle(file);
    return error;
}

void WriteReport(Snapshot& snapshot) noexcept
{
    FILE* text = OpenStackText(snapshot);
    const DWORD error = WriteDump(snapshot);
    if (text)
    {
        std::fprintf(text, "dump_error=%lu\n", static_cast<unsigned long>(error));
        std::fclose(text);
    }
}

LONG WINAPI OnException(EXCEPTION_POINTERS* ptrs)
{
    const DWORD savedError = GetLastError();
    const DWORD threadId = GetCurrentThreadId();
    // Guard before reading any borrowed exception metadata. A fault while
    // classifying it must not recursively start another capture or wait.
    if (threadId != s_workerId.load(std::memory_order_relaxed) &&
        !s_handlerActive.test_and_set(std::memory_order_acquire))
    {
        if (IsCandidate(ptrs))
        {
            const auto captured = s_handoff.TryCapture(
                [&](Snapshot& out) noexcept {
                    if(!CaptureSnapshot(ptrs,threadId,out))return false;
                    auto d=LmvEvidence::Object(out.record.ExceptionAddress);d.valid|=d.Observed;d.observed=threadId;
                    LmvEvidence::Observe(LmvEvidence::Site::FirstChance,LmvEvidence::EventKind::Transition,LmvEvidence::Current(),d,
                        LmvEvidence::Outcome::Returned,LmvEvidence::ResultDomain::ExceptionCode,out.record.ExceptionCode);
                    return true;
                });
            if (captured != SnapshotHandoff<Snapshot>::CaptureResult::Ignored)
            {
                SetEvent(s_request.load(std::memory_order_acquire));
                if (captured == SnapshotHandoff<Snapshot>::CaptureResult::Queued)
                    WaitForSingleObject(s_done, kFaultWaitMs);
                // A timeout is not permission to release the snapshot or handles.
            }
        }
        s_handlerActive.clear(std::memory_order_release);
    }
    SetLastError(savedError);
    return EXCEPTION_CONTINUE_SEARCH;
}

DWORD WINAPI Worker(void*)
{
    s_workerId.store(GetCurrentThreadId(), std::memory_order_relaxed);
    HMODULE dbghelp = LoadLibraryExW(L"dbghelp.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (dbghelp)
        s_writeDump = std::bit_cast<DumpFn>(GetProcAddress(dbghelp, "MiniDumpWriteDump"));
    wchar_t temporary[MAX_PATH] {};
    const DWORD length = GetTempPathW(MAX_PATH, temporary);
    MODULEINFO module {};
    const bool moduleKnown = GetModuleInformation(GetCurrentProcess(), reinterpret_cast<HMODULE>(&__ImageBase),
                                                  &module, sizeof(module)) != FALSE;
    HANDLE request = nullptr, done = nullptr;
    PVOID handler = nullptr;
    bool published = false;
    if (s_writeDump && length > 0 && length < MAX_PATH && moduleKnown && !s_handoff.ShouldExit())
    {
        s_moduleBegin = reinterpret_cast<std::uintptr_t>(module.lpBaseOfDll);
        s_moduleEnd = s_moduleBegin + module.SizeOfImage;
        const bool pathsReady = _snwprintf_s(s_textPath, _TRUNCATE, L"%lsopti_crash_stack_%lu.txt", temporary,
                                            static_cast<unsigned long>(GetCurrentProcessId())) > 0 &&
                                _snwprintf_s(s_dumpPath, _TRUNCATE, L"%lsopti_crash_%lu.dmp", temporary,
                                            static_cast<unsigned long>(GetCurrentProcessId())) > 0;
        if (pathsReady && s_moduleEnd > s_moduleBegin)
        {
            request = CreateEventW(nullptr, FALSE, FALSE, nullptr);
            done = CreateEventW(nullptr, TRUE, FALSE, nullptr);
            if (request && done && !s_handoff.ShouldExit())
            {
                s_done = done;
                handler = AddVectoredExceptionHandler(1, OnException);
                if (handler)
                {
                    // Once published these two handles remain process-owned.
                    // Disable and an already-dispatched handler can still use
                    // them after RemoveVectoredExceptionHandler returns.
                    s_request.store(request, std::memory_order_release);
                    published = true;
                    if (s_handoff.Arm())
                    {
                        while (!s_handoff.ShouldExit())
                        {
                            if (WaitForSingleObject(request, INFINITE) != WAIT_OBJECT_0)
                                break;
                            if (s_handoff.TryWrite(WriteReport))
                                SetEvent(done);
                        }
                    }
                }
            }
        }
    }
    s_handoff.RequestStop();
    if (handler)
        RemoveVectoredExceptionHandler(handler);
    if (!published)
    {
        // No handler could claim work, and Disable could never see these.
        if (request) CloseHandle(request);
        if (done) CloseHandle(done);
    }
    if (dbghelp) FreeLibrary(dbghelp);
    return 0;
}
}

void EnableCrashSnap()
{
    if (!s_handoff.BeginInitialization())
        return;
    HMODULE pinned = nullptr;
    // A suspended VEH entry can begin after unregistration. Pinning is the
    // explicit conservative contract: enabling CrashSnap disables hot-unload
    // of this module for this process. No worker/VEH code can become unmapped.
    if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_PIN,
                            reinterpret_cast<LPCWSTR>(&__ImageBase), &pinned))
    {
        s_handoff.FailInitialization();
        return;
    }
    const HANDLE thread = CreateThread(nullptr, 0, Worker, nullptr, 0, nullptr);
    if (thread)
        CloseHandle(thread); // No join, including from the loader-lock stop hook.
    else
        s_handoff.FailInitialization();
}

void DisableCrashSnap()
{
    s_handoff.RequestStop();
    if (const HANDLE request = s_request.load(std::memory_order_acquire))
        SetEvent(request);
}
}

// tools/dx9-x86's x64 helper waits for the core's startup threads. This explicit
// predicate excludes only our persistent worker, even before its thread ID has
// been published. It does not classify any other core thread as ready.
extern "C" __declspec(dllexport) BOOL OptiScalerIsCrashSnapWorkerStart(const void* start)
{
    return start == reinterpret_cast<const void*>(&dlssnr::crashsnap::Worker) ? TRUE : FALSE;
}
