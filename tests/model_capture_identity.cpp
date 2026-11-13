#include "../OptiScaler/telemetry/ModelComparison.h"
#include <cassert>
#include <cstring>
#include <iostream>
using namespace Lemmylevni::Telemetry;
static ModelIdentity Identity()
{
    MochizukiNrInfo i{}; i.struct_size=sizeof i;i.active_model=MOCHIZUKI_NR_MODEL_CLASSIC;
    i.model_generation=7;i.model_identity_flags=MOCHIZUKI_NR_MODEL_RESOLVED|MOCHIZUKI_NR_MODEL_BASE_PINNED;
    i.model_bytes=3;i.frame_w=1920;i.frame_h=1080;i.model_w=1920;i.model_h=1080;i.max_passes=1;
    std::strcpy(i.model_sha256,"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    return ModelIdentity::FromInfo(i);
}
int main()
{
    Recorder r;r.SetEnabled(true);r.SetContext(9);
    const auto model=Identity();r.GpuSample(9,Stage::Neural,5,100,model);
    auto s=r.Read(101); assert(s.model.Verified()&&s.model==model);
    ModelCapture run;assert(run.Start("etiket model kimliği değildir",s,101));
    for(int n=1;n<=120;++n){r.GpuSample(9,Stage::Neural,4,101+n,model);run.Observe(r.Read(101+n),101+n);}
    assert(run.Statistics().known&&run.Identity().Verified());
    const auto json=run.Json();assert(json.find("\"model_identity_verified\":true")!=json.npos);
    assert(json.find("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")!=json.npos);
    assert(json.find("\"frame_width\":1920")!=json.npos);
    assert(run.Start("aynı bağlam yeni model",r.Read(222),222));
    auto next=model;++next.generation;r.GpuSample(9,Stage::Neural,4,223,next);run.Observe(r.Read(223),223);
    assert(run.State()==CaptureState::ContextChanged&&!run.Statistics().known&&run.Count()==0);
    r.GpuSample(9,Stage::Neural,4,224,model);assert(run.Start("aynı model yeni ayar",r.Read(224),224));
    next=model;++next.settingsGeneration;r.GpuSample(9,Stage::Neural,4,225,next);run.Observe(r.Read(225),225);
    assert(run.State()==CaptureState::ContextChanged&&run.Count()==0);
    r.SetSourceEpoch(9,2);assert(!r.Read(224).model.Resolved());
    r.GpuSample(9,Stage::Neural,4,225,model);assert(r.Read(226).model.Verified());
    assert(!r.Read(2226).model.Resolved()); // identity is tied to a fresh completed measurement
    r.GpuSample(9,Stage::Neural,4,2227);assert(!r.Read(2227).model.Resolved()); // old producer cannot inherit a hash
    r.SetEnabled(false);assert(!r.Read(2228).model.Resolved());
    std::cout<<json<<'\n';
}
