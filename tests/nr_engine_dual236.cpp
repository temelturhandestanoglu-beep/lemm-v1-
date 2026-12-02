#include "dlssnr/backend/NrEngineProfiles.h"
#include "dlssnr/backend/NrEngineSave.h"
#include <SimpleIni.h>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <string>

namespace B=DlssNr::Backend;
namespace P=B::Profiles;
static unsigned checks=0;
void Need(bool v,const char* why){++checks;if(!v)throw std::runtime_error(why);}
std::optional<bool> Read(CSimpleIniA& ini,const char* key){
    const char* value=ini.GetValue("DlssNr",key,nullptr);
    if(!value)return std::nullopt;
    const std::string text(value);
    if(text=="true")return true;
    if(text=="false")return false;
    return std::nullopt;
}
auto Reader(CSimpleIniA& ini){return [&](const char* key){return Read(ini,key);};}
auto Writer(CSimpleIniA& ini){return [&](const char* key,bool value){ini.SetValue("DlssNr",key,value?"true":"false");};}
struct Config {std::string NrBackend="mochizuki";int MochizukiRenoPasses=4;};
const char* Both="[DlssNr]\nH024ProfileVersion=1\nMochiEnabled=false\nMochiApplyAfterRR=true\nMochiPresentWithoutUpscaler=false\nDanielEnabled=true\nDanielApplyAfterRR=false\nDanielPresentWithoutUpscaler=true\n[Other]\nKeep=unchanged\n";
int main(int argc,char** argv){
 try{
    Need(argc==2,"case required");const std::string name=argv[1];
    const auto daniel=B::ParseKind("daniel");
    if(name=="names"){
        Need(daniel!=B::Kind::Off&&daniel!=B::Kind::Mochizuki,"Daniel is still rejected or aliases Mochizuki");
        for(const char* value:{"daniel","DaNiEl","neuralhub","NEURALHUB"})
            Need(B::ParseKind(value)==daniel,"supported alias did not select Daniel");
        for(const char* value:{"daniel09","none","off","unknown","daniel010"})
            Need(B::ParseKind(value)==B::Kind::Off,"retired/unknown backend was promoted");
        for(const char* value:{"","auto","mochizuki","MOCHIZUKI","lmxxf","LmXxF"})
            Need(B::ParseKind(value)==B::Kind::Mochizuki,"existing Mochizuki default changed");
        Need(static_cast<int>(B::Kind::Mochizuki)==0&&static_cast<int>(B::Kind::Off)==1,"existing enum identities changed");
    }else if(name=="pending"){
        CSimpleIniA ini;Need(ini.LoadData(Both)>=0,"fixture parse failed");P::State live;
        const auto current=live.Load(B::Kind::Mochizuki,{true,false,true},1,Reader(ini));
        Need(current==std::optional(P::Shared{false,true,false}),"Mochi profile changed");Config config;
        Need(P::Queue(config,daniel,true,live),"verified Daniel selection refused");
        Need(config.NrBackend=="daniel","pending backend was not canonical Daniel");
        Need(live.Running()==B::Kind::Mochizuki&&config.MochizukiRenoPasses==4,"pending request changed live engine or model settings");
        live.Save({true,true,false},Writer(ini));
        Need(Read(ini,"MochiEnabled")==true&&Read(ini,"MochiPresentWithoutUpscaler")==false,"live profile was not saved");
        Need(Read(ini,"DanielEnabled")==true&&Read(ini,"DanielApplyAfterRR")==false&&Read(ini,"DanielPresentWithoutUpscaler")==true,"pending profile was overwritten by live controls");
    }else if(name=="roundtrip"){
        CSimpleIniA ini;Need(ini.LoadData(Both)>=0,"fixture parse failed");P::State selected;
        const auto current=selected.Load(daniel,{false,true,false},1,Reader(ini));
        Need(current==std::optional(P::Shared{true,false,true}),"Daniel complete profile not restored");
        selected.Save({false,false,false},Writer(ini));std::string disk;Need(ini.Save(disk)>=0,"INI serialization failed");
        CSimpleIniA reopened;Need(reopened.LoadData(disk)>=0,"INI roundtrip failed");P::State restarted,other;
        Need(restarted.Load(daniel,{true,true,true},1,Reader(reopened))==std::optional(P::Shared{false,false,false}),"Daniel saved controls not restored");
        Need(other.Load(B::Kind::Mochizuki,{true,false,true},1,Reader(reopened))==std::optional(P::Shared{false,true,false}),"Mochi controls lost in Daniel save");
        Need(std::string(reopened.GetValue("Other","Keep"))=="unchanged","unrelated INI section changed");
    }else if(name=="legacy"){
        const P::Shared inherited{false,true,true};CSimpleIniA ini;
        Need(ini.LoadData("[DlssNr]\nMochiEnabled=true\nMochiApplyAfterRR=false\nMochiPresentWithoutUpscaler=false\nDanielEnabled=bad\nDanielApplyAfterRR=false\n")>=0,"fixture parse failed");
        P::State partial;Need(partial.Load(daniel,inherited,1,Reader(ini))==std::optional(inherited),"incomplete Daniel record did not inherit active generic controls");
        partial.Save(inherited,Writer(ini));
        Need(Read(ini,"MochiEnabled")==true&&Read(ini,"MochiApplyAfterRR")==false&&Read(ini,"MochiPresentWithoutUpscaler")==false,"legacy Daniel load changed stored Mochi record");
        CSimpleIniA empty;P::State old;Need(old.Load(daniel,inherited,0,Reader(empty))==std::optional(inherited),"legacy selected controls lost");
    }else if(name=="asset_gate"){
        CSimpleIniA ini;P::State live;live.Load(B::Kind::Mochizuki,{true,false,true},0,Reader(ini));Config config;
        Need(!P::Queue(config,daniel,false,live)&&config.NrBackend=="mochizuki","missing assets admitted or changed pending preference");
        Need(P::Queue(config,daniel,true,live)&&config.NrBackend=="daniel","verified alternative cannot be selected");
        Need(P::Queue(config,B::Kind::Off,false,live)&&config.NrBackend=="off","Off requires optional model assets or was not persisted");
    }else if(name=="future_schema"){
        for(int version:{-1,2,3}){CSimpleIniA ini;ini.LoadData(Both);P::State future;Config config;unsigned writes=0;
            Need(!future.Load(daniel,{true,false,true},version,Reader(ini)),"future schema loaded");
            Need(!future.CanSelect()&&!P::Queue(config,daniel,true,future),"future schema was rewritten");
            future.Save({false,false,false},[&](const char*,bool){++writes;});Need(writes==0,"future schema persisted");}
    }else if(name=="one_session"){
        CSimpleIniA ini;ini.LoadData(Both);P::State live;
        Need(live.Load(daniel,{false,true,false},1,Reader(ini)).has_value(),"Daniel session did not initialize");
        Need(!live.Load(B::Kind::Mochizuki,{true,true,true},1,Reader(ini)),"second Load changed session");
        Need(live.Running()==daniel,"live owner changed during selection");Config config;
        Need(P::Queue(config,B::Kind::Mochizuki,true,live)&&config.NrBackend=="mochizuki","return to Mochi cannot be queued");
        Need(live.Running()==daniel,"queued Mochi request changed Daniel owner");
    }else if(name=="failed_save"){
        struct Ops {bool staged=false,discarded=false,unlocked=false;std::string disk=Both;
            bool Lock(){return true;}void Unlock(){unlocked=true;}
            bool Read(std::string& previous,bool& missing){previous=disk;missing=false;return true;}
            bool Stage(const std::string&){staged=true;return true;}
            bool Publish(){return false;}void Discard(){discarded=true;}} ops;
        CSimpleIniA ini;ini.LoadData(Both);std::string before;ini.Save(before);P::State live;
        Need(live.Load(daniel,{false,false,false},1,Reader(ini)).has_value(),"Daniel profile did not initialize");
        {P::IniTransaction tx(ini);live.Save({false,true,false},Writer(ini));ini.SetValue("DlssNr","NrBackend","mochizuki");Need(!tx.Publish(ops),"failed file publication accepted");}
        std::string after;ini.Save(after);Need(after==before&&ops.disk==Both,"failed save contaminated next publication");
        Need(ops.staged&&ops.discarded&&ops.unlocked,"atomic save cleanup failed");
    }else throw std::runtime_error("unknown case");
    std::cout<<"PASS "<<name<<" checks="<<checks<<"\n";return 0;
 }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}
}
