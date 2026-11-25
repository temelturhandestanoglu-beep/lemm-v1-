#include <d3d12.h>
#include <optional>
#include <iostream>
#include <cassert>
#include <climits>
#include <memory>
#include <atomic>
#include <mutex>
#include <map>
#include <OptiScaler/dlssnr/amd/ExplicitStage.h>
#include <OptiScaler/dlssnr/amd/FoveationLifetime.h>
#include <OptiScaler/dlssnr/backend/Kind.h>
#include <OptiScaler/diagnostics/NrFrameDiagnostics.h>
namespace NrDiag=Lemmylevni::NrDiagnostics;
constexpr int NVSDK_NGX_Result_Success=0;
struct Setting{bool v;bool value_or_default()const{return v;}bool has_value()const{return true;}unsigned value()const{return D3D12_RESOURCE_STATE_COPY_SOURCE;}};
struct Config{Setting DlssNrEnabled{true},RestoreComputeSignature{false},RestoreGraphicSignature{false},ColorResourceBarrier{true},OutputResourceBarrier{true};static Config* Instance(){static Config c;return &c;}};
enum {NVSDK_NGX_Parameter_Color=1,NVSDK_NGX_Parameter_Reset,NVSDK_NGX_Parameter_Output,NVSDK_NGX_Parameter_MotionVectors,NVSDK_NGX_Parameter_Depth,NVSDK_NGX_Parameter_ExposureTexture,NVSDK_NGX_Parameter_DLSS_Pre_Exposure,NVSDK_NGX_Parameter_DLSS_Exposure_Scale,NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Width,NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Height,NVSDK_NGX_Parameter_OutWidth,NVSDK_NGX_Parameter_OutHeight,NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_X,NVSDK_NGX_Parameter_DLSS_Input_Color_Subrect_Base_Y};
struct NVSDK_NGX_Parameter{ID3D12Resource* color=nullptr;void Get(int,void** p){*p=color;}void Set(int,ID3D12Resource* p){color=p;}void Get(int, float*){}int Get(int key,UINT* p){*p=(key==NVSDK_NGX_Parameter_DLSS_Render_Subrect_Dimensions_Width)?2:key==NVSDK_NGX_Parameter_Reset?0:1;return NVSDK_NGX_Result_Success;}};
ID3D12Resource* Resource(NVSDK_NGX_Parameter* p,int key){return key==NVSDK_NGX_Parameter_Color?p->color:nullptr;}
// One already accepted Mochizuki owner is the external selector boundary here.
namespace DlssNr::Backend {
Kind ActiveKindFromConfig(){return Kind::Mochizuki;}
bool WorkRequested(){return Config::Instance()->DlssNrEnabled.value_or_default();}
bool SubmissionHooksWanted(){return true;}
}
namespace D3D12Hooks{bool CanRestoreRootSignature(ID3D12GraphicsCommandList*){return true;}}
struct ScopedNrStateEnvelope{ScopedNrStateEnvelope(ID3D12GraphicsCommandList*,bool){}};
void ReportSkipOnce(const char*){}void Message(const char*){}
struct {bool wroteTarget=false,stageEverRan=false;}g_nr;
ID3D12Resource* seen=nullptr;ID3D12Resource stable{0};
uint64_t runSerial=0,stageHistoryGap=0,stageHistoryAcceptedGap=0,stageGap=0;bool stageGapReset=false;
int beforeCalls=0, modelCalls=0;bool applyModel=true,admitted=true,recorded=true;
ID3D12Resource* saved=nullptr;NVSDK_NGX_Parameter* savedParams=nullptr;
namespace AmdPreSr{struct Frame{bool afterUpscale=false,reset=false;ID3D12Resource* colour=nullptr,*motion=nullptr,*depth=nullptr,*exposure=nullptr;float preExposure=1,exposureScale=1;UINT width=0,height=0,guideWidth=0,guideHeight=0;D3D12_RESOURCE_STATES colourState=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;};}
AmdPreSr::Frame bound;
#ifndef BASELINE
struct State{AmdPreSr::Foveation::Lease lifetime;};
struct Slot{State state;ID3D12GraphicsCommandList* game=nullptr;DlssNr::AmdBridge::ExplicitStage stage{};unsigned long long recycledSeen=0;};
struct Pool{std::mutex mutex;std::vector<std::unique_ptr<Slot>> slots,parked;
 struct{unsigned long long recycledCalls=0,recycledMatches=0;}events;
#define ID3D12CommandList ID3D12GraphicsCommandList
#include "duplicate.inc"
#undef ID3D12CommandList
};Pool pool;std::atomic<Pool*> preSrSubmissions{&pool};
#endif
namespace DlssNr::AmdBridge{
bool HasFiles(){return true;}void InvalidateHistory(){}
bool Before(ID3D12GraphicsCommandList*,NVSDK_NGX_Parameter* p,ID3D12CommandQueue*){++beforeCalls;seen=p->color;saved=p->color;savedParams=p;p->color=&stable;return true;}
bool HasReplacement(NVSDK_NGX_Parameter* p){return savedParams==p;}void Restore(NVSDK_NGX_Parameter* p){if(savedParams==p){p->color=saved;savedParams=nullptr;saved=nullptr;}}
#ifndef BASELINE
bool Run(ID3D12GraphicsCommandList* cmd,NVSDK_NGX_Parameter* params,ID3D12CommandQueue*,bool afterUpscale,ID3D12Resource** outResult,const ExplicitStage* stage){
 *outResult=nullptr;
 if(HasReplacement(params))return true;
 NrDiag::Event event{};
 #include "suppress.inc"
 const auto& cfg=*Config::Instance();
 #include "bind.inc"
 #include "reset.inc"
 bound=f;seen=f.colour;
 if(!recorded)return true;
 auto lease=std::make_unique<Slot>();lease->game=cmd;lease->stage=*stage;
 assert(lease->state.lifetime.Record(1));lease->state.lifetime.Seal(1);pool.slots.push_back(std::move(lease));
 stable.desc=f.colour->desc;stable.state=D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE;
 auto fallback=*stage;fallback.destination=&stable;fallback.destinationState=stable.state;
 assert(CopyStage(cmd,fallback));
 ++modelCalls;
 // Scalar runtime boundary double: private work executes only on first submit.
 // Actual observed proof + all model-dependent effects are exercised by pre_sr_admission_140.py.
 auto once=std::make_shared<bool>(false);bool effect=applyModel&&admitted;
 const auto capturedGap=stageGap;const bool capturedReset=stageGapReset;
 cmd->commands.push_back([once,effect,capturedGap,capturedReset]{if(!*once){*once=true;if(effect){stable.pixel=99;
 const auto stageGap=capturedGap;const bool stageGapReset=capturedReset;
#include "gap-consume.inc"
 }}});
 struct{struct{ID3D12Resource* Get(){return &::stable;}}stable;}slotValue;
 auto* slot=&slotValue;auto* replacement=&stable;
 auto*& originalColour=saved;auto*& replacedParams=savedParams;
 #include "select.inc"
 return true;
}
#include "stage.inc"
#endif
}
namespace DlssNr{
bool StageCarriesTheModel(){return false;}
void EvaluateBeforeUpscale(ID3D12GraphicsCommandList*,NVSDK_NGX_Parameter*,ID3D12CommandQueue* =nullptr,unsigned long long=0);
bool EvaluateStage(ID3D12GraphicsCommandList*,NVSDK_NGX_Parameter*,ID3D12Resource*,ID3D12Resource*,ID3D12CommandQueue* =nullptr);
#include "seam.inc"
}
enum class Upscaler {FSR_RR,Other};enum{NVSDK_NGX_Feature_SuperSampling,NVSDK_NGX_Feature_RayReconstruction,NVSDK_NGX_Feature_FrameGeneration};
#ifndef BASELINE
bool Ordinary(bool requestNrPlacement,bool _isEnlargementStage,Upscaler upscaler,bool nrStageReady){
#include "ordinary.inc"
return ordinaryNr;}
ID3D12Resource* nextInput=nullptr;
namespace DlssNr {ID3D12Resource* StageInputSurface(ID3D12GraphicsCommandList*,ID3D12Resource*){return nextInput;}}
UINT RenderWidth(){return 8;}UINT RenderHeight(){return 4;}
ID3D12Resource* Setup(ID3D12GraphicsCommandList* InCommandList,ID3D12Resource* nextOutput,bool nrStageRequested,bool& nrStageReady,bool enlargementReady=true){
#include "setup.inc"
}
bool Dispatch(ID3D12GraphicsCommandList* InCommandList,NVSDK_NGX_Parameter* InParameters,ID3D12Resource* input,ID3D12Resource* output,bool nrStageReady){
#include "dispatch.inc"
}
struct CallerFeature{Upscaler kind=Upscaler::Other;int calls=0;bool request=false;
 Upscaler GetUpscalerType(){return kind;}
 bool EvaluateWithNrPlacement(ID3D12GraphicsCommandList*,NVSDK_NGX_Parameter*,bool requested){++calls;request=requested;return true;}
#include "default.inc"
};
void NativeCall(ID3D12GraphicsCommandList* InCmdList,NVSDK_NGX_Parameter* InParameters,int feature){
#include "native.inc"
 DlssNr::AmdBridge::Restore(InParameters);
}
void BridgeCall(ID3D12GraphicsCommandList* cmdList,NVSDK_NGX_Parameter* InParameters,CallerFeature* dx12Feature,bool vk){
 ID3D12CommandQueue* Dx12CommandQueue=nullptr;unsigned long long _frameCount=1;bool dx12EvalResult=false;
 if(vk){
#include "Vk.inc"
 }else{
#include "Dx11.inc"
 }
 assert(dx12EvalResult);
}
void RequestCall(ID3D12GraphicsCommandList* InCmdList,NVSDK_NGX_Parameter* InParameters,CallerFeature* feature,int kind){
 struct {int featureID;} ctxData{kind};bool evalSuccess=false;
#include "request.inc"
 assert(evalSuccess);
}
#else
struct FakeFeature{Upscaler kind=Upscaler::Other;Upscaler GetUpscalerType(){return kind;}};
struct Ctx{FakeFeature* feature;};std::map<unsigned,Ctx> Dx12Contexts;struct Handle{unsigned Id=1;};
bool Ordinary(bool,bool,Upscaler kind,bool){FakeFeature current{kind};Dx12Contexts[1]={&current};Handle h;auto* InFeatureHandle=&h;int feature=NVSDK_NGX_Feature_SuperSampling;ID3D12GraphicsCommandList cmd;auto* InCmdList=&cmd;ID3D12Resource r;NVSDK_NGX_Parameter p{&r};auto* InParameters=&p;int before=beforeCalls;
#include "ordinary.inc"
DlssNr::AmdBridge::Restore(InParameters);return beforeCalls!=before;}
#endif
int main(){
 int failures=0;auto check=[&](bool b,const char* m){if(!b){std::cerr<<"FAIL: "<<m<<'\n';++failures;}};
 ID3D12GraphicsCommandList cmd;ID3D12Resource original{10},stage{20},dest{-1};NVSDK_NGX_Parameter params{&original};
 bool wrote=DlssNr::EvaluateStage(&cmd,&params,&stage,&dest,nullptr);cmd.Execute();
 check(seen==&stage,"explicit stage source must replace NGX original as model input");check(wrote,"stage must report recorded output");check(dest.pixel==20||dest.pixel==99,"stage destination must receive current input or admitted output");check(params.color==&original,"explicit stage must preserve NGX parameters");
 check(!Ordinary(true,false,Upscaler::Other,true),"viable dual stage must suppress ordinary pre-SR");
 check(Ordinary(true,false,Upscaler::Other,false),"failed setup/no split must use ordinary pre-SR");
 check(!Ordinary(true,false,Upscaler::FSR_RR,false),"FSR-RR must retain composed seam");
#ifndef BASELINE
 check(bound.width==8&&bound.height==4&&bound.colourState==D3D12_RESOURCE_STATE_UNORDERED_ACCESS,"explicit extent/UAV state must override unrelated NGX/config state");
 check(bound.guideWidth==2&&bound.guideHeight==1,"guides retain their actual render grid");
 check(!Ordinary(false,false,Upscaler::Other,false),"default bridge calls must not gain another ordinary seam");
 check(!Ordinary(true,true,Upscaler::Other,false),"enlargement recursion must not gain ordinary NR");
 stage.pixel=25;cmd.Execute();check(dest.pixel==25,"replay must refresh current source, never repeat private model work");
 cmd.commands.clear();stage.pixel=30;int prior=modelCalls;
 check(DlssNr::EvaluateStage(&cmd,&params,&stage,&dest,nullptr),"duplicate evaluation still records current output");cmd.Execute();
 check(dest.pixel==30&&modelCalls==prior,"same recording/resources with new content must copy current source without second model");
 // Set-aside recordings still own duplicate suppression; a foreign list cannot reset them.
 pool.parked.push_back(std::move(pool.slots.back()));pool.slots.pop_back();
 auto* parked=pool.parked.back().get();ID3D12GraphicsCommandList foreignList;
 check(pool.HasStageRecording(&cmd,parked->stage),"parked recording must retain its exact source/destination identity");
 auto foreignStage=parked->stage;foreignStage.source=&original;
 check(!pool.HasStageRecording(&cmd,foreignStage),"different source cannot match a parked recording");
 foreignStage=parked->stage;foreignStage.destination=&original;
 check(!pool.HasStageRecording(&cmd,foreignStage),"different destination cannot match a parked recording");
 pool.Recycled(&foreignList);
 check(!parked->state.lifetime.resetMask&&!parked->recycledSeen&&pool.events.recycledMatches==0,
       "foreign list reset must leave parked recording owned");
 pool.Recycled(&cmd);
 check(parked->state.lifetime.resetMask==1&&parked->recycledSeen==1&&pool.events.recycledMatches==1,
       "matching reset must reach parked lifetime and diagnostics exactly once");
 check(!pool.HasStageRecording(&cmd,parked->stage),"reset parked recording must release duplicate suppression");
 cmd.commands.clear();check(DlssNr::EvaluateStage(&cmd,&params,&stage,&dest,nullptr),"reset permits next recording");cmd.Execute();check(modelCalls==prior+1&&dest.pixel==99,"reset must clear duplicate suppression");
 auto reset=[&]{pool.slots.clear();pool.parked.clear();cmd.commands.clear();dest.pixel=-1;stage.pixel=20;};
 for(int mode=0;mode<3;++mode){reset();applyModel=mode!=0;admitted=mode!=1;recorded=mode!=2;prior=modelCalls;check(DlssNr::EvaluateStage(&cmd,&params,&stage,&dest,nullptr),"network-only/rejected/no-record must record fallback");cmd.Execute();check(dest.pixel==20&&params.color==&original,"network-only/rejected/no-record preserve current stage and parameters");check(mode!=0||modelCalls==prior+1,"network-only still requests benchmark");}
 applyModel=admitted=recorded=true;
 for(int mode=0;mode<9;++mode){reset();auto desc=dest.desc;auto stageDesc=stage.desc;auto device=dest.device;ID3D12Device foreign;
  if(mode==0)dest.desc.Width++;if(mode==1)dest.desc.Height++;if(mode==2)dest.desc.Format=DXGI_FORMAT_R16G16B16A16_FLOAT;if(mode==3)dest.desc.MipLevels=2;if(mode==4)dest.desc.SampleDesc.Count=2;if(mode==5)dest.device=&foreign;if(mode==6)stage.desc.Format=dest.desc.Format=DXGI_FORMAT_UNKNOWN;if(mode==7)dest.desc.DepthOrArraySize=2;
  auto* target=mode==8?&stage:&dest;
  check(!DlssNr::EvaluateStage(&cmd,&params,&stage,target,nullptr),"invalid explicit contract must fail");check(!Dispatch(&cmd,&params,&stage,target,true),"caller must also reject invalid fallback");check(cmd.commands.empty(),"invalid contract must record no copy/barrier");dest.desc=desc;stage.desc=stageDesc;dest.device=device;
 }
 reset();DlssNr::EvaluateAfterUpscale(&cmd,&params,nullptr,true,0);check(cmd.commands.empty(),"generic post-upscale remains inactive");
 reset();check(!DlssNr::AmdBridge::Stage(&cmd,&params,nullptr,{&stage,&dest,D3D12_RESOURCE_STATE_COPY_SOURCE,D3D12_RESOURCE_STATE_UNORDERED_ACCESS,8,4})&&cmd.commands.empty(),"unsupported explicit source state rejects without commands");
 reset();check(!DlssNr::EvaluateStage(&cmd,&params,nullptr,&dest,nullptr)&&!DlssNr::EvaluateStage(&cmd,&params,&stage,nullptr,nullptr)&&!DlssNr::EvaluateStage(nullptr,&params,&stage,&dest,nullptr)&&!DlssNr::EvaluateStage(&cmd,nullptr,&stage,&dest,nullptr)&&cmd.commands.empty(),"null explicit inputs reject without commands");
 reset();DlssNr::EvaluateAtSeam(&cmd,&params,nullptr,true,&stage,nullptr,D3D12_RESOURCE_STATE_UNORDERED_ACCESS);check(cmd.commands.empty()&&params.color==&original,"half override must never read NGX color");
 reset();bool ready=false;nextInput=nullptr;check(!Setup(&cmd,&dest,true,ready)&&!ready,"failed allocation must not claim viable stage");nextInput=&stage;check(!Setup(&cmd,&dest,true,ready,false)&&!ready,"failed enlargement setup cannot claim viable split");check(Setup(&cmd,&dest,true,ready)==&stage&&ready,"validated matching setup claims stage");ready=false;dest.desc.Height++;check(!Setup(&cmd,&dest,true,ready)&&!ready,"mismatched height rejects stage setup");dest.desc.Height--;ready=false;check(Setup(&cmd,&dest,false,ready)==&stage&&!ready,"bridge/default setup preserves copy only stage");
 reset();Config::Instance()->DlssNrEnabled.v=false;check(Dispatch(&cmd,&params,&stage,&dest,true),"disabled stage has caller fallback");cmd.Execute();check(dest.pixel==20,"disabled stage copies current source");Config::Instance()->DlssNrEnabled.v=true;
 reset();stage.pixel=40;const auto beforeA=runSerial;
 check(DlssNr::EvaluateStage(&cmd,&params,&stage,&dest,nullptr),"first evaluate in one recording");prior=modelCalls;
 cmd.commands.push_back([&]{stage.pixel=60;}); // next EvaluateInternal rewrites the same resource
 check(DlssNr::EvaluateStage(&cmd,&params,&stage,&dest,nullptr),"second evaluate in same recording");
 cmd.Execute();check(dest.pixel==60&&modelCalls==prior,"intervening source write in one recording must not reuse earlier enhancement");
 check(runSerial==beforeA+2,"rewritten duplicate must consume real-input serial even when model work is suppressed");
 pool.Recycled(&cmd);cmd.commands.clear();stage.pixel=70;
 check(DlssNr::EvaluateStage(&cmd,&params,&stage,&dest,nullptr),"accepted stage after duplicate and Reset");check(bound.reset,"next stage must carry runtime reset after rewritten duplicate");cmd.Execute();
 {const bool jitterHistory=true,haveFoveationJitter=true;struct{bool reset=false;float jitterX=.25f,jitterY=.5f;} f;
 const auto lastFoveationSerial=beforeA+1;const int lastFoveationGrid=1,requestedGrid=1;
 const float lastFoveationJitterX=1,lastFoveationJitterY=2;
 struct{float jitterStepX=0,jitterStepY=0;}options;
#include "foveation-jitter.inc"
 check(options.jitterStepX==0&&options.jitterStepY==0,"stage duplicate gap must block next foveation jitter continuity");}
 check(dest.pixel==99&&modelCalls==prior+1,"Reset still admits the next stage model after duplicate gap");
 reset();for(int kind:{NVSDK_NGX_Feature_SuperSampling,NVSDK_NGX_Feature_RayReconstruction,NVSDK_NGX_Feature_FrameGeneration}){
  int old=beforeCalls;NativeCall(&cmd,&params,kind);check(beforeCalls==old+(kind!=NVSDK_NGX_Feature_FrameGeneration)&&params.color==&original,"native SS/RR invoke once; frame generation never invokes NR");
  CallerFeature feature;RequestCall(&cmd,&params,&feature,kind);check(feature.calls==1&&feature.request==(kind!=NVSDK_NGX_Feature_FrameGeneration),"actual NGX caller forwards only SS/RR placement request");
 }
 for(bool vk:{false,true}){CallerFeature feature;int old=beforeCalls;BridgeCall(&cmd,&params,&feature,vk);check(beforeCalls==old+1&&feature.calls==1&&!feature.request&&params.color==&original,"interop bridge retains exactly existing Before/Evaluate/Restore with no placement request");feature.kind=Upscaler::FSR_RR;old=beforeCalls;BridgeCall(&cmd,&params,&feature,vk);check(beforeCalls==old,"interop FSR-RR retains own composed seam");}
 reset();for(int i=0;i<3;++i){auto* answer=DlssNr::EvaluateAfterDenoise(&cmd,&params,&stage);check(answer==&stable&&params.color==&original&&seen==&stage,"FSR-RR composed seam must restore reused game params");}
 if(!failures)std::cout<<"stage source/state/extent, stable continuation, duplicate/replay/reset, current fallback, validation, setup/placement and FSR-RR restore passed\n";
#endif
 return failures?1:0;
}
