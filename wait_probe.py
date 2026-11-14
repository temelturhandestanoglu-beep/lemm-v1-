"""Windows QPC trace of real fallback waits when the overlay takes ownership."""
import pathlib, subprocess, sys
root=pathlib.Path(sys.argv[1])
old,new=sys.argv[2:4]
for ref in (old,new):
    header=subprocess.check_output(['git','show',ref+':OptiScaler/proxies/XeFGPacing.h'],cwd=root).decode()
    def block(sig):
        start=header.index(sig)
        return header[start:header.index('\n}',start)+2]
    test=r"""
#include <Windows.h>
#include <intrin.h>
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <thread>
#include <vector>
LARGE_INTEGER g_freq;
std::atomic<int64_t> g_bypassUntil{0};
int64_t QpcFromNs(int64_t ns){return (ns*g_freq.QuadPart)/1000000000LL;}
int64_t ticks(){LARGE_INTEGER n;QueryPerformanceCounter(&n);return n.QuadPart;}
"""
    test+=block('inline void BypassFor(')+'\n'+block('inline void WaitUntil(')
    test+=r"""
int main(){
    QueryPerformanceFrequency(&g_freq);
    int failures=0;
    for(bool handoff:{false,true})for(int fps:{15,20,30,60})for(int m:{3,6}){
        std::vector<double> excess;
        int lateSignals=0;
        for(int i=0;i<32;i++){
            std::atomic<int64_t> target{0}, signal{0}, done{0};
            std::thread worker([&]{
                auto t=ticks()+g_freq.QuadPart/fps/m;
                target.store(t);
                WaitUntil(t);
                done.store(ticks());
            });
            while(!target.load())SwitchToThread();
            const auto t=target.load(), notifyAt=t-g_freq.QuadPart/fps/m+g_freq.QuadPart/2000;
            if(handoff){
                while(ticks()<notifyAt)YieldProcessor();
                signal.store(ticks());BypassFor(.25);
            }
            worker.join();g_bypassUntil=0;
            if(handoff && (signal.load()>=t || done.load()<signal.load())){++lateSignals;continue;}
            double ms=1000.*(done.load()-(handoff?signal.load():t))/g_freq.QuadPart;
            if(!handoff && ms<0)++failures;
            excess.push_back(ms);
        }
        if(excess.size()<20){++failures;continue;}
        std::sort(excess.begin(),excess.end());
        printf("TRACE %d %d %d %zu %d %.4f %.4f\n",int(handoff),fps,m,excess.size(),lateSignals,excess[excess.size()/2],excess[(excess.size()*95+99)/100-1]);
    }
    return failures!=0;
}
"""
    pathlib.Path('wait_probe.cpp').write_text(test)
    subprocess.run(['cl','/EHsc','/nologo','/O2','/std:c++20','wait_probe.cpp','/Fe:wait_probe.exe'],check=True)
    result=subprocess.check_output(['.\\wait_probe.exe'],text=True)
    print(ref,result,sep='\n',flush=True)
