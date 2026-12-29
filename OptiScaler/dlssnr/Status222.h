#pragma once
#include <atomic>
#include <cstdint>
#include <mutex>

// Read-only handoff. No device, descriptor, command list or context escapes the render thread.
namespace DlssNr::Status222
{
enum class Path { Before, After, Present };
enum class Output { Unknown, Recorded, Failed, Bypass, Current, Delayed };
struct Receipt
{
    Output output = Output::Unknown;
    uint64_t input = 0, source = 0;
    bool submitted = false;
    bool Valid() const noexcept { return output == Output::Current || output == Output::Delayed; }
};
// A source is meaningful only for the exact queued input. Never infer age from a menu choice.
inline Receipt Result(bool submitted, bool clean, bool bypass, uint64_t input, uint64_t current,
                      uint64_t source, unsigned age) noexcept
{
    if (!submitted) return { Output::Failed };
    const bool identified = input && current == input && age <= 2 && current > age && source == current - age;
    return { bypass ? Output::Bypass : !clean || !identified ? Output::Unknown :
             age ? Output::Delayed : Output::Current, input, identified ? source : 0, true };
}
struct Sample
{
    Path path {};
    unsigned width = 0, height = 0;
    bool result = false, realDepth = false, motion = false, foveated = false, f5 = false;
    bool requested = false, eligible = false, accepted = false, recorded = false, history = false, combined = false;
    unsigned long long serial = 0;
    uint64_t personMaskUntil = 0;
    int personModel = -1;
    unsigned barriers = 0;
    Receipt receipt {};
    uint64_t fenceValue = 0;
    bool completed = false;
    uint64_t stream = 0;
    unsigned format = 0;
    bool jittered = false, inputKnown = false, hdrInput = false;
    void Confirm(Receipt r) noexcept
    {
        receipt = r;
        result = r.Valid();
    }
};
struct Network
{
    uint64_t epoch = 0, when = 0, frames = 0;
    unsigned optimized = 0, smallOptimized = 0, pass = 0, architecture = 0, stage = 0;
    bool building = false, failed = false;
    unsigned modelWidth = 0, modelHeight = 0, motionRefused = 0;
    float gpuMedian = 0, gpuP95 = 0;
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
    std::atomic<bool> outstanding { false };
    View latest;
    Network network;

  public:
    void Clear() noexcept { generation.fetch_add(1, std::memory_order_release); }
    void Cancel(uint64_t ticket) noexcept
    {
        // A late list-reset callback must not invalidate a replacement session.
        generation.compare_exchange_strong(ticket, ticket + 1, std::memory_order_release, std::memory_order_relaxed);
    }
    uint64_t Ticket() const noexcept { return generation.load(std::memory_order_acquire); }
    bool Wanted() const noexcept { return requested.load(std::memory_order_relaxed); }
    // Existing fence observations only. SR and Present have independent counters.
    void Cover(uint64_t ticket, bool present, uint64_t value, uint64_t stream = 0) noexcept
    {
        if (!value || value == UINT64_MAX || !outstanding.load(std::memory_order_relaxed)) return;
        std::unique_lock lock(mutex, std::try_to_lock);
        if (!lock || latest.generation != ticket || ticket != Ticket()) return;
        auto& f = latest.frame;
        if (f.stream == stream && (f.path == Path::Present) == present && f.fenceValue && f.fenceValue <= value && f.receipt.submitted)
        {
            f.completed = true;
            outstanding.store(false, std::memory_order_relaxed);
        }
    }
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
        outstanding.store(latest.frame.fenceValue != 0, std::memory_order_relaxed);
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
inline uint64_t NewStream() noexcept
{
    static std::atomic<uint64_t> next { 0 };
    return next.fetch_add(1, std::memory_order_relaxed) + 1;
}
enum Reason : unsigned { MissingDepth=1, NoMotion=2, Warped=4, Unconfirmed=8, NoResult=16,
                         FirstFrame=32, Pending=64, TemporalOff=128, ModelOff=256, Cropped=512, Cut=1024,
                         ResourceError=2048, DirectionUnknown=4096, NoSilver=8192, Delayed=16384,
                         Unverified=32768, Bypassed=65536, Busy=131072, DisabledDepth=262144 };
inline unsigned Blockers(bool temporal, bool apply, bool silver, bool useDepth, bool crop, bool cut,
                         bool failed, bool unknownDirection) noexcept
{
    return (temporal ? 0u : TemporalOff) | (apply ? 0u : ModelOff) | (silver ? 0u : NoSilver) |
           (useDepth ? 0u : DisabledDepth) | (crop ? Cropped : 0u) | (cut ? Cut : 0u) |
           (failed ? ResourceError : 0u) | (unknownDirection ? DirectionUnknown : 0u);
}
inline unsigned GhostReasons(const View& v)
{
    const auto& f = v.frame;
    if (!v.valid || !f.requested) return Pending;
    unsigned reasons = f.barriers;
    if (!f.realDepth) reasons |= MissingDepth;
    if (!f.motion) reasons |= NoMotion;
    if (f.foveated) reasons |= Warped;
    if (f.receipt.output == Output::Delayed) reasons |= Delayed;
    if (f.receipt.output == Output::Bypass && !(reasons & ModelOff)) reasons |= Bypassed;
    if (!f.result && !reasons)
        reasons |= f.receipt.output == Output::Failed ? NoResult : Unverified;
    if (f.eligible && !f.accepted && !reasons) reasons |= Unconfirmed;
    if (!f.recorded && !reasons) reasons |= f.accepted ? Busy : Pending;
    if (f.recorded && !reasons)
    {
        if (f.receipt.output != Output::Current || !f.receipt.submitted) reasons |= Unverified;
        else if (!f.history) reasons |= FirstFrame;
    }
    return reasons;
}
} // namespace DlssNr::Status222
