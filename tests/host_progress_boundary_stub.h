#pragma once
// CPU extraction fixtures model only the authenticated host-journal boundary.
// The real journal/ownership tests compile its production portable state.
#include "../OptiScaler/diagnostics/CoreGuideDetails.h"
#include <cstdint>
#include <utility>

namespace Lemmylevni::Diagnostics::HostProgress {
enum class Phase : std::uint32_t {
    None,
    CorePrepare, CoreHiddenPresent, CoreGuides, CoreMotion, CoreDepth,
    CoreEvaluate, CoreOverlay, CoreVisiblePresent, CoreFgLock,
    SdkPresent, SdkStatus, SdkEnable,
    NrRenderLock, NrInfoLock, NrRecordLock, NrSubmitLock, NrPrepare,
    NrEnqueue, NrInfo, NrFinishConsumer, NrConsumerExecute, NrRetire,
    NrSignal, NrFrameWait, NrGuideExport, NrException
};
struct PreserveLastError {};
struct Scope {
    explicit Scope(Phase, CoreGuideDetail = CoreGuideDetail::None) noexcept {}
    explicit Scope(CoreGuideDetail) noexcept {}
};
template<class Tag, class F> decltype(auto) Call(Tag phase, F&& call)
    noexcept(noexcept(std::forward<F>(call)())) {
    Scope scope(phase);
    return std::forward<F>(call)();
}
template<class F> decltype(auto) Call(Phase phase, CoreGuideDetail detail, F&& call)
    noexcept(noexcept(std::forward<F>(call)())) {
    Scope scope(phase, detail);
    return std::forward<F>(call)();
}
inline void MarkFailure(Phase, std::uint32_t) noexcept {}
}

namespace GuideProgress = Lemmylevni::Diagnostics::HostProgress;
using GuideDetail = GuideProgress::CoreGuideDetail;
