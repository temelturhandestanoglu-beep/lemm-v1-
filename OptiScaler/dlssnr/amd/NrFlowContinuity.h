#pragma once
#include <cstdint>
namespace AmdPresentExperimental {
// 1.1.6 F1 (F5 07add0ed, adapted): NR history survives single presents without a flow; frame generation keeps
// FlowContinuity. NR restarts on the first frame, a changed flow signature (size, format, engine), or, once, on the
// first flow after a flowless gap longer than MaxGapMs. Scene cuts and source changes reset NR separately.
class NrFlowContinuity {
    std::uint32_t signature_ = 0;
    std::uint64_t flowlessSinceMs_ = 0;
    bool seen_ = false, flowless_ = false;
public:
    static constexpr std::uint64_t MaxGapMs = 2000;
    bool Update(std::uint32_t signature, bool valid, std::uint64_t nowMs) {
        bool reset = !seen_ || signature != signature_;
        signature_ = signature; seen_ = true;
        if (!valid) {
            if (!flowless_) { flowless_ = true; flowlessSinceMs_ = nowMs; }
            return reset;
        }
        if (flowless_) { reset = reset || nowMs - flowlessSinceMs_ > MaxGapMs; flowless_ = false; }
        return reset;
    }
    void Clear() { seen_ = false; flowless_ = false; }
};
}
