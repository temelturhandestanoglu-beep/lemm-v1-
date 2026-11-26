#pragma once

#include <telemetry/GpuTimingPlan.h>
#include <cstdint>
#include <mutex>
#include <optional>
#include <utility>

// Query after every owned Present. The packaged Streamline implementation
// replaces its count with the latest Present group's result; sparse queries
// cannot recover the groups between them. Per-Present reads also satisfy SDKs
// that accumulate since the previous query. Only publication is rate-limited.
class PresentedRate
{
    static constexpr double SampleMs = 200.0;
    static constexpr double StaleMs = 500.0;
  public:
    enum class Reason { NoObservation, WarmingUp, Ready, QueryFailed, InvalidCount, Concurrent, Stale };
    struct Observation
    {
        std::optional<double> fps;
        double atMs=-1, queryAtMs=-1, windowMs=0;
        std::uint64_t windowFrames=0, windowPresents=0;
        std::uint32_t lastCount=0;
        Reason reason=Reason::NoObservation;
        bool reportDue=false;
    };
    // Cover the SDK Present and its following query, not just the query itself.
    // A later Present can replace the SDK's latest-group value while an earlier
    // caller is descheduled after returning from Present.
    class PresentScope
    {
        friend class PresentedRate;
        PresentedRate* _meter=nullptr;
        std::uint64_t _epoch=0, _id=0;
        bool _observed=false;
        explicit PresentScope(PresentedRate& meter) : _meter(&meter)
        {
            std::lock_guard lock(meter._mutex);
            // Capture before invalidation: the arriving scope is uncertain too,
            // even if all older overlapping scopes retire before its query.
            _epoch=meter._epoch;
            if(meter._nextPresentId != UINT64_MAX) _id=++meter._nextPresentId;
            if(meter._activePresents)
                meter.ResetLocked(Reason::Concurrent);
            ++meter._activePresents;
        }
      public:
        PresentScope() noexcept = default;
        PresentScope(const PresentScope&)=delete;
        PresentScope& operator=(const PresentScope&)=delete;
        PresentScope(PresentScope&& other) noexcept
            : _meter(std::exchange(other._meter,nullptr)),_epoch(other._epoch),_id(other._id),_observed(other._observed) {}
        PresentScope& operator=(PresentScope&&)=delete;
        ~PresentScope() noexcept { End(); }
        std::uint64_t Id() const noexcept { return _id; }
        void End() noexcept
        {
            if(!_meter)return;
            auto& meter=*_meter;
            std::lock_guard lock(meter._mutex);
            // A skipped owner/failed boundary has no attributable packet. A
            // reset already invalidated older scopes; never clear their count.
            if(!_observed && _epoch==meter._epoch)
                meter.ResetLocked(Reason::NoObservation);
            --meter._activePresents;
            _meter=nullptr;
        }
    };
    static const char* ReasonName(Reason reason)
    {
        switch(reason){
        case Reason::WarmingUp:return "WarmingUp";
        case Reason::Ready:return "Ready";
        case Reason::QueryFailed:return "QueryFailed";
        case Reason::InvalidCount:return "InvalidCount";
        case Reason::Concurrent:return "Concurrent";
        case Reason::Stale:return "Stale";
        default:return "NoObservation";
        }
    }
  private:
    mutable std::mutex _mutex;
    double _lastQueryMs=-1, _windowStartMs=-1, _retryAfterMs=-1;
    double _lastReportMs=-1;
    std::uint64_t _windowFrames=0, _windowPresents=0;
    Observation _observation;
    std::uint64_t _epoch = 0;
    std::uint64_t _activePresents = 0, _nextPresentId = 0;
    bool _queryPending = false;
    bool _haveBaseline = false;

    void ClearWindow(double now,Reason reason)
    {
        _windowStartMs=now;_windowFrames=_windowPresents=0;
        _observation={};_observation.reason=reason;
    }
    void ResetLocked(Reason reason)
    {
        ++_epoch;_haveBaseline=false;
        // Overlap invalidates attribution, not a preceding SDK failure's retry
        // deadline. Retain its query clock too so clock reversal still resets it.
        if(reason!=Reason::Concurrent)_lastQueryMs=_retryAfterMs=-1;
        ClearWindow(-1,reason);
    }
    void CaptureObservation(double now,Observation* receipt)
    {
        if(!receipt)return;
        *receipt=_observation;
        // Reserve while holding the meter mutex; a logger may run after a
        // subsequent Present, but can neither race this clock nor reread it.
        if(_lastReportMs<0 || now<_lastReportMs || now-_lastReportMs>=2000)
        {
            _lastReportMs=now;receipt->reportDue=true;
        }
    }
  public:
    PresentScope BeginPresent() { return PresentScope(*this); }

