#pragma once
// CPU wall times only. The proxy Stage is serialized by the bridge and the host runs on one thread.
// Recording uses the existing transfers, never a new GPU query, flush, fence or wait.
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cwchar>

namespace dx9wire::transfer216
{
using Tick = int64_t;
constexpr unsigned Batch = 600;

struct Metric
{
    uint64_t sum = 0, peak = 0;
    unsigned over1ms = 0;

    void Add(uint64_t ticks, uint64_t frequency)
    {
        sum += ticks;
        if (ticks > peak)
            peak = ticks;
        over1ms += ticks > frequency / 1000;
    }
};

// A single bounded, self-contained snapshot per process. The worker owns no pointer into
// the stage, device, host or CRT path objects. A slow disk can lose a report, never queue a backlog.
struct Packet
{
    wchar_t path[MAX_PATH] {};
    char line[512] {};
    DWORD size = 0;
    HMODULE reference = nullptr;
};
inline Packet packet {};
inline std::atomic_flag busy = ATOMIC_FLAG_INIT;

inline void CALLBACK Append(PTP_CALLBACK_INSTANCE instance, void*)
{
    if (packet.reference)
        FreeLibraryWhenCallbackReturns(instance, packet.reference);
    const auto file = CreateFileW(packet.path, FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                                  nullptr, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file != INVALID_HANDLE_VALUE)
    {
        DWORD written = 0;
        WriteFile(file, packet.line, packet.size, &written, nullptr);
        CloseHandle(file);
    }
    busy.clear(std::memory_order_release);
}

struct Timing
{
    wchar_t path[MAX_PATH] {};
    uint64_t frequency = 0;
    DWORD game = 0;
    UINT width = 0, height = 0;
    bool host = false;
    unsigned samples = 0, invalid = 0, dropped = 0;
    Metric read, lock, copy, beforeLock;
    unsigned earlyReads = 0;

    // Once per new shared-memory stage. A new size or device starts a separate window.
    void Start(const wchar_t* folder, DWORD gameId, bool isHost, UINT w, UINT h)
    {
        *this = {};
        if (!folder || std::wcslen(folder) + 24 >= MAX_PATH)
            return;
        wchar_t ini[MAX_PATH] {};
        std::swprintf(ini, MAX_PATH, L"%ls\\OptiScaler.ini", folder);
        LARGE_INTEGER f {};
        if (!GetPrivateProfileIntW(L"Dx9X86", L"TransferTiming", 1, ini) || !QueryPerformanceFrequency(&f) ||
            f.QuadPart <= 0)
            return;
        std::swprintf(path, MAX_PATH, L"%ls\\dx9-transfer.log", folder);
        frequency = static_cast<uint64_t>(f.QuadPart);
        game = gameId;
        host = isHost;
        width = w;
        height = h;
    }

    Tick Stamp() const
    {
        LARGE_INTEGER q {};
        return frequency && QueryPerformanceCounter(&q) ? q.QuadPart : 0;
    }

    bool Publish()
    {
        if (busy.test_and_set(std::memory_order_acquire))
            return false;
        std::wmemcpy(packet.path, path, MAX_PATH);
        // Work on integer microseconds so the log has no locale-dependent decimal separators.
        const auto us = [&](uint64_t ticks, unsigned count = 1) {
            return static_cast<unsigned long long>(double(ticks) * 1000000. / double(frequency) / count + .5);
        };
        char fields[320] {};
        if (host)
            std::snprintf(fields, sizeof(fields), "submit_us=%llu/%llu/%u", us(copy.sum, samples), us(copy.peak),
                          copy.over1ms);
        else
            std::snprintf(fields, sizeof(fields), "read_us=%llu/%llu/%u lock_us=%llu/%llu/%u copy_us=%llu/%llu/%u "
                          "early=%u before_lock_us=%llu/%llu/%u",
                          us(read.sum, samples), us(read.peak), read.over1ms, us(lock.sum, samples), us(lock.peak),
                          lock.over1ms, us(copy.sum, samples), us(copy.peak), copy.over1ms, earlyReads,
                          earlyReads ? us(beforeLock.sum, earlyReads) : 0ULL, us(beforeLock.peak), beforeLock.over1ms);
        SYSTEMTIME t {};
        GetLocalTime(&t);
        const int n = std::snprintf(packet.line, sizeof(packet.line),
                                    "%02u:%02u:%02u.%03u DX9Transfer216 %s game=%lu %ux%u n=%u invalid=%u "
                                    "dropped=%u avg/max/over1ms %s\r\n",
                                    unsigned(t.wHour), unsigned(t.wMinute), unsigned(t.wSecond), unsigned(t.wMilliseconds),
                                    host ? "host" : "proxy", game, width, height, samples, invalid, dropped, fields);
        // Hold the DLL (but not the host EXE) until the last instruction of this callback has returned.
        packet.reference = nullptr;
        if (n > 0 && size_t(n) < sizeof(packet.line) &&
            (host || GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, reinterpret_cast<LPCWSTR>(&packet),
                                         &packet.reference)))
        {
            packet.size = DWORD(n);
            if (TrySubmitThreadpoolCallback(Append, nullptr, nullptr))
                return true;
            if (packet.reference)
                FreeLibrary(packet.reference);
        }
        busy.clear(std::memory_order_release);
        return false;
    }

    void Record(Tick begin, Tick readDone, Tick locked, Tick end, Tick lockStart, bool early)
    {
        if (!frequency)
            return;
        if (begin <= 0 || readDone < begin || lockStart < readDone || locked < lockStart || end < locked)
        {
            ++invalid;
            return;
        }
        read.Add(readDone - begin, frequency);
        if (early)
        {
            // Includes host ACK and the bridge checks between submission and LockRect.
            ++earlyReads;
            beforeLock.Add(lockStart - readDone, frequency);
        }
        lock.Add(locked - lockStart, frequency);
        copy.Add(end - locked, frequency);
        if (++samples == Batch)
        {
            dropped = Publish() ? 0 : dropped + 1;
            samples = invalid = 0;
            earlyReads = 0;
            read = lock = copy = beforeLock = {};
        }
    }
    void Record(Tick begin, Tick readDone, Tick locked, Tick end)
    {
        Record(begin, readDone, locked, end, readDone, false);
    }
    void Submit(Tick begin, Tick end) { Record(begin, begin, begin, end); }
};
} // namespace dx9wire::transfer216
