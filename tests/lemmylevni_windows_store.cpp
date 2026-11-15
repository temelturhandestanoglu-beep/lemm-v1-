#include "LemmylevniSettingsWin.h"
#include <cassert>
#include <iostream>
void reset(){assert(fake::handles==0&&fake::locked==0);fake::files={{"settings.ini","[Other]\nx=keep\n[Network]\nModel=CC_SMALL_FP8\n"}};fake::badRead=fake::badFlush=fake::badPublish=fake::timeout=fake::abandoned=false;fake::publishCalls=fake::failPublishCall=0;fake::destructiveReplace=false;fake::bytesBeforeFailure=-1;fake::maxChunk=3;}
int main(){
 const std::vector<std::pair<std::string,std::string>> changes={{"Model","CC_SILVER_AARDWOLD"},{"Fast Passes","1"}};
 reset();auto original=fake::files["settings.ini"];assert(lemmy::store::Save("settings.ini",changes));assert(lemmy::Parse(lemmy::document::Lines(fake::files["settings.ini"])).model==lemmy::kOld);assert(fake::files.size()==1&&fake::handles==0&&fake::locked==0);
 for(int point=0;point<5;++point){reset();fake::badRead=point==0;fake::bytesBeforeFailure=point==1?8:-1;fake::badFlush=point==2;fake::badPublish=point==3;fake::timeout=point==4;
  assert(!lemmy::store::Save("settings.ini",changes));assert(fake::files["settings.ini"]==original&&fake::files.size()==1&&fake::handles==0&&fake::locked==0);
 }
 reset();fake::destructiveReplace=true;assert(lemmy::store::Save("settings.ini",changes));assert(fake::files.contains("settings.ini"));
 reset();fake::files.clear();assert(lemmy::store::Save("settings.ini",changes));assert(fake::files.size()==1);
 reset();fake::abandoned=true;assert(lemmy::store::Save("settings.ini",changes));assert(fake::handles==0&&fake::locked==0);
 std::cout<<"Production Windows wrapper: short-write loops, read/write/flush/publish/lock failures, cleanup, missing file and abandoned mutex passed against API fixture\n";
}
