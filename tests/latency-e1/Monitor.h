#pragma once
#include <windows.h>
#include <psapi.h>
#include <cassert>
#include <cstdio>
#pragma comment(lib,"psapi.lib")
struct Monitor
{
    ULONGLONG begin = GetTickCount64(), next = 30000;
    DWORD handles = 0;
    SIZE_T base = 0, high = 0;
    void sample(HANDLE h, unsigned frames, const char* name, bool finish = false)
    {
        const ULONGLONG ms = GetTickCount64() - begin;
        if (!finish && ms < next) return;
        next = ms + 30000;
        DWORD count = 0;
        PROCESS_MEMORY_COUNTERS_EX counter {};
        assert(GetProcessHandleCount(h, &count));
        assert(GetProcessMemoryInfo(h,reinterpret_cast<PROCESS_MEMORY_COUNTERS*>(&counter),sizeof(counter)));
        if (!base) { base = counter.PrivateUsage; handles = count; }
        if (high < counter.PrivateUsage) high = counter.PrivateUsage;
        printf("%s elapsed_ms=%llu frames=%u handles=%lu change=%ld private_KiB=%zu change_KiB=%lld peak_sample_KiB=%zu\n",
               name,ms,frames,count,long(count)-long(handles),counter.PrivateUsage/1024,
               (static_cast<long long>(counter.PrivateUsage)-static_cast<long long>(base))/1024,high/1024);
        fflush(stdout);
        if (finish)
        {
            assert(count <= handles + 8);
            assert(counter.PrivateUsage <= base + 64*1024*1024);
        }
    }
};
