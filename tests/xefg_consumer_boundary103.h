#pragma once
// These older admission fixtures contain no native GPU objects. Their use-ledger
// and owned-list retirement calls are explicit external boundaries; actual
// implementations and producer/consumer ordering run in test_provider_consumers103.
#include "OptiScaler/framegen/xefg/XeFGFrameAdmission.h"
#include "OptiScaler/framegen/lifecycle/FrameBundle.h"
#include <memory>
#include <initializer_list>
namespace FrameLifecycle::Dx12 {
using RecordingUse103=std::shared_ptr<int>;
struct CopyBoundary103 {
    std::uint64_t Generation(std::uintptr_t){return 1;}
    RecordingUse103 CaptureRecording(std::uintptr_t,std::uint64_t){return std::make_shared<int>(1);}
    bool KeepBatch(std::uintptr_t,std::uint64_t,std::initializer_list<void*>,
                   std::initializer_list<void*> = {},std::initializer_list<void*> = {}){return true;}
};
inline CopyBoundary103& Uses(){static CopyBoundary103 value;return value;}
}
namespace GpuCopyRetirement103 {template<class T>void ObserveUses(T*){}}
namespace xefg {
struct InputUses103 {
    struct Key{std::uintptr_t context=0,owner=0;std::uint64_t generation=0;FrameKey frame{};};
    using Token=std::shared_ptr<int>;
    template<class T,class Q>Token Reserve(Key,T*,Q*){return std::make_shared<int>(1);}
    bool Expose(const Token&){return true;}
    void Accepted(const Token&){}void CancelUnexposed(const Token&){}
};
}
inline bool InputProducersReady103(const xefg::FrameKey&){return true;}
template<class T>void ObserveInputPresent103(const T&,bool){}

// 1.1.6 G1: extracted XeFG_Dx12::SetResourceInternal bodies record their reject reason. Fixtures whose
// fake XeFG_Dx12 has no member of that name use this fallback; recording is diagnostics only.
// G2: extracted final-image reject branches call Lemmylevni::FgTagReject::Describe.
#include "OptiScaler/framegen/xefg/XeFGTagReject.h"
#include "OptiScaler/framegen/xefg/XeFGRejectReport.h"
#ifndef LEMMYLEVNI_TEST_TAG_REJECT_FALLBACK
#define LEMMYLEVNI_TEST_TAG_REJECT_FALLBACK
inline xefg::TagRejectLog _tagRejects;
#endif