    void Reset()
    {
        std::lock_guard lock(_mutex);
        ResetLocked(Reason::NoObservation);
    }

    template<class Query>
    bool Observe(double now, Query query,Observation* receipt=nullptr,PresentScope* present=nullptr,bool requireQuery=false)
    {
        if(receipt)*receipt={};
        std::unique_lock lock(_mutex);
        if(present)
        {
            if(present->_meter!=this || present->_observed)
                return false;
            present->_observed=true;
            if(present->_epoch!=_epoch || _activePresents!=1)
                return false;
        }
        else if(_activePresents)
        {
            ResetLocked(Reason::Concurrent);
            return false;
        }
        if (!Lemmylevni::Telemetry::TimingFinite(now) || now < 0.0)
        {
            ResetLocked(Reason::NoObservation);
            return false;
        }

        if (_queryPending)
        {
            // A skipped snapshot is an unmeasured group. Invalidate both this
            // interval and the in-flight result instead of silently losing it.
            ResetLocked(Reason::Concurrent);
            return false;
        }
        if (_lastQueryMs>=0 && now<_lastQueryMs)
            ResetLocked(Reason::NoObservation);
        if (!requireQuery && _retryAfterMs>=0 && now<_retryAfterMs)
            return false;
        const double elapsed = now - _lastQueryMs;
        const bool contiguous = _haveBaseline && _lastQueryMs>=0 && elapsed>0 && elapsed<=StaleMs;
        const auto epoch = _epoch;
        _queryPending = true;
        lock.unlock();
        const std::optional<std::uint32_t> count = query();
        lock.lock();
        _queryPending = false;
        if (epoch != _epoch)
            return false;

        _lastQueryMs = now;
        _haveBaseline = count.has_value();
        if (!count)
        {
            ClearWindow(now,Reason::QueryFailed);
            _observation.queryAtMs=now;
            _retryAfterMs=now+SampleMs;
            CaptureObservation(now,receipt);
            return true;
        }
        _retryAfterMs=-1;
        if (!contiguous)
        {
            // No interval can be assigned to the first result after a reset,
            // failed query or gap. Drain it and establish a fresh baseline.
            ClearWindow(now,Reason::WarmingUp);
        }
        else if (*count==0 || *count>elapsed*10.0)
        {
            // Zero supplies no output evidence. Reject corrupt values above
            // 10,000 FPS without clamping them into a plausible-looking rate.
            ClearWindow(now,Reason::InvalidCount);
        }
        else
        {
            _windowFrames+=*count;++_windowPresents;
            const double windowMs=now-_windowStartMs;
            if (windowMs>=SampleMs)
            {
                _observation.fps=static_cast<double>(_windowFrames)*1000.0/windowMs;
                _observation.atMs=now;
                _observation.windowMs=windowMs;
                _observation.windowFrames=_windowFrames;
                _observation.windowPresents=_windowPresents;
                _observation.reason=Reason::Ready;
                _windowStartMs=now;_windowFrames=_windowPresents=0;
            }
        }
        _observation.queryAtMs=now;
        _observation.lastCount=*count;
        CaptureObservation(now,receipt);
        return true;
    }

    Observation Sample(double now) const
    {
        std::unique_lock lock(_mutex,std::try_to_lock);
        if (!lock || !Lemmylevni::Telemetry::TimingFinite(now))
            return {};
        auto result=_observation;
        if (_lastQueryMs<0 || now<_lastQueryMs || now-_lastQueryMs>StaleMs ||
            (result.fps && (now<result.atMs || now-result.atMs>StaleMs)))
        {
            result.fps.reset();
            if (_lastQueryMs>=0)result.reason=Reason::Stale;
        }
        return result;
    }
    std::optional<double> Fps(double now) const { return Sample(now).fps; }
};
