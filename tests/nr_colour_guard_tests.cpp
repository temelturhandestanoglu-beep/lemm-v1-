#include "../OptiScaler/dlssnr/amd/NrColourGuardState.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiFastTelemetry.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiModelTelemetry.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiInfoBytes.h"
#include "../OptiScaler/dlssnr/amd/NrColourGuardPalette.h"
#include "../OptiScaler/dlssnr/amd/NrSourceDetailLifetime.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiColourActivity.h"
#include <cassert>
#include <cstring>
#include <iostream>
#include <limits>
int main(){
 // A checked option is not proof that this frame can run colour protection.
 // In particular, an NR job with zero actual colour contribution is not Off.
 using namespace AmdPreSr::NrColourGuard;
 GateInput gate{true,true,true,true,true,true,true,true,true};
 assert(Classify(gate)==Gate::Eligible);
 gate.colourActive=false;assert(Classify(gate)==Gate::ColourInactive);
 gate.colourKnown=false;assert(Classify(gate)==Gate::UnverifiedColour);
 gate.modelRecorded=false;assert(Classify(gate)==Gate::WaitingForModel);
 gate.supported=false;assert(Classify(gate)==Gate::Unsupported);
 gate.requested=false;assert(Classify(gate)==Gate::Off);
 gate={true,true,true,true,false,true,true};assert(Classify(gate)==Gate::WaitingForModel);
 gate={false,true,true,true,true,true,true};assert(Classify(gate)==Gate::WaitingForModel);
 gate={true,true,true,true,true,true,true,false,false};
 assert(Classify(gate)==Gate::ModelNotApplied&&gate.modelRecorded);
 gate.applyModel=true;assert(Classify(gate)==Gate::WaitingForModel&&gate.modelRecorded);
 assert(MenuGate(Gate::Eligible,100,200,true,true)==Gate::Eligible);
 assert(MenuGate(Gate::Eligible,100,2101,true,true)==Gate::WaitingForModel);
 assert(MenuGate(Gate::Eligible,0,200,true,true)==Gate::WaitingForModel);
 assert(MenuGate(Gate::Eligible,100,99,true,true)==Gate::WaitingForModel);
 assert(MenuGate(Gate::Eligible,100,200,false,true)==Gate::WaitingForModel);
 assert(MenuGate(Gate::Eligible,100,200,true,false)==Gate::ModelNotApplied);
 assert(std::strcmp(GateName(Gate::ColourInactive),"nr-colour-inactive")==0);
 // Production mode/epoch transition used by the unsupported-encoding exit.
 AmdPreSr::NrColourGuard::ReferenceMode mode;
 assert(mode.Observe(true));const auto sdrEpoch=mode.epoch;
 assert(mode.enabled&&!mode.Observe(true));
 assert(mode.Observe(false)&&!mode.enabled&&mode.epoch>sdrEpoch);
 const auto hdrEpoch=mode.epoch;assert(!mode.Observe(false)&&mode.epoch==hdrEpoch);
 assert(mode.Observe(true)&&mode.enabled&&mode.epoch>hdrEpoch);
 const auto autoEpoch=mode.epoch;assert(mode.SelectManual(true)&&mode.manual&&mode.epoch>autoEpoch);
 const auto manualEpoch=mode.epoch;assert(!mode.SelectManual(true)&&mode.epoch==manualEpoch);
 assert(mode.SelectManual(false)&&!mode.manual&&mode.epoch>manualEpoch);

 AmdPreSr::NrColourGuard::AllocationBackoff retry;unsigned attempts=0;
 for(unsigned tick=0;tick<3000;++tick)if(retry.Ready(tick)){++attempts;retry.Failed(tick);}
 assert(attempts==3&&!retry.Ready(2999)&&retry.Ready(3000));
 retry.Reset();assert(retry.Ready(2999));

 static_assert(offsetof(MochizukiNrInfo,prepared_colour_flags)==616&&offsetof(MochizukiNrInfo,completion_flags)==728&&offsetof(MochizukiNrInfo,interleaved_state)==840&&sizeof(MochizukiNrInfo)==856);
 assert(MochizukiInfo::Bytes(616)==616&&MochizukiInfo::Bytes(619)==616);
 assert(MochizukiInfo::Bytes(620)==620&&MochizukiInfo::Bytes(623)==620&&MochizukiInfo::Bytes(624)==624&&MochizukiInfo::Bytes(728)==728&&MochizukiInfo::Bytes(800)==800&&MochizukiInfo::Bytes(840)==840);
 DlssNr::MochizukiModel::Telemetry telemetry;MochizukiNrInfo info{};
 telemetry.PrepareSettings({});telemetry.PreparedColour(true);telemetry.CopyTo(info);
 auto generation=info.model_settings_generation;assert(info.prepared_colour_flags==1);
 telemetry.SettingsChanged();telemetry.CopyTo(info);assert(info.model_settings_generation==generation&&info.prepared_colour_flags==1);
 telemetry.PrepareSettings({});telemetry.CopyTo(info);assert(info.model_settings_generation>generation&&info.prepared_colour_flags==0);
 telemetry.PreparedColour(true);telemetry.Clear();telemetry.CopyTo(info);assert(info.prepared_colour_flags==0);

 // Actual runtime telemetry clears prior admission at Begin/Prepared, including
 // Fast-disabled real NR. A covering consumer fence alone never authorizes it.
 DlssNr::MochizukiFast::Telemetry fast;nr::lemmy_fast::FramePlan plan{};plan.requested.on=false;
 auto attempt=fast.Begin(100,17);fast.Prepared(attempt,plan,101);
 info={};info.struct_size=sizeof info;info.model_generation=2;info.model_settings_generation=3;info.prepared_colour_flags=1;
 fast.CopyTo(info);assert(!MochizukiColour::Admitted(&info,17,2,3));
 fast.Submitted(attempt,plan,1,102,true);fast.CopyTo(info);assert(MochizukiColour::Admitted(&info,17,2,3));
 assert(!MochizukiColour::Admitted(&info,18,2,3)&&!MochizukiColour::Admitted(&info,17,4,3));
 attempt=fast.Begin(103,18);fast.Prepared(attempt,plan,104);fast.CopyTo(info);assert(!MochizukiColour::Admitted(&info,18,2,3));
 fast.Block(attempt,MOCHIZUKI_NR_FAST_RECORD_FAILED,105);fast.CopyTo(info);assert(!MochizukiColour::Admitted(&info,18,2,3));
 assert(!MochizukiColour::Admitted(nullptr,18,2,3));
 const float later[3]={0,1,0},off[3]={0,0,0};
 assert(!MochizukiColour::Active(true,false,1,0,1,later));
 assert(MochizukiColour::Active(true,false,1,1,0,off));
 assert(MochizukiColour::Active(true,true,1,0,1,off));
 assert(!MochizukiColour::Active(true,true,1,1,0,later));
 assert(MochizukiColour::Active(true,true,3,0,0,later));
 assert(!MochizukiColour::Active(false,true,3,1,1,later));
 assert(!MochizukiColour::Active(true,true,30,1,0,off));
 using namespace AmdPreSr::NrSourceDetail;
 assert(!Eligible(false,1,true,true,false,false));assert(!Eligible(true,1,true,false,true,false));
 assert(!Eligible(true,1,false,true,true,true));assert(Eligible(true,1,true,true,false,false));
 auto same=[](NcgColour a,NcgColour b){return std::memcmp(&a,&b,sizeof a)==0;};
 NcgColour model{.4f,.5f,.7f,.32f};NcgEstimate none{0,0,0};assert(same(model,NcgCorrect(model,none)));
 NcgColour bad=model;bad.g=std::numeric_limits<float>::quiet_NaN();assert(same(bad,NcgCorrect(bad,{.3f,-.2f,1})));
 NcgColour black{0,0,0,1};assert(same(black,NcgCorrect(black,{.3f,-.2f,1})));
 // Gamut interpolation is one scalar and cannot change luminance or alpha.
 for(int i=0;i<2000;++i){float v=i/2000.f;NcgColour n{v,.5f,1.f-v,.37f};auto r=NcgCorrect(n,{.5f,-.25f,1});
   auto y=[](NcgColour c){return .2126f*NcgDecode(c.r)+.7152f*NcgDecode(c.g)+.0722f*NcgDecode(c.b);};
   assert(std::abs(y(n)-y(r))<1e-6f&&r.a==n.a);assert(r.r>=0&&r.r<=1&&r.g>=0&&r.g<=1&&r.b>=0&&r.b<=1);}
 std::cout<<"nr_colour_guard: exact route bypass, invalid data, alpha, luma and gamut invariants passed\n";
}
