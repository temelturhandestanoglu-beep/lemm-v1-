#pragma once
// CPU extraction fixtures model only the authenticated host-journal boundary.
// The real journal/ownership tests compile its production portable state.
#include "../OptiScaler/diagnostics/CoreGuideDetails.h"
#include "../OptiScaler/diagnostics/FaultEvidenceOperations.h"
#include "../OptiScaler/diagnostics/SdkPresentDetails.h"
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
inline LmvEvidence::Correlation Capture(){return {};}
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
template<class F> auto OriginalPresent(SdkPresentDetail,const void*,F&& call){return Call(Phase::SdkPresent,std::forward<F>(call));}
inline void MarkFailure(Phase, std::uint32_t) noexcept {}
}

namespace GuideProgress = Lemmylevni::Diagnostics::HostProgress;
using GuideDetail = GuideProgress::CoreGuideDetail;

// 1.1.6 G1: extracted XeFG_Dx12::SetResourceInternal bodies record their reject reason. Fixtures whose
// fake XeFG_Dx12 has no member of that name use this fallback; recording is diagnostics only.
// G2: extracted final-image reject branches call Lemmylevni::FgTagReject::Describe.
#include "../OptiScaler/framegen/xefg/XeFGTagReject.h"
#include "../OptiScaler/framegen/xefg/XeFGRejectReport.h"
#ifndef LEMMYLEVNI_TEST_TAG_REJECT_FALLBACK
#define LEMMYLEVNI_TEST_TAG_REJECT_FALLBACK
inline xefg::TagRejectLog _tagRejects;
#endif
