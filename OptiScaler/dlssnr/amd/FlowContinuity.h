#pragma once
#include <cstdint>
namespace AmdPresentExperimental {
// A guide discontinuity must invalidate both NR history and frame-generation
// history. Called once per source frame, never for generated presents.
class FlowContinuity {
    std::uint32_t signature_ = 0;
    bool seen_ = false, valid_ = false;
public:
    bool Update(std::uint32_t signature, bool valid, bool cut) {
        const bool reset = !seen_ || signature != signature_ || valid != valid_ || cut;
        signature_ = signature; valid_ = valid; seen_ = true;
        return reset;
    }
    void Clear() { seen_ = false; valid_ = false; }
};
}
