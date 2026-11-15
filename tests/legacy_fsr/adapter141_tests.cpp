#include <upscalers/legacy_fsr/adapter141.hpp>
#include <algorithm>
#include <cstdlib>
#include <iostream>
#include <type_traits>
using namespace lemmylevni::legacy;
static_assert(!std::is_convertible_v<InspectionDecision141,Decision>);
namespace Old = DlssNr::LegacyFrame;
unsigned checks=0;
void check(bool ok,const char* what){++checks;if(!ok){std::cerr<<"FAIL: "<<what<<'\n';std::exit(1);}}
bool has(const Inspection141& r,Reason why){return std::find(r.decision.srReasons.begin(),r.decision.srReasons.end(),why)!=r.decision.srReasons.end();}
int main(){
 FinalImage141 s{};s.source={42,7,Old::Transfer::Sdr};s.transport=Old::Transport::Dx11;
 s.output={2560,1440};s.frameId=11;s.deviceId=8;s.queueId=9;
 auto r=InspectFinalImage141(s);
 check(r.frame.streamId==42 && r.frame.epoch==7,"logical source identity");
 check(r.frame.frameId==11,"source sequence");
 check(r.frame.display.width==2560 && r.frame.display.height==1440,"observed output");
 check(r.frame.render.width==0 && r.frame.render.height==0,"output is not render evidence");
 check(r.origin==Backend::DX11,"DX11 origin");
 check(r.frame.backend==Backend::DX12,"consumer is DX12");
 check(r.frame.ownership==UpscalerOwnership::Unknown,"absence is not legacy proof");
 check(r.decision.sr==SrRoute::Preserve,"unknown owner bypass");
 check(has(r,Reason::OwnershipUnknown),"owner reason");
 check(has(r,Reason::MissingJitter),"no fake jitter");
 check(has(r,Reason::MissingMotion),"no fake object motion");
 check(has(r,Reason::MissingProjection),"no guessed camera");
 check(has(r,Reason::RuntimeUnavailable),"no loaded-runtime claim");
 check(r.frame.preExposure==0,"no guessed exposure");
 check(r.frame.hud==HudProtection::Unknown,"final image is not HUDless");
 check(r.frame.transfer==ColorTransfer::Srgb,"explicit SDR");
 s.source.transfer=Old::Transfer::NonSdr;r=InspectFinalImage141(s);
 check(r.frame.transfer==ColorTransfer::Unknown,"non SDR is not linear");
 s.source.transfer=Old::Transfer::Unknown;r=InspectFinalImage141(s);
 check(r.frame.transfer==ColorTransfer::Unknown,"unknown colour remains unknown");
 s.source.generation=9;r=InspectFinalImage141(s);check(r.frame.epoch==9,"resize generation");
 s.capturedDepth=true;s.estimatedFlow=true;r=InspectFinalImage141(s);
 check(r.capturedDepth && r.estimatedFlow,"captured facts retained");
 check(r.frame.depth.provenance==Provenance::Unknown,"depth candidate not verified geometry");
 check(r.frame.motion.provenance==Provenance::ImageEstimated,"image motion provenance");
 check(!r.frame.fullSceneMotion,"flow not full scene motion");
 check(r.frame.jitter.mode==JitterMode::Unknown,"flow cannot manufacture jitter");
 check(r.decision.sr==SrRoute::Preserve,"flow plus depth not FSR");
 check(!r.decision.fgEligible,"inspection does not drive FG");
 s.nativeObserved=true;r=InspectFinalImage141(s);
 check(r.frame.ownership==UpscalerOwnership::NativePresent,"positive native observation");
 check(has(r,Reason::NativeUpscalerPresent),"native bypass reason");
 check(r.decision.sr==SrRoute::Preserve,"native route preserved");
 s.transport=Old::Transport::Dx9Host;r=InspectFinalImage141(s);
 check(r.origin==Backend::Unknown,"host name does not identify game API");
 s.transport=Old::Transport::Dx9;check(InspectFinalImage141(s).origin==Backend::DX9,"D3D9");
 s.transport=Old::Transport::Dx12;check(InspectFinalImage141(s).origin==Backend::DX12,"D3D12");
 s.transport=Old::Transport::OpenGL;check(InspectFinalImage141(s).origin==Backend::OpenGL,"OpenGL");
 s.transport=Old::Transport::Vulkan;check(InspectFinalImage141(s).origin==Backend::Vulkan,"Vulkan");
 s.transport=Old::Transport::Unknown;check(InspectFinalImage141(s).origin==Backend::Unknown,"unknown API");
 s={};r=InspectFinalImage141(s);check(r.decision.sr==SrRoute::Preserve,"empty snapshot bypass");
 std::cout<<checks<<" adapter checks passed\n";
}
