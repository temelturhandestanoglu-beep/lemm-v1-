#pragma once
// CPU wall times only. The proxy Stage is serialized by the bridge and the host runs on one thread.
// Recording uses the existing transfers, never a new GPU query, flush, fence or wait.
#include <atomic>
#include <algorithm>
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

// The two processes share a QPC timebase. Correlate by game, generation and frame id.
// Proxy: first copy call, before Post, before Post, collected ACK. Host: upload start,
// Present start, Present return, observed copy completion. Never sum overlapping spans.
struct Span
{
    uint64_t id;
    Tick begin, first, second, end;
};
struct Timelines
{
    Span frames[Batch] {};
    uint64_t generation = 0;
    unsigned count = 0, rejected = 0;

    void Add(uint64_t gen, Span s)
    {
        if (!gen || !s.id || s.begin <= 0 || s.first < s.begin || s.second < s.first || s.end < s.second ||
            count >= Batch || (count && (gen != generation || s.id <= frames[count - 1].id)))
        {
            ++rejected;
            return;
        }
        generation = gen;
        frames[count++] = s;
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
    Timelines trace;
    uint64_t frequency = 0;
    DWORD game = 0;
    bool host = false, detailed = false;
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
        // Percentiles, formatting and all disk I/O run on the original bounded worker.
        const auto& trace = packet.trace;
        const unsigned n = trace.count;
        if (n)
        {
            Tick durations[Batch];
            for (unsigned i = 0; i < n; ++i)
                durations[i] = trace.frames[i].end - trace.frames[i].begin;
            std::sort(durations, durations + n);
            const auto percentile = [&](unsigned p) {
                return static_cast<unsigned long long>(double(durations[(n * p + 99) / 100 - 1]) *
                                                       1000000. / double(packet.frequency) + .5);
            };
            const char* side = packet.host ? "host" : "proxy";
            const unsigned long long gen = trace.generation;
            char line[384];
            const int size = std::snprintf(line, sizeof(line),
                "DX9Span217 %s game=%lu gen=%llu n=%u invalid=%u ids=%llu-%llu p95/p99/max_us=%llu/%llu/%llu\r\n",
                side, packet.game, gen, n, trace.rejected, static_cast<unsigned long long>(trace.frames[0].id),
                static_cast<unsigned long long>(trace.frames[n - 1].id), percentile(95), percentile(99), percentile(100));
            if (size > 0 && size_t(size) < sizeof(line))
                WriteFile(file, line, DWORD(size), &written, nullptr);
            // The default is one anchor per window. TransferTiming=2 enables full rows for short A/B captures.
            for (unsigned i = 0; i < (packet.detailed ? n : 1u); ++i)
            {
                const auto& s = trace.frames[i];
                const int bytes = std::snprintf(line, sizeof(line),
                    "DX9Frame217 %s game=%lu gen=%llu id=%llu hz=%llu qpc=%lld/%lld/%lld/%lld\r\n",
                    side, packet.game, gen, static_cast<unsigned long long>(s.id),
                    static_cast<unsigned long long>(packet.frequency), static_cast<long long>(s.begin),
                    static_cast<long long>(s.first), static_cast<long long>(s.second), static_cast<long long>(s.end));
                if (bytes > 0 && size_t(bytes) < sizeof(line))
                    WriteFile(file, line, DWORD(bytes), &written, nullptr);
            }
        }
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
    Timelines trace;
    Tick capture = 0;
    Span sent {};
    uint64_t sentGeneration = 0;
    bool detailed = false;

    // Once per new shared-memory stage. A new size or device starts a separate window.
    void Start(const wchar_t* folder, DWORD gameId, bool isHost, UINT w, UINT h)
    {
        *this = {};
        if (!folder || std::wcslen(folder) + 24 >= MAX_PATH)
            return;
        wchar_t ini[MAX_PATH] {};
        std::swprintf(ini, MAX_PATH, L"%ls\\OptiScaler.ini", folder);
        LARGE_INTEGER f {};
        const auto timing = GetPrivateProfileIntW(L"Dx9X86", L"TransferTiming", 1, ini);
        if (!timing || !QueryPerformanceFrequency(&f) || f.QuadPart <= 0)
            return;
        detailed = timing == 2;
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

    void ProxyEvent(uint64_t gen, uint64_t id, bool posting)
    {
        if (!frequency)
            return;
        const Tick now = Stamp();
        if (posting)
        {
            sent = { id, capture, now, now, 0 };
            sentGeneration = gen;
            return;
        }
        if (id == sent.id && gen == sentGeneration)
        {
            sent.end = now;
            trace.Add(gen, sent);
        }
        else
            ++trace.rejected;
        sent = {};
    }

    void HostFrame(uint64_t gen, uint64_t id, Tick present, Tick returned, Tick observed)
    {
        if (frequency)
            trace.Add(gen, { id, capture, present, returned, observed });
    }

    bool Publish()
    {
        if (busy.test_and_set(std::memory_order_acquire))
            return false;
        packet.trace = trace;
        packet.frequency = frequency;
        packet.game = game;
        packet.host = host;
        packet.detailed = detailed;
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
            trace.count = trace.rejected = 0;
            earlyReads = 0;
            read = lock = copy = beforeLock = {};
        }
    }
    void Record(Tick begin, Tick readDone, Tick locked, Tick end)
    {
        Record(begin, readDone, locked, end, readDone, false);
    }
    void Submit(Tick begin, Tick end)
    {
        capture = begin;
        Record(begin, begin, begin, end);
    }
};
} // namespace dx9wire::transfer216
