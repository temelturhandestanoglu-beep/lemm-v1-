#pragma once
#include <atomic>
#include <cstdint>

class GuideFormatState
{
    // Odd epochs are quarantined. A successful full Off advances to a new
    // even epoch, so a Dispatch captured before the transition stays stale.
    std::atomic<std::uint64_t> _epoch {};
    std::atomic<unsigned> _nativePresents {};
    struct Receipt
    {
        const GuideFormatState* owner;
        std::uint64_t generation;
        const void* chain;
        bool operator==(const Receipt&) const = default;
    };
    inline static thread_local Receipt _native {};
  public:
    std::uint64_t Epoch() const { return _epoch.load(); }
    bool Pending() const { return (Epoch() & 1) != 0; }
    bool NativeInUse() const { return _nativePresents.load() != 0; }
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
    class NativeMask
    {
        Receipt _previous;
      public:
        NativeMask() : _previous(_native) { _native = {}; }
        ~NativeMask() { _native = _previous; }
        bool Grants(const GuideFormatState& state, std::uint64_t generation, const void* chain) const
        {
            return chain && _previous == Receipt {&state, generation, chain};
        }
        NativeMask(const NativeMask&) = delete;
        NativeMask& operator=(const NativeMask&) = delete;
    };

    class NativeUse
    {
        GuideFormatState& _state;
        Receipt _previous;
      public:
        NativeUse(GuideFormatState& state, std::uint64_t generation, const void* verifiedChain)
            : _state(state), _previous(_native)
        {
            _state._nativePresents.fetch_add(1);
            _native = verifiedChain ? Receipt {&state, generation, verifiedChain} : Receipt {};
        }
        ~NativeUse()
        {
            _native = _previous;
            _state._nativePresents.fetch_sub(1);
        }
        NativeUse(const NativeUse&) = delete;
        NativeUse& operator=(const NativeUse&) = delete;
    };
};
