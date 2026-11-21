#pragma once
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <mutex>
#include "GpuTimingPlan.h"
#include "ModelIdentity.h"

// Evidence from the host and the SDK is intentionally kept separate. In
// particular, framesPresented is a queued-present count, NOT an independent
// generated-frame counter or a display scanout measurement. No API below can
// turn it into either one. All storage is bounded; disabled hooks are one load.
namespace Lemmylevni::Telemetry
{
enum class Issue { None, XeFgInitialization, XeLlInitialization, MotionInvalid, FlowFailed, FlowWarming,
    GenerationDisabled, SdkRejected, MultiplierLimited, NoFramesQueued, NoInterpolationObserved, PresentationFailed,
    ResourcePressure, StatusUnavailable, InvalidObservation, Stale, Unknown };
enum class Motion { Unknown, Native, Estimated, Invalid };
enum class Health { Unknown, Off, Ready, Failed };
enum class Stage : std::size_t { Neural, Generation, Flow, Count };
enum class Route : std::size_t { Native, Child, VulkanChild, Dx9Host, Neural, Count };
struct CountReceipt { int requested=0, accepted=0; bool observed=false; };
struct Metric { bool known = false; double value = 0; };
struct DisplayTarget { std::uint32_t processId=0; std::uint64_t hwnd=0,epoch=0; };
struct Snapshot
{
    bool enabled = false;
    std::uintptr_t context = 0;
    std::uint64_t sourceEpoch = 0;
    int requested = 0, accepted = 0, capacity = 0;
    Metric gameFps, sdkQueuedFps, sdkQueuedRatio, lastSdkQueued;
    Metric generatedFrames, displayedFps, appliedMultiplier, inputToDisplayMs;
    Metric averageFrameMs, maximumFrameMs, frameDeviationMs;
    Metric neuralMs, generationMs, flowMs;
    double neuralSampleAt = -1;
    ModelIdentity model;
    DisplayTarget displayTarget;
    Motion motion = Motion::Unknown;
    Health xell = Health::Unknown, antiLag = Health::Unknown;
    Issue issue = Issue::None;
    int sdkResult = 0;
    std::size_t sampleCount = 0;
};

class Recorder final
{
    static constexpr std::size_t Capacity = 512;
    static constexpr double WindowMs = 2000, MinimumSpanMs = 100;
    struct Event { double at = 0; unsigned queued = 0; bool known = false; };
    struct Timed { Metric value; double at = -1; ModelIdentity model; };
    std::atomic<bool> enabled { false };
    mutable std::mutex mutex;
    std::uintptr_t context = 0;
    std::uint64_t sourceEpoch = 0;
    DisplayTarget displayTarget;
    inline static std::atomic<std::uint64_t> nextDisplayEpoch {0};
    int requested = 0, accepted = 0, capacity = 0;
    std::array<Event, Capacity> events {};
    std::size_t head = 0, count = 0;
    Timed queued;
    std::array<Timed, static_cast<std::size_t>(Stage::Count)> gpu {};
    Motion motion = Motion::Unknown;
    double motionAt = -1;
    Health xell = Health::Unknown, antiLag = Health::Unknown;
    Issue issue = Issue::None;
    int sdkResult = 0;
    double lastObservation = -1;
    std::uintptr_t countOwner = 0;
    CountReceipt observedCounts;

    void Clear()
    {
        countOwner=0; observedCounts={};
        context = 0; sourceEpoch = 0; requested = accepted = capacity = 0; head = count = 0;
        displayTarget = {};
        queued = {}; gpu = {}; motion = Motion::Unknown; motionAt = -1;
        xell = antiLag = Health::Unknown; issue = Issue::None; sdkResult = 0; lastObservation = -1;
    }
    bool Accept(std::uintptr_t id) const { return enabled.load(std::memory_order_relaxed) && id && id == context; }
    static bool Time(double t) { return TimingFinite(t) && t >= 0; }
    static bool Fresh(double at, double now) { return at >= 0 && now >= at && now-at <= WindowMs; }
    static int Multiplier(int v) { return v >= 2 && v <= 6 ? v : 0; }
    const Event& At(std::size_t i) const { return events[(head+i)%Capacity]; }

