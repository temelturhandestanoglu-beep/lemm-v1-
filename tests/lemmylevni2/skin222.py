"""Real SimpleIni -> legacy options -> Silver controls. Do not silently migrate numeric -1."""
from profile218 import src, opti, backend, root, config, header, reader
import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
# Add the production INI handlers for the optional component and preprocessing.
keys = ("NrPersonPartition", "NrPersonModel", "NrFaceInputSize", "NrPersonStrength", "NrPersonDetailGain",
        "NrPersonDebugMask", "MochizukiPreprocessExposure", "MochizukiPreprocessBias")
fields, load, save = [], [], []
for key in keys:
    fields.append(re.search(r"CustomOptional<[^>]+> " + key + r" [^;]+;", header)[0])
    load.append(re.search(key + r"\.set_from_config\([^;]+;", config)[0])
    save.append(re.search(r'ini.SetValue\("DlssNr", "'+key+r'",[^;]+;', config)[0])
src = src.replace("struct Config {", reader("std::optional<int> Config::readInt")+"\nstruct Config {\n"+
                  "\n".join(fields)+"\nCustomOptional<bool> DlssNrEnabled{true};")
src = src.replace("void Load() {", "void Load() {\n"+"\n".join(load)).replace(
    "void Save() {", "void Save() {\n"+"\n".join(save))
code = r'''
#include "dlssnr/person/PersonSummary.h"
#include <cstring>
int main() {
    unsigned checks=0;
    for(const char* setting: {"","auto","-1","0","0.8","1","-2","3","nan","inf"})
    for(bool engine: {false,true}) for(bool mask: {false,true}) for(bool follow: {false,true}) {
        ini.Reset();
        for(auto base: {"SkinStructure","Pass2Skin","Pass3Skin","Pass4Skin"}) {
            std::string k=std::string("MochizukiReno")+base;
            if (*setting) assert(ini.SetValue("DlssNr",k.c_str(),setting)>=0);
            if (engine) assert(ini.SetValue("DlssNr",(k+"EngineAuto").c_str(),"true")>=0);
        }
        ini.SetValue("DlssNr","MochizukiRenoAutoMask",mask?"true":"false");
        for(int k=2;k<=4;++k)
            ini.SetValue("DlssNr",("MochizukiRenoPass"+std::to_string(k)+"FollowPass1").c_str(),follow?"true":"false");
        float expected=engine ? -1.f : (*setting=='-' || std::string(setting)=="0") ? 0.f :
                           std::string(setting)=="0.8" ? .8f : 1.f;
        for(int round=0;round<4;++round) {
            Config cfg;cfg.Load();MochizukiNrControls c{};Fill(cfg,c);
            assert(c.reno_auto_mask==mask && c.reno_pass_follow_0==follow);
            for(float actual:{c.reno_skin_structure,c.reno_pass_skin_structure_0,
                              c.reno_pass_skin_structure_1,c.reno_pass_skin_structure_2}) {
                if(actual!=expected) std::cerr<<"skin "<<setting<<" engine "<<engine<<" got "<<actual<<" expected "<<expected<<std::endl;
                assert(actual==expected);
                ++checks;
            }
            cfg.Save();std::string data; assert(ini.Save(data)>=0);ini.Reset();assert(ini.LoadData(data)>=0);
        }
    }
    using namespace DlssNr::Person;
    for (auto reason:{Availability::MissingWorker,Availability::MissingRuntime,Availability::MissingModel,
                      Availability::Empty,Availability::Failed,Availability::ReadError,Availability::Loading}) {
        ini.Reset();
        assert(ini.LoadData("[DlssNr]\nMochizukiRenoPassesMode=1\nMochizukiRenoFastStrength=2.00\n"
                            "MochizukiRenoSkinStructure=0.63\nMochizukiPreprocessBias=-0.25\nMochizukiPreprocessExposure=2\n"
                            "NrPersonStrength=0.80\nNrPersonDetailGain=0.72\nNrPersonModel=2\nNrPersonPartition=true\n")>=0);
        for(int i=0;i<3;++i){
            Config cfg;cfg.Load();
            MochizukiNrControls before{},after{};
            Fill(cfg,before);
            assert(Summary(cfg,{},true,100,[&](int model,int){ assert(model==2);return reason; })==reason);
            Fill(cfg,after);
            assert(!std::memcmp(&before,&after,sizeof(before)));
            assert(after.reno_passes_mode==1u && after.reno_fast_sade==3u && after.reno_fast_strength==2.f && after.reno_skin_structure==.63f);
            assert(cfg.MochizukiPreprocessBias.value_or_default()==-.25f && cfg.MochizukiPreprocessExposure.value_or_default()==2);
            assert(cfg.NrPersonStrength.value_or_default()==.8f && cfg.NrPersonDetailGain.value_or_default()==.72f);
            cfg.Save();
            std::string data;assert(ini.Save(data)>=0);ini.Reset();assert(ini.LoadData(data)>=0);
        }
    }
    std::cout<<"PASS unchanged Sade 2.00, skin, exposure and person controls through 21 failed-worker profile cycles\n";
    std::cout<<"PASS "<<checks<<" skin controls, automatic vs zero, legacy, mask, overrides, SimpleIni reloads"<<std::endl;
}
'''
with TemporaryDirectory() as tmp:
    exe=Path(tmp)/'skin'
    subprocess.run(['g++','-std=c++20','-O0','-isystem',root/'external/simpleini','-I',opti,'-I',backend,
                    '-x','c++','-','-o',exe],input=src+code,text=True,check=True)
    subprocess.run([exe],check=True)
