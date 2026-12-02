#pragma once

#include <cstdint>
#include <optional>

namespace xefg
{
struct MemoryIdentity
{
    std::uint64_t luid, generation;
    bool operator==(const MemoryIdentity&) const = default;
};

struct MemoryUsage
{
    std::uint64_t budget, usage;
};

// Owned by the XeFG lifecycle mutex. Uses monotonic milliseconds.
class MemoryTelemetry
{
    std::optional<MemoryIdentity> _identity;
    std::optional<std::uint64_t> _lastPoll;
    std::optional<MemoryUsage> _usage;

  public:
    void Invalidate()
    {
        _identity.reset();
        _usage.reset();
    }

    std::optional<MemoryUsage> Read(MemoryIdentity identity, std::uint64_t now) const
    {
        if (_identity != identity || !_lastPoll || now < *_lastPoll || now - *_lastPoll >= 1000)
            return std::nullopt;
        return _usage;
    }

    template<class Query>
    std::optional<MemoryUsage> Poll(MemoryIdentity identity, std::uint64_t now, Query&& query)
    {
        if (_identity != identity)
        {
            Invalidate();
            _identity = identity;
        }
        if (_lastPoll && now >= *_lastPoll && now - *_lastPoll < 1000)
            return std::nullopt;
        _lastPoll = now;
        _usage = query();
        return _usage;
    }
};
}
