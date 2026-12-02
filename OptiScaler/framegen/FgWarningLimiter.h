#pragma once

#include <cstdint>
#include <optional>

namespace Lemmylevni
{
class FgWarningLimiter
{
  public:
    static constexpr std::uint64_t IntervalMs = 10000;

    // Counts one event. Returns the number of events covered when a line
    // is due now, otherwise nothing.
    std::optional<std::uint64_t> Note(std::uint64_t nowMs)
    {
        ++_pending;
        if (_started && nowMs - _lastLineMs < IntervalMs)
            return std::nullopt;
        _started = true;
        _lastLineMs = nowMs;
        const auto count = _pending;
        _pending = 0;
        return count;
    }

  private:
    bool _started = false;
    std::uint64_t _lastLineMs = 0, _pending = 0;
};
}
