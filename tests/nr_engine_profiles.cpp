#include "../OptiScaler/dlssnr/backend/NrEngineProfiles.h"
#include <SimpleIni.h>
#include <cassert>
#include <iostream>
#include <optional>
#include <string>
using namespace DlssNr::Backend;
namespace P = DlssNr::Backend::Profiles;
static unsigned checks=0;
void check(bool value) { ++checks; assert(value); }
std::optional<bool> boolean(CSimpleIniA& ini,const char* key) {
 const auto value=ini.GetValue("DlssNr",key,nullptr); if(!value)return std::nullopt;
 if(std::string(value)=="true")return true; if(std::string(value)=="false")return false; return std::nullopt;
}
auto reader(CSimpleIniA& ini){return [&](const char* key){return boolean(ini,key);};}
auto writer(CSimpleIniA& ini){return [&](const char* key,bool value){ini.SetValue("DlssNr",key,value?"true":"false");};}
struct ConfigFixture { std::string NrBackend="mochizuki"; int MochizukiRenoPasses=4; };
int main(){
 check(P::SchemaVersion(nullptr)==0&&P::SchemaVersion("0")==0&&P::SchemaVersion("1")==1);
 for(const auto* version:{"2","auto","bad","","1.0","-1"})check(P::SchemaVersion(version)==-1);
 for(const auto* retired:{"daniel","daniel09","NeuralHub","lmxxf","none","off","unknown"})check(ParseKind(retired)==Kind::Off);
 for(const auto* value:{"","auto","mochizuki","MOCHIZUKI"})check(ParseKind(value)==Kind::Mochizuki);
 CSimpleIniA ini; ini.LoadData("[DlssNr]\nMochiEnabled=true\nMochiApplyAfterRR=false\nMochiPresentWithoutUpscaler=true\nMochizukiRenoPasses=4\n[Other]\nKeep=unchanged\n");
 P::State mochi; auto current=mochi.Load(Kind::Mochizuki,{true,true,false},1,reader(ini));
 check(current==std::optional(P::Shared{true,false,true}));
 check(mochi.Running()==Kind::Mochizuki&&mochi.CanSelect());
 ConfigFixture config;
 check(!P::Queue(config,Kind::Mochizuki,false,mochi));
 check(P::Queue(config,Kind::Mochizuki,true,mochi));
 check(config.NrBackend=="mochizuki"&&config.MochizukiRenoPasses==4);
 check(!P::Queue(config,Kind::Off,true,mochi));
 mochi.Save({false,false,true},writer(ini));
 check(boolean(ini,"MochiEnabled")==false);
 check(std::string(ini.GetValue("Other","Keep"))=="unchanged");
 std::string disk; check(ini.Save(disk)>=0); CSimpleIniA reopened; check(reopened.LoadData(disk)>=0);
 P::State reloaded;check(reloaded.Load(Kind::Mochizuki,{true,true,false},1,reader(reopened))==std::optional(P::Shared{false,false,true}));
 check(!reloaded.Load(Kind::Off,{false,false,false},1,reader(reopened)));
 check(reloaded.Running()==Kind::Mochizuki);
 CSimpleIniA old; P::State legacy; const P::Shared kept{false,true,true};
 check(legacy.Load(Kind::Mochizuki,kept,0,reader(old))==std::optional(kept));
 legacy.Save(kept,writer(old));
 check(boolean(old,"MochiEnabled")==false&&boolean(old,"MochiApplyAfterRR")==true);
 CSimpleIniA partial;partial.LoadData("[DlssNr]\nMochiEnabled=maybe\nMochiApplyAfterRR=false\n");P::State incomplete;
 check(incomplete.Load(Kind::Mochizuki,kept,1,reader(partial))==std::optional(kept));
 P::State future;check(!future.Load(Kind::Mochizuki,kept,2,reader(old)));check(!future.CanSelect());
 check(!P::Queue(config,Kind::Mochizuki,true,future));
 P::State historical;check(!historical.Load(Kind::Off,kept,0,reader(old)));check(!historical.CanSelect());
 check(!P::Queue(config,Kind::Mochizuki,true,historical));
 std::cout<<"production profile checks="<<checks<<"; retired-engine refusal, restart, save, legacy, future-schema PASS\n";
}
