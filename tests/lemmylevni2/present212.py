"""Allocation count on the actual status code; verify new embedded shaders against the released source."""
from pathlib import Path
import subprocess
import re
import json
import tempfile
import sys

root = Path(__file__).resolve().parents[2]
base = 'a2fa180418eae5878f8be6e240159ff23c08016c'
path = 'OptiScaler/dlssnr/amd/PresentExperimental.h'
before = ((Path(sys.argv[1]) / path).read_text() if len(sys.argv)>1 else
          subprocess.check_output(['git','show',base+':'+path], cwd=root).decode())
present = (root/path).read_text()
host = (root/'OptiScaler/dlssnr/backend/MochizukiBackend.cpp').read_text(encoding='utf-8-sig')
def method(name):
    i=host.index(name)
    return host[i:host.index('\n}',i)+2]
status=present[present.index('        if (!stopped)\n            status = std::string("NR without') if 'status = std::string("NR without upscaling (")' in present else present.index('        // Reuse the status string'):present.index('        return modified && !stopped;')]
code=r"""
#include <string>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <atomic>
#include <mutex>
#include <cassert>
#include <cstdint>
static unsigned allocations=0;
void* operator new(std::size_t bytes) {
    ++allocations;
    if(auto* p=std::malloc(bytes))return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept {std::free(p);}
void operator delete(void* p,std::size_t) noexcept {std::free(p);}
#define LOG_INFO(...) ((void)0)
struct MochizukiBackend {
    std::string status;
    mutable std::mutex statusMutex;
    void SetStatus(const char*);
    std::string Status() const;
    void AppendStatus(std::string&) const;
};
""" + method('void MochizukiBackend::SetStatus(') + '\n' + method('std::string MochizukiBackend::Status()') + '\n'
if 'MochizukiBackend::AppendStatus(' in host:
    code+=method('void MochizukiBackend::AppendStatus(')
code+=r"""
void set(std::string& status,MochizukiBackend* mochizuki,bool usedF5,bool flowValid,bool flowFailed,bool sceneCut,bool realDepth,bool neural,bool stopped){
""" + status + r"""
}
int main(){
    MochizukiBackend backend;
    std::string line;
    auto run=[&]{
        backend.SetStatus("mochizuki: Record ok (pending EnqueueNetwork)");
        backend.SetStatus("mochizuki: running");
        backend.SetStatus("mochizuki: running");
        set(line,&backend,true,true,false,true,true,true,false);
        assert(line=="NR without upscaling (F5 motion, real depth, scene reset, stabilized): mochizuki: running");
        set(line,nullptr,false,false,false,false,false,false,false);
        assert(line=="NR without upscaling (Optical Flow warming up, synthetic depth, stabilized): NR off, guides only");
        set(line,nullptr,false,false,true,false,false,true,false);
        assert(line=="NR without upscaling (synthetic guides; Optical Flow unavailable, synthetic depth, stabilized): NR runs on the game's other D3D12 device; restart the game for NR");
    };
    run();
    unsigned start=allocations;
    for(int i=0;i<100000;++i)run();
    auto count=allocations-start;
    std::printf("300000 status changes/displays: %u string allocations after warmup\n",count);
    return count?1:0;
}
"""
with tempfile.TemporaryDirectory() as td:
    exe=Path(td)/'status'
    subprocess.run(['g++','-std=c++20','-O2','-Werror','-Wno-mismatched-new-delete','-x','c++','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
definitions=(root/'OptiScaler/dlssnr/amd/PresentShaders212.h').read_text()
original=re.findall(r'(?:const char\* (?:vs|ps|shader)|static constexpr char (?:vs|ps)\[\])\s*=\s*(R"\(.*?\)"|(?:"[^"]*"\s*)+);',before,re.S)
assert len(original)==6, len(original)
for name, body in zip(['PresentCompose','PresentDensify','PresentVS','PresentPS','PresentVS','PresentDepth'],original):
    src=body[3:-2] if body.startswith('R"') else ''.join(json.loads(x) for x in re.findall('"[^"]*"',body))
    assert definitions.split(name+'[] =',1)[1].lstrip().startswith('R"('+src+')";'),name
    assert 'LemmyGuardDxbc::'+name in present
assert present.count('LemmyGuardDxbc::PresentVS')==4
print('All 6 Present stages unchanged, 5 distinct programs now embedded')
# The Vulkan generator must find exactly the same source as the embedded DXBC compiler.
vk=(root/'tools/gen_ffx_opticalflow.ps1').read_text(encoding='utf-8-sig')
guides=re.search(r"\$guides = Join-Path \$PSScriptRoot '([^']+)'",vk)[1]
source=(root/'tools'/guides.replace('\\','/')).read_text()
pattern=re.search(r"\$densify = \[regex\]::Match\(\$source, '([^']+)'\)",vk)[1]
assert re.findall(pattern,source)==[original[1][3:-2]], 'Vulkan generator missed or changed the densify program'
print('Vulkan generator uses the identical Optical Flow densify source')
