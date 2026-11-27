#include "../third_party/mochizuki/windows/src/core/nr_fast_frame_plan.hpp"
#include "../OptiScaler/dlssnr/backend/LemmylevniControlsSettings.h"
#include "../OptiScaler/dlssnr/backend/MochizukiFastHost.h"
#include "../OptiScaler/dlssnr/backend/MochizukiNamedProfiles.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiModelTelemetry.h"
#include "../OptiScaler/dlssnr/backend/mochizuki_runtime/MochizukiFastTelemetry.h"
#include "../third_party/mochizuki/windows/src/core/nr_fast.hpp"
// The frozen 1.3.9 parser depended on this old planner constant (zero).
namespace nr { inline constexpr int kResetWarmupDefault = 0; }
#include "fixtures/fast_legacy_settings_139.hpp"
#include <cstdio>
#include <cassert>
int main(){int fails=0,r=0,r2=0;auto check=[&](bool x,const char* why){printf("%s %s\n",x?"PASS":"FAIL",why);fails+=!x;};
 nr::lemmy_fast::Settings s;s.on=true;s.method=4;
 for(unsigned n:{1u,2u,8u})for(bool available:{false,true})for(float strength:{0.f,.25f,1.f}){
 s.detail_strength=strength;auto p=nr::lemmy_fast::plan(s,n,&r,available);check(p.real_passes()==1,"Method4 always one real pass");
 p.note_recorded(false);check(!p.recorded(),"admission is not recording");p.note_recorded(true);check(p.recorded()==(available&&strength>0),"recorded enhancement requires admission and positive strength");
 check(p.valid_for(&r,false)&&!p.valid_for(&r2,true),"lost optional capacity keeps one pass; replacement runtime rejects job");
 auto off=s;off.on=false;check(nr::lemmy_fast::plan(off,n,&r,true).real_passes()==n,"Fast off restores saved real stack");}
 using namespace DlssNr::LemmylevniControls;
 auto v=ReadOptions("[Network]\nFast Passes=1\nFast Method=neural detail\n");
 check(v.fast.method==4&&v.fast.detail_strength==.25f&&v.fast.passes==2,"parse method/default strength/saved preference");
 for(auto invalid:{"nan","inf","garbage","8junk"})check(ReadOptions(std::string("[Network]\nFast Method=4\nFast Saved Strength=")+invalid+"\n").fast.passes==2,"invalid saved key uses safe default");
 v.fast.passes=7;v.fast.detail_strength=.6f;auto updates=Updates(v,nullptr);check(updates.has_value(),"Method4 updates allowed");
 std::string text=lemmy::document::Update("[Network]\nFast Strength=5\n",*updates);auto reread=ReadOptions(text);check(reread.fast.passes==7&&reread.fast.detail_strength==.6f,"cold read retains independent strengths");
 auto old=legacy_lemmy::Parse(lemmy::document::Lines(text));check(old.fast.method==0&&old.fast.passes==1&&!nr::fast::active(old.fast),"actual old parser sees neutral extrapolation");
 for(auto method:{0u,3u}){auto next=reread;next.fast.method=method;auto changes=Updates(next,&reread);auto back=ReadOptions(lemmy::document::Update(text,*changes));check(back.fast.method==method&&back.fast.passes==7,"Method4 to legacy restores ordinary strength");}
 DlssNr::Appearance::Document profile;profile.name="single";for(auto pair:*updates)profile.network.insert(pair);auto serialized=DlssNr::Appearance::Serialize(profile);DlssNr::Appearance::Document restored;std::string error;check(!serialized.empty()&&DlssNr::Appearance::Parse(serialized,restored,error)&&restored==profile,"profile export/import preserves new keys");
 DlssNr::Appearance::Document partial;partial.name="legacy";partial.network["Fast Method"]="extrapolation";
 auto merged=DlssNr::Appearance::Merge(profile,partial);check(merged.network["Fast Strength"]=="7.000","partial legacy profile restores saved strength instead of neutral wire value");
 auto key=nr::lemmy_fast::settings_key(s);s.detail_strength=.61f;check(key!=nr::lemmy_fast::settings_key(s),"Method4 strength participates in identity");
 for(auto method:{0u,3u}){s.method=method;key=nr::lemmy_fast::settings_key(s);s.detail_strength+=.1f;check(key==nr::lemmy_fast::settings_key(s),"legacy hash ignores new strength");}
 DlssNr::MochizukiModel::Telemetry telemetry;DlssNr::MochizukiModel::FrameSettings settings{};MochizukiNrInfo info{};settings.fastKey=nr::lemmy_fast::settings_key(s);telemetry.PrepareSettings(settings);telemetry.CopyTo(info);auto generation=info.model_settings_generation;s.method=4;settings.fastKey=nr::lemmy_fast::settings_key(s);telemetry.PrepareSettings(settings);telemetry.CopyTo(info);check(info.model_settings_generation>generation,"INI method changes timing settings cohort");generation=info.model_settings_generation;s.detail_strength=.13f;settings.fastKey=nr::lemmy_fast::settings_key(s);telemetry.PrepareSettings(settings);telemetry.CopyTo(info);check(info.model_settings_generation>generation,"INI detail strength changes timing settings cohort");
 DlssNr::MochizukiFast::Telemetry observed;s.method=4;s.detail_strength=.25f;
 for(bool available:{false,true})for(bool recorded:{false,true})for(bool submitted:{false,true}){
 auto attempt=observed.Begin(100,1);observed.Request(attempt,s);auto plan=nr::lemmy_fast::plan(s,8,&r,available);observed.Prepared(attempt,plan,101);observed.CopyTo(info);check(info.fast_real_passes==0,"preparation cannot claim applied output");plan.note_recorded(recorded);observed.Submitted(attempt,plan,1,102,submitted);observed.CopyTo(info);check(info.fast_real_passes==(submitted?1u:0u),"observed output pass requires actual submit; no saved stack");check((info.fast_state==MOCHIZUKI_NR_FAST_SUBMITTED)==(available&&recorded&&submitted),"method enhancement status requires admission recording submit");}
 check(offsetof(MochizukiNrControls,settings_semantics)==524&&sizeof(MochizukiNrControls)==MOCHIZUKI_NR_CONTROLS_010_BYTES&&offsetof(MochizukiNrInfo,completion_flags)==728&&offsetof(MochizukiNrInfo,interleaved_state)==840&&sizeof(MochizukiNrInfo)==856,"historical control/timing prefix unchanged and completion ABI appended");
 return fails?1:0;}
