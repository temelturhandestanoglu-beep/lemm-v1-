#pragma once
#include "FoveationLifetime.h"
#include <utility>

namespace AmdPreSr::PreSrSubmission {
inline bool SourceSdr(bool flagsKnown,bool hdr,unsigned sourceEncoding) {
    return flagsKnown && !hdr && sourceEncoding<2;
}
// Each reservation permits at most one private producer/effects recording. A
// failed effect recording still occupies its reservation until the game fence
// and recycle notification; failures cannot lap the shared eight-set rings.
struct ReservationRing {
    static constexpr unsigned count=3;
    unsigned next=0;
    // Never skip an older busy reservation, even when a foreign queue finishes
    // newer rejected attempts. Otherwise failed producer records could lap rings.
    template<class Ready> bool ReadyNext(Ready ready) const {return ready(next);}
    void Advance() {next=(next+1)%count;}
};
struct State {
    Foveation::Lease lifetime;
    bool attempted = false;
    bool Begin() {
        if (attempted || lifetime.poisoned || !lifetime.recorded || !lifetime.sealed || lifetime.resetMask) return false;
        attempted = true;
        return true;
    }
};
// Used at the real between boundary. Mandatory output transfer is independent
// of model acceptance; only the final effect list is conditional. No private
// command is recorded in the replayable game list.
template<class Producer, class Enqueue, class Outputs, class Consumer>
bool Execute(Producer&& producer, Enqueue&& enqueue, Outputs&& outputs, Consumer&& consumer) {
    producer();
    const auto proof = enqueue();
    outputs();
    return consumer(proof);
}
}
