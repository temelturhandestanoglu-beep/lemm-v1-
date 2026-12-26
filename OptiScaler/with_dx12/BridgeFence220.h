#pragma once

// DX11 bridge, after SetEventOnCompletion on an auto-reset event. A timed-out
// registration can signal during another wait. Only the requested fence value
// proves completion. Keep one budget even when several old signals arrive.
// Related regression: janblade/OptiScaler-F5-DLSSNR-Multipass#500.
namespace BridgeFence220
{
template <class Fence>
inline DWORD WaitArmed(Fence* fence, HANDLE event, UINT64 target, DWORD budgetMs)
{
    const auto start = GetTickCount64();
    for (;;)
    {
        const auto done = fence->GetCompletedValue();
        if (done == UINT64_MAX)
            return WAIT_FAILED;
        if (done >= target)
            return WAIT_OBJECT_0;

        const auto elapsed = GetTickCount64() - start;
        if (elapsed >= budgetMs)
            return WAIT_TIMEOUT;
        const DWORD status = WaitForSingleObject(event, budgetMs - static_cast<DWORD>(elapsed));
        if (status == WAIT_TIMEOUT)
        {
            // The GPU may have finished at the deadline.
            const auto last = fence->GetCompletedValue();
            if (last == UINT64_MAX)
                return WAIT_FAILED;
            return last >= target ? WAIT_OBJECT_0 : WAIT_TIMEOUT;
        }
        if (status != WAIT_OBJECT_0)
            return WAIT_FAILED;
    }
}

// Polling replaces repeated five-second waits. A burst of polls must not use up
// the game's 30 fallback attempts while the same live queue is recovering.
struct CopyRecovery
{
    UINT64 target = 0;
    UINT64 started = 0;
    bool PollOnly(UINT64 value, UINT64 now)
    {
        if (target != value)
        {
            target = value;
            started = now;
            return false;
        }
        return value != 0 && now - started < 5000;
    }
};

inline DWORD Remaining(UINT64 started)
{
    const auto elapsed = GetTickCount64() - started;
    return elapsed >= 5000 ? 0 : 5000 - static_cast<DWORD>(elapsed);
}

template <class Fence> inline HRESULT ResizeFailure(Fence* fence)
{
    return fence && fence->GetCompletedValue() == UINT64_MAX ? DXGI_ERROR_DEVICE_REMOVED
                                                            : DXGI_ERROR_WAS_STILL_DRAWING;
}
} // namespace BridgeFence220
