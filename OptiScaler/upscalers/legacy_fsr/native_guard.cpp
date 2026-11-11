#include "native_guard.hpp"
namespace lemmylevni { namespace legacy {
namespace {
bool native_event(OwnershipEvent kind) {
    return kind==OwnershipEvent::NativeCapability || kind==OwnershipEvent::NativeContext
        || kind==OwnershipEvent::NativeDispatch;
}
}

bool NativeUpscalerGuard::begin_session(std::uint64_t value) {
    if(value==0) return false;
    if(value==session_) return true;
    session_=value;
    renderer_=0;
    lastContractSequence_=0;
    nativePresent_=false;
    unresolvedNativeHint_=false;
    legacyConfirmed_=false;
    ++revision_;
    return true;
}

bool NativeUpscalerGuard::begin_renderer(std::uint64_t value) {
    if(session_==0 || value==0) return false;
    if(value==renderer_) return true;
    renderer_=value;
    lastContractSequence_=0;
    legacyConfirmed_=false;
    ++revision_;
    // Native evidence is process-scoped, independent of renderer lifetime.
    return true;
}

UpscalerOwnership NativeUpscalerGuard::observe(const OwnershipObservation& o) {
    if(session_==0 || o.processSession!=session_) return ownership();
    if(o.origin==ObservationOrigin::Lemmylevni) return ownership();

    // Delayed positive native evidence remains authoritative even when its
    // renderer epoch/sequence is old, or no renderer is initialized yet.
    if(native_event(o.kind)) {
        const bool trusted=o.origin==ObservationOrigin::Game
            || o.origin==ObservationOrigin::VerifiedAdapter;
        if(trusted) {
            if(!nativePresent_) {
                nativePresent_=true;
                legacyConfirmed_=false;
                ++revision_;
            }
        } else if(!unresolvedNativeHint_) {
            unresolvedNativeHint_=true;
            legacyConfirmed_=false;
            ++revision_;
        }
        return ownership();
    }

    // A game name, old API, absent call/DLL, or any other candidate heuristic
    // never establishes the adapter contract required to touch the scene.
    // Candidate observations also cannot supersede delayed authoritative
    // contract events: only a verified renewal can supersede an older revoke.
    if(o.kind!=OwnershipEvent::VerifiedLegacyContract
       && o.kind!=OwnershipEvent::LegacyContractRevoked)
        return ownership();
    if(o.origin!=ObservationOrigin::VerifiedAdapter || renderer_==0
       || o.rendererEpoch!=renderer_ || o.sequence==0 || o.sequence<=lastContractSequence_)
        return ownership();
    lastContractSequence_=o.sequence;
    if(o.kind==OwnershipEvent::LegacyContractRevoked) {
        legacyConfirmed_=false;
        ++revision_;
    } else if(o.kind==OwnershipEvent::VerifiedLegacyContract
              && !nativePresent_ && !unresolvedNativeHint_) {
        legacyConfirmed_=true;
        ++revision_;
    }
    return ownership();
}

UpscalerOwnership NativeUpscalerGuard::ownership() const {
    if(nativePresent_) return UpscalerOwnership::NativePresent;
    if(session_!=0 && renderer_!=0 && legacyConfirmed_ && !unresolvedNativeHint_)
        return UpscalerOwnership::LegacyConfirmed;
    return UpscalerOwnership::Unknown;
}

LegacyPermit NativeUpscalerGuard::permit() const {
    LegacyPermit p;
    if(ownership()==UpscalerOwnership::LegacyConfirmed) {
        p.owner_=this;
        p.session_=session_;
        p.renderer_=renderer_;
        p.revision_=revision_;
    }
    return p;
}

bool NativeUpscalerGuard::can_submit(const LegacyPermit& p) const {
    return ownership()==UpscalerOwnership::LegacyConfirmed && p.owner_==this
        && p.session_==session_ && p.renderer_==renderer_ && p.revision_==revision_;
}

const char* NativeUpscalerGuard::diagnostic() const {
    if(nativePresent_)
        return "Oyunun yerel yükselticisi algılandı; eski oyun yükseltmesi kapalı.";
    if(unresolvedNativeHint_)
        return "Yükseltici kanıtının kaynağı belirsiz; mevcut görüntü yolu korunuyor.";
    if(ownership()==UpscalerOwnership::LegacyConfirmed)
        return "Eski oyun adaptör sözleşmesi doğrulandı; kare verileri ayrıca denetlenecek.";
    return "Eski oyun adaptör sözleşmesi doğrulanmadı; mevcut görüntü yolu korunuyor.";
}
}}
