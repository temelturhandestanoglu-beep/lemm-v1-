#include <iostream>
#include <cassert>
#include <string>
#include <vector>
#include <limits>
#if __has_include("LemmylevniSettingsCore.h")
#include "LemmylevniSettingsCore.h"
#include "LemmylevniSettingsStore.h"
#if __has_include("LemmylevniControlsSettings.h")
#include "LemmylevniControlsSettings.h"
#define HAVE_CONTROL_SETTINGS
#endif
struct Ops:lemmy::store::Ops{
 std::string original,staged;bool exists=true,locked=false,failLock=false,failRead=false,failStage=false,failPublish=false;int publications=0,discards=0;
 bool Lock()override{locked=!failLock;return locked;} void Unlock()override{locked=false;}
 bool Read(std::string& s,bool& missing)override{assert(locked);s=original;missing=!exists;return !failRead;}
 bool Stage(const std::string& s)override{assert(locked);staged=failStage?s.substr(0,s.size()/2):s;return !failStage;}
 bool Publish()override{assert(locked);if(failPublish)return false;original=staged;exists=true;staged.clear();++publications;return true;}
 void Discard()override{staged.clear();++discards;}
};
int main(){
#ifndef HAVE_CONTROL_SETTINGS
 std::cerr<<"FAIL: host settings mapping is missing\n";return 1;
#else
 using namespace DlssNr::LemmylevniControls;
 auto ui=ReadOptions("[Network]\nFastPasses=1 ; enabled\nFast Method=3\nFast Edit Strength=1\nReset Warm-up=6\n");assert(ui.warmup==6 && ui.fast.on && !nr::lemmy_fast::active(ui.fast));
 auto beforeUi=ui;ui.fast.halo_guard=1;auto delta=Updates(ui,&beforeUi);assert(delta && delta->size()==1 && delta->front().first=="Halo Guard");
 auto all=Updates(ui,nullptr);assert(all && all->size()==12);
 assert(std::find(all->begin(),all->end(),std::pair<std::string,std::string>{"Optimized","0"})!=all->end());
 {bool ip=false,pr=false;for(auto& kv:*all){ip|=kv.first=="Interleaved Passes"&&kv.second=="0";pr|=kv.first=="Interleaved Preset"&&kv.second=="1";}assert(ip&&pr);}
 {auto il=ReadOptions("[Network]\nInterleaved Passes=4\nInterleaved Preset=2\n");assert(il.interleaved==4&&il.interleavedPreset==2);
  auto off=ReadOptions("[Network]\nInterleaved Passes=1\n");assert(off.interleaved==0);}
 ui.fast.passes=std::numeric_limits<float>::quiet_NaN();assert(!Updates(ui,nullptr));
#endif
 auto p=lemmy::Parse({"[Network]"});assert(p.warmup==0);
 assert(p.model==lemmy::kOld && p.interleaved==0 && p.interleavedPreset==1);   // 1.5.1 defaults: old model, Interleaved off
 p=lemmy::Parse({"[Network]","Reset Warm-up = 6","Fast Passes = 1 ; yes","FastMethod = 3","Fast Edit Strength = 1"});assert(p.warmup==6&&p.fast.on&&p.fast.method==nr::lemmy_fast::kEditStrength&&!nr::lemmy_fast::active(p.fast));
 assert(lemmy::Parse({"[Network]","FastMatchPasses = rubbish"}).fast.match);
 Ops o;o.original="; keep\r\n[Other]\r\nKey=value\r\n[Network]\r\nFast Passes=0 ; keep comment\r\nFastPasses=0\r\n";const auto before=o.original;
 std::vector<std::pair<std::string,std::string>> edits={{"Fast Passes","1"},{"Reset Warm-up","0"}};
 assert(lemmy::store::Commit(o,edits));assert(!o.locked&&o.publications==1&&o.staged.empty());assert(o.original.find("[Other]\r\nKey=value\r\n")!=std::string::npos);assert(o.original.find("; keep comment")!=std::string::npos);assert(lemmy::Parse(lemmy::document::Lines(o.original)).fast.on);
 auto saved=o.original;assert(lemmy::store::Commit(o,edits));assert(o.publications==1&&o.original==saved);
 for(int stage=0;stage<4;++stage){Ops f;f.original=before;f.failLock=stage==0;f.failRead=stage==1;f.failStage=stage==2;f.failPublish=stage==3;assert(!lemmy::store::Commit(f,edits));assert(f.original==before&&f.publications==0&&!f.locked&&f.staged.empty());}
 Ops missing;missing.exists=false;missing.original="";assert(lemmy::store::Commit(missing,edits));assert(missing.exists&&lemmy::Parse(lemmy::document::Lines(missing.original)).fast.on);
 Ops invalid;invalid.original=std::string("[N\0etwork]",10);assert(!lemmy::store::Commit(invalid,edits));assert(invalid.publications==0);
 auto dup=lemmy::document::Update("[Network]\nFastPasses=0\nFastPasses=0\n[Other]\nx=2\n[Network]\nFast Passes=0\n",edits);assert(lemmy::Parse(lemmy::document::Lines(dup)).fast.on);
auto alias=lemmy::document::Update("[Network]\nReset Warm-up=0\nResetWarmup=6\n",{{"Reset Warm-up","0"}});assert(lemmy::Parse(lemmy::document::Lines(alias)).warmup==0);
 auto mixed=lemmy::document::Update("[Other]\r\nx=keep\n[Network]\nHalo Guard=0\r\n",{{"Halo Guard","1"}});assert(mixed.find("x=keep\n[Network]\n")!=std::string::npos);
auto one=lemmy::document::Update("[Network]\nModel=CC_SMALL_FP8\n[Other]\nx=keep\n",{{"Fast Passes","1"}});assert(one.find("[Network]",one.find("[Network]")+1)==std::string::npos);assert(lemmy::Parse(lemmy::document::Lines(one)).fast.on);
 auto bom=lemmy::Parse(lemmy::document::Lines("\xEF\xBB\xBF[Network]\nReset Warm-up=7\n"));assert(bom.warmup==7);
 Ops independent;independent.original="[Network]\nFast Passes=0\nModel=CC_SMALL_FP8\n";assert(lemmy::store::Commit(independent,{{"Halo Guard","1"}}));assert(!lemmy::Parse(lemmy::document::Lines(independent.original)).fast.on);
 std::cout<<"Shared defaults/parser and complete transaction tests passed\n";
}
#else
int main(){std::cerr<<"FAIL: shared settings transaction is missing\n";return 1;}
#endif
