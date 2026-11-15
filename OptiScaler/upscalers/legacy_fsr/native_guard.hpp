#ifndef LEMMYLEVNI_LEGACY_FSR_NATIVE_GUARD_HPP
#define LEMMYLEVNI_LEGACY_FSR_NATIVE_GUARD_HPP
#include "policy.hpp"
#include <cstdint>

namespace lemmylevni { namespace legacy {

enum class OwnershipEvent {
    NativeCapability, NativeContext, NativeDispatch,
    LegacyCandidate, VerifiedLegacyContract, LegacyContractRevoked
};
enum class ObservationOrigin { Unknown, Game, Lemmylevni, VerifiedAdapter };
struct OwnershipObservation {
    std::uint64_t processSession=0, rendererEpoch=0, sequence=0;
    OwnershipEvent kind=OwnershipEvent::LegacyCandidate;
    ObservationOrigin origin=ObservationOrigin::Unknown;
};

class NativeUpscalerGuard;
class LegacyPermit {
public:
    LegacyPermit()=default;
private:
    friend class NativeUpscalerGuard;
    const NativeUpscalerGuard* owner_=nullptr;
    std::uint64_t session_=0, renderer_=0, revision_=0;
};

// Event-fed policy only, not a hook or universal native-upscaler detector.
// The caller supplies a unique process-instance token (not a reusable PID) and
// never reuses a renderer epoch within that process. Trusted adapter events
// share one monotonic positive sequence per renderer epoch.
// One instance per process, externally serialized. Keep permits within this
// object's lifetime. Recheck immediately before submit while holding the same
// serialization boundary as observe; a permit is not a synchronization fence.
class NativeUpscalerGuard {
public:
    NativeUpscalerGuard()=default;
    NativeUpscalerGuard(const NativeUpscalerGuard&)=delete;
    NativeUpscalerGuard& operator=(const NativeUpscalerGuard&)=delete;
    bool begin_session(std::uint64_t uniqueProcessSession);
    bool begin_renderer(std::uint64_t rendererEpoch);
    UpscalerOwnership observe(const OwnershipObservation&);
    UpscalerOwnership ownership() const;
    LegacyPermit permit() const;
    bool can_submit(const LegacyPermit&) const;
    const char* diagnostic() const;
private:
    std::uint64_t session_=0, renderer_=0, revision_=0, lastContractSequence_=0;
    bool nativePresent_=false, unresolvedNativeHint_=false, legacyConfirmed_=false;
};

}} // namespace lemmylevni::legacy
#endif
