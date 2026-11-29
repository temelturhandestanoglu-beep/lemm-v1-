// Used only by CPU fixtures; production Begin/End, wire publication and snapshot reads remain in the path.
#pragma once
#include "diagnostics/FaultEvidence.h"
namespace FixtureEvidence {
namespace FE=Lemmylevni::Diagnostics::FaultEvidence;
inline FE::Wire::Mapping mapping{};
inline std::atomic<unsigned> nextThread{0},clock{1};
inline thread_local unsigned id=++nextThread;
inline void Dispatch(FE::Adapter::Call& call) noexcept {FE::Adapter::RecordCall(mapping,call,id,++clock);}
inline void Install(){
    FE::Header h{};h.arch=64;h.pid=1;h.birth=1;h.capture=2;h.frequency=100000;h.qpc=1;h.utc=1;
    FE::Wire::SetText(h.product,"Lemmylevni");FE::Wire::SetText(h.build,"fixture");FE::Wire::SetText(h.revision,"unknown");
    FE::Wire::Initialize(mapping,h);FE::Adapter::Arm();FE::Adapter::Ready(Dispatch);
}
}
