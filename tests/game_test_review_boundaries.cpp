#include <diagnostics/DiagnosticReport.h>
#include <iostream>
#include <stdexcept>
using namespace Lemmylevni;using namespace Telemetry::FrameDrop;using namespace Diagnostics;
static void check(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
template<class F> void conditions(F& f,int requested=1,int accepted=1,bool dynamic=false){
 if constexpr(requires(F x){x.xeRequestedInterpolations;x.xeAcceptedInterpolations;x.xeDynamicKnown;x.xeDynamicRequested;}){
  f.xeRequestedInterpolations=requested;f.xeAcceptedInterpolations=accepted;f.xeDynamicKnown=true;f.xeDynamicRequested=dynamic;
 }else throw std::runtime_error("missing observed XeFG condition fields");
}
template<class F> void optionalConditions(F& f){if constexpr(requires(F x){x.xeRequestedInterpolations;})conditions(f);}
static Frame frame(unsigned n){Frame f;f.owner=1;f.providerContext=2;f.source=3;f.sequence=n;f.atMs=(n-1)*100.;f.cpuTotalMs=1;f.provider=Provider::XeFG;f.fgRequested=f.f5=true;f.guideReason=12;f.guideValid=true;f.visibleAccepted=true;f.visibleResultKnown=true;f.sdkQueued=2;f.sdkResultKnown=true;optionalConditions(f);return f;}
static Telemetry::Snapshot route(){Telemetry::Snapshot r;r.enabled=true;r.context=1;r.displayTarget.processId=1;r.displayTarget.hwnd=2;r.displayTarget.epoch=3;return r;}
static Telemetry::Presentation::Snapshot os(){Telemetry::Presentation::Snapshot o;o.state=Telemetry::Presentation::ObserverState::Running;o.source.processId=1;o.source.hwnd=2;o.source.epoch=3;o.qpcFrequency=1000;o.producedAtQpc=o.lastEventQpc=2100;o.windowStartQpc=100;o.windowEndQpc=2100;o.counts.displayedXeFG=2;return o;}
// Separate cases make each missing boundary an observable runtime RED.
int main(int argc,char**argv){try{check(argc==2,"case required");std::string mode=argv[1];Recorder r;r.StartSession(0);
 if(mode=="i1-zero"||mode=="i1-single"||mode=="i1-reset"){
  for(unsigned i=1;i<=601;++i){auto f=frame(i);if(i<601&&mode!="i1-reset")f.sdkQueued=mode=="i1-zero"?0:1;if(mode=="i1-reset"&&i==1)f.historyReset=true;r.Observe(f);}
  auto j=GameTestJson(r.FinishSessionAndRead(60001).session);check(!j["temiz_ornek"].get<bool>(),"observed zero/single/reset event cannot receive clean headline");check(!j["gozlenen_sorun"].get<bool>()&&j["gozlenen_olay"].get<bool>(),"neutral event is not a proven fault");check(j["sonuc"].get<std::string>().find("Gözlenen olay")!=std::string::npos,"known neutral event gets a visible event headline");
 }else if(mode=="i2-old"){
  auto o=os();Telemetry::Presentation::ApplyFreshness(o,4000);check(!(o.flags&Telemetry::Presentation::Stale),"OS cache is initially valid at 1.9 seconds old");
  check(GameTestOsWindow(o,route(),4000,5900,5900,1000).is_null(),"1.9s pre-cache plus 1.9s cached OS snapshot must not claim current display");
 }else if(mode=="i2-clocks"){
  auto o=os();auto r=route();
  check(GameTestOsWindow(o,r,3000,3100,3100,1000)["xefg_sunum_gozlendi"]==true,"current matching QPC window is usable");
  check(GameTestOsWindow(o,r,3000,3100,0,0).is_null(),"unknown report clock is unknown");
  check(GameTestOsWindow(o,r,3000,3100,2000,1000).is_null(),"future snapshot clock is unknown");
  check(GameTestOsWindow(o,r,3000,3100,3100,2000).is_null(),"frequency mismatch is unknown");
  auto fresh=RefreshPresentationClock(o,5900,1000);ReportData data;data.observers[0]={true,fresh};check(BuildSummary(data)["olcum_yollari"][0]["sunum_gözlemi"]["kullanilabilir"]==false,"stale copy also disables general report observer evidence");
 }else if(mode=="i3-zero-acceptance"){
  for(unsigned i=1;i<=601;++i){auto f=frame(i);conditions(f,1,0,false);r.Observe(f);}
  auto snapshot=r.FinishSessionAndRead(60001);auto j=GameTestJson(snapshot.session);
  check(snapshot.session.xeConditionUnknown==601&&!j["temiz_ornek"].get<bool>(),"zero acceptance is unconfirmed and cannot pass fixed-condition gate");
  check(FrameDropJson(snapshot)["son_kareler"][0]["xefg_kabul_edilen_interpolasyon"].is_null(),"unconfirmed acceptance is null in raw frame JSON");
 }else if(mode=="i3-unknown"){
  for(unsigned i=1;i<=601;++i){auto f=frame(i);f.xeRequestedInterpolations=-1;f.xeDynamicKnown=false;r.Observe(f);}auto s=r.FinishSessionAndRead(60001).session;check(s.xeConditionUnknown==601&&!GameTestJson(s)["temiz_ornek"].get<bool>(),"unknown multiplier conditions cannot pass fixed condition gate");
 }else if(mode=="i3-multiplier"||mode=="i3-dynamic"){
  for(unsigned i=1;i<=601;++i){auto f=frame(i);conditions(f,i<=300?1:mode=="i3-multiplier"?2:1,i<=300?1:mode=="i3-multiplier"?2:1,mode=="i3-dynamic"&&i>300);r.Observe(f);}
  auto s=r.FinishSessionAndRead(60001).session;check(s.epochChanges==1&&!GameTestJson(s)["temiz_ornek"].get<bool>(),"same-context requested/accepted or dynamic change breaks fixed-condition test");
 }else if(mode=="m1-finish"||mode=="m1-epoch"||mode=="m1-full"){
  auto f=frame(1);f.failure=Failure::Copy;r.Observe(f);
  if(mode=="m1-epoch"){f=frame(2);f.source=4;r.Observe(f);}
  if(mode=="m1-full")for(unsigned i=2;i<=33;++i)r.Observe(frame(i));
  auto snapshot=r.FinishSessionAndRead(3301);auto e=FrameDropJson(snapshot)["olay"];
  check(e["sonraki_kareler_tamam"].get<bool>()==(mode=="m1-full"),"collection closed does not mean 32 post frames completed");check(e["toplama_kapandi"]==true,"collection closure is explicit");check(e["toplanan_sonraki_kare"]==(mode=="m1-full"?32:0),"actual post frame count is exact");
 }else throw std::runtime_error("unknown case");
 std::cout<<"PASS review boundary "<<mode<<"\n";return 0;
}catch(const std::exception& e){std::cerr<<"FAIL: "<<e.what()<<"\n";return 1;}}
