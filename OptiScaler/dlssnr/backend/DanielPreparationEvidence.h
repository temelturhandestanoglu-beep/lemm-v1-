#pragma once
#include "../../diagnostics/FaultEvidenceOperations.h"
#include <exception>
#include <optional>

namespace DlssNr::Backend::DanielPreparation {
// Published LMVD v1 values for sites 109 and 110.
enum class Phase : uint32_t { Retirement=1, Carrier, Context, Output, Staging, Conversion, Fast };
enum class Reason : uint32_t {
    OwnerLocked=1, OwnerDevice, OwnerInFlight, DestroyLatched, InFlight, MissingDestroy,
    DestroyCall, MissingExports, CreateCall, EmptyContext, ObserveCall, InvalidIdentity, Exiting
};
struct Result {
    LmvEvidence::ResultDomain domain=LmvEvidence::ResultDomain::None;
    uint32_t raw=0;
    std::optional<Reason> reason;
    static bool Reject(Result* target,Reason why,LmvEvidence::ResultDomain domain=LmvEvidence::ResultDomain::None,
                       uint32_t raw=0) noexcept {
        if(target)*target={domain,raw,why};
        return false;
    }
};

// Exists only on the background worker stack. Preserve the last entered stage even
// after it returned, so bookkeeping exceptions don't fabricate a native failure.
class Evidence {
    std::optional<LmvEvidence::Scope> active;
    LmvEvidence::Details details{};
public:
    Result result{};
    void Enter(Phase phase,std::optional<unsigned> slot={}) noexcept {
        details=slot?LmvEvidence::Value(*slot):LmvEvidence::Details{};
        details.valid|=LmvEvidence::Details::Phase;
        details.phase=static_cast<uint32_t>(phase);
        result={};
        active.emplace(LmvEvidence::Site::DanielPrepareStage,LmvEvidence::EvidenceClass::ApplicationWork,
                       LmvEvidence::Current(),details);
    }
    bool Finish(bool ok,LmvEvidence::Outcome failure=LmvEvidence::Outcome::Failed) noexcept {
        if(result.reason){
            details.valid|=LmvEvidence::Details::Role;
            details.role=static_cast<uint32_t>(*result.reason);
        }
        active->Finish(ok?LmvEvidence::Outcome::Returned:failure,result.domain,result.raw,&details);
        active.reset();
        return ok;
    }
    bool Boolean(bool value) noexcept {
        result.domain=LmvEvidence::ResultDomain::Boolean;
        result.raw=value;
        return Finish(value);
    }
    // Called only from a catch handler. Classify C++ exceptions without parsing
    // diagnostic text or presenting an application category as a native code.
    void Caught() noexcept {
        if(active){
            active->Finish(LmvEvidence::Outcome::Unwound);
            active.reset();
        }
        result={};
        details.valid|=LmvEvidence::Details::Detail;
        try {throw;}
        catch(const std::exception&){details.detail=1;}
        catch(...){details.detail=2;}
        LmvEvidence::Observe(LmvEvidence::Site::DanielPrepareException,LmvEvidence::EventKind::Failure,
                             LmvEvidence::Current(),details,LmvEvidence::Outcome::Failed);
    }
    void FinishWorker(LmvEvidence::Scope& worker,LmvEvidence::Outcome outcome) const noexcept {
        if(outcome==LmvEvidence::Outcome::Returned)worker.Finish(outcome);
        else worker.Finish(outcome,result.domain,result.raw,&details);
    }
};
}
