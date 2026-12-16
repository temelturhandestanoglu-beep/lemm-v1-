#pragma once
#include <cstddef>
#include <cstring>
#include "dx9_wire.h"

namespace dx9wire
{
// Allow the first GetData to submit the event and give the driver that option again
// every eight polls, even if the original batch is still buffered. The intervening
// checks only ask for completion. Keep the same deadline, one pause per pending
// result and the exact HRESULT (including a still-pending query at the deadline).
template <class Probe> inline HRESULT WaitForCopy(Probe probe)
{
    const ULONGLONG deadline = GetTickCount64() + GpuWaitMs;
    for (unsigned poll = 0;; ++poll)
    {
        const HRESULT result = probe((poll & 7u) == 0);
        if (result != S_FALSE || GetTickCount64() >= deadline)
            return result;
        YieldProcessor();
    }
}

// The section shared with the host is packed. Avoid a call per scanline only if
// the staging surface has the same pitch. Padding must never be sent to the host.
inline void CopyPackedRows(void* dest, const void* src, UINT row, UINT height, std::ptrdiff_t pitch)
{
    if (pitch > 0 && static_cast<size_t>(pitch) == row)
    {
        std::memcpy(dest, src, size_t(height) * row);
        return;
    }
    for (UINT y = 0; y < height; ++y)
        std::memcpy(static_cast<BYTE*>(dest) + size_t(y) * row,
                    static_cast<const BYTE*>(src) + std::ptrdiff_t(y) * pitch, row);
}
} // namespace dx9wire
