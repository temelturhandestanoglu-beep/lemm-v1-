#include "upscalers/legacy_fsr/policy.hpp"
#include <cmath>
#include <functional>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>
using namespace lemmylevni::legacy;

static void check(bool value, const char* message) {
    if (!value) throw std::runtime_error(message);
}
static Frame frame(std::uint64_t id = 1) {
    Frame f;
    f.frameId=id; f.epoch=1; f.streamId=10; f.viewId=20; f.deviceId=30;
    f.consumerQueueId=40; f.backend=Backend::DX12;
    f.ownership=UpscalerOwnership::LegacyConfirmed;
    f.render={1280,720}; f.display={1920,1080}; f.frameTimeMs=16.67;
    auto resource = [&](std::uint64_t rid, Size size) {
        Resource r;
        r.id=rid; r.size=size; r.frameId=id; r.epoch=1; r.streamId=10;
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
    f.projection.verticalFovRadians=1.0; f.projection.viewSpaceToMeters=1.0;
    f.projection.depthConvention=DepthConvention::Reversed;
    f.pose.provenance=Provenance::Engine;
    f.pose.position={1,2,3}; f.pose.up={0,1,0};
    f.pose.right={1,0,0}; f.pose.forward={0,0,1};
    f.jitter.mode=JitterMode::AppliedDuringRender;
    f.jitter.provenance=Provenance::Engine; f.jitter.frameId=id;
    f.jitter.epoch=1; f.jitter.patternId=8; f.jitter.x=0.25; f.jitter.y=0;
    f.transfer=ColorTransfer::Linear; f.preExposure=1;
    f.hud=HudProtection::SeparateUiLayer;
    return f;
}
static Capabilities caps() {
    Capabilities c; c.runtimeQueried=true; c.deviceId=30; c.backend=Backend::DX12;
    c.nativeSr=true; c.mlFg=true; c.analyticalFg=true; c.xeMfgReady=true;
    return c;
}
static Request request(FgProvider p=FgProvider::FsrMl) {
    Request r; r.superResolution=true; r.fg=p; return r;
}
static void seed(Controller& c, FgProvider p=FgProvider::Off) {
    check(c.commit(c.evaluate(frame(),caps(),request(p)),true,true),"seed commit");
}
static bool reason(const std::vector<Reason>& reasons, Reason r) {
    for (auto v: reasons) if(v==r) return true;
    return false;
}

int main() {
    int failed=0, passed=0;
    auto test=[&](const char* name, const std::function<void()>& body) {
        try { body(); ++passed; std::cout << "PASS " << name << '\n'; }
        catch(const std::exception& e) { ++failed; std::cout << "FAIL " << name << ": " << e.what() << '\n'; }
    };
    // Removing first-frame SR eligibility or reset must fail this check.
    test("first frame permits SR with reset, suppresses FG", [] {
        Controller c; auto d=c.evaluate(frame(),caps(),request());
        check(d.sr==SrRoute::NativeMetadataEligible,"native SR");
        check(d.reset && !d.fgEligible,"first frame reset without FG");
        check(!c.history().valid,"evaluate is pure");
    });
    test("native AA accepts equal render and display", [] {
        Controller c; auto f=frame(); f.display=f.render; f.presentColor.size=f.display;
        check(c.evaluate(f,caps(),request()).sr==SrRoute::NativeMetadataEligible,"native AA");
    });
    test("FSR FG remains deferred even with complete metadata", [] {
        Controller c; seed(c);
        for(auto p:{FgProvider::FsrMl,FgProvider::FsrAnalytical}) {
            auto d=c.evaluate(frame(2),caps(),request(p));
            check(!d.fgEligible && reason(d.fgReasons,Reason::Deferred),"deferred FSR FG");
        }
    });
    test("known absent jitter selects spatial rather than native SR", [] {
        Controller c; auto f=frame(); f.jitter.mode=JitterMode::KnownNone; f.jitter.x=0;
        check(c.evaluate(f,caps(),request()).sr==SrRoute::Spatial,"no render jitter");
    });
    test("unknown or double zero applied jitter blocks native SR", [] {
        Controller c; auto f=frame(); f.jitter.mode=JitterMode::Unknown;
        check(c.evaluate(f,caps(),request()).sr==SrRoute::Spatial,"unknown jitter");
        f=frame(); f.jitter.x=0;
        check(c.evaluate(f,caps(),request()).sr==SrRoute::Spatial,"double zero");
    });
    test("estimated motion is research candidate, never native", [] {
        Controller c; seed(c); auto f=frame(2); f.motion.provenance=Provenance::ImageEstimated;
        auto d=c.evaluate(f,caps(),request());
        check(d.estimatedCandidate && d.sr==SrRoute::Spatial && !d.fgEligible,"estimate gated");
    });
    test("camera-only motion cannot stand for full scene motion", [] {
        Controller c; auto f=frame(); f.fullSceneMotion=false;
        check(c.evaluate(f,caps(),request()).sr==SrRoute::Spatial,"partial motion");
    });
    test("estimated or stale depth blocks native routes", [] {
        Controller c; seed(c); auto f=frame(2); f.depth.provenance=Provenance::ImageEstimated;
        check(!c.evaluate(f,caps(),request()).fgEligible,"estimated depth");
        f=frame(2); f.depth.frameId=1;
        auto d=c.evaluate(f,caps(),request());
        check(d.sr==SrRoute::Spatial && !d.fgEligible,"stale depth");
    });
    test("per-resource device view epoch and stream are checked", [] {
        for(int field=0;field<4;++field) {
            Controller c; auto f=frame();
            if(field==0) f.depth.consumerDeviceId=99;
            if(field==1) f.depth.viewId=99;
            if(field==2) f.depth.epoch=99;
            if(field==3) f.depth.streamId=99;
            check(c.evaluate(f,caps(),request()).sr==SrRoute::Spatial,"identity mismatch");
        }
    });
    test("correct queued wait can replace CPU completion", [] {
        Controller c; auto f=frame(); f.depth.cpuCompletedValue=0;
        f.depth.waitRecorded=true; f.depth.waitQueueId=40; f.depth.waitDeviceId=30;
        f.depth.waitFenceId=50; f.depth.waitValue=7;
        check(c.evaluate(f,caps(),request()).sr==SrRoute::NativeMetadataEligible,"queued wait");
        f.depth.waitValue=6;
        check(c.evaluate(f,caps(),request()).sr==SrRoute::Spatial,"insufficient wait");
        f.depth.waitValue=7; f.depth.waitQueueId=41;
        check(c.evaluate(f,caps(),request()).sr==SrRoute::Spatial,"wrong queue");
        f.depth.waitQueueId=40; f.depth.waitFenceId=51;
        check(c.evaluate(f,caps(),request()).sr==SrRoute::Spatial,"wrong fence");
    });
    test("resource import read state dimensions and fence evidence required", [] {
        for(int field=0;field<4;++field) {
            Controller c; auto f=frame();
            if(field==0) f.depth.importOrCopyVerified=false;
            if(field==1) f.depth.state=ReadState::Unknown;
            if(field==2) f.depth.size.width=1;
            if(field==3) f.depth.fenceId=0;
            check(c.evaluate(f,caps(),request()).sr==SrRoute::Spatial,"resource gate");
        }
    });
    test("invalid dimensions or frame time reject commit", [] {
        for(int field=0;field<4;++field) {
            Controller c; auto f=frame();
            if(field==0) f.render.width=0;
            if(field==1) f.frameTimeMs=0;
            if(field==2) f.frameTimeMs=std::numeric_limits<double>::quiet_NaN();
            if(field==3) f.frameTimeMs=std::numeric_limits<double>::infinity();
            auto d=c.evaluate(f,caps(),request());
            check(d.sr==SrRoute::Preserve && !d.fgEligible && !c.commit(d,true,true),"invalid frame");
        }
    });
    test("projection invalid ranges NaN and untagged infinity rejected", [] {
        for(int field=0;field<6;++field) {
            Controller c; auto f=frame();
            if(field==0) f.projection.nearPlane=0;
            if(field==1) f.projection.farPlane=0.05;
            if(field==2) f.projection.verticalFovRadians=4;
            if(field==3) f.projection.viewSpaceToMeters=-1;
            if(field==4) f.projection.farPlane=std::numeric_limits<double>::quiet_NaN();
            if(field==5) f.projection.farPlane=std::numeric_limits<double>::infinity();
            check(c.evaluate(f,caps(),request()).sr==SrRoute::Spatial,"projection invalid");
        }
    });
    test("tagged positive infinite far is accepted", [] {
        Controller c; auto f=frame(); f.projection.infiniteFar=true;
        f.projection.farPlane=std::numeric_limits<double>::infinity();
        check(c.evaluate(f,caps(),request()).sr==SrRoute::NativeMetadataEligible,"infinite far");
        f.projection.farPlane=std::numeric_limits<double>::quiet_NaN();
        check(c.evaluate(f,caps(),request()).sr==SrRoute::Spatial,"NaN even tagged");
    });
    test("unknown color or invalid exposure suppresses native routes", [] {
        for(int field=0;field<5;++field) {
            Controller c; seed(c); auto f=frame(2);
            if(field==0) f.transfer=ColorTransfer::Unknown;
            if(field==1) f.preExposure=0;
            if(field==2) f.preExposure=-1;
            if(field==3) f.preExposure=std::numeric_limits<double>::quiet_NaN();
            if(field==4) f.preExposure=std::numeric_limits<double>::infinity();
            auto d=c.evaluate(f,caps(),request());
            check(d.sr==SrRoute::Preserve && !d.fgEligible,"color contract");
        }
    });
    test("gap cut epoch device view stream and size reset FG history", [] {
        for(int field=0;field<8;++field) {
            Controller c; seed(c); auto f=frame(field==0?3:2);
            if(field==1) f.cameraCut=true;
            if(field==2) f.epoch=2;
            if(field==3) f.deviceId=31;
            if(field==4) f.viewId=21;
            if(field==5) f.streamId=11;
            if(field==6) f.render.width=640;
            if(field==7) f.display.width=3840;
            auto d=c.evaluate(f,caps(),request());
            check(d.reset && !d.fgEligible,"history transition");
        }
    });
    test("failure invalidates history without advancing source or provider", [] {
        Controller c; seed(c); auto r=request(FgProvider::XeMfg); r.previousProviderDrained=true;
        check(!c.commit(c.evaluate(frame(2),caps(),r),false,true),"failed receipt");
        check(!c.history().valid && c.history().frameId==1 && c.history().provider==FgProvider::Off,"unchanged source/provider");
        auto d=c.evaluate(frame(2),caps(),request()); check(d.reset && !d.fgEligible,"recovery reset");
        check(c.commit(d,true,true),"recovery commit");
        check(!c.evaluate(frame(3),caps(),request()).reset,"recovered history");
    });
    test("generated-only presentation cannot advance history", [] {
        Controller c; seed(c); check(!c.commit(c.evaluate(frame(2),caps(),request()),true,false),"fake present");
        check(c.history().frameId==1 && !c.history().valid,"invalidated without advance");
    });
    test("duplicate old and foreign decisions never advance or poison history", [] {
        Controller c; auto first=c.evaluate(frame(),caps(),request());
        auto old=c.evaluate(frame(2),caps(),request()); check(c.commit(first,true,true),"first commit");
        check(!c.commit(first,false,false) && !c.commit(old,true,true),"old tickets");
        check(!c.commit(c.evaluate(frame(),caps(),request()),true,true),"same source");
        Controller other; check(!other.commit(c.evaluate(frame(2),caps(),request()),true,true),"foreign controller");
        check(c.history().valid && c.history().frameId==1,"history preserved");
    });
    test("provider transition requires drain and resets interpolation", [] {
        Controller c; seed(c,FgProvider::XeMfg); auto r=request(FgProvider::Off);
        auto blocked=c.evaluate(frame(2),caps(),r);
        check(!blocked.fgEligible && reason(blocked.fgReasons,Reason::ProviderNotDrained),"drain gate");
        check(c.commit(blocked,true,true) && c.history().provider==FgProvider::XeMfg,"provider retained");
        r.previousProviderDrained=true; auto d=c.evaluate(frame(3),caps(),r);
        check(d.reset && !d.fgEligible,"transition reset");
        check(c.commit(d,true,true) && c.history().provider==FgProvider::Off,"transition committed");
        check(!c.evaluate(frame(4),caps(),r).reset,"new provider sequential");
    });
    test("runtime query gates SR independently of unavailable ML", [] {
        Controller c; seed(c); auto cp=caps(); cp.mlFg=false;
        auto d=c.evaluate(frame(2),cp,request());
        check(!d.fgEligible && d.sr==SrRoute::NativeMetadataEligible,"ML runtime separate");
        cp=caps(); cp.runtimeQueried=false;
        check(c.evaluate(frame(2),cp,request()).sr==SrRoute::Spatial,"unqueried runtime");
    });
    test("XeMFG uses adapter readiness and single provider", [] {
        Controller c; seed(c,FgProvider::XeMfg); auto f=frame(2);
        f.pose.provenance=Provenance::Unknown; f.depth.provenance=Provenance::Unknown;
        check(c.evaluate(f,caps(),request(FgProvider::XeMfg)).fgEligible,"adapter readiness");
        auto cp=caps(); cp.xeMfgReady=false;
        check(!c.evaluate(f,cp,request(FgProvider::XeMfg)).fgEligible,"adapter not ready");
    });
    test("stale future FG present image does not block SR", [] {
        Controller c; seed(c); auto f=frame(2); f.presentColor.frameId=1;
        auto d=c.evaluate(f,caps(),request());
        check(d.sr==SrRoute::NativeMetadataEligible,"independent surfaces");
    });
    test("unrequested effects preserve real frame history", [] {
        Controller c; Request r;
        auto d=c.evaluate(frame(),caps(),r);
        check(d.sr==SrRoute::Preserve && !d.fgEligible && c.commit(d,true,true),"off route");
        check(c.history().provider==FgProvider::Off,"off provider");
    });
    test("unknown ownership blocks native and spatial legacy work", [] {
        Controller c; auto f=frame(); f.ownership=UpscalerOwnership::Unknown;
        auto d=c.evaluate(f,caps(),request());
        check(d.sr==SrRoute::Preserve && reason(d.srReasons,Reason::OwnershipUnknown),"unknown guard");
        f.depth.provenance=Provenance::ImageEstimated;
        check(c.evaluate(f,caps(),request()).sr==SrRoute::Preserve,"spatial guard");
    });
    test("native ownership bypasses legacy work with valid resources", [] {
        Controller c; auto f=frame(); f.ownership=UpscalerOwnership::NativePresent;
        auto d=c.evaluate(f,caps(),request());
        check(d.sr==SrRoute::Preserve && reason(d.srReasons,Reason::NativeUpscalerPresent),"native guard");
    });
    test("midstream native observation resets legacy history", [] {
        Controller c; seed(c); auto f=frame(2); f.ownership=UpscalerOwnership::NativePresent;
        auto d=c.evaluate(f,caps(),request());
        check(d.reset && d.sr==SrRoute::Preserve,"native takeover");
    });
    test("ownership guard does not disable delegated XeMFG", [] {
        Controller c; seed(c,FgProvider::XeMfg); auto f=frame(2);
        f.ownership=UpscalerOwnership::NativePresent;
        auto d=c.evaluate(f,caps(),request(FgProvider::XeMfg));
        check(d.sr==SrRoute::Preserve && d.fgEligible,"preserve XeMFG");
    });
    // A successful source presentation cannot substitute for native SR history.
    test("native SR resumes with reset after spatial fallback", [] {
        Controller c; seed(c);
        auto fallback=frame(2); fallback.motion.provenance=Provenance::ImageEstimated;
        auto d=c.evaluate(fallback,caps(),request(FgProvider::Off));
        check(d.sr==SrRoute::Spatial && c.commit(d,true,true),"spatial presented");
        auto resumed=c.evaluate(frame(3),caps(),request(FgProvider::Off));
        check(resumed.sr==SrRoute::NativeMetadataEligible && resumed.reset,"native history is stale");
    });
    test("first native SR resets after SR-disabled source presentation", [] {
        Controller c; Request off;
        check(c.commit(c.evaluate(frame(),caps(),off),true,true),"source presented without SR");
        auto first=c.evaluate(frame(2),caps(),request(FgProvider::Off));
        check(first.sr==SrRoute::NativeMetadataEligible && first.reset,"native history never initialized");
    });
    test("native SR resumes with reset after SR is disabled", [] {
        Controller c; seed(c); Request off;
        check(c.commit(c.evaluate(frame(2),caps(),off),true,true),"source presented while SR disabled");
        auto resumed=c.evaluate(frame(3),caps(),request(FgProvider::Off));
        check(resumed.sr==SrRoute::NativeMetadataEligible && resumed.reset,"disabled SR did not update history");
    });
    test("public route mutation cannot manufacture native SR history", [] {
        Controller c; Request off;
        auto d=c.evaluate(frame(),caps(),off); d.sr=SrRoute::NativeMetadataEligible;
        check(c.commit(d,true,true),"source presented");
        check(c.evaluate(frame(2),caps(),request(FgProvider::Off)).reset,"private route receipt");
    });
    test("SR history reset preserves sequential delegated XeMFG", [] {
        Controller c; seed(c,FgProvider::XeMfg);
        auto r=request(FgProvider::XeMfg); r.superResolution=false;
        check(c.commit(c.evaluate(frame(2),caps(),r),true,true),"XeMFG source presentation");
        auto resumed=c.evaluate(frame(3),caps(),request(FgProvider::XeMfg));
        check(resumed.reset && resumed.fgEligible,"independent SR and XeMFG history");
    });
    std::cout << "SUMMARY passed=" << passed << " failed=" << failed << '\n';
    return failed?1:0;
}
