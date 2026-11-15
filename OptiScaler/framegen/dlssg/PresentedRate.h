#pragma once

#include <telemetry/GpuTimingPlan.h>
#include <cstdint>
#include <mutex>
#include <optional>

// Streamline returns a count since the previous query. The first successful
// call drains any pre-existing count and starts a timed interval.
class PresentedRate
{
    static constexpr double SampleMs = 200.0;
    static constexpr double StaleMs = 500.0;
    mutable std::mutex _mutex;
    double _lastQueryMs = -1.0;
    std::optional<double> _fps;
    std::uint64_t _epoch = 0;
    bool _queryPending = false;
    bool _haveBaseline = false;

  public:
    struct Observation { std::optional<double> fps; double atMs=-1; };
    void Reset()
    {
        std::lock_guard lock(_mutex);
        ++_epoch;
        _lastQueryMs = -1.0;
        _haveBaseline = false;
        _fps.reset();
    }

    template<class Query>
    void Observe(double now, Query query)
    {
        if (!Lemmylevni::Telemetry::TimingFinite(now) || now < 0.0)
        {
            Reset();
            return;
        }

        std::unique_lock lock(_mutex);
        if (_queryPending)
            return;
        const double elapsed = now - _lastQueryMs;
        if (_lastQueryMs >= 0.0 && elapsed >= 0.0 && elapsed < SampleMs)
            return;
        const bool contiguous = _haveBaseline && elapsed >= SampleMs && elapsed <= StaleMs;
        const auto epoch = _epoch;
        _queryPending = true;
        lock.unlock();
        const std::optional<std::uint32_t> count = query();
        lock.lock();
        _queryPending = false;
        if (epoch != _epoch)
            return;

        _fps.reset();
        _lastQueryMs = now;
        _haveBaseline = count.has_value();
        // A zero count supplies no evidence of any output. Reject corrupt
        // counter values above 10,000 FPS without clamping them to a rate.
        if (contiguous && count && *count > 0 && *count <= elapsed * 10.0)
            _fps = static_cast<double>(*count) * 1000.0 / elapsed;
    }

    Observation Sample(double now) const
    {
        std::unique_lock lock(_mutex,std::try_to_lock);
        if (!lock || !Lemmylevni::Telemetry::TimingFinite(now) || now < _lastQueryMs || now - _lastQueryMs > StaleMs)
            return {};
        return {_fps,_lastQueryMs};
    }
    std::optional<double> Fps(double now) const { return Sample(now).fps; }
};
