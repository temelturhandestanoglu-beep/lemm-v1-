"""Run the production SettingsFromConfig mapping before and after dropping unused transfers."""
from pathlib import Path
import re, subprocess, tempfile
root=Path(__file__).resolve().parents[2]
ref='d0cff7863364c86dece00a3cd44921d6da5492aa'
def read(name, old):
    fn='OptiScaler/dlssnr/amd/'+name
    return subprocess.check_output(['git','show',ref+':'+fn],cwd=root).decode() if old else (root/fn).read_text()
for old in (True,False):
    impl=read('AmdBridge.cpp',old)
    header=read('AmdPreSr.h',old)
    fields=header[header.index('struct LookSettings'):header.index('inline DXGI_FORMAT DepthReadFormat')]
    method=impl[impl.index('AmdPreSr::Settings SettingsFromConfig('):impl.index('bool HasFiles()')]
    names=re.findall(r'cfg\.(\w+)\.value_or_default\(\)',method)
    cpp='''
#include <cassert>
#include <cstdio>
using UINT=unsigned;
struct Option { unsigned value_or_default() const { ++reads; return 3; } static inline int reads=0; };
namespace AmdPreSr {
''' + fields + '}\nstruct Config { Option '+','.join(names)+'; };\n' + method + '''
int main(){
    Config c;
    auto s=SettingsFromConfig(c,.75f);
    assert(s.modelScale==.75f && s.passes==3 && !s.firstPass && !s.spinDraw);
    std::printf("Settings: %d reads, %zu bytes\\n",Option::reads,sizeof(s));
    return Option::reads;
}
'''
    with tempfile.TemporaryDirectory() as tmp:
        exe=Path(tmp)/'mapping'
        subprocess.run(['g++','-std=c++20','-Wall','-Werror','-x','c++','-','-o',exe],input=cpp,text=True,check=True)
        rc=subprocess.run([exe]).returncode
        assert rc == (37 if old else 1), (old,rc)
print("PASS legacy transfer cleanup; scale, passes, first pass and graphics preferences preserved")
