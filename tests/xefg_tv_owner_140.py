from cadence_140_fixture import *
test=r"""
#include <string>
void markers(uint32_t id,bool local=false){InputContext c;c.localContext=local;for(unsigned p=0;p<6;++p)InputCommon::note_tv_marker(c,{id,p},true);}
int main(int argc,char** argv){assert(argc==2);auto x=std::make_shared<XeLL>();InputCommon::currently_active_tech=x;
 TvCadence::Input i{};i.native2x=true;i.width=3840;i.height=2160;i.forceVsync=true;i.syncInterval=1;i.explicitCap=60;i.display=TvCadence::Rate{60000,1001};InputContext game;
 auto boundary=[&]{return InputCommon::begin_tv_cadence(i,11,7);};std::string which=argv[1];if(which=="existing_game_cap"){InputCommon::gameMode.minimum_interval_us=40000;x->modes.push_back(40000);}auto t=boundary();
 if(which=="existing_game_cap"){assert(x->modes.size()==1 && "already accepted explicit game cap must not be cleared on profile admission");assert(tv.plan.owner==TvCadence::Owner::External);return 0;}
 assert(tv.plan.owner==TvCadence::Owner::Cpu&&x->modes.back()==0);
 if(which=="cpu") {InputCommon::end_tv_cadence(t,false);assert(FrameLimit::sleeps==0);InputCommon::end_tv_cadence(t,true);InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==0);t=boundary();InputCommon::end_tv_cadence(t,false);assert(FrameLimit::sleeps==0 && "failed Present must not spend an otherwise CPU-eligible ticket");InputCommon::end_tv_cadence(t,true);InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==1);InputCommon::tv_sleep(game,x,1);assert(x->sleeps==0);}
 if(which=="mismatched_input") {InputCommon::tv_sleep(game,x,0);markers(17);t=boundary();assert(tv.plan.owner==TvCadence::Owner::Cpu && "sleep/marker freshness must refer to the same actual game ID");}
 if(which=="duplicate_freshness") {InputCommon::tv_sleep(game,x,0);markers(0);for(int n=0;n<5;++n){t=boundary();InputCommon::tv_sleep(game,x,0);markers(0);}t=boundary();assert(tv.plan.owner==TvCadence::Owner::Cpu && "duplicate sleeps cannot refresh cadence input evidence");}
 if(which=="no_markers") {InputCommon::tv_sleep(game,x,0);t=boundary();assert(tv.plan.owner==TvCadence::Owner::Cpu);markers(0,true);t=boundary();assert(tv.plan.owner==TvCadence::Owner::Cpu);}
 if(which=="clear_failure"||which=="mode_failure"||which=="reset"||which=="external") {
  InputCommon::tv_sleep(game,x,0);markers(0);t=boundary();assert(tv.plan.owner==TvCadence::Owner::XeLL);
  if(which=="clear_failure") {x->failSleep=x->failClear=true;InputCommon::tv_sleep(game,x,1);assert(x->sleeps==1&&tv.plan.owner==TvCadence::Owner::Uncertain);t=boundary();InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==0);x->failClear=false;t=boundary();InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==1&&!tv.modInterval);}
  if(which=="mode_failure") {x->failMode=true;InputCommon::tv_sleep(game,x,1);assert(x->sleeps==0&&tv.plan.owner==TvCadence::Owner::Uncertain);t=boundary();InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==0);}
  if(which=="reset") {x->during=[] {InputCommon::reset_tv_cadence();};InputCommon::tv_sleep(game,x,1);assert(tv.modInterval);InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==0);t=boundary();assert(!tv.modInterval&&tv.plan.owner==TvCadence::Owner::Cpu);InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==0);t=boundary();InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==1);}
  if(which=="external") {InputCommon::tv_sleep(game,x,1);InputCommon::gameMode.minimum_interval_us=40000;t=boundary();assert(tv.plan.owner==TvCadence::Owner::External&&!tv.modInterval);InputCommon::tv_sleep(game,x,2);assert(x->modes.back()==40000);InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==0);}
 }
 if(which=="freshness") {InputCommon::tv_sleep(game,x,0);markers(0);t=boundary();assert(tv.plan.owner==TvCadence::Owner::XeLL);for(int j=0;j<4;++j)t=boundary();assert(tv.plan.owner==TvCadence::Owner::Cpu);}
 if(which=="rtss") {i.external=true;t=boundary();InputCommon::tv_sleep(game,x,1);assert(x->sleeps==0&&tv.plan.owner==TvCadence::Owner::External);InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==0);}
 if(which=="other_backend") {InputCommon::activeOutput=LowLatencyMode::Reflex;auto other=std::make_shared<LowLatencyTech>();InputCommon::currently_active_tech=other;i.external=true;t=boundary();assert(!InputCommon::tv_sleep(game,other,1).has_value());assert(!InputCommon::tv_cadence_profile());}
 if(which=="approximate") {markers(1,true);assert(std::string(InputCommon::tv_cadence_diagnostic()).find("yaklaşık")!=std::string::npos && "local markers must remain explicitly approximate");}
 if(which=="exit") {i.explicitCap=0;t=boundary();assert(!InputCommon::tv_cadence_owns_cap());}
}
"""
with tempfile.TemporaryDirectory() as t:
 p=Path(t);(p/'x.cpp').write_text(pre+bodies+test)
 subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-I',str(r),str(p/'x.cpp'),'-o',str(p/'x')],check=True)
 failed=[]
 for case in ['mismatched_input','duplicate_freshness','existing_game_cap','cpu','no_markers','clear_failure','mode_failure','reset','external','freshness','rtss','other_backend','exit','approximate']:
  result=subprocess.run([str(p/'x'),case],capture_output=True,text=True,timeout=10)
  if result.returncode:failed.append(case)
  print(('FAIL' if result.returncode else 'PASS')+' actual cadence owner '+case,result.stderr.strip())
 assert not failed,failed
