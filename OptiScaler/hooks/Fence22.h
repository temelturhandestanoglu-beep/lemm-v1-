#pragma once

// D3D12 events are wakeups, never proof of completion. A timed-out registration
// can still signal the same auto-reset event long after another target was armed.
namespace Fence22
{
inline HRESULT Wait(ID3D12Fence* fence, HANDLE event, UINT64 target, ULONGLONG deadline)
{
    if (!fence || target == UINT64_MAX)
        return E_FAIL;

    bool armed = false;
    for (;;)
    {
        const UINT64 completed = fence->GetCompletedValue();
        if (completed == UINT64_MAX)
            return DXGI_ERROR_DEVICE_REMOVED;
        if (completed >= target)
            return S_OK;

        if (!event)
            return E_FAIL;
        const auto now = GetTickCount64();
        // The normal allocator path needs no clock read if already complete.
        if (!deadline)
            deadline = now + 5000;
        if (now >= deadline)
            return DXGI_ERROR_WAS_STILL_DRAWING;

        if (!armed)
        {
            const HRESULT hr = fence->SetEventOnCompletion(target, event);
            if (FAILED(hr))
                return hr;
            armed = true;
            continue;
        }

        const DWORD result = WaitForSingleObject(event, static_cast<DWORD>(deadline - now));
        if (result == WAIT_TIMEOUT)
        {
            const auto last = fence->GetCompletedValue();
            if (last == UINT64_MAX)
                return DXGI_ERROR_DEVICE_REMOVED;
            return last >= target ? S_OK : DXGI_ERROR_WAS_STILL_DRAWING;
        }
        if (result != WAIT_OBJECT_0)
            return E_FAIL;
    }
}
} // namespace Fence22
