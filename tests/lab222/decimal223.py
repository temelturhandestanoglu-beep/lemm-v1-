"""Compare the exact legacy six-place C serialization and startup parser with all installed locales."""
from pathlib import Path
import hashlib
import os
import subprocess
import sys
import tempfile

base=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(base/'tests/lemmylevni2'))
from case218 import function

source=(base/'OptiScaler/Config.cpp').read_text()
body=r"""
#include <algorithm>
#include <bit>
#include <clocale>
#include <cstdio>
#include <locale>
#include <optional>
#include <random>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
#include "PassStrengthIni.h"
"""
body+=function(source,'static inline bool isFloat(')
body+=function(source,'std::string GetFloatValue(std::optional<float>')
body+=r"""
void check(bool ok) {
    if (!ok) throw std::runtime_error("decimal codec mismatch");
}
int main(int argc, char **argv) {
    check(argc>1 && std::setlocale(LC_ALL,"C"));
    std::locale::global(std::locale::classic());
    std::mt19937 gen(733211);
    std::vector<float> sample = {0.f,-0.f, 119.5f, 59.94f, .9f, 1.5f, .25f, .625f, .875f, .85f, .75f,
                                 .70f, .1f, -.125f, 1.e-8f, 3.40282346e38f, -3.40282346e38f};
    while (sample.size()<65536) {
        uint32_t bits = gen();
        if ((bits & 0x7f800000u) != 0x7f800000u) sample.push_back(std::bit_cast<float>(bits));
    }
    std::vector<std::string> canonical;
    for (float x:sample) {
        const std::string legacy=std::to_string(x);
        if (legacy!=GetFloatValue(x)) throw std::runtime_error("changed classic output "+legacy);
        canonical.push_back(legacy);
    }
    std::printf("PASS fixed C spelling %zu values seed 733211\n",sample.size());
    size_t pairs=0;
    for (int lang=1;lang<argc;++lang) {
        std::locale::global(std::locale(argv[lang]));
        check(std::setlocale(LC_NUMERIC,argv[argc-lang])!=nullptr);
        check(GetFloatValue(std::nullopt)=="auto");
        for (unsigned i=0;i<sample.size();i+=i<17 ? 1 : 47) {
            check(canonical[i]==GetFloatValue(sample[i]));
            std::string comma=canonical[i];
            std::replace(comma.begin(),comma.end(),'.',',');
            std::istringstream parser(canonical[i]);
            parser.imbue(std::locale::classic());
            float original,a,b;
            check((parser>>original) && parser.eof());
            check(isFloat(canonical[i],a) && isFloat(comma,b));
            check(std::bit_cast<uint32_t>(a)==std::bit_cast<uint32_t>(original));
            check(std::bit_cast<uint32_t>(b)==std::bit_cast<uint32_t>(original));
            ++pairs;
        }
        for (const char* bad: {"","auto","1,000.5","1.00.0","0,1,1","nan","-Inf","3.4x","-+2","--1","1e99"}) {
            float v=0;
            check(!isFloat(bad,v));
        }
    }
    std::printf("PASS mixed locale pairs %d, values %zu, bad inputs %d\n",argc-1,pairs,(argc-1)*11);
}
"""
locales=sorted(subprocess.check_output(['locale','-a'],text=True).splitlines())
if not set(['C','tr_TR.utf8','en_US.utf8'])<=set(locales):
    raise RuntimeError('C, en_US and tr_TR locales required')
with tempfile.TemporaryDirectory() as scratch:
    tmp=Path(scratch)
    src=tmp/'decimal.cpp'
    src.write_text(body)
    exe=tmp/'check'
    cxx=os.environ.get('CXX','g++')
    subprocess.run([cxx,'-std=c++20','-O2','-I',base/'OptiScaler','-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all','-no-pie',src,'-o',exe],check=True)
    print(subprocess.check_output([cxx,'--version'],text=True).splitlines()[0])
    for p in [Path(__file__),base/'OptiScaler/Config.cpp',base/'OptiScaler/PassStrengthIni.h',src,exe]:
        print(p.name,hashlib.sha256(p.read_bytes()).hexdigest(),flush=True)
    subprocess.run([exe,*locales],check=True)
