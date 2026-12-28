#pragma once
#include <atomic>
#include <cstdint>
#include <mutex>

// Read-only handoff. No device, descriptor, command list or context escapes the render thread.
namespace DlssNr::Status222
{
enum class Path { Before, After, Present };
struct Sample
{
    Path path {};
    unsigned width = 0, height = 0;
    bool result = false, realDepth = false, motion = false, foveated = false, f5 = false;
    bool requested = false, eligible = false, accepted = false, recorded = false, history = false, combined = false;
    unsigned long long serial = 0;
};
struct Network
{
    uint64_t epoch = 0, when = 0, frames = 0;
    unsigned optimized = 0, smallOptimized = 0, pass = 0, architecture = 0, stage = 0;
    bool building = false, failed = false;
};
struct View
{
    Sample frame {};
    uint64_t stamp = 0, generation = 0;
    bool valid = false;
    Network model {};
    bool modelKnown = false;
};
class Monitor
{
    std::atomic<uint64_t> generation { 1 };
    std::atomic<bool> requested { false };
    std::mutex mutex;
    View latest;
    Network network;

  public:
    void Clear() noexcept { generation.fetch_add(1, std::memory_order_release); }
    uint64_t Ticket() const noexcept { return generation.load(std::memory_order_acquire); }
    template<class Capture> void Publish(uint64_t ticket, Capture capture)
    {
        if (!requested.load(std::memory_order_relaxed))
            return;
        std::unique_lock lock(mutex, std::try_to_lock);
        if (!lock || ticket != Ticket() || !requested.exchange(false))
            return;
        latest = capture();
        latest.generation = ticket;
        latest.valid = true;
    }
    // Same cadence as the existing GetInfo poll. Never wait on the UI from the producer.
    void Observe(Network n)
    {
        std::unique_lock lock(mutex, std::try_to_lock);
        if (lock && n.epoch == Ticket())
            network = n;
    }
    View Read(uint64_t now)
    {
        std::lock_guard lock(mutex);
        auto v = latest;
        v.valid = v.valid && v.generation == Ticket() && now >= v.stamp && now - v.stamp < 1000;
        if (!v.valid || now - v.stamp >= 200)
            requested.store(true, std::memory_order_release);
        v.model = network;
        v.modelKnown = network.epoch == Ticket() && now >= network.when && now - network.when < 1000;
        if (v.generation != Ticket())
            v.valid = false;
        return v;
    }
};
inline Monitor monitor;
enum Reason : unsigned { MissingDepth=1, NoMotion=2, Warped=4, Unconfirmed=8, NoResult=16,
                         FirstFrame=32, Pending=64 };
inline unsigned GhostReasons(const View& v)
{
    const auto& f = v.frame;
    if (!v.valid || !f.requested) return Pending;
    unsigned reasons = 0;
    if (!f.realDepth) reasons |= MissingDepth;
    if (!f.motion) reasons |= NoMotion;
    if (f.foveated) reasons |= Warped;
    if (!f.result) reasons |= NoResult;
    if (f.eligible && !f.accepted) reasons |= Unconfirmed;
    if (!f.recorded && !reasons) reasons |= Pending;
    if (f.recorded && !f.history) reasons |= FirstFrame;
    return reasons;
}
} // namespace DlssNr::Status222
