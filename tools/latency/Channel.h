#pragma once
#include <windows.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include "../dx9-x86/dx9_wire.h"
#include "Gate.h"

namespace latency
{
using U = unsigned long long;
inline U tick() { LARGE_INTEGER v; QueryPerformanceCounter(&v); return v.QuadPart; }
inline U freq() { LARGE_INTEGER v; QueryPerformanceFrequency(&v); return v.QuadPart; }
inline LONG read(volatile LONG& v) { return InterlockedCompareExchange(&v, 0, 0); }
struct Row
{
    U generation, id, stamp[32], data[20];
};
static_assert(sizeof(Row) == 432);
struct Ring
{
    volatile LONG head, tail, drops;
    Row rows[512];
    void put(const Row& r)
    {
        unsigned i = unsigned(read(head)) & 511, next = (i + 1) & 511;
        if (next == (unsigned(read(tail)) & 511)) { InterlockedIncrement(&drops); return; }
        rows[i] = r;
        InterlockedExchange(&head, LONG(next));
    }
    bool take(Row& r)
    {
        unsigned i = unsigned(read(tail)) & 511;
        if (i == (unsigned(read(head)) & 511)) return false;
        r = rows[i];
        InterlockedExchange(&tail, LONG((i+1)&511));
        return true;
    }
};
struct Channel
{
    volatile LONG mode, allowed, outputs, delay, vrr, fault, serial, reserved;
    volatile LONG depth, jumps, applied, rejected;
    Ring proxy, host;
};
static_assert(sizeof(Channel) == 442448);
inline Channel* channel = nullptr;
inline Channel* connect(DWORD pid, bool create)
{
    wchar_t key[96];
    swprintf_s(key, L"Local\\LemmylevniLatency212E1v2_%lu", pid);
    HANDLE file = create ? CreateFileMappingW(INVALID_HANDLE_VALUE, nullptr, PAGE_READWRITE, 0, sizeof(Channel), key)
                         : OpenFileMappingW(FILE_MAP_ALL_ACCESS, FALSE, key);
    if (!file) return nullptr;
    if (create && GetLastError() == ERROR_ALREADY_EXISTS) { CloseHandle(file); return nullptr; }
    auto view = static_cast<Channel*>(MapViewOfFile(file, FILE_MAP_ALL_ACCESS, 0, 0, sizeof(Channel)));
    if (!create || !view) CloseHandle(file); // Keep the host name alive until process exit.
    return view;
}
}
