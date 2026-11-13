#pragma once
#include <array>
#include <cstdint>
#include <mutex>
namespace LegacyLatency {
enum class Event { Sleep, SimulationStart, SimulationEnd, RenderStart, RenderEnd, PresentStart, PresentEnd };
// Shared XeLL can outlive a swapchain. Keep its ID high-water mark process-wide,
// including reservations for frames that were slept but never tagged/presented.
class Timeline {
    mutable std::mutex mutex_;
    uint64_t high_=0;
    bool native_=false, blocked_=false;
    uint32_t Next(uint64_t preferred) {
        const auto next=preferred>high_ ? preferred : high_+1;
        if(next>UINT32_MAX) { blocked_=true;return 0; }
        high_=next;return static_cast<uint32_t>(next);
    }
public:
    uint32_t ReserveNative(uint64_t preferred) {
        std::lock_guard lock(mutex_);if(blocked_) return 0;
        native_=true;return Next(preferred);
    }
    uint32_t Fallback(uint64_t frame) {
        std::lock_guard lock(mutex_);if(blocked_) return 0;
        if(native_) return Next(frame);
        if(frame>high_) high_=frame;
        return static_cast<uint32_t>(frame); // Preserve the existing SDK path.
    }
    bool IsReservation(uint32_t id) const {
        std::lock_guard lock(mutex_);return !blocked_ && id!=0 && id<=high_;
    }
    bool NativeUsed() const { std::lock_guard lock(mutex_);return native_; }
    bool Blocked() const { std::lock_guard lock(mutex_);return blocked_; }
    void ExternalOwner() { std::lock_guard lock(mutex_);if(native_) blocked_=true; }
};
inline Timeline& ProcessTimeline() { static Timeline timeline;return timeline; }
// No fabricated engine timestamps. The producer marks approximate source-frame
// boundaries at Present and sleeps before returning to the game's next frame.
class FrameClock {
    uint32_t id_=0;
    enum class Phase { Off, Simulation, Render, Present } phase_=Phase::Off;
    template<class Sink> void Start(Sink& s) {
        id_=s.ReserveId();if(id_==0) { phase_=Phase::Off;return; }
        s.Emit(Event::Sleep,id_);s.Emit(Event::SimulationStart,id_);phase_=Phase::Simulation;
    }
public:
    uint32_t Id() const { return phase_==Phase::Off ? 0 : id_; }
    template<class Sink> void Prepare(Sink& s) {
        if(phase_==Phase::Off) Start(s);
        if(phase_==Phase::Simulation) {
            s.Emit(Event::SimulationEnd,id_);s.Emit(Event::RenderStart,id_);phase_=Phase::Render;
        }
    }
    template<class Sink> void PresentStart(Sink& s) {
        if(phase_!=Phase::Render) return;
        s.Emit(Event::RenderEnd,id_);s.Emit(Event::PresentStart,id_);phase_=Phase::Present;
    }
    template<class Sink> void PresentEnd(Sink& s,bool success) {
        if(phase_!=Phase::Present) return;
        s.Emit(Event::PresentEnd,id_);phase_=Phase::Off;
        if(success) Start(s);
    }
    void Stop() { phase_=Phase::Off; }
};
// Resource, constant and present tags resolve through one bounded ledger.
// A real game SDK owns its IDs; changing owners after native pacing requires
// a game restart, because a swapchain rebuild alone may retain the XeLL context.
template<std::size_t N> class FrameIds {
    struct Entry { uint64_t frame=0;uint32_t id=0; };
    std::array<Entry,N> rows_{};
    mutable std::mutex mutex_;
    Timeline& timeline_;
    uint32_t lastBound_=0;
public:
    explicit FrameIds(Timeline& timeline=ProcessTimeline()) : timeline_(timeline) {}
    uint32_t ReserveNative(uint64_t preferred) { return timeline_.ReserveNative(preferred); }
    bool Bind(uint64_t frame,uint32_t id) {
        std::lock_guard lock(mutex_);
        if(id!=0 && (!timeline_.IsReservation(id) || id<=lastBound_)) {
            rows_[frame%N]={frame,0};return false;
        }
        if(id==0) id=timeline_.Fallback(frame);
        rows_[frame%N]={frame,id};
        if(id!=0) lastBound_=id;
        return id!=0;
    }
    uint32_t Resolve(uint64_t frame) const {
        std::lock_guard lock(mutex_);
        if(timeline_.Blocked()) return 0;
        const auto& row=rows_[frame%N];
        if(row.frame==frame) return row.id;
        return timeline_.NativeUsed() ? 0 : static_cast<uint32_t>(frame);
    }
};
}
