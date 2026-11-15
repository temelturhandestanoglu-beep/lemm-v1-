#include "upscalers/legacy_fsr/sdk_dispatch141.hpp"
#include <functional>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>
using namespace lemmylevni::legacy;
namespace {
int queries=0,dispatches=0;
ffxReturnCode_t queryCode=0,dispatchCode=0;
const char* providerName="FSR 4.1.2";
std::uint64_t providerId=123;
ffxDispatchDescUpscale recorded{};
void require(bool b,const char* m){if(!b)throw std::runtime_error(m);}
void* ptr(std::uintptr_t n){return reinterpret_cast<void*>(n);}
ffxReturnCode_t query(ffxContext* c,ffxQueryDescHeader* h){
    ++queries;require(c && *c==ptr(100),"context passed to SDK query");
    require(h->type==FFX_API_QUERY_DESC_TYPE_GET_PROVIDER_VERSION,"provider query type");
    auto* d=reinterpret_cast<ffxQueryGetProviderVersion*>(h);
    d->versionId=providerId;d->versionName=providerName;return queryCode;
}
ffxReturnCode_t dispatch(ffxContext* c,const ffxDispatchDescHeader* h){
    ++dispatches;require(c && *c==ptr(100),"context passed to SDK dispatch");
    require(h->type==FFX_API_DISPATCH_DESC_TYPE_UPSCALE,"upscale only");
    recorded=*reinterpret_cast<const ffxDispatchDescUpscale*>(h);return dispatchCode;
}
struct Fixture {
    Controller controller;
    NativeUpscalerGuard guard;
    Frame frame{};
    SdkContext141 context{};
    SdkResources141 resources{};
    SdkApi141 api{query,dispatch};
    Fixture(){
        queries=dispatches=0;queryCode=dispatchCode=0;providerName="FSR 4.1.2";providerId=123;
        guard.begin_session(1);guard.begin_renderer(1);
        guard.observe({1,1,1,OwnershipEvent::VerifiedLegacyContract,ObservationOrigin::VerifiedAdapter});
        frame.frameId=9;frame.epoch=1;frame.streamId=10;frame.viewId=20;
        frame.deviceId=30;frame.consumerQueueId=40;frame.backend=Backend::DX12;
        frame.ownership=UpscalerOwnership::LegacyConfirmed;
        frame.render={1280,720};frame.display={1920,1080};frame.frameTimeMs=16.5;
        auto input=[&](std::uint64_t id){Resource r;r.id=id;r.frameId=9;r.epoch=1;
            r.streamId=10;r.viewId=20;r.consumerDeviceId=30;r.size=frame.render;
            r.provenance=Provenance::Engine;r.importOrCopyVerified=true;
            r.state=ReadState::DX12ShaderRead;r.fenceId=50;r.producerFenceValue=7;
            r.cpuCompletedValue=7;return r;};
        frame.color=input(1);frame.depth=input(2);frame.motion=input(3);
        frame.motionConvention=MotionConvention::CurrentToPreviousRenderPixelsTopLeftUnjittered;
        frame.fullSceneMotion=true;frame.transfer=ColorTransfer::Linear;frame.preExposure=2;
        frame.hud=HudProtection::VerifiedHudless;
        frame.projection={Provenance::Engine,0.125,1000,1,1,false,DepthConvention::Conventional};
        frame.jitter={JitterMode::AppliedDuringRender,Provenance::Engine,9,1,8,0.25,-0.125};
        context.context=ptr(100);context.device=ptr(30);context.queue=ptr(40);
        context.providerId=123;
        context.maxRender=frame.render;context.display=frame.display;
        context.flags=FFX_UPSCALE_ENABLE_AUTO_EXPOSURE;
        resources.commandList=ptr(80);resources.device=ptr(30);resources.queue=ptr(40);
        auto texture=[&](std::uintptr_t id,Size size,std::uint32_t format,std::uint32_t state){
            FfxApiResource r{};r.resource=ptr(id);r.description.type=FFX_API_RESOURCE_TYPE_TEXTURE2D;
            r.description.format=format;r.description.width=size.width;r.description.height=size.height;
            r.description.depth=1;r.description.mipCount=1;r.state=state;return r;};
        resources.color=texture(1,frame.render,FFX_API_SURFACE_FORMAT_R16G16B16A16_FLOAT,FFX_API_RESOURCE_STATE_COMPUTE_READ);
        resources.depth=texture(2,frame.render,FFX_API_SURFACE_FORMAT_R32_FLOAT,FFX_API_RESOURCE_STATE_COMPUTE_READ);
        resources.motion=texture(3,frame.render,FFX_API_SURFACE_FORMAT_R16G16_FLOAT,FFX_API_RESOURCE_STATE_COMPUTE_READ);
        resources.output=texture(4,frame.display,FFX_API_SURFACE_FORMAT_R16G16B16A16_FLOAT,FFX_API_RESOURCE_STATE_UNORDERED_ACCESS);
        resources.output.description.usage=FFX_API_RESOURCE_USAGE_UAV;
    }
    void experimental(){
        frame.color.provenance=Provenance::Captured;
        frame.depth.provenance=Provenance::Captured;
        frame.motion.provenance=Provenance::ImageEstimated;
        frame.fullSceneMotion=false;
        frame.projection.provenance=Provenance::Configured;
        frame.jitter={JitterMode::KnownNone,Provenance::Configured,9,1,0,0,0};
        frame.hud=HudProtection::MixedFinalImage;
    }
    void next(){++frame.frameId;++frame.color.frameId;++frame.depth.frameId;++frame.motion.frameId;++frame.jitter.frameId;}
    RecordResult141 run(SrInputContract contract=SrInputContract::EngineMetadata){return RecordUpscale141(controller,guard,guard.permit(),frame,context,resources,api,true,contract);}
};
}
int main(){
    int pass=0,fail=0;
    auto test=[&](const char* name,const std::function<void()>& f){try{f();++pass;std::cout<<"PASS "<<name<<'\n';}
        catch(const std::exception& e){++fail;std::cout<<"FAIL "<<name<<": "<<e.what()<<'\n';}};
    test("explicit experimental captured frame records real FSR without claiming engine metadata",[]{
        Fixture f;f.experimental();
        require(f.run().status==RecordStatus141::MetadataRejected&&dispatches==0,"strict engine route still rejects estimated input");
        auto r=f.run(SrInputContract::ExperimentalFinalImage);
        require(r.status==RecordStatus141::Recorded&&r.decision&&dispatches==1,"experimental SDK call and receipt");
        require(r.decision->sr==SrRoute::ExperimentalTemporalEligible&&r.decision->estimatedCandidate,"honest route and quality");
        require(recorded.renderSize.width==1280&&recorded.renderSize.height==720&&recorded.upscaleSize.width==1920&&recorded.upscaleSize.height==1080,"low input high output");
        require(recorded.jitterOffset.x==0&&recorded.jitterOffset.y==0,"no fabricated render jitter");
        require(f.frame.motion.provenance==Provenance::ImageEstimated&&!f.frame.fullSceneMotion&&f.frame.hud==HudProtection::MixedFinalImage,"input quality metadata untouched");
        require(!f.controller.history().hasCommittedFrame,"record is not submission or presentation");
    });
    test("experimental route still rejects synthetic depth stale resources false jitter and unknown input",[]{
        for(int k=0;k<16;++k){Fixture f;f.experimental();
            switch(k){
            case 0:f.frame.depth.provenance=Provenance::ImageEstimated;break;
            case 1:f.frame.depth.provenance=Provenance::Configured;break;
            case 2:--f.frame.depth.frameId;break;
            case 3:f.frame.depth.cpuCompletedValue=6;break;
            case 4:f.frame.depth.consumerDeviceId=31;break;
            case 5:f.frame.color.provenance=Provenance::Unknown;break;
            case 6:f.frame.motion.provenance=Provenance::Unknown;break;
            case 7:f.frame.motionConvention=MotionConvention::Unknown;break;
            case 8:f.frame.fullSceneMotion=true;break;
            case 9:f.frame.hud=HudProtection::Unknown;break;
            case 10:f.frame.hud=HudProtection::HeuristicMask;break;
            case 11:f.frame.jitter.mode=JitterMode::Unknown;break;
            case 12:f.frame.jitter.x=.25;break;
            case 13:--f.frame.jitter.frameId;break;
            case 14:f.frame.projection.provenance=Provenance::Unknown;break;
            case 15:f.frame.projection.depthConvention=DepthConvention::Unknown;break;
            }
            require(f.run(SrInputContract::ExperimentalFinalImage).status==RecordStatus141::MetadataRejected&&queries==0&&dispatches==0,"experimental input rejected before SDK");
        }
    });
    test("experimental route preserves the native ownership and explicit request gates",[]{
        for(int k=0;k<3;++k){Fixture f;f.experimental();auto permit=f.guard.permit();
            if(k==0)f.frame.ownership=UpscalerOwnership::Unknown;
            if(k==1)f.frame.ownership=UpscalerOwnership::NativePresent;
            if(k==2)f.guard.observe({1,1,2,OwnershipEvent::NativeContext,ObservationOrigin::Game});
            const auto r=RecordUpscale141(f.controller,f.guard,permit,f.frame,f.context,f.resources,f.api,true,SrInputContract::ExperimentalFinalImage);
            require(r.status==RecordStatus141::OwnershipBlocked&&queries==0&&dispatches==0,"ownership gate");
        }
        Fixture f;f.experimental();const auto r=RecordUpscale141(f.controller,f.guard,f.guard.permit(),f.frame,f.context,f.resources,f.api,false,SrInputContract::ExperimentalFinalImage);
        require(r.status==RecordStatus141::NotRequested&&queries==0&&dispatches==0,"explicit opt in");
    });
    test("experimental SR controller cannot acquire an existing FG provider",[]{
        Fixture f;Capabilities c{};c.xeMfgReady=true;c.backend=Backend::DX12;c.deviceId=30;
        Request request{};request.fg=FgProvider::XeMfg;
        require(f.controller.commit(f.controller.evaluate(f.frame,c,request),true,true),"seed external FG state");
        f.next();f.experimental();f.frame.jitter.frameId=f.frame.frameId;
        require(f.run(SrInputContract::ExperimentalFinalImage).status==RecordStatus141::MetadataRejected&&dispatches==0,"dedicated SR owner only");
        require(f.controller.history().provider==FgProvider::XeMfg,"do not change other provider owner");
    });
    test("experimental history advances only after real presentation and stays separate from native history",[]{
        Fixture f;f.experimental();auto r=f.run(SrInputContract::ExperimentalFinalImage);
        require(r.decision&&f.controller.commit(*r.decision,true,true),"presented experimental frame");
        require(f.controller.history().experimentalSrValid&&!f.controller.history().nativeSrValid,"quality-specific history");
        f.context.forceReset=false;f.next();r=f.run(SrInputContract::ExperimentalFinalImage);
        require(r.status==RecordStatus141::Recorded&&!recorded.reset,"continuous experimental history");
        require(!f.controller.commit(*r.decision,true,false)&&!f.controller.history().experimentalSrValid,"failed present invalidates history");
        r=f.run(SrInputContract::ExperimentalFinalImage);require(r.status==RecordStatus141::Recorded&&recorded.reset,"retry resets");
    });
    test("experimental dispatch failure has no successful output receipt and resets retry",[]{
        Fixture f;f.experimental();auto r=f.run(SrInputContract::ExperimentalFinalImage);
        require(r.decision&&f.controller.commit(*r.decision,true,true),"seed");f.context.forceReset=false;f.next();
        dispatchCode=FFX_API_RETURN_ERROR_RUNTIME_ERROR;r=f.run(SrInputContract::ExperimentalFinalImage);
        require(r.status==RecordStatus141::SdkFailure&&!r.decision&&!f.controller.history().experimentalSrValid,"failed work not publishable");
        dispatchCode=0;r=f.run(SrInputContract::ExperimentalFinalImage);
        require(r.status==RecordStatus141::Recorded&&recorded.reset,"failed dispatch resets");
    });
    test("exact bare provider name and the selected context provider ID are enforced",[]{
        for(const auto* name:{"4.1.2","4.1.2 *"}){Fixture f;providerName=name;require(f.run().status==RecordStatus141::Recorded,"bare provider");}
        Fixture f;providerId=124;require(f.run().status==RecordStatus141::ProviderUnsupported&&dispatches==0,"context provider changed");
    });
    test("complete scene records the real SDK descriptor without history commit",[]{
        Fixture f;auto r=f.run();require(r.status==RecordStatus141::Recorded && r.decision.has_value(),"recorded receipt");
        require(queries==1 && dispatches==1,"one query and dispatch");
        require(recorded.commandList==ptr(80) && recorded.color.resource==ptr(1) && recorded.output.resource==ptr(4),"resource binding");
        require(recorded.renderSize.width==1280 && recorded.renderSize.height==720 && recorded.upscaleSize.width==1920 && recorded.upscaleSize.height==1080,"real render/output");
        require(recorded.motionVectorScale.x==1 && recorded.motionVectorScale.y==1,"render pixel motion scale");
        require(recorded.jitterOffset.x==.25f && recorded.jitterOffset.y==-.125f,"actual render jitter");
        require(recorded.cameraNear==.125f && recorded.cameraFar==1000 && recorded.preExposure==2 && recorded.frameTimeDelta==16.5f,"camera exposure time");
        require(recorded.reset && !recorded.enableSharpening && recorded.header.pNext==nullptr,"first reset no implicit sharpening");
        require(!f.controller.history().hasCommittedFrame,"record is not present");
    });
    test("driver version suffix is accepted",[]{Fixture f;providerName="FSR 4.1.2 *";require(f.run().status==RecordStatus141::Recorded,"driver");});
    test("wrong provider and misleading version strings never dispatch",[]{
        for(auto n:{"FSR 3.1.6","FSR 4.1.1","FSR 4.1.20","other 4.1.2","FSR 4.1.2 beta","FSR 5.0.0",""}){
            Fixture f;providerName=n;auto r=f.run();require(r.status==RecordStatus141::ProviderUnsupported && dispatches==0 && !r.decision,"version rejection");}
    });
    test("failed or null provider query never dispatches",[]{for(int k=0;k<3;++k){Fixture f;
        if(k==0)queryCode=FFX_API_RETURN_NO_PROVIDER;if(k==1)providerName=nullptr;if(k==2)providerId=0;
        require(f.run().status!=RecordStatus141::Recorded && dispatches==0,"no provider");}});
    test("SDK dispatch error returns no commit receipt",[]{Fixture f;dispatchCode=FFX_API_RETURN_ERROR_RUNTIME_ERROR;
        auto r=f.run();require(r.status==RecordStatus141::SdkFailure && r.sdkCode==3 && !r.decision,"failure separated");
        require(!f.controller.history().valid,"no history");});
    test("native takeover invalidates the permit before any SDK call",[]{Fixture f;auto permit=f.guard.permit();
        f.guard.observe({1,1,2,OwnershipEvent::NativeContext,ObservationOrigin::Game});
        auto r=RecordUpscale141(f.controller,f.guard,permit,f.frame,f.context,f.resources,f.api,true);
        require(r.status==RecordStatus141::OwnershipBlocked && queries==0 && dispatches==0,"stale permit");});
    test("unknown ownership and user disabled do not invoke SDK",[]{Fixture f;f.frame.ownership=UpscalerOwnership::Unknown;
        require(f.run().status==RecordStatus141::OwnershipBlocked && queries==0,"unknown");
        f.frame.ownership=UpscalerOwnership::LegacyConfirmed;
        auto r=RecordUpscale141(f.controller,f.guard,f.guard.permit(),f.frame,f.context,f.resources,f.api,false);
        require(r.status==RecordStatus141::NotRequested && queries==0,"disabled");});
    test("actual resource format size identity state and output alias are enforced",[]{
        for(int k=0;k<12;++k){Fixture f;
            switch(k){case 0:f.resources.color.resource=ptr(99);break;
            case 1:f.resources.depth.description.width=1279;break;
            case 2:f.resources.motion.description.format=FFX_API_SURFACE_FORMAT_R32_FLOAT;break;
            case 3:f.resources.color.state=FFX_API_RESOURCE_STATE_RENDER_TARGET;break;
            case 4:f.resources.output.resource=f.resources.color.resource;break;
            case 5:f.resources.output.description.usage=0;break;
            case 6:f.resources.output.description.width=1280;break;
            case 7:f.resources.depth.description.format=FFX_API_SURFACE_FORMAT_R32_TYPELESS;break;
            case 8:f.resources.color.description.mipCount=2;break;
            case 9:f.resources.color.description.depth=2;break;
            case 10:f.resources.color.description.format=FFX_API_SURFACE_FORMAT_R8G8B8A8_SRGB;break;
            case 11:f.resources.color.description.type=FFX_API_RESOURCE_TYPE_BUFFER;break;}
            require(f.run().status==RecordStatus141::ResourceMismatch && queries==0,"bad resource");}
    });
    test("context device queue bounds and creation flags must match",[]{for(int k=0;k<9;++k){Fixture f;
        switch(k){case 0:f.context.device=ptr(31);break;case 1:f.resources.queue=ptr(41);break;
        case 2:f.resources.device=ptr(31);break;case 3:f.context.maxRender.width=1279;break;
        case 4:f.context.display.width=1919;break;case 5:f.context.flags|=FFX_UPSCALE_ENABLE_DEPTH_INVERTED;break;
        case 6:f.context.flags|=FFX_UPSCALE_ENABLE_MOTION_VECTORS_JITTER_CANCELLATION;break;
        case 7:f.context.flags=0;break;case 8:f.context.flags|=FFX_UPSCALE_ENABLE_DISPLAY_RESOLUTION_MOTION_VECTORS;break;}
        require(f.run().status==RecordStatus141::ContextMismatch && queries==0,"bad context");}});
    test("missing SDK pointers context or command list fail safely",[]{for(int k=0;k<4;++k){Fixture f;
        if(k==0)f.api.query=nullptr;if(k==1)f.api.dispatch=nullptr;if(k==2)f.context.context=nullptr;if(k==3)f.resources.commandList=nullptr;
        require(f.run().status!=RecordStatus141::Recorded && queries==0,"invalid binding");}});
    test("estimated motion stale source and missing real jitter never dispatch",[]{for(int k=0;k<4;++k){Fixture f;
        if(k==0)f.frame.motion.provenance=Provenance::ImageEstimated;if(k==1)--f.frame.depth.frameId;
        if(k==2)f.frame.jitter.mode=JitterMode::KnownNone;if(k==3)f.frame.fullSceneMotion=false;
        require(f.run().status==RecordStatus141::MetadataRejected && queries==0,"bad metadata");}});
    test("HUD heuristic cannot enter temporal upscaling",[]{Fixture f;f.frame.hud=HudProtection::HeuristicMask;
        require(f.run().status==RecordStatus141::MetadataRejected && queries==0,"HUD");});
    test("double values must survive float narrowing",[]{for(int k=0;k<5;++k){Fixture f;
        if(k==0)f.frame.preExposure=1e300;if(k==1)f.frame.preExposure=1e-300;
        if(k==2)f.frame.frameTimeMs=1e300;if(k==3)f.frame.projection.nearPlane=1e-300;
        if(k==4)f.frame.jitter.x=std::numeric_limits<double>::infinity();
        require(f.run().status==RecordStatus141::MetadataRejected && queries==0,"float reject");}});
    test("SRGB transfer and inverted infinite depth follow context flags",[]{Fixture f;
        f.frame.transfer=ColorTransfer::Srgb;f.frame.projection.depthConvention=DepthConvention::Reversed;
        f.frame.projection.infiniteFar=true;f.frame.projection.farPlane=std::numeric_limits<double>::infinity();
        f.context.flags|=FFX_UPSCALE_ENABLE_NON_LINEAR_COLORSPACE|FFX_UPSCALE_ENABLE_DEPTH_INVERTED|FFX_UPSCALE_ENABLE_DEPTH_INFINITE;
        require(f.run().status==RecordStatus141::Recorded,"srgb inverted");
        require(recorded.flags==FFX_UPSCALE_FLAG_NON_LINEAR_COLOR_SRGB && recorded.cameraFar==.125f && recorded.cameraNear==std::numeric_limits<float>::max(),"FSR inverted camera planes");});
    test("only actual presentation commit advances sequential history",[]{Fixture f;auto first=f.run();
        require(f.controller.commit(*first.decision,true,true),"external presentation commit");
        f.context.forceReset=false;
        ++f.frame.frameId;++f.frame.color.frameId;++f.frame.depth.frameId;++f.frame.motion.frameId;++f.frame.jitter.frameId;
        require(f.run().status==RecordStatus141::Recorded && !recorded.reset,"continuous SR");});
    test("SR recording does not request removal of existing XeMFG",[]{Fixture f;
        Capabilities c{};c.runtimeQueried=true;c.nativeSr=true;c.xeMfgReady=true;c.backend=Backend::DX12;c.deviceId=30;
        Request req{};req.superResolution=true;req.fg=FgProvider::XeMfg;
        require(f.controller.commit(f.controller.evaluate(f.frame,c,req),true,true),"seed XeMFG");
        f.context.forceReset=false;
        ++f.frame.frameId;++f.frame.color.frameId;++f.frame.depth.frameId;++f.frame.motion.frameId;++f.frame.jitter.frameId;
        auto r=f.run();require(r.status==RecordStatus141::Recorded && r.decision->provider==FgProvider::XeMfg,"preserve XeMFG owner");
        require(!recorded.reset,"SR must not reset every frame merely because XeMFG is active");
        require(f.controller.commit(*r.decision,true,true) && f.controller.history().provider==FgProvider::XeMfg,"SR commit preserves owner");
    });
    test("failed recording invalidates history before same frame retry",[]{Fixture f;auto first=f.run();
        require(f.controller.commit(*first.decision,true,true),"seed");f.context.forceReset=false;
        ++f.frame.frameId;++f.frame.color.frameId;++f.frame.depth.frameId;++f.frame.motion.frameId;++f.frame.jitter.frameId;
        dispatchCode=3;require(f.run().status==RecordStatus141::SdkFailure,"failure");
        dispatchCode=0;require(f.run().status==RecordStatus141::Recorded && recorded.reset,"retry reset");
    });
    std::cout<<"SDK recording tests: "<<pass<<" passed, "<<fail<<" failed\n";return fail?1:0;
}
