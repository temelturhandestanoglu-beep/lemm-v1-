#include "OptiScaler/menu/RuntimeStatusRules.h"
#include "OptiScaler/dlssnr/backend/ObservedNrOptions.h"
#include "OptiScaler/telemetry/MfgTelemetry.h"
#include "OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h"
#include <cassert>
#include <iostream>
using namespace Lemmylevni::RuntimeStatus;
using namespace DlssNr::LemmylevniControls;

struct MemoryFile : lemmy::store::Ops {
    std::string data="[Network]\nModel = CC_SMALL_FP8_EXPERIMENTAL\n", staged;
    bool writable=true;
    bool Lock() override {return true;}
    void Unlock() override {}
    bool Read(std::string& s,bool& missing) override {s=data;missing=false;return true;}
    bool Stage(const std::string& s) override {staged=s;return writable;}
    bool Publish() override {data=staged;return true;}
    void Discard() override {}
};
int main() {
    ObservedNrOptions cache;
    assert(!cache.Read());
    Options options;
    options.fast.on=true; options.fast.passes=2;
    auto token=cache.BeginRead();
    cache.EndRead(token,options);
    assert(cache.Read()->fast.on);
    MemoryFile file;
    auto previousRead=cache.BeginRead();
    cache.Write([&](std::string& document) {
        return lemmy::store::Commit(file,{{"Fast Passes","1"}},&document);
    },ReadOptions);
    cache.EndRead(previousRead,options);
    assert(cache.Read()->model==0 && cache.Read()->fast.on); // Retired Experimental is now the official Small family.
    assert(ModelKind(1)==MOCHIZUKI_NR_MODEL_SMALL && ModelKind(3)==MOCHIZUKI_NR_MODEL_CLASSIC);
    file.writable=false;
    auto changed=cache.Write([&](std::string& document) {
        return lemmy::store::Commit(file,{{"Fast Passes","0"}},&document);
    },ReadOptions);
    assert(!changed && !cache.Read());
    Inputs in;
    in.now=2000;
    auto v=Evaluate(in);
    assert(!v.model && !v.frame && v.motion==Guide::Unknown);
    MochizukiNrInfo info{};
    info.struct_size=sizeof info; info.fast_observed_tick=500;info.fast_frame_id=42;
    info.fast_requested_passes=2;info.fast_real_passes=1;info.fast_state=MOCHIZUKI_NR_FAST_SUBMITTED;
    info.fast_settings_key=nr::lemmy_fast::settings_key(options.fast);
    info.completion_flags=MOCHIZUKI_NR_DIAGNOSTIC_PREPARED;
    info.prepared_session=1;info.prepared_job=9;info.prepared_frame=42;
    info.prepared_model_generation=info.model_generation=7;
    info.prepared_settings_generation=info.model_settings_generation=5;
    info.active_model=MOCHIZUKI_NR_MODEL_SMALL;info.network=1;
    info.model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED;
    in.info=&info;in.published=500;in.nrEnabled=in.mochi=in.apply=in.observedWork=true;info.renodx_effective=1;
    in.options=options;
    in.observedScope={NrRoute::FinalImage,10};
    in.currentScope={NrRoute::FinalImage,11};
    assert(!Evaluate(in).submitted && !Evaluate(in).model && Evaluate(in).historical);
    in.published=in.now+1;
    assert(!Evaluate(in).historical && !Evaluate(in).submitted);
    in.published=500;
    in.currentScope=CurrentScope(false,false,0);
    assert(!Evaluate(in).submitted && !Evaluate(in).model && Evaluate(in).historical);
    in.currentScope=CurrentScope(true,false,10);
    assert(!Evaluate(in).submitted && Evaluate(in).historical);
    in.observedScope={NrRoute::Upscaler,10};
    v=Evaluate(in);
    assert(v.model==MOCHIZUKI_NR_MODEL_SMALL && v.precision=="FP16" && v.frame==42 && v.submitted);
    in.nrEnabled=false; assert(!Evaluate(in).model && !Evaluate(in).submitted);in.nrEnabled=true;
    for(auto at:{0u,499u,2001u}){info.fast_observed_tick=at;assert(!Evaluate(in).submitted);}
    info.fast_observed_tick=500;in.published=499;assert(!Evaluate(in).model);in.published=500;
    info.prepared_job=0;assert(!Evaluate(in).submitted);info.prepared_job=9;
    info.prepared_session=0;assert(!Evaluate(in).submitted);info.prepared_session=1;
    info.prepared_model_generation=6;assert(!Evaluate(in).submitted);info.prepared_model_generation=7;
    in.options->model=2;assert(Evaluate(in).model==1 && !Evaluate(in).submitted);in.options->model=0;
    info.active_model=MOCHIZUKI_NR_MODEL_INT4; info.network=0;assert(Evaluate(in).precision=="Karma INT4");
    info.active_model=MOCHIZUKI_NR_MODEL_SMALL;
    in.options->interleaved=3;info.interleaved_requested_passes=3;info.interleaved_preset=1;
    info.interleaved_state=MOCHIZUKI_NR_IL_SUBMITTED;
    info.interleaved_flags=MOCHIZUKI_NR_IL_ACTIVE|MOCHIZUKI_NR_IL_MOTION;
    v=Evaluate(in);assert(v.interleaved && v.submitted && v.motion==Guide::Present && v.depth==Guide::Unused);
    info.fast_observed_tick=499;assert(Evaluate(in).depth==Guide::Stale);
    info.interleaved_state=MOCHIZUKI_NR_IL_OFF;assert(Evaluate(in).depth==Guide::Unknown);
    info.interleaved_state=MOCHIZUKI_NR_IL_SUBMITTED;info.fast_observed_tick=0;
    assert(Evaluate(in).depth==Guide::Unknown);info.fast_observed_tick=500;
    info.interleaved_state=MOCHIZUKI_NR_IL_UNAVAILABLE;info.interleaved_flags=0;
    v=Evaluate(in);assert(!v.submitted && v.motion==Guide::Unused && v.depth==Guide::Unknown);
    ++in.now; // 1501 ms since both publication and the fallback job
    v=Evaluate(in);assert(v.motion==Guide::Stale && v.depth==Guide::Unknown);
    in.published=in.now; // menu received a newer publication of the same fallback job
    v=Evaluate(in);assert(v.motion==Guide::Stale && v.depth==Guide::Unknown);
    in.now=2000;in.published=500;
    info.fast_reason=MOCHIZUKI_NR_FAST_HOST_BYPASS;info.fast_state=MOCHIZUKI_NR_FAST_UNAVAILABLE;
    assert(Evaluate(in).motion==Guide::Unknown);
    info.struct_size=352;assert(!Evaluate(in).model && !Evaluate(in).submitted);
    using namespace Lemmylevni::Telemetry;
    Recorder recorder; recorder.SetEnabled(true);recorder.SetContext(11);
    recorder.SetCounts(11,6,4,6);recorder.Present(11,500,true,true,4,true,true,0,17);
    assert(recorder.TryCounts(17,2000).accepted==4 && recorder.TryCounts(18,2000).accepted==0);
    assert(recorder.TryCounts(17,2001).accepted==0 && recorder.TryCounts(17,499).accepted==0);
    recorder.SetIssue(11,Issue::GenerationDisabled); assert(!recorder.TryCounts(17,500).accepted);
    recorder.Present(11,600,true,true,4,true,true,0,17);
    recorder.SetCounts(11,6,2,6); assert(!recorder.TryCounts(17,600).accepted);
    recorder.Present(11,601,true,false,0,true,false,-1,17); assert(!recorder.TryCounts(17,601).accepted);
    recorder.Present(11,602,true,true,2,true,true,0,17); assert(recorder.TryCounts(17,602).accepted==2);
    recorder.SetSourceEpoch(11,1); assert(!recorder.TryCounts(17,602).accepted);
    recorder.SetContext(12);assert(recorder.TryCounts(17,500).accepted==0);
    for (auto oldOutput:{0u,1u,2u,4u}) assert(CountsLane(oldOutput,3,0,true)==XeLane::None);
    assert(CountsLane(3,3,0,false)==XeLane::None && CountsLane(3,3,0,true)==XeLane::VulkanChild);
    assert(CountsLane(3,5,0,true)==XeLane::Child && CountsLane(3,2,2,false)==XeLane::D3D9Host);
    assert(FgName(4,0,"")=="Yeniden izdüşüm" && FgName(0,6,"")=="Kapalı");
    assert(FgName(3,6,"")=="XeFG" && FgName(2,6,"")=="Daniel DLSS MFG");
    assert(GameApi(0,5,0,false)=="OpenGL" && GameApi(0,3,0,false)=="Vulkan");
    assert(GameApi(2,2,2,false)=="D3D9" && GameApi(0,5,0,true)!=std::string_view("OpenGL"));
    assert(SdkRoute(XeLane::Child,false)==Unknown && SdkRoute(XeLane::None,true)==Unknown);
    assert(SdkRoute(XeLane::Child,true)=="XeFG · D3D12 yardımcı penceresi");
    recorder.SetContext(13);recorder.SetCounts(13,6,4,6);
    assert(!recorder.TryCounts(17,605).observed);
    recorder.Present(13,606,true,false,4,true,true,-1,17);assert(!recorder.TryCounts(17,606).observed);
    recorder.Present(13,607,true,true,4,true,true,0,17);assert(recorder.TryCounts(17,607).observed);
    assert(!recorder.TryCounts(18,607).observed);
    assert(SdkRoute(CountsLane(2,3,0,true),recorder.TryCounts(17,607).observed)==Unknown);
    assert(BridgeName(1)=="D3D11 → D3D12" && BridgeName(2)=="D3D9 → D3D12");
    std::cout<<"PASS actual NR method/identity/age/guides, settings transaction, scoped FG receipt\n";
}
