"""Replay the real NoteFrame, PaceFrame and ScheduleFrame with a deterministic QPC."""
from pathlib import Path
import argparse
import subprocess
import tempfile
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
a=p.parse_args()
src=(a.repo/'OptiScaler/proxies/XeFGPacing.h').read_text()
def fn(key):
    start=src.index(key); brace=src.index('{',start);depth=0
    for i in range(brace,len(src)):
        depth+=(src[i]=='{')-(src[i]=='}')
        if depth==0:return src[start:i+1]
    raise ValueError(key)
h=r'''
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
template<class T>struct Option {T value;T value_or_default()const{return value;}};
struct Config{Option<std::string> LemmylevniXeFgPacing{"auto"};static Config* Instance(){static Config c;return &c;}};
#include <vector>
struct LARGE_INTEGER {int64_t QuadPart;};int64_t clockTicks=1000000, scheduledWait;
void QueryPerformanceCounter(LARGE_INTEGER* n){n->QuadPart=clockTicks;}
constexpr int64_t Headroom=90;constexpr int32_t SampleCount=15;
int64_t NsFromQpc(int64_t x){return x;} int64_t QpcFromNs(int64_t x){return x;}
void WaitUntil(int64_t t){clockTicks=std::max(clockTicks,t);}
void RecordGap(int64_t){}
std::atomic<int64_t> g_bypassUntil{0};
#define LOG_INFO(...) ((void)0)
'''
globals_=src[src.index('inline LARGE_INTEGER g_freq'):src.index('// bool sched(')]
globals_+=src[src.index('using SchedFn ='):src.index('// What the provider was handed')]
globals_+=src[src.index('constexpr int32_t SchedLogLimit'):src.index('// void* timestamp(')]
funcs=src[src.index('// Median of the recent real frame periods'):src.index('inline void NoteFedFrameTime')]
driver=r'''
int main(int argc,char**argv){
 int mode=std::atoi(argv[1]),fps=std::atoi(argv[2]),mult=std::atoi(argv[3]);
 const int64_t base=std::llround(1.e9/fps);g_freq.QuadPart=1000000000;
 alignas(16) uint8_t ctx[1024]{}, burst[64]{};uint64_t count=mult-1;
 std::memcpy(burst+8,&count,sizeof(count));
 g_schedNative=[](void*,void*,uint8_t,void*,uint32_t){clockTicks+=scheduledWait;return true;};
 g_ringSnapshot=[](void*,void*)->void*{return nullptr;};
 std::vector<int64_t> history;double peak=0;int checked=0;
 for(int frame=0;frame<100;frame++){
   for(uint64_t index=1;index<=count;index++){
     if(mode==2 || (mode==3 && frame%2==0))PaceFrame(index,count);
     else if(index<count){scheduledWait=(mode!=0 && frame%3==2 && index==1)?16000000:0;ScheduleFrame(ctx,burst,index);}
     if(index==1 && !history.empty()){
       auto ref=history;std::sort(ref.begin(),ref.end());auto delta=std::abs(RenderTimeMs()-ref[ref.size()/2]/1.e6);
       peak=std::max(peak,delta);++checked;
     }
   }
   int64_t work=base;if(mode==4){if(frame>=25&&frame<60)work=base*2;if(frame==62)work=base*5;}
   clockTicks+=work;history.push_back(work);if(history.size()>15)history.erase(history.begin());
 }
 std::printf("%d %d %d %d %.7f\n",mode,fps,mult,checked,peak);
 return 0;
}
'''
with tempfile.TemporaryDirectory() as d:
    file=Path(d)/'timing.cpp';exe=file.with_suffix('')
    file.write_text(h+globals_+'constexpr int RingOffset=4,BurstGateOffset=0;uint8_t* g_ring=nullptr;\n'+funcs+fn('inline void PaceFrame(')+fn('inline void ScheduleFrame(')+driver)
    subprocess.run(['g++','-std=c++20','-O2','-Wall','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',str(file),'-o',str(exe)],check=True)
    rows=[subprocess.check_output([str(exe),str(mode),str(fps),str(mult)],text=True).split()
          for mode in range(5) for fps in (10,15,20,24,30,40,60) for mult in (3,4,5,6)]
for mode,name in enumerate(('constant','intermittent','wall','mixed','step-and-hitch')):
    group=[float(r[4]) for r in rows if int(r[0])==mode]
    print(f'{name}: {len(group)} cases; peak estimation error {max(group):.6f} ms')
print(f'{len(rows)} scenarios, {sum(int(r[3]) for r in rows)} interval checks')
raise SystemExit(any(float(r[4])>0.00001 for r in rows))
