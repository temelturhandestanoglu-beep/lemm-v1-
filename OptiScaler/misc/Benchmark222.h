#pragma once
// GPL-3.0. Settle interval and low-1% definition after OpenNR-OptiScaler 57378a2b6e3.
// Observe one source per run. A request for N frames is never proof that N were produced.
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <functional>
#include <numeric>
#include <string_view>
#include <vector>

namespace LemmyBench222
{
using Tick = std::int64_t;
using Ticket = std::uint64_t;
inline constexpr Tick Settle = 3000000, Duration = 90000000, Break = 3000000;
inline constexpr unsigned Capacity = 131072;
inline Tick Now() noexcept
{
    return std::chrono::duration_cast<std::chrono::microseconds>(
               std::chrono::steady_clock::now().time_since_epoch()).count();
}

enum class Source : unsigned { Off, Xe, Open, OpenInput, Base, Unavailable };

inline Source Identify(std::string_view provider, std::string_view stage) noexcept
{
    if (provider == "XeFG" && stage == "sdk")
        return Source::Xe;
    if (provider == "OpenFG" && stage == "present")
        return Source::Open;
    if (provider == "OpenFG" && stage == "input")
        return Source::OpenInput;
    return Source::Off; // including OpenFG's queue
}

struct Gap
{
    unsigned us = 0;
    Tick end = 0;
};

struct Report
{
    unsigned count = 0, generated = 0, unknown = 0, dropped = 0, breaks = 0, gaps = 0;
    unsigned p99 = 0, validModel = 0, delayed = 0;
    bool usable = false, needsModel = false, interrupted = false;
    Tick lastModel = 0;
    Ticket epoch = 0, stream = 0;
    unsigned width = 0, height = 0, route = 0;
    Ticket firstInput = 0, lastInput = 0;
    unsigned realInputs = 0;
    bool modelFirst = false;
    bool CompleteNR() const noexcept
    {
        return !needsModel || (!interrupted && firstInput && validModel == realInputs &&
            realInputs == count + 1 && lastInput - firstInput == count && Duration - lastModel <= Break);
    }
    bool changed = false, dynamic = false, host = false, waiting = false;
    Source kind = Source::Off;
    Tick elapsed = 0, first = 0, finalTime = 0;
    double fps = 0, totalFps = 0, low = 0;
    std::array<Gap, 3> worst {};
};

struct Samples
{
    Report run {};
    std::vector<unsigned> times;

    // Called only after the menu transfers ownership to a worker.
    Report Summarize()
    {
        Report r = run;
        r.usable = r.count >= 100 && !r.changed && !r.waiting && !r.dropped && !r.breaks &&
                   r.first <= Break && Duration - r.finalTime <= Break &&
                   r.CompleteNR();
        if (!r.count)
            return r;
        const auto n = (r.count + 99u) / 100u;
        const auto p = r.count / 100u; // descending nearest-rank P99 index
        std::partial_sort(times.begin(), times.begin() + p + 1, times.end(), std::greater<>());
        r.p99 = times[p];
        r.low = 1e6 * n / std::accumulate(times.begin(), times.begin() + n, 0.0);
        r.fps = 1e6 * r.count / r.elapsed;
        if (!r.unknown && !r.dropped && !r.changed && r.kind != Source::Base)
            r.totalFps = 1e6 * (r.generated + r.count) / r.elapsed;
        return r;
    }
};

class Meter
{
    // The low byte identifies the provider. A new generation rejects callbacks from a cancelled run.
    std::atomic<Ticket> token { 0 };
    Ticket generation = 0;
    std::atomic_flag writing = ATOMIC_FLAG_INIT;
    // High 32 bits are the generation. Count contention without charging a later run.
    std::atomic<Ticket> losses { 0 };
    std::atomic<Tick> start { 0 };
    Samples samples;
    const void* owner = nullptr;
    unsigned mode = 0, observedLoss = 0;
    Tick last = 0;
    Ticket epoch = 0;
    unsigned width = 0, height = 0, path = 0;
    bool trackModel = false;

    bool Enter(Ticket id) noexcept
    {
        if (!id || Token() != id)
            return false;
        if (writing.test_and_set(std::memory_order_acquire))
        {
            auto busy = losses.load(std::memory_order_relaxed);
            if (busy >> 32 == id >> 8)
                losses.compare_exchange_strong(busy, busy + 1, std::memory_order_relaxed);
            return false;
        }
        if (Token() == id)
            return true;
        writing.clear(std::memory_order_release);
        return false;
    }

  public:
    Ticket Token() const noexcept { return token.load(std::memory_order_acquire); }
    bool Active() const noexcept { return Token() != 0; }
    static Source Kind(Ticket id) noexcept { return static_cast<Source>(id & 255u); }
    Tick Start() const noexcept { return start.load(std::memory_order_acquire); }

    // UI only. Reserve the entire bound once. A callback cannot allocate or wait.
    bool Begin(Source selected, Tick now, bool dynamic = false, bool host = false, bool waitModel = false)
    {
        if (selected == Source::Off || selected == Source::Unavailable ||
            writing.test_and_set(std::memory_order_acquire))
            return false;
        if (Active())
        {
            writing.clear(std::memory_order_release);
            return false;
        }
        try
        {
            samples.times.reserve(Capacity);
        }
        catch (...)
        {
            writing.clear(std::memory_order_release);
            return false;
        }
        samples.times.clear();
        samples.run = {};
        samples.run.kind = selected;
        samples.run.dynamic = dynamic;
        samples.run.host = host;
        samples.run.waiting = samples.run.needsModel = trackModel = waitModel;
        epoch = 0;
        owner = nullptr;
        last = 0;
        observedLoss = 0;
        start.store(waitModel ? 0 : now + Settle, std::memory_order_release);
        ++generation;
        losses.store(generation << 32, std::memory_order_relaxed);
        token.store((generation << 8) | static_cast<unsigned>(selected), std::memory_order_release);
        writing.clear(std::memory_order_release);
        return true;
    }

