"""Repeat passive, edited, temporary and reset saves through 2.1.23's real INI table and ABI."""
from pathlib import Path
import hashlib
import os
import subprocess
import sys
import tempfile
ROOT=Path.cwd()
sys.path.insert(0,str(ROOT/'tests/lemmylevni2'))
from profile218 import src, opti, backend

body=r"""
#include <array>
#include <locale>
#include <clocale>
using Keys = std::array<std::string,3>;
const Keys keys={"MochizukiRenoFastStrength","MochizukiRenoSadeStrength","MochizukiRenoExtrapolationStrength"};
Keys readback() {
    Keys values;
    for(size_t i=0;i<3;i++) values[i]=ini.GetValue("DlssNr",keys[i].c_str(),"");
    return values;
}
void check(bool ok,const char* text) {
    if (!ok) {std::cerr<<"FAIL "<<text<<"\n";std::exit(1);}
}
void save(Config& c) {
    c.Save();
    check(ini.SaveFile("test.ini")>=0,"disk save");
    ini.Reset();
    check(ini.LoadFile("test.ini")>=0,"disk reload");
    check(std::string(ini.GetValue("XeFG","InterpolationCount",""))=="3","other section");
}
void active(Config& cfg,bool extrap,float expected) {
    cfg.MochizukiRenoPassesMode=1u;
    cfg.MochizukiRenoFastUseExtrapolation=extrap;
    cfg.RestorePassStrength();
    check(PassMode217(&cfg) == (extrap ? 2 : 1), "method picker");
    MochizukiNrControls abi{};
    Fill(cfg,abi);
    check(abi.reno_fast_strength==expected,"strength");
    check(extrap ? abi.reno_fast_passes_0==expected : abi.reno_fast_sade==3u,"method");
}
int main() {
    int cases=0, passive=0, edits=0;
    for (auto locale : {"C","tr_TR.utf8","en_US.utf8"}) {
        std::locale::global(std::locale(locale));
        for (bool fast : {false,true}) for (bool extrap : {false,true})
        for (auto shared : {"","auto","1,250000","2.00","2.600000"})
        for (auto first : {"","1.25","auto"}) for(auto second : {"","2,60","auto"}) {
            ini.Reset();
            check(ini.LoadData("[XeFG]\nInterpolationCount=3\n[DlssNr]\n")>=0,"initial load");
            ini.SetValue("DlssNr","MochizukiRenoPassesMode",fast?"1":"0");
            ini.SetValue("DlssNr","MochizukiRenoFastUseExtrapolation",extrap?"true":"false");
            const Keys old={shared,first,second};
            for(size_t i=0;i<3;i++) if(!old[i].empty()) ini.SetValue("DlssNr",keys[i].c_str(),old[i].c_str());
            Config cfg;
            cfg.Load();
            for (int repeat=0;repeat<3;repeat++) {
                if (repeat==1) cfg.MochizukiRenoFastStrength.set_volatile_value(1.75f);
                save(cfg);
                check(old==readback(),"passive or volatile changed a key");
                ++passive;
            }
            Config edited;
            edited.Load();
            edited.MochizukiRenoPassesMode=1u;
            edited.MochizukiRenoFastUseExtrapolation=false;
            edited.RestorePassStrength();
            edited.EditPassStrength(1.75f);
            save(edited);
            edited.MochizukiRenoFastUseExtrapolation=true;
            edited.RestorePassStrength();
            edited.EditPassStrength(2.75f);
            save(edited);
            for (bool select : {false,true,false,true}) {
                active(edited,select,select?2.75f:1.75f);
                save(edited);
                Config reopened;
                reopened.Load();
                active(reopened,select,select?2.75f:1.75f);
                ++edits;
            }
            edited.MochizukiRenoSadeStrength.reset();
            edited.MochizukiRenoExtrapolationStrength.reset();
            save(edited);
            auto values=readback();
            check(values[1].empty() && values[2].empty(),"shared reset stale independent key");
            Config restored;
            restored.Load();
            active(restored,true,2.75f);
            active(restored,false,2.75f);
            ++cases;
        }
    }
    std::cout<<"PASS cases="<<cases<<" passive_or_volatile="<<passive<<" edited="<<edits
             <<" reset="<<cases<<" locales=3\n";
}
"""
with tempfile.TemporaryDirectory() as tmp:
    work=Path(tmp)
    source=work/'save.cpp'
    source.write_text('#define NOMINMAX\n#include <ranges>\n'+src+body,encoding='utf8')
    binary=work/'save'
    command=[os.environ.get('CXX','clang++'),'-std=c++23','-ffast-math','-O2','-DNDEBUG','-Wall','-Wextra','-Werror']
    if 'clang' in command[0]:
        command.extend(['-fms-extensions','-fno-finite-math-only'])
    print(' '.join(command),flush=True)
    subprocess.run([*command,'-isystem',ROOT/'external/simpleini','-I',opti,'-I',backend,source,'-o',binary],cwd=work,check=True)
    for p in [Path(__file__),source,binary]: print(p.name,hashlib.sha256(p.read_bytes()).hexdigest(),flush=True)
    sys.exit(subprocess.run([binary],cwd=work).returncode)
