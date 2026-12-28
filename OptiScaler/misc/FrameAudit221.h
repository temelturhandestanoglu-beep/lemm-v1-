#pragma once
#include "Benchmark222.h"
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstddef>
#include <cstdint>

namespace Fg221
{
// The UI request may change while a HUD-less input is missing. Disabling never needs that input.
template<class Set>
bool Transition(bool& applied, bool requested, bool hudless, Set set)
{
    if (requested == applied || (requested && !hudless) || !set(requested))
        return false;
    applied = requested;
    return true;
}

inline bool DirectIntel(const void* origin, const void* fg, const void* sr)
{
    return origin && (origin == fg || origin == sr);
}

// Only the unpublished suffix belongs to this transaction. Never release a texture in an active set.
template<class T, std::size_t Rows, std::size_t Columns, class Create>
bool Allocate(T* (&sets)[Rows][Columns], unsigned first, unsigned end, Create create)
{
    if (end > Columns || first > end)
        return false;
    T* pending[Rows][Columns] {};
    for (std::size_t i = 0; i < Rows; ++i)
        for (unsigned j = first; j < end; ++j)
        {
            if (sets[i][j])
                continue;
            T* resource = nullptr;
            if (!create(&resource) || !resource)
            {
                for (auto& row : pending)
                    for (auto* p : row)
                        if (p)
                            p->Release();
                return false;
            }
            pending[i][j] = resource;
        }
    for (std::size_t i = 0; i < Rows; ++i)
        for (unsigned j = first; j < end; ++j)
            if (pending[i][j])
                sets[i][j] = pending[i][j];
    return true;
}

struct Summary
{
    int64_t micros = 0;
    unsigned real = 0, generated = 0, unknown = 0, p99 = 0, queued = 0;
};

// One window per producer. The first call anchors time. A missing provider status is never estimated.
class Window
{
    const void* owner = nullptr;
    int64_t last = 0;
    uint64_t stream = 0;
    unsigned target = 0;
    std::array<unsigned, 120> intervals {};
    Summary sum {};

  public:
    bool Sample(const void* producer, int64_t now, int extra, Summary& out, unsigned queued = 0, unsigned mode = 0)
    {
        const auto dt = now - last;
        last = now;
        if (!producer || owner != producer || target != mode || dt <= 0 || dt > 2000000)
        {
            static std::atomic<uint64_t> sequence { 0 };
            stream = producer ? sequence.fetch_add(1, std::memory_order_relaxed) + 1 : 0;
            target = mode;
            owner = producer;
            sum = {};
            return false;
        }
        if (extra < 0 || extra > 32)
            ++sum.unknown;
        else
            sum.generated += static_cast<unsigned>(extra);
        sum.queued += queued;
        sum.micros += dt;
        intervals[sum.real++] = static_cast<unsigned>(dt);
        if (sum.real != intervals.size())
            return false;
        constexpr std::size_t index = (120 * 99 + 99) / 100 - 1;
        std::nth_element(intervals.begin(), intervals.begin() + index, intervals.end());
        sum.p99 = intervals[index];
        out = sum;
        sum = {};
        return true;
    }
#if defined(_WIN32) && defined(LOG_INFO)
    void Record(const void* producer, const char* provider, int extra, const char* stage, unsigned queued = 0, unsigned mode = 0)
    {
        static const bool enabled = [] {
            wchar_t value[2] {};
            return GetEnvironmentVariableW(L"LEMMY_221_COMPARE", value, 2) == 1 && value[0] == L'1';
        }();
        LemmyBench222::Feed(producer, provider, stage, extra, mode);
        if (!enabled)
            return;
        const auto stamp = std::chrono::steady_clock::now().time_since_epoch();
        Summary s;
        if (Sample(producer, std::chrono::duration_cast<std::chrono::microseconds>(stamp).count(), extra, s, queued, mode))
        {
            if (s.queued)
                LOG_INFO("LemmyCompare221 provider={} real={} generated={} unknown={} us={} p99_us={} stage={} queued={} stream={}",
                         provider, s.real, s.generated, s.unknown, s.micros, s.p99, stage, s.queued, stream);
            else
                LOG_INFO("LemmyCompare221 provider={} real={} generated={} unknown={} us={} p99_us={} stage={} stream={}",
                         provider, s.real, s.generated, s.unknown, s.micros, s.p99, stage, stream);
        }
    }
#endif
};
} // namespace Fg221