    // Before the first valid output, refused frames leave the meter waiting. Once started, a
    // missing source or changed configuration invalidates this run, never a newer one.
    void Model(Ticket id, Tick now, bool valid, bool old, Ticket generationId,
               unsigned w, unsigned h, unsigned route, Ticket input, Ticket stream = 0) noexcept
    {
        if (!Enter(id)) return;
        auto& r = samples.run;
        if (trackModel)
        {
            if (!valid || !w || !h || !generationId || !input)
                r.changed |= !r.waiting;
            else
            {
                if (r.waiting)
                {
                    r.waiting = false;
                    epoch = generationId;
                    width = w;
                    height = h;
                    path = route;
                    r.epoch = epoch;
                    r.stream = stream;
                    r.width = w;
                    r.height = h;
                    r.route = route;
                    start.store(now + Settle, std::memory_order_release);
                }
                r.changed |= r.stream != stream || epoch != generationId || width != w || height != h || path != route;
                if (now >= Start() && now <= Start() + Duration)
                {
                    const auto offset = now - Start();
                    r.interrupted |= offset < r.lastModel || offset - r.lastModel > Break;
                    // A measured source delivers one real callback per input. Its order relative to
                    // submission depends on the API, but it must remain 1:1 within this session.
                    // A delayed image is correlated by the input, not the older image it contains.
                    if (!r.validModel)
                    {
                        r.firstInput = input;
                        r.modelFirst = !r.realInputs;
                    }
                    r.interrupted |= input < r.firstInput || input - r.firstInput != r.validModel ||
                                     r.realInputs != r.validModel + unsigned(!r.modelFirst);
                    r.lastInput = input;
                    r.lastModel = offset;
                    ++r.validModel;
                    r.delayed += old;
                }
            }
        }
        writing.clear(std::memory_order_release);
    }
    void Reject(Ticket id) noexcept { Model(id, 0, false, false, 0, 0, 0, 0, 0); }

    void Add(Ticket id, Source kind, const void* producer, Tick now, int extra, unsigned target) noexcept
    {
        if (Kind(id) != kind || !Enter(id))
            return;
        const auto from = Start();
        auto& r = samples.run;
        if (from && now >= from && now <= from + Duration)
        {
            const unsigned loss = static_cast<unsigned>(losses.load(std::memory_order_relaxed));
            if (loss != observedLoss)
                last = 0;
            observedLoss = loss;
            if (!producer || (last && now <= last) || samples.times.size() >= Capacity)
            {
                ++r.dropped;
                last = 0;
            }
            else if (owner && (owner != producer || (!r.dynamic && mode != target)))
            {
                // Never aggregate intervals of two independent producers or two fixed settings.
                r.changed = true;
                last = 0;
            }
            else
            {
                if (trackModel)
                {
                    if (!r.realInputs && !r.validModel)
                        r.modelFirst = false;
                    r.interrupted |= r.validModel != r.realInputs + unsigned(r.modelFirst);
                    ++r.realInputs;
                }
                const auto dt = now - last;
                if (last && dt > Break)
                    ++r.breaks;
                else if (last)
                {
                    const auto us = static_cast<unsigned>(dt);
                    samples.times.push_back(us);
                    ++r.count;
                    r.elapsed += dt;
                    if (kind == Source::OpenInput || extra < 0 || extra > 32)
                        ++r.unknown;
                    else
                        r.generated += static_cast<unsigned>(extra);
                    if (us > 50000)
                        ++r.gaps;
                    Gap g { us, now - from };
                    for (auto& high : r.worst)
                        if (g.us > high.us)
                            std::swap(g, high);
                }
                if (!owner)
                    r.first = now - from;
                r.finalTime = now - from;
                owner = producer;
                mode = target;
                last = now;
            }
        }
        writing.clear(std::memory_order_release);
    }

    // Only the UI can stop the run. Retry next menu tick if a producer is finishing a sample.
    bool Finish(Samples* out) noexcept
    {
        if (writing.test_and_set(std::memory_order_acquire))
            return false;
        token.store(0, std::memory_order_release);
        if (out)
        {
            out->run = samples.run;
            out->run.dropped += static_cast<unsigned>(losses.load(std::memory_order_relaxed));
            samples.times.swap(out->times);
        }
        writing.clear(std::memory_order_release);
        return true;
    }
};

inline Meter meter;
inline void Feed(const void* producer, const char* provider, const char* stage, int extra, unsigned target) noexcept
{
    const Ticket id = meter.Token();
    if (!id || !provider || !stage)
        return;
    const Source kind = Identify(provider, stage);
    if (kind == Meter::Kind(id))
        meter.Add(id, kind, producer, Now(), extra, target);
}

inline void GamePresent(const void* producer, unsigned api) noexcept
{
    const Ticket id = meter.Token();
    if (Meter::Kind(id) == Source::Base)
        meter.Add(id, Source::Base, producer, Now(), 0, api);
}

inline void ModelResult(Ticket id, bool valid, bool delayed, Ticket epoch,
                        unsigned width, unsigned height, unsigned path, Ticket input, Ticket stream = 0) noexcept
{
    if (id)
        meter.Model(id, Now(), valid, delayed, epoch, width, height, path, input, stream);
}
} // namespace LemmyBench222