  public:
    bool Enabled() const { return enabled.load(std::memory_order_relaxed); }
    void SetEnabled(bool value)
    {
        if (Enabled() == value) return;
        std::lock_guard lock(mutex);
        if (enabled.exchange(value, std::memory_order_release) != value) Clear();
    }
    void SetContext(std::uintptr_t id)
    {
        if (!Enabled()) return;
        std::lock_guard lock(mutex);
        if (!enabled.load(std::memory_order_relaxed)) return;
        if (id != context) { Clear(); context = id; }
    }
    void ResetContext(std::uintptr_t id)
    {
        if (!Enabled()) return;
        std::lock_guard lock(mutex);
        if (id == context) Clear();
    }
    void SetSourceEpoch(std::uintptr_t id, std::uint64_t epoch)
    {
        if (!Enabled()) return;
        std::lock_guard lock(mutex);
        if (!Accept(id) || epoch == sourceEpoch) return;
        sourceEpoch = epoch;
        // A new source period must not inherit queued-present rates or a last
        // successful zero from the previous context/geometry/multiplier period.
        head = count = 0; queued = {}; lastObservation = -1; sdkResult = 0;
        gpu = {}; motion = Motion::Unknown; motionAt = -1; issue = Issue::None;
    }
    void SetCounts(std::uintptr_t id, int wanted, int confirmed, int allocation)
    {
        if (!Enabled()) return;
        std::lock_guard lock(mutex);
        if (!Accept(id)) return;
        const int nextRequested=Multiplier(wanted), nextAccepted=Multiplier(confirmed);
        if (requested!=nextRequested || accepted!=nextAccepted) { countOwner=0; observedCounts={}; }
        requested=nextRequested; accepted=nextAccepted; capacity=Multiplier(allocation);
    }
    void SetDisplayTarget(std::uintptr_t id, std::uint32_t processId, std::uint64_t hwnd)
    {
        if (!Enabled()) return;
        std::lock_guard lock(mutex);
        if (!Accept(id)) return;
        if (!processId || !hwnd) {displayTarget={};return;}
        if (displayTarget.processId==processId && displayTarget.hwnd==hwnd) return;
        displayTarget={processId,hwnd,++nextDisplayEpoch};
    }
    // One call per actual application Present, immediately after the existing
    // serialized SDK status query, never from the menu thread. A failed query is
    // an unknown observation, not zero generated frames. Old contexts are ignored.
    void Present(std::uintptr_t id, double now, bool presented, bool queryOk,
                 unsigned framesQueued, bool fgEnabled, bool interpolationOk, int result, std::uintptr_t owner=0)
    {
        if (!Enabled() || !Time(now)) return;
        std::lock_guard lock(mutex);
        if (!Accept(id) || (lastObservation >= 0 && now < lastObservation)) return;
        if (lastObservation >= 0 && now-lastObservation > WindowMs) head = count = 0;
        lastObservation = now; sdkResult = result;
        countOwner=owner;
        const bool acceptedStatus=presented && queryOk && interpolationOk && fgEnabled && framesQueued<=6;
        observedCounts={requested, acceptedStatus ? accepted : 0, acceptedStatus && framesQueued>0};
        const bool valid = presented && queryOk && framesQueued <= 6;
        queued = { { valid, valid ? double(framesQueued) : 0 }, now, {} };
        if (!presented) issue = Issue::PresentationFailed;
        else if (!queryOk) issue = Issue::StatusUnavailable;
        else if (framesQueued > 6) issue = Issue::InvalidObservation;
        else if (!fgEnabled) issue = Issue::GenerationDisabled;
        else if (!interpolationOk) issue = Issue::SdkRejected;
        else if (framesQueued == 0) issue = Issue::NoFramesQueued;
        else if (framesQueued == 1) issue = Issue::NoInterpolationObserved;
        else issue = Issue::None;
        if (!presented) return;
        while (count && now-At(0).at > WindowMs) { head = (head+1)%Capacity; --count; }
        if (count == Capacity) { head = (head+1)%Capacity; --count; }
        events[(head+count)%Capacity] = { now, framesQueued, valid && fgEnabled && interpolationOk };
        ++count;
    }
    void SetIssue(std::uintptr_t id, Issue value)
    {
        if (!Enabled()) return;
        std::lock_guard lock(mutex);
        if (Accept(id)) {
            issue=value;
            if (value!=Issue::None && value!=Issue::MultiplierLimited) { countOwner=0; observedCounts={}; }
        }
    }
    void SetHealth(std::uintptr_t id, Health xeLl, Health antiLag2)
    {
        if (!Enabled()) return;
        std::lock_guard lock(mutex);
        if (Accept(id)) { xell = xeLl; antiLag = antiLag2; }
    }
    void SetMotion(std::uintptr_t id, Motion value, double now)
    {
        if (!Enabled() || !Time(now)) return;
        std::lock_guard lock(mutex);
        if (Accept(id)) { motion = value; motionAt = now; }
    }
    // Call ONLY for completed timestamp queries on the measured GPU queue.
    // A CPU duration, a fence wait, or SDK initialization is never a sample.
    void GpuSample(std::uintptr_t id, Stage stage, double ms, double now, const ModelIdentity& model = {})
    {
        if (!Enabled() || !Time(now) || !TimingFinite(ms) || ms < 0 || ms > 10000 || stage >= Stage::Count) return;
        std::lock_guard lock(mutex);
        if (Accept(id)) gpu[static_cast<std::size_t>(stage)] = { { true, ms }, now, stage == Stage::Neural ? model : ModelIdentity{} };
    }
    CountReceipt TryCounts(std::uintptr_t owner, double now) const
    {
        std::unique_lock lock(mutex,std::try_to_lock);
        if (!lock || !Enabled() || !context || !owner || countOwner!=owner || !Time(now) ||
            lastObservation<=0 || now<lastObservation || now-lastObservation>1500) return {};
        return observedCounts;
    }
    Snapshot Read(double now) const
    {
        Snapshot s;
        if (!Enabled() || !Time(now)) return s;
        std::lock_guard lock(mutex);
        if (!enabled.load(std::memory_order_relaxed)) return s;
        s.enabled = true; s.context = context; s.requested = requested; s.accepted = accepted; s.capacity = capacity;
        s.sourceEpoch = sourceEpoch;
        s.displayTarget = displayTarget;
        s.xell = xell; s.antiLag = antiLag; s.issue = issue; s.sdkResult = sdkResult;
        if (s.issue == Issue::None && requested > 0 && accepted > 0 && accepted < requested) s.issue = Issue::MultiplierLimited;
        if (Fresh(queued.at, now)) s.lastSdkQueued = queued.value;
        else if (lastObservation >= 0 && (s.issue == Issue::None || s.issue == Issue::MultiplierLimited))
            s.issue = Issue::Stale;
        if (Fresh(motionAt, now)) s.motion = motion;
        Metric* destinations[] = { &s.neuralMs, &s.generationMs, &s.flowMs };
        for (std::size_t i = 0; i < gpu.size(); ++i) if (Fresh(gpu[i].at, now)) *destinations[i] = gpu[i].value;
        if (s.neuralMs.known) {
            const auto& neural = gpu[static_cast<std::size_t>(Stage::Neural)];
            s.neuralSampleAt = neural.at; s.model = neural.model;
        }
        std::size_t first = 0;
        while (first < count && !Fresh(At(first).at, now)) ++first;
        s.sampleCount = count-first;
        if (s.sampleCount < 2) return s;
        const double span = At(count-1).at-At(first).at;
        if (span < MinimumSpanMs) return s;
        const double intervals = double(s.sampleCount-1);
        double sum2 = 0, maximum = 0, totalQueued = 0;
        bool allKnown = true;
        for (std::size_t i = first+1; i < count; ++i)
        {
            const double dt = At(i).at-At(i-1).at;
            maximum = std::max(maximum, dt); sum2 += dt*dt;
            allKnown = allKnown && At(i).known; totalQueued += At(i).queued;
        }
        const double average = span/intervals;
        s.gameFps = { true, intervals*1000/span }; s.averageFrameMs = { true, average };
        s.maximumFrameMs = { true, maximum };
        s.frameDeviationMs = { true, std::sqrt(std::max(0.0, sum2/intervals-average*average)) };
        if (allKnown) { s.sdkQueuedFps = { true, totalQueued*1000/span }; s.sdkQueuedRatio = { true, totalQueued/intervals }; }
        return s;
    }
};

inline std::array<Recorder, static_cast<std::size_t>(Route::Count)> Recorders;
// Observed provider initialization only. This is not proof that latency improved
// or that the game emitted a complete set of input/present markers.
inline std::atomic<Health> AntiLagState { Health::Unknown };
// Only a nonblocking stop signal may be registered here. Disabling telemetry,
// including through configuration reload while the panel is hidden, must stop
// the explicitly launched observer. This path never creates the UI client.
using PresentationStopFunction = void(*)();
inline std::atomic<PresentationStopFunction> PresentationStopHook { nullptr };
inline void RequestPresentationObserverStop()
{
    if (const auto stop = PresentationStopHook.load(std::memory_order_acquire)) stop();
}
inline Recorder& For(Route route) { return Recorders[static_cast<std::size_t>(route)]; }
inline void SetEnabled(bool value)
{
    for (auto& recorder : Recorders) recorder.SetEnabled(value);
    if (!value) RequestPresentationObserverStop();
}
inline const char* IssueText(Issue issue)
{
    switch(issue)
    {
    case Issue::None: return "Engel bildirilmedi; kare üretimi ayrıca doğrulanmalıdır";
    case Issue::XeFgInitialization: return "XeFG başlatılamadı";
    case Issue::XeLlInitialization: return "XeLL başlatılamadı";
    case Issue::MotionInvalid: return "Geçerli hareket verisi bulunamadı";
    case Issue::FlowFailed: return "Optik akış başarısız oldu";
    case Issue::FlowWarming: return "Optik akışın önceki karesi bekleniyor";
    case Issue::GenerationDisabled: return "Kare üretimi etkinleştirilmedi";
    case Issue::SdkRejected: return "SDK kare üretimini reddetti";
    case Issue::MultiplierLimited: return "MFG çarpanı sınırlandırıldı";
    case Issue::NoFramesQueued: return "SDK sunum kuyruğuna kare göndermedi";
    case Issue::NoInterpolationObserved: return "SDK yalnız bir kareyi sunum kuyruğuna gönderdi; ara kare sunumu gözlenmedi";
    case Issue::PresentationFailed: return "Kareler sunulamadı";
    case Issue::ResourcePressure: return "GPU veya bellek yetersizliği";
    case Issue::StatusUnavailable: return "SDK sunum durumu ölçülemedi";
    case Issue::InvalidObservation: return "SDK gözlemi geçerli aralıkta değil";
    case Issue::Stale: return "Güncel ölçüm bekleniyor";
    default: return "Bilinmeyen hata";
    }
}
} // namespace Lemmylevni::Telemetry
