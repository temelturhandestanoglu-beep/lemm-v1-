"""Replay the verified 1.3.1.78 present thunk with a native-forwarding spy."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[1])
repo = parser.parse_args().repo
header = (repo / 'OptiScaler/proxies/XeFGPacing.h').read_text()

def body(signature):
    start = header.index(signature)
    return header[start:header.index('\n}', start) + 2]

stub = r"""
#include <cstdint>
#include <cstdio>
using PresentFn = int64_t (*)(void*, uint32_t, uint32_t, uint64_t, void*, void*, uint64_t);
constexpr unsigned DXGI_PRESENT_TEST=1, DXGI_PRESENT_DO_NOT_WAIT=8, DXGI_PRESENT_ALLOW_TEARING=512;
constexpr int PacedCallerRva=1, LastFrameCallerRva=2;
uint8_t module[4], *g_base=module, *caller;
bool g_enabled, bypass;
bool Bypassed(){return bypass;}
void* _ReturnAddress(){return caller;}
int paced, forwarded, failures;
bool sawLast;
void TryPace(void*, void*, void*, uint64_t, bool last){++paced;sawLast=last;}
unsigned expectedFlags, expectedSync;
PresentFn g_native=[](void* ctx, uint32_t sync, uint32_t flags, uint64_t id, void* frame, void* slot, uint64_t last)->int64_t{
    ++forwarded;
    if (ctx!=module || sync!=expectedSync || flags!=expectedFlags || id!=901 ||
        frame!=module+1 || slot!=module+2 || last!=83) ++failures;
    return -77;
};
"""
driver = r"""
#include <initializer_list>
int main(){
    int trials=0, badSpecial=0, badNormal=0;
    for (bool enabled: {false,true}) for (bool handoff: {false,true}) for (unsigned sync: {0u,1u})
    for (unsigned flags: {0u,DXGI_PRESENT_TEST,DXGI_PRESENT_DO_NOT_WAIT,DXGI_PRESENT_TEST|DXGI_PRESENT_DO_NOT_WAIT,
                          DXGI_PRESENT_ALLOW_TEARING,DXGI_PRESENT_ALLOW_TEARING|DXGI_PRESENT_DO_NOT_WAIT})
    for (int site: {PacedCallerRva,LastFrameCallerRva,3}){
        g_enabled=enabled;bypass=handoff;caller=module+site;expectedFlags=flags;expectedSync=sync;
        paced=forwarded=0;sawLast=false;
        const auto result=Detour(module,sync,flags,901,module+1,module+2,83);
        const bool special=(flags & (DXGI_PRESENT_TEST|DXGI_PRESENT_DO_NOT_WAIT))!=0;
        const bool expected=enabled && !bypass && !special && site!=3;
        if (result!=-77 || forwarded!=1 || paced!=expected || (paced && sawLast!=(site==LastFrameCallerRva))) {
            ++failures;
            if (special) ++badSpecial; else ++badNormal;
        }
        ++trials;
    }
    std::printf("present-thunk trials=%d unexpected_special_pacing=%d normal_control_failures=%d failures=%d\n",
                trials,badSpecial,badNormal,failures);
    return failures!=0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / 'thunk.cpp'
    path.write_text(stub + body('inline int64_t Detour(') + driver)
    binary = path.with_suffix('')
    subprocess.run([os.environ.get('CXX','c++'), '-std=c++20', '-Wall', '-Werror', '-O2',
                    str(path), '-o', str(binary)], check=True)
    raise SystemExit(subprocess.run([str(binary)]).returncode)
