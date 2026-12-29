// Test-only x86 client. A row follows the reset back to A, after the ACK check.
// No inference about physical GPU completion, residency or object ownership.
#include <psapi.h>
#include <tlhelp32.h>
#pragma comment(lib, "psapi.lib")

static void ObserveBoundary(unsigned cycle)
{
    const DWORD own = GetCurrentProcessId();
    DWORD helper = 0;
    PROCESSENTRY32W entry { sizeof(entry) };
    HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    Require(snapshot != INVALID_HANDLE_VALUE && Process32FirstW(snapshot, &entry), "process sample");
    do {
        if (entry.th32ParentProcessID == own && _wcsicmp(entry.szExeFile, L"OptiScalerDx9Host.exe") == 0)
        {
            Require(!helper, "more than one helper");
            helper = entry.th32ProcessID;
        }
    } while (Process32NextW(snapshot, &entry));
    CloseHandle(snapshot);
    Require(helper != 0, "helper not found");
    DWORD clientThreads = 0, helperThreads = 0;
    snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD, 0);
    THREADENTRY32 thread { sizeof(thread) };
    Require(snapshot != INVALID_HANDLE_VALUE && Thread32First(snapshot, &thread), "thread sample");
    do {
        clientThreads += thread.th32OwnerProcessID == own;
        helperThreads += thread.th32OwnerProcessID == helper;
        thread.dwSize = sizeof(thread);
    } while (Thread32Next(snapshot, &thread));
    CloseHandle(snapshot);
    Require(clientThreads && helperThreads, "no live threads");
    FILE* log = nullptr;
    Require(fopen_s(&log, "process.csv", cycle ? "a" : "w") == 0 && log, "counter file");
    for (auto pid : {own, helper})
    {
        HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
        PROCESS_MEMORY_COUNTERS_EX memory {};
        DWORD handles = 0;
        Require(process && GetProcessMemoryInfo(process, reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&memory),
                sizeof(memory)) && GetProcessHandleCount(process, &handles), "process counters");
        CloseHandle(process);
        Require(memory.PrivateUsage && handles, "empty process counters");
        Require(std::fprintf(log, "%u,%lld,%lu,%zu,%lu,%lu\n", cycle, Now(), pid, memory.PrivateUsage,
                    handles, pid == own ? clientThreads : helperThreads) > 0, "write counters");
    }
    Require(std::fclose(log) == 0, "flush counters");
}
