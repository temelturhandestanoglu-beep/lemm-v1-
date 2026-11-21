#pragma once
#include <atomic>
#include <cstdint>

class GuideFormatState
{
    // Odd epochs are quarantined. A successful full Off advances to a new
    // even epoch, so a Dispatch captured before the transition stays stale.
    std::atomic<std::uint64_t> _epoch {};
    std::atomic<unsigned> _nativePresents {};
    inline static thread_local GuideFormatState* _nativeOwner = nullptr;
    inline static thread_local std::uint64_t _nativeGeneration = 0;
  public:
    std::uint64_t Epoch() const { return _epoch.load(); }
    bool Pending() const { return (Epoch() & 1) != 0; }
    // Only the provider's exclusive HUDless writer calls these transitions.
    void Request(std::atomic<unsigned>& pendingDisable)
    {
        _epoch.fetch_add(1);
        pendingDisable.fetch_or(2u);
    }
    void Recovered() { _epoch.fetch_add(1); }
    bool AllowsOn(std::uint64_t dispatchEpoch, bool sdkOff) const
    {
        return !(dispatchEpoch & 1) && Epoch() == dispatchEpoch &&
               !(dispatchEpoch && sdkOff && _nativePresents.load());
    }
    class NativeUse
    {
        GuideFormatState& _state;
        GuideFormatState* _previous;
        std::uint64_t _previousGeneration;
      public:
        NativeUse(GuideFormatState& state, std::uint64_t generation)
            : _state(state), _previous(_nativeOwner), _previousGeneration(_nativeGeneration)
        {
            _state._nativePresents.fetch_add(1);
            _nativeOwner = &_state;
            _nativeGeneration = generation;
        }
        bool IsContinuation() const { return _previous == &_state && _previousGeneration == _nativeGeneration; }
        ~NativeUse()
        {
            _nativeOwner = _previous;
            _nativeGeneration = _previousGeneration;
            _state._nativePresents.fetch_sub(1);
        }
        NativeUse(const NativeUse&) = delete;
        NativeUse& operator=(const NativeUse&) = delete;
    };
};
