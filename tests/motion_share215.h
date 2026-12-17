// Lemmylevni 2.1.15 · P2 experiment, test code only: sharing the full-size motion texture between D3D12 and Vulkan
// instead of copying it through a shared buffer (2F with D3D12's copy, 4F with Vulkan's upload as well).
//
// Not in the product. Two parts:
//  - Decide(): whether a device may share the motion texture, from capabilities a real driver must report
//    (tests/motion_share215_probe.cpp asks a Vulkan driver; tests/lemmylevni2/motion_share215.py feeds fakes).
//  - Share<Driver>: the per-frame ownership schedule and the life of the shared textures, without any CPU wait:
//      D3D12 producer   COMMON -> UNORDERED_ACCESS (writes motion) -> COMMON, then Signal(produced, P)
//      Vulkan consumer  waits `produced` >= P (timeline semaphore imported from the D3D12 fence, GPU-side);
//                       layout GENERAL kept for life (no UNDEFINED transition: that would discard the D3D12 data),
//                       release/acquire with VK_QUEUE_FAMILY_EXTERNAL, reads in the compute stage, then signals
//                       `consumed` = C
//      next producer    D3D12 queue Wait(consumed, C) before writing again (GPU-side)
//    A size change makes a new generation; the old one is released only once its last `consumed` value completed
//    (polled when the next frame starts, never waited for). Anything that fails before the frame is handed to the
//    queues falls back to the buffer path for that frame and stays there; after hand-off nothing is run twice and
//    nothing still in flight is released.
#pragma once
#include <cstdint>
#include <deque>
#include <string>

namespace MotionShare215
{
struct Caps
{
    bool vulkan = false;              // a Vulkan device answered
    bool externalMemoryWin32 = false; // VK_KHR_external_memory_win32 (and _capabilities)
    bool luidValid = false;           // VkPhysicalDeviceIDProperties::deviceLUIDValid
    bool luidMatches = false;         // ... equal to the D3D12 adapter's LUID
    bool formatImportable = false;    // R16G16_SFLOAT, optimal tiling, STORAGE|SAMPLED, D3D12_RESOURCE_BIT importable
    bool dedicatedOnly = false;       // the import needs VkMemoryDedicatedAllocateInfo (allowed, recorded)
    bool memoryTypeFound = false;     // a device-local memory type in the handle's memoryTypeBits
    bool fenceImportable = false;     // a D3D12 fence imports as a timeline semaphore (D3D12_FENCE_BIT)
    bool extentFits = false;          // the frame's extent within maxExtent
};

enum class Reason
{
    Ok,
    NoVulkan,
    NoExtension,
    WrongAdapter,
    FormatNotImportable,
    NoMemoryType,
    NoFenceInterop,
    TooLarge
};

inline const char* Text(Reason r)
{
    switch (r)
    {
    case Reason::Ok:
        return "share the motion texture";
    case Reason::NoVulkan:
        return "no Vulkan device";
    case Reason::NoExtension:
        return "no VK_KHR_external_memory_win32";
    case Reason::WrongAdapter:
        return "the Vulkan device is not the D3D12 adapter (LUID)";
    case Reason::FormatNotImportable:
        return "R16G16_SFLOAT with D3D12_RESOURCE_BIT is not importable";
    case Reason::NoMemoryType:
        return "no device-local memory type for the handle";
    case Reason::NoFenceInterop:
        return "the D3D12 fence does not import as a timeline semaphore";
    case Reason::TooLarge:
        return "the extent exceeds maxExtent";
    }
    return "?";
}

inline Reason Decide(const Caps& c)
{
    if (!c.vulkan)
        return Reason::NoVulkan;
    if (!c.externalMemoryWin32)
        return Reason::NoExtension;
    if (!c.luidValid || !c.luidMatches)
        return Reason::WrongAdapter;
    if (!c.formatImportable)
        return Reason::FormatNotImportable;
    if (!c.memoryTypeFound)
        return Reason::NoMemoryType;
    if (!c.fenceImportable)
        return Reason::NoFenceInterop;
    if (!c.extentFits)
        return Reason::TooLarge;
    return Reason::Ok;
}

// What a driver must do for the schedule; the fake in the test and a real one would implement it.
//   Create(w, h)  a shared D3D12 texture and its Vulkan import, one handle each; false on refusal or no memory
//   Release(gen)  both
//   Completed()   the `consumed` timeline value the GPU reached (non-blocking)
//   Lost()        the device was removed
template <class Driver> class Share
{
  public:
    enum class Path
    {
        Shared,
        Buffer
    };
    struct Stats
    {
        uint64_t shared = 0, buffer = 0, generations = 0, released = 0, deferred = 0, refused = 0;
    };

    Share(Driver& d, Reason decision) : drv(d), on(decision == Reason::Ok) {}
    ~Share() { Shutdown(); }

    // One frame of w x h. Returns the path this frame's motion takes. `handOff` is false when the frame is abandoned
    // before its lists reach the queues (the caller's own failure): then nothing of it was consumed.
    Path Frame(uint32_t w, uint32_t h, bool handOff = true)
    {
        Collect();
        if (drv.Lost())
        {
            Lose();
            return Count(Path::Buffer);
        }
        if (!on)
            return Count(Path::Buffer);
        if (!current.live || current.w != w || current.h != h)
        {
            if (current.live)
            {
                retired.push_back(current); // released once its last consumed value completes
                current.live = false;
                ++stats.deferred;
            }
            if (!drv.Create(w, h, nextGen))
            {
                ++stats.refused;
                on = false; // before any hand-off of this generation: the buffer path from now on
                return Count(Path::Buffer);
            }
            current = { true, w, h, nextGen++, 0 };
            ++stats.generations;
        }
        if (!handOff)
            return Count(Path::Buffer); // this frame's lists never ran; the texture keeps its last hand-off
        current.lastConsumed = ++consumed;
        drv.Submit(current.gen, consumed);
        return Count(Path::Shared);
    }

    void Shutdown()
    {
        if (current.live)
        {
            retired.push_back(current);
            current.live = false;
        }
        // The owner waits for its queues before it destroys a session (as the product does); then all goes.
        drv.Drain();
        Collect();
    }

    const Stats& Counters() const { return stats; }
    bool Sharing() const { return on; }

  private:
    struct Gen
    {
        bool live = false;
        uint32_t w = 0, h = 0;
        uint64_t gen = 0, lastConsumed = 0;
    };
    Path Count(Path p)
    {
        ++(p == Path::Shared ? stats.shared : stats.buffer);
        return p;
    }
    void Collect()
    {
        const uint64_t done = drv.Completed();
        while (!retired.empty() && retired.front().lastConsumed <= done)
        {
            drv.Release(retired.front().gen);
            ++stats.released;
            retired.pop_front();
        }
    }
    void Lose()
    {
        // A removed device completes nothing more: its objects go without waiting, sharing stops.
        if (current.live)
            retired.push_back(current);
        current.live = false;
        for (const Gen& g : retired)
        {
            drv.Release(g.gen);
            ++stats.released;
        }
        retired.clear();
        on = false;
    }

    Driver& drv;
    bool on;
    Gen current;
    std::deque<Gen> retired;
    uint64_t nextGen = 1, consumed = 0;
    Stats stats;
};
} // namespace MotionShare215
