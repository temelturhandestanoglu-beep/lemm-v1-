// Command-recording doubles: execute the unmodified production Present consumer
// selection against scalar pixels and explicit resource states.
#include "OptiScaler/dlssnr/amd/PresentContinuity.h"
#include "OptiScaler/dlssnr/amd/NrColourGuardState.h"
#include "OptiScaler/dlssnr/backend/LegacyFrameColor.h"
#include <memory>
#include <algorithm>
struct ID3D12Resource {int pixel=10,state=3;};
struct Command : ID3D12CommandList {
 bool failClose=false;std::vector<std::function<void()>> actions;
 int Close(){return failClose?-1:0;}
 void CopyResource(ID3D12Resource* out,ID3D12Resource* in){actions.push_back([=]{*out=*in;});}
};
template<class T>struct Ptr {T* p;T* Get(){return p;}T* operator->(){return p;}};
struct Option {float value;float value_or_default()const{return value;}};
struct BoolOption {bool value;bool value_or_default()const{return value;}};
struct Config {
 Option MochizukiStabilizerStrength{1},MochizukiStabilizerThreshold{1},NrColourGuardLimit{1},NrSourceDetailStrength{1},NrSourceDetail{1};
 BoolOption NrColourGuard{true},NrColourGuardManualLock{false};Option NrColourGuardManualLimit{2},NrChromaFidelity{0};
 static Config* Instance(){static Config c;return &c;}
};
constexpr int D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE=3,D3D12_RESOURCE_STATE_COMMON=0,D3D12_RESOURCE_STATE_COPY_SOURCE=4,D3D12_RESOURCE_STATE_COPY_DEST=5;
void Transition(Command* c,ID3D12Resource* r,int,int after){c->actions.push_back([=]{r->state=after;});}
struct Effect {
 AmdPreSr::NrColourGuard::ReferenceMode mode;unsigned transitions=0;bool lastManual=false;float lastStrength=0;
 ID3D12Resource out;unsigned recorded=0;bool blend=false,reject=false;
 template<class... T>Effect(T...){}
 ID3D12Resource* Change(Command* c,ID3D12Resource* r,int delta){++recorded;c->actions.push_back([this,r,delta]{out.pixel=r->pixel+delta;});return &out;}
 template<class T>ID3D12Resource* Record(Command* c,T,ID3D12Resource* r,bool continuous,float,float,ID3D12Resource*){blend=continuous;return Change(c,r,continuous?100:1);}
 template<class T>ID3D12Resource* Record(Command* c,ID3D12Resource*,ID3D12Resource* r,unsigned,unsigned,float strength,T,bool manual=false,float fidelity=0){(void)fidelity;lastManual=manual;lastStrength=strength;return Change(c,r,1);}
 template<class T>ID3D12Resource* Record(Command* c,ID3D12Resource*,ID3D12Resource*,ID3D12Resource* r,unsigned,unsigned,float,T){return reject?r:Change(c,r,1);}
 ID3D12Resource* Record(Command* c,ID3D12Resource* r,unsigned,unsigned,bool){return Change(c,r,5);}
 void Observe(bool active){if(mode.Observe(active))++transitions;}void Idle(){}void Invalidate(){}bool WantsAdmission(Command*){return true;}
 void Admission(Command*,const MochizukiNrInfo*){}template<class T>bool SubmissionPossible(T*,Command*){return true;}
};
namespace AmdPreSr {
 using ResidualStabilizer=Effect;
 namespace NrSourceDetail {using Dx12=Effect;}
 namespace NrColourGuard {using Dx12=Effect;}
 namespace NrLayers {using Dx12=Effect;}
}
namespace LemmyLut {using Dx12=Effect;}
namespace Lemmylevni::NrLayers {inline int Status=0;}
void Check(int result){if(result<0)throw std::runtime_error("close failed");}
struct Present {
 bool neural=true;AmdPreSr::NrColourGuard::GateInput colourObservation{};
 Command consumer;Ptr<Command> cmd{&consumer};int placeholder=0;Ptr<int> device{&placeholder},fence{&placeholder},queue{&placeholder};
 ID3D12Resource in,mv,z,original,backPixel,network;Ptr<ID3D12Resource> input{&in},motion{&mv},depth{&z},layerOriginal{&original};
 ID3D12Resource* back=&backPixel;int backState=0;
 std::unique_ptr<Effect> stabilizer=std::make_unique<Effect>();
 Effect detail,colour,lut,layer;Effect* sourceDetail=&detail;Effect* colourGuard=&colour;Effect* postLut=&lut;Effect* layers=&layer;
 unsigned width=32,height=32;uintptr_t telemetryId=1;uint64_t sourceDetailGeneration=1;
 struct {uint64_t sequence=8;} frameToken;
 bool modified=false,residualRecorded=false,modelAdmitted=false,applyModel=true,networkRecorded=true,sourceSdr=true,useLayers=false,flowValid=true,useF5=false,lastDepthReal=true,stableLast=false;
 bool frameSubmissionUnconfirmed=true,upscaled=false,fsrApplied=false;
 // The public-output provider is absent in this Mochi fixture; the unchanged
 // production composition branch must still compile with that explicit boundary.
 Effect* daniel=nullptr;bool publicOutputRecorded=false,publicOutputAdmitted=false;
 AmdPreSr::NrSourceDetail::FrameIdentity publicIdentity{};
 AmdPresentExperimental::ResidualContinuity danielResidualHistory{};
 struct {bool reset=false;} f;
 struct {uint64_t at=100;} observation;
 DlssNr::LegacyFrame::Transport transport=DlssNr::LegacyFrame::Transport::Dx12;
 AmdPreSr::NrSourceDetail::FrameIdentity preparedIdentity{1,1,2,3,8};
 AmdPresentExperimental::ResidualContinuity residualHistory{{1,1,2,3,7},99,2};
 MochizukiNrInfo preparedInfo{};
 Present(){preparedInfo.struct_size=sizeof preparedInfo;preparedInfo.prepared_colour_flags=1;consumer.id=2;}
 ID3D12Resource* CurrentRejectionMask(bool,bool){return nullptr;}
 ID3D12Resource* RecordMotionDebug(bool,bool){return nullptr;}
 void InvalidateResidualHistory(){residualHistory={};}
 void Compose(ID3D12Resource* dst,int,ID3D12Resource* src){consumer.actions.push_back([=]{dst->pixel=src->pixel;});}
 bool CanReset(){
#include "quarantine.inc"
  return true;
 }
 void Finish(const MochizukiNrInfo* proof){
  using AmdPresentExperimental::AdmittedModel;
  ID3D12Resource* result=&network;
#include "decision.inc"
  modified=result!=nullptr;
#include "consumer.inc"
  Check(cmd->Close());stableLast=modified;
 }
};
