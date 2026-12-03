#pragma once
// 1.1.7.1: handover rules for an NR backend that failed permanently.
//
// A backend is *parked* when it is broken, tracks no GPU work, is not exiting
// and its device was not lost. A parked backend keeps every resource it still
// holds (nothing is destroyed again) but it no longer blocks a switch, a
// retirement or the release of NR demand. Unknown GPU work (a failed signal
// with a live job) and device loss keep blocking, as before.
namespace DlssNr::Backend::Handover
{
struct State { bool broken=false, hasWork=false, exiting=false, deviceLost=false, retired=false, context=false; };
constexpr bool Parked(const State& s){ return s.broken && !s.hasWork && !s.exiting && !s.deviceLost; }
constexpr bool Quiescent(const State& s){ return (!s.hasWork && !s.broken && !s.exiting) || Parked(s); }
// Retired: a healthy backend that finished its retirement, or a parked one.
constexpr bool Retired(const State& s){ return Parked(s) || (!s.hasWork && !s.broken && !s.exiting && s.retired && !s.context); }
}
