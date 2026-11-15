"""Replay ownership handoff during an already running XeFG fallback wait."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
header = (root/'OptiScaler/proxies/XeFGPacing.h').read_text()
start = header.index('inline void WaitUntil(')
wait = header[start:header.index('\n}', start)+2]
driver = r"""
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
struct LARGE_INTEGER {int64_t QuadPart;};
std::atomic<int64_t> g_bypassUntil{0};
int64_t ticks, handoff;
void QueryPerformanceCounter(LARGE_INTEGER* out){out->QuadPart=ticks;}
int64_t QpcFromNs(int64_t ns){return ns/100;}
void advance(){ticks+=100; if(handoff && ticks>=handoff)g_bypassUntil.store(10000000);}
void Sleep(int){advance();}
void YieldProcessor(){advance();}
"""
with tempfile.TemporaryDirectory() as temp:
    path=Path(temp)/'wait.cpp'
    path.write_text(driver+wait+r"""
int main(){
    int failures=0,n=0;
    int64_t worst=0;
    for(int fps:{15,20,30,60})for(int m:{3,4,5,6})for(int arrival:{0,100,1500,-1}){
        const int64_t target=10000000/fps/m;
        ticks=0;handoff=arrival>0?arrival:0;g_bypassUntil.store(arrival<0?10000000:0);
        WaitUntil(target);
        const int64_t expected=arrival<0?0:arrival?arrival:target;
        if(ticks<expected || ticks-expected>=100)++failures;
        if(arrival && ticks-expected>worst)worst=ticks-expected;
        ++n;
    }
    std::printf("waits=%d failures=%d max_extra_simulated_ms=%.3f\n",n,failures,worst/10000.);
    return failures!=0;
}
""")
    exe=path.with_suffix('')
    subprocess.run(['g++','-std=c++20','-O2',str(path),'-o',str(exe)],check=True)
    subprocess.run([str(exe)],check=True)
