"""AYAR-01. Replay edits, resets and mode changes under alternating locales on Linux.

Reuse profile218's C++ Config, menu and ABI extraction. Only the isolated
fixture process changes locale. The game and user files are never accessed.
"""
import hashlib
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests/lemmylevni2'))
from profile218 import src, opti, backend

code = src + r'''
#include <random>
#include <array>
#include <locale>
#include <cassert>
void choose(Config& c,unsigned which) {
    c.MochizukiRenoPassesMode=unsigned(which!=0);
    c.MochizukiRenoFastUseExtrapolation=which==2;
    c.MochizukiRenoFastVariant=which>=3 ? which-2:0u;
    c.RestorePassStrength();
}
using State = std::array<float,5>;
State check_state(Config c) {
    MochizukiNrControls abi{};
    Fill(c,abi);
    // Preserve the current mode and ABI as well as both future choices.
    State result={float(PassMode217(&c)),abi.reno_fast_strength,0.f,0.f,float(bool(c.MochizukiRenoSadeStrength))};
    for(unsigned sel : {1u,2u}) {
        choose(c,sel);
        abi={};
        Fill(c,abi);
        assert(abi.reno_fast_sade==(sel==1 ? 3u:0u));
        if(sel==2) assert(abi.reno_fast_passes_0==abi.reno_fast_strength);
        assert(abi.reno_fast_strength>=1.f && abi.reno_fast_strength<=3.f);
        result[1+sel]=abi.reno_fast_strength;
    }
    return result;
}
int main() {
    const char* locales[]={"C","tr_TR.utf8","en_US.utf8","fr_FR.utf8"};
    const char* values[]={"","auto","1.125000","1,625000","2.0","2,375","3.0","1.1e+0","1,3456789","+2.9"};
    std::minstd_rand rnd(222013);
    unsigned calls=0, chosen=0, reset=0, edits[2]={};
    for(int series=0;series<360;++series) {
        std::locale::global(std::locale(locales[rnd()%4]));
        ini.Reset();
        assert(ini.LoadData("[DlssNr]\n")>=0);
        auto set=[](const char* k,const char* v){if(*v) assert(ini.SetValue("DlssNr",k,v)>=0);};
        set("MochizukiRenoPassesMode",rnd()%2?"1":"0");
        set("MochizukiRenoFastUseExtrapolation",rnd()%2?"true":"false");
        set("MochizukiRenoFastVariant",std::to_string(rnd()%5).c_str());
        for(const char* k:{"MochizukiRenoFastStrength","MochizukiRenoSadeStrength","MochizukiRenoExtrapolationStrength"})
            set(k,values[rnd()%10]);
        Config c;
        c.Load();
        for(int round=0;round<15;++round) {
            unsigned op=rnd()%10;
            if(round>0) {
                if(op<=6) {choose(c,op); ++chosen;}
                if(op==7) {
                    ++reset;
                    c.MochizukiRenoSadeStrength.reset();
                    c.MochizukiRenoExtrapolationStrength.reset();
                }
                if(op>=8) {
                    unsigned mode=op-7;
                    ++edits[mode-1];
                    choose(c,mode);
                    auto prev=check_state(c);
                    float power=1.f+float(rnd()%2000000)/1000000.f;
                    c.EditPassStrength(power);
                    auto now=check_state(c);
                    const unsigned other = mode==1 ? 3 : 2;
                    assert(now[1]==power && now[mode+1]==power && now[other]==prev[other]);
                }
            }
            auto before=check_state(c);
            c.Save();
            std::string data;
            assert(ini.Save(data)>=0);
            ini.Reset();
            std::locale::global(std::locale(locales[rnd()%4]));
            assert(ini.LoadData(data)>=0);
            Config again;
            again.Load();
            auto after=check_state(again);
            if(before!=after) {
                printf("FAIL series=%d round=%d op=%u\n",series,round,op);
                for(int i=0;i<5;i++) printf(" %d: %g -> %g\n",i,double(before[i]),double(after[i]));
                for(const char* k:{"MochizukiRenoFastStrength","MochizukiRenoSadeStrength","MochizukiRenoExtrapolationStrength"})
                    printf("%s=%s\n",k,ini.GetValue("DlssNr",k,"<absent>"));
                return 1;
            }
            c=again;
            ++calls;
        }
    }
    assert(360 + chosen + reset + edits[0] + edits[1] == calls && calls==5400);
    assert(chosen && reset && edits[0] && edits[1]);
    printf("PASS seed=222013 rounds=%u initial=360 choice=%u reset=%u sade=%u extrapolation=%u\n",
           calls,chosen,reset,edits[0],edits[1]);
}
'''


def main():
    cxx = os.environ.get('CXX', 'g++')
    flags = ['-std=c++23', '-O1', '-no-pie', '-fsanitize=address,undefined',
             '-fno-sanitize-recover=all', '-ffast-math']
    print(platform.system(), platform.machine(), platform.python_version(),
          subprocess.check_output([cxx, '--version'], text=True).splitlines()[0], *flags, flush=True)
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        source, exe = work/'probe.cpp', work/'locale'
        source.write_text(code, encoding='utf-8')
        subprocess.run([cxx, *flags, '-I', ROOT/'external/simpleini', '-I', opti, '-I', backend,
                        source.name, '-o', exe.name], cwd=work, check=True)
        for file in (Path(__file__), opti/'PassStrengthIni.h', opti/'Config.cpp', opti/'Config.h',
                     backend/'MochizukiRenoKeys.inc', ROOT/'external/simpleini/SimpleIni.h', source, exe):
            print(file.name, hashlib.sha256(file.read_bytes()).hexdigest(), flush=True)
        subprocess.run([exe], cwd=work, check=True, timeout=240)


if __name__ == '__main__':
    main()
