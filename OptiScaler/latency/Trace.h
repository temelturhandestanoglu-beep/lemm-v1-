#pragma once
#include <windows.h>
#include <atomic>
#include <cstdint>

// Only the optional x64 bridge executable supplies this endpoint.
namespace LemmyTrace
{
using Endpoint = unsigned(__cdecl*)(unsigned, unsigned long long, unsigned long long);
inline Endpoint endpoint()
{
    static const auto fn = reinterpret_cast<Endpoint>(GetProcAddress(GetModuleHandleW(nullptr), "LemmyLatencyV1"));
    return fn;
}
inline std::atomic_uint mode { 0 };
inline bool active() { return mode.load(std::memory_order_relaxed) != 0; }
inline void event(unsigned id, unsigned long long a = 0, unsigned long long b = 0)
{
    if (active())
        if (auto fn = endpoint())
            fn(id, a, b);
}

inline bool recording()
{
    if (!active())
        return false;
    const auto fn = endpoint();
    if (fn && !fn(95, 0, 0))
        return true;
    mode.store(0);
    return false;
}
} // namespace LemmyTrace
