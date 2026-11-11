#pragma once
#include "policy.hpp"
#include <dlssnr/backend/LegacyFrameHistory.h>

namespace lemmylevni::legacy {
// Observation of the existing final-image path, NOT a scene-render contract or
// IPC ABI. The host's backbuffer size is not the game's internal render size.
struct FinalImage141 {
    DlssNr::LegacyFrame::SourceStamp source{};
    DlssNr::LegacyFrame::Transport transport=DlssNr::LegacyFrame::Transport::Unknown;
    Size output{};
    std::uint64_t frameId=0, deviceId=0, queueId=0;
    bool capturedDepth=false, estimatedFlow=false, nativeObserved=false;
};
// A detached diagnostic value cannot be passed to Controller::commit and
// contains no pointer to the short-lived controller used for inspection.
struct InspectionDecision141 {
    SrRoute sr=SrRoute::Preserve;
    bool fgEligible=false;
    std::vector<Reason> srReasons;
};
struct Inspection141 {
    Frame frame{};
    Backend origin=Backend::Unknown;
    bool capturedDepth=false, estimatedFlow=false;
    InspectionDecision141 decision{};
};
// Diagnostic-only: no resource import, GPU submission, present, history commit,
// ownership promotion or FG switching. Call under the present context lock.
Inspection141 InspectFinalImage141(const FinalImage141& snapshot);
}
