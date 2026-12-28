"""Real SimpleIni -> legacy options -> Silver controls. Do not silently migrate numeric -1."""
from profile218 import src, opti, backend, root
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
code = r'''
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
    std::cout<<"PASS "<<checks<<" skin controls, automatic vs zero, legacy, mask, overrides, SimpleIni reloads"<<std::endl;
}
'''
with TemporaryDirectory() as tmp:
    exe=Path(tmp)/'skin'
    subprocess.run(['g++','-std=c++20','-O0','-isystem',root/'external/simpleini','-I',opti,'-I',backend,
                    '-x','c++','-','-o',exe],input=src+code,text=True,check=True)
    subprocess.run([exe],check=True)
