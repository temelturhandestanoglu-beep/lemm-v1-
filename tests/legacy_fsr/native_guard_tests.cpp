#include "upscalers/legacy_fsr/native_guard.hpp"
#include <iostream>
#include <stdexcept>
#include <string>

using namespace lemmylevni::legacy;
namespace {
int passed=0, failed=0;
void check(bool value, const char* message) { if (!value) throw std::runtime_error(message); }
template<class F> void test(const char* name, F function) {
    try { function(); ++passed; std::cout << "PASS " << name << '\n'; }
    catch (const std::exception& e) { ++failed; std::cout << "FAIL " << name << ": " << e.what() << '\n'; }
}
OwnershipObservation event(OwnershipEvent kind, ObservationOrigin origin,
                          std::uint64_t sequence=1, std::uint64_t session=101,
                          std::uint64_t epoch=3) {
    return {session, epoch, sequence, kind, origin};
}
void start(NativeUpscalerGuard& g) {
    check(g.begin_session(101), "session"); check(g.begin_renderer(3), "renderer");
}
void legacy(NativeUpscalerGuard& g, std::uint64_t sequence=1) {
    g.observe(event(OwnershipEvent::VerifiedLegacyContract, ObservationOrigin::VerifiedAdapter, sequence));
}
Frame complete_frame(std::uint64_t id, UpscalerOwnership ownership) {
    Frame f;
    f.frameId=id; f.epoch=3; f.streamId=10; f.viewId=20; f.deviceId=30;
    f.consumerQueueId=40; f.backend=Backend::DX12; f.ownership=ownership;
    f.render={1280,720}; f.display={1920,1080}; f.frameTimeMs=16.67;
    const auto resource=[&](std::uint64_t rid, Size size) {
        Resource r;
        r.id=rid; r.size=size; r.frameId=id; r.epoch=3; r.streamId=10;
        r.viewId=20; r.consumerDeviceId=30; r.importOrCopyVerified=true;
        r.state=ReadState::DX12ShaderRead; r.provenance=Provenance::Engine;
        r.fenceId=50; r.producerFenceValue=7; r.cpuCompletedValue=7;
        return r;
    };
    f.color=resource(1,f.render); f.depth=resource(2,f.render);
    f.motion=resource(3,f.render); f.presentColor=resource(4,f.display);
    f.motionConvention=MotionConvention::CurrentToPreviousRenderPixelsTopLeftUnjittered;
    f.fullSceneMotion=true;
    f.projection.provenance=Provenance::Engine;
    f.projection.nearPlane=0.1; f.projection.farPlane=1000;
    f.projection.verticalFovRadians=1; f.projection.viewSpaceToMeters=1;
    f.projection.depthConvention=DepthConvention::Reversed;
    f.jitter.mode=JitterMode::AppliedDuringRender;
    f.jitter.provenance=Provenance::Engine; f.jitter.frameId=id;
    f.jitter.epoch=3; f.jitter.patternId=8; f.jitter.x=0.25;
    f.transfer=ColorTransfer::Linear; f.preExposure=1;
    f.hud=HudProtection::SeparateUiLayer;
    return f;
}
}
int main() {
    test("default_unknown_never_grants_permit", [] {
        NativeUpscalerGuard g;
        check(g.ownership()==UpscalerOwnership::Unknown, "default unknown");
        check(!g.can_submit(g.permit()), "no implicit approval");
        check(!g.begin_session(0), "zero session rejected");
    });
    test("verified_current_adapter_allows_legacy", [] {
        NativeUpscalerGuard g; start(g); legacy(g);
        check(g.ownership()==UpscalerOwnership::LegacyConfirmed, "verified legacy");
        check(g.can_submit(g.permit()), "valid permit");
    });
    test("candidate_and_no_native_events_are_not_proof", [] {
        NativeUpscalerGuard g; start(g);
        for (std::uint64_t i=1;i<=500;++i)
            g.observe(event(OwnershipEvent::LegacyCandidate, ObservationOrigin::VerifiedAdapter,i));
        check(g.ownership()==UpscalerOwnership::Unknown, "candidate is not confirmation");
        check(!g.can_submit(g.permit()), "time alone never opens SR");
    });
    test("own_runtime_does_not_count_as_game_native", [] {
        NativeUpscalerGuard g; start(g); legacy(g);
        const auto p=g.permit();
        g.observe(event(OwnershipEvent::NativeContext, ObservationOrigin::Lemmylevni,2));
        check(g.ownership()==UpscalerOwnership::LegacyConfirmed, "own context ignored");
        check(g.can_submit(p), "own runtime doesn't revoke contract");
    });
    test("game_native_capability_context_and_dispatch_latch", [] {
        for (auto kind : {OwnershipEvent::NativeCapability,OwnershipEvent::NativeContext,OwnershipEvent::NativeDispatch}) {
            NativeUpscalerGuard g; start(g); legacy(g); auto p=g.permit();
            g.observe(event(kind, ObservationOrigin::Game,2));
            check(g.ownership()==UpscalerOwnership::NativePresent, "native latch");
            check(!g.can_submit(p), "old permit revoked before submission");
        }
    });
    test("native_latch_survives_menu_and_renderer_reset", [] {
        NativeUpscalerGuard g; start(g);
        g.observe(event(OwnershipEvent::NativeDispatch,ObservationOrigin::Game));
        check(g.begin_renderer(4), "new renderer");
        g.observe(event(OwnershipEvent::VerifiedLegacyContract,ObservationOrigin::VerifiedAdapter,2,101,4));
        check(g.ownership()==UpscalerOwnership::NativePresent, "renderer reset cannot erase native game");
    });
    test("same_session_does_not_erase_native_latch", [] {
        NativeUpscalerGuard g; start(g);
        g.observe(event(OwnershipEvent::NativeCapability,ObservationOrigin::Game));
        check(g.begin_session(101), "same session accepted without clearing");
        check(g.ownership()==UpscalerOwnership::NativePresent, "still native");
    });
    test("new_session_clears_and_foreign_events_cannot_restore_old_state", [] {
        NativeUpscalerGuard g; start(g);
        g.observe(event(OwnershipEvent::NativeDispatch,ObservationOrigin::Game));
        check(g.begin_session(202), "new session"); check(g.begin_renderer(1), "new epoch");
        g.observe(event(OwnershipEvent::NativeDispatch,ObservationOrigin::Game,9));
        check(g.ownership()==UpscalerOwnership::Unknown, "old process event ignored");
        g.observe(event(OwnershipEvent::VerifiedLegacyContract,ObservationOrigin::VerifiedAdapter,1,202,1));
        check(g.ownership()==UpscalerOwnership::LegacyConfirmed, "new process independent");
    });
    test("delayed_positive_native_evidence_still_blocks", [] {
        NativeUpscalerGuard g; start(g); legacy(g,10);
        g.observe(event(OwnershipEvent::NativeContext,ObservationOrigin::Game,2));
        check(g.ownership()==UpscalerOwnership::NativePresent, "late positive evidence retained");
    });
    test("unknown_origin_native_hint_blocks_conservatively", [] {
        NativeUpscalerGuard g; start(g); legacy(g);
        const auto p=g.permit();
        g.observe(event(OwnershipEvent::NativeCapability,ObservationOrigin::Unknown,2));
        check(g.ownership()==UpscalerOwnership::Unknown, "unknown origin blocks");
        check(!g.can_submit(p), "permit revoked");
        legacy(g,3);
        check(g.ownership()==UpscalerOwnership::Unknown, "unresolved native hint not overwritten");
    });
    test("stale_epoch_legacy_contract_does_not_open", [] {
        NativeUpscalerGuard g; start(g); check(g.begin_renderer(4), "epoch");
        legacy(g);
        check(g.ownership()==UpscalerOwnership::Unknown, "old epoch cannot promote");
    });
    test("untrusted_legacy_claim_does_not_open", [] {
        NativeUpscalerGuard g; start(g);
        g.observe(event(OwnershipEvent::VerifiedLegacyContract,ObservationOrigin::Game));
        check(g.ownership()==UpscalerOwnership::Unknown, "wrong origin not contract");
    });
    test("revoked_contract_cannot_be_reopened_by_old_message", [] {
        NativeUpscalerGuard g; start(g); legacy(g,4); const auto p=g.permit();
        g.observe(event(OwnershipEvent::LegacyContractRevoked,ObservationOrigin::VerifiedAdapter,7));
        legacy(g,5);
        check(g.ownership()==UpscalerOwnership::Unknown, "stale confirmation rejected");
        check(!g.can_submit(p), "revoked permit rejected");
    });
    test("candidate_cannot_suppress_delayed_contract_revocation", [] {
        NativeUpscalerGuard g; start(g); legacy(g,1); const auto p=g.permit();
        g.observe(event(OwnershipEvent::LegacyCandidate,ObservationOrigin::VerifiedAdapter,3));
        g.observe(event(OwnershipEvent::LegacyContractRevoked,ObservationOrigin::VerifiedAdapter,2));
        check(g.ownership()==UpscalerOwnership::Unknown, "candidate is not a contract renewal");
        check(!g.can_submit(p), "delayed revocation invalidates original permit");
    });
    test("newer_verified_contract_survives_stale_revocation_despite_candidate_order", [] {
        NativeUpscalerGuard g; start(g); legacy(g,1); const auto old=g.permit();
        g.observe(event(OwnershipEvent::LegacyCandidate,ObservationOrigin::VerifiedAdapter,5));
        legacy(g,3);
        check(!g.can_submit(old), "new authoritative contract renews permit despite candidate");
        const auto renewed=g.permit();
        check(g.can_submit(renewed), "new contract authorizes renewed permit");
        g.observe(event(OwnershipEvent::LegacyContractRevoked,ObservationOrigin::VerifiedAdapter,2));
        check(g.ownership()==UpscalerOwnership::LegacyConfirmed, "older revoke cannot supersede verified renewal");
        check(g.can_submit(renewed), "newer verified permit remains valid");
    });
    test("renderer_change_invalidates_legacy_permit", [] {
        NativeUpscalerGuard g; start(g); legacy(g); const auto p=g.permit();
        check(g.begin_renderer(4), "epoch");
        check(!g.can_submit(p), "old renderer permit invalid");
        check(g.ownership()==UpscalerOwnership::Unknown, "re-probe required");
    });
    test("permit_from_other_guard_never_authorizes", [] {
        NativeUpscalerGuard a,b; start(a); start(b); legacy(a); legacy(b);
        check(!b.can_submit(a.permit()), "foreign guard receipt");
    });
    test("zero_and_unscoped_lifecycle_calls_never_open_or_erase_state", [] {
        NativeUpscalerGuard g;
        check(!g.begin_renderer(3), "renderer requires process session");
        start(g); legacy(g); const auto p=g.permit();
        check(!g.begin_session(0) && !g.begin_renderer(0), "invalid ids rejected");
        check(g.can_submit(p), "rejected lifecycle calls have no side effects");
        check(g.begin_renderer(3) && g.can_submit(p), "same epoch preserves contract");
    });
    test("native_evidence_before_renderer_and_from_old_epoch_blocks", [] {
        for (std::uint64_t epoch : {0U,2U}) {
            NativeUpscalerGuard g; check(g.begin_session(101), "session");
            g.observe(event(OwnershipEvent::NativeDispatch,ObservationOrigin::Game,1,101,epoch));
            check(g.begin_renderer(3), "renderer"); legacy(g,2);
            check(g.ownership()==UpscalerOwnership::NativePresent, "positive process evidence retained");
        }
    });
    test("zero_sequence_contract_and_replay_never_promote", [] {
        NativeUpscalerGuard g; start(g); legacy(g,0);
        check(!g.can_submit(g.permit()), "zero sequence rejected");
        g.observe(event(OwnershipEvent::LegacyContractRevoked,ObservationOrigin::VerifiedAdapter,4));
        legacy(g,4);
        check(g.ownership()==UpscalerOwnership::Unknown, "equal sequence replay rejected");
    });
    test("own_and_untrusted_events_do_not_poison_adapter_sequence", [] {
        NativeUpscalerGuard g; start(g);
        g.observe(event(OwnershipEvent::NativeContext,ObservationOrigin::Lemmylevni,100));
        g.observe(event(OwnershipEvent::LegacyCandidate,ObservationOrigin::Game,100));
        legacy(g,1);
        check(g.can_submit(g.permit()), "trusted sequence remains independent");
    });
    test("unknown_native_hint_survives_renderer_reset", [] {
        NativeUpscalerGuard g; start(g); legacy(g);
        g.observe(event(OwnershipEvent::NativeDispatch,ObservationOrigin::Unknown,2));
        check(g.begin_renderer(4), "new renderer");
        g.observe(event(OwnershipEvent::VerifiedLegacyContract,ObservationOrigin::VerifiedAdapter,1,101,4));
        check(g.ownership()==UpscalerOwnership::Unknown, "unresolved process hint survives reset");
    });
    test("trusted_adapter_native_evidence_is_equivalent_to_game_evidence", [] {
        NativeUpscalerGuard g; start(g); legacy(g);
        g.observe(event(OwnershipEvent::NativeCapability,ObservationOrigin::VerifiedAdapter,2));
        check(g.ownership()==UpscalerOwnership::NativePresent, "adapter positive evidence");
    });
    test("guard_takeover_blocks_real_eligible_SR_but_preserves_independent_XeMFG", [] {
        NativeUpscalerGuard g; start(g); legacy(g);
        Controller c; Capabilities caps; Request request;
        caps.runtimeQueried=true; caps.nativeSr=true; caps.backend=Backend::DX12;
        caps.deviceId=30; caps.xeMfgReady=true;
        request.superResolution=true; request.fg=FgProvider::XeMfg;
        const auto first=c.evaluate(complete_frame(1,g.ownership()),caps,request);
        check(first.sr==SrRoute::NativeMetadataEligible, "complete legacy frame qualifies");
        check(c.commit(first,true,true), "seed successful source and SR history");
        const auto pending=c.evaluate(complete_frame(2,g.ownership()),caps,request);
        const auto pendingPermit=g.permit();
        check(pending.sr==SrRoute::NativeMetadataEligible && g.can_submit(pendingPermit), "work may be prepared");
        g.observe(event(OwnershipEvent::NativeContext,ObservationOrigin::Game,2));
        check(!g.can_submit(pendingPermit), "prepared legacy work revoked before submit");
        const auto d=c.evaluate(complete_frame(2,g.ownership()),caps,request);
        check(d.sr==SrRoute::Preserve && d.reset, "native path preserved with valid frame");
        check(d.fgEligible && d.provider==FgProvider::XeMfg, "ownership gate leaves existing XeMFG independent");
    });
    std::cout << "Native guard: " << passed << " passed, " << failed << " failed\n";
    return failed ? 1 : 0;
}
