#pragma once
#include <framegen/lifecycle/FrameLifecycleDx12.h>

namespace ShaderOwned103
{
struct Snapshot { std::uint64_t allocationRefusals = 0, ownershipFailures = 0; bool pressure = false; };
inline std::atomic<std::uint64_t> allocationRefusals {0}, ownershipFailures {0};
inline std::atomic<bool> pressure {false}, reportedCapacity {false}, reportedOwnership {false};
inline Snapshot Status() { return {allocationRefusals.load(), ownershipFailures.load(), pressure.load()}; }
inline void Refused()
{
    ++allocationRefusals;
    pressure = true;
    if (!reportedCapacity.exchange(true))
        LOG_WARN("Shader native owner capacity is busy; new affected allocations are deferred, quality settings are unchanged");
}
inline void UnknownOwner()
{
    ++ownershipFailures;
    if (!reportedOwnership.exchange(true))
        LOG_ERROR("Shader original ownership is unregistered; retaining the caller reference");
}
}

// Reserve the eventual original-ref release before allocating a native object.
// Recording references independently protect all submitted and replayable uses.
// The bounded worker performs final COM callbacks outside renderer/provider locks.
template <class T, class Create> HRESULT CreateShaderOwned(T** output, Create&& create)
{
    if (!output || *output)
        return E_INVALIDARG;
    auto& uses = FrameLifecycle::Dx12::Uses();
    auto reservation = uses.ReserveOwner();
    if (!reservation)
    {
        ShaderOwned103::Refused();
        return E_OUTOFMEMORY;
    }
    ShaderOwned103::pressure = false;
    const auto finish = [&](HRESULT result)
    {
        if (*output)
        {
            if (!uses.AdoptOwner(reservation, *output))
            {
                // This private reservation was never exposed. An invalid state
                // is an invariant failure: retain its quota and original ref.
                ShaderOwned103::UnknownOwner();
                return E_FAIL;
            }
            if (FAILED(result))
            {
                uses.ReleaseOwner(*output);
                *output = nullptr;
            }
        }
        else
        {
            uses.CancelOwner(reservation);
            if (SUCCEEDED(result))
                return E_FAIL;
        }
        return result;
    };
    try { return finish(create()); }
    catch (...) { finish(E_FAIL); throw; }
}

template <class T> bool ReleaseShaderOwned(T*& object)
{
    if (!object)
        return true;
    if (!FrameLifecycle::Dx12::Uses().ReleaseOwner(object))
    {
        ShaderOwned103::UnknownOwner();
        return false;
    }
    object = nullptr;
    return true;
}
