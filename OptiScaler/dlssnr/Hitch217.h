#pragma once

#include "Performance212.h"
#include <atomic>
#ifdef _WIN32
#include "Creation217.h"
#endif

// No driver calls, I/O, or borrowed resource pointers on the producer side.
// This journal observes the same retired tickets as LemmyFrame213, not the display.
namespace DlssNr::Hitch217
{
using Tick = std::uint64_t;
inline constexpr unsigned Capacity = 128;
inline std::atomic<bool> enabled { false };

struct Side
{
    Tick id, stamp, fg, gpu, wall, wait, lock, alloc, record, model;
    Tick matchedProvider, context;
    std::uint32_t frame, viewport;
    template <typename E> static Side Read(const E& e) noexcept
    {
        // Ticket zero means there is no exact SL join. Never serialize the
        // provider address or reuse an NR call ID as a display frame number.
        const Tick matched = e.exact ? (e.source ? e.source : e.ticket) : 0;
        return { e.id,        e.stamp,      e.fg,        e.gpu,   e.cpu.wall,    e.cpu.wait,  e.cpu.lock,
                 e.cpu.alloc, e.cpu.record, e.cpu.model, matched, e.key.context, e.key.token, e.key.viewport };
    }
};

struct Sample
{
    Side before;
    struct End : Side
    {
        Tick gap;
    } after;
    Tick epoch;
    unsigned stream;
    bool active;
};

struct Journal
{
    std::array<Sample, Capacity> rows;
    Tick start[4], epoch[4], lost;
    unsigned head, count;

    // Called inside the non-blocking Events213 gate. Newest requests may be lost
    // under pressure, but cannot overwrite the evidence of the initial stall.
    template <typename E> void Accept(unsigned index, const E& prev, const E& e) noexcept
    {
        if (!e.ticket)
            return;
        if (!e.gap || !start[index] || e.stamp < start[index])
        {
            start[index] = e.stamp;
            ++epoch[index];
        }
        if (e.gap <= 50000 || !prev.ticket || e.ticket != prev.ticket + 1 || e.stamp <= prev.stamp ||
            e.stamp - prev.stamp != e.gap)
            return;
        if (count == Capacity)
        {
            ++lost;
            return;
        }
        rows[(head + count) % Capacity] = {
            Side::Read(prev), { Side::Read(e), e.gap }, epoch[index], index, e.stamp - start[index] >= 30000000
        };
        ++count;
    }

    bool Pop(Sample& row) noexcept
    {
        if (!count)
            return false;
        row = rows[head];
        head = (head + 1) % Capacity;
        --count;
        return true;
    }
};
inline Journal journal {};
template <typename E> inline void Observe(unsigned index, const E& previous, const E& event) noexcept
{
    if (enabled.load(std::memory_order_relaxed))
        journal.Accept(index, previous, event);
}

inline Tick Micros() noexcept
{
    return std::chrono::duration_cast<std::chrono::microseconds>(Perf212::Clock::now().time_since_epoch()).count();
}
struct Calibration
{
    Tick us = 0, qpc = 0, frequency = 0, error = 0, pid = 0;
    Calibration() noexcept
    {
#ifdef _WIN32
        pid = GetCurrentProcessId();
        LARGE_INTEGER tick {}, freq {};
        if (!QueryPerformanceFrequency(&freq) || freq.QuadPart <= 0)
            return;
        const auto a = Micros();
        if (!QueryPerformanceCounter(&tick) || tick.QuadPart <= 0)
            return;
        const auto b = Micros();
        if (b < a)
            return;
        error = b - a;
        us = a + error / 2;
        qpc = static_cast<Tick>(tick.QuadPart);
        frequency = static_cast<Tick>(freq.QuadPart);
#endif
    }
};

inline void Pump(std::atomic_flag& gate, const std::atomic<unsigned>& drops, Tick now) noexcept
{
    // A single consumer claims a drain slot. Never wait on an observer or
    // compete with the original collectors on every frame.
    static std::atomic<Tick> last { 0 };
    auto prior = last.load(std::memory_order_relaxed);
    if (now <= prior || now - prior < 100000 || !last.compare_exchange_strong(prior, now, std::memory_order_relaxed))
        return;
#ifdef _WIN32
    Creation217::Poll();
#endif
    if (gate.test_and_set(std::memory_order_acquire))
        return;
    Sample s {};
    const auto lost = journal.lost;
    const bool found = journal.Pop(s);
    gate.clear(std::memory_order_release);
    if (!found)
        return;
    try
    {
        const Calibration clock;
        const char* const streams[] = { "XeFG-input", "NR-SR-call", "NR-present-call", "NR-dispatch-call" };
        const auto& p = s.before;
        const auto& e = s.after;
        LOG_INFO("LemmyHitch217 series={} epoch={} prev_id={} id={} start_us={} end_us={} gap_us={} sync_us={} "
                 "sync_qpc={} qpc_freq={} sync_error_us={} prev_nr_us={} prev_gpu_slot_us={} prev_submit_offset_us={} "
                 "nr_us={} wait_us={} lock_us={} alloc_us={} record_us={} model_us={} gpu_slot_us={} "
                 "xefg_submit_offset_us={} dropped_total={} lost_events={} phase={} pid={} "
                 "prev_sl_join={} sl_join={} sl_context={} sl_frame={} sl_view={}",
                 streams[s.stream], s.epoch, p.id, e.id, p.stamp, e.stamp, e.gap, clock.us, clock.qpc, clock.frequency,
                 clock.error, p.wall, p.gpu, p.fg, e.wall, e.wait, e.lock, e.alloc, e.record, e.model, e.gpu, e.fg,
                 drops.load(std::memory_order_relaxed), lost, s.active ? "active" : "startup", clock.pid,
                 p.matchedProvider, e.matchedProvider, e.context, e.frame, e.viewport);
    }
    catch (...)
    {
    }
}

inline void Poll(std::atomic_flag& gate, const std::atomic<unsigned>& drops) noexcept
{
#ifdef _WIN32
    static const bool requested = []
    {
        wchar_t value[2] {};
        return GetEnvironmentVariableW(L"LEMMY_217_TRACE", value, 2) == 1 && value[0] == L'1';
    }();
    if (!requested)
        return;
    if (!enabled.load(std::memory_order_relaxed))
        enabled.store(true, std::memory_order_relaxed);
#endif
    if (enabled.load(std::memory_order_relaxed))
        Pump(gate, drops, Micros());
}
} // namespace DlssNr::Hitch217
