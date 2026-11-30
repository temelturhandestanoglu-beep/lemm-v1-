"""Exercise resume through the production pacing callbacks with 10 MHz QPC."""
from pathlib import Path
import subprocess
import tempfile
root=Path(__file__).resolve().parents[1]
src=(root/'OptiScaler/proxies/XeFGPacing.h').read_text()
def function(sig):
    start=src.index(sig);brace=src.index('{',start);n=0
    for i in range(brace,len(src)):
        n+=(src[i]=='{')-(src[i]=='}')
        if n==0:return src[start:i+1]
h=r'''
#include <algorithm>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
template<class T>struct Option {T value;T value_or_default()const{return value;}};
struct Config{Option<std::string> LemmylevniXeFgPacing{"auto"};static Config* Instance(){static Config c;return &c;}};
struct LARGE_INTEGER{int64_t QuadPart;};int64_t clockTicks=100000;void QueryPerformanceCounter(LARGE_INTEGER* x){x->QuadPart=clockTicks;}
void WaitUntil(int64_t t){clockTicks=std::max(clockTicks,t);} void RecordGap(int64_t){}
constexpr int64_t Headroom=90;constexpr int32_t SampleCount=15;
std::atomic<int64_t> g_bypassUntil{0};
#define LOG_INFO(...) ((void)0)
'''
driver=r'''
int main(){
 g_freq.QuadPart=10000000;
 auto burst=[](int workMs){clockTicks+=workMs*10000LL;PaceFrame(1,3);};
 PaceFrame(1,3);burst(40);int failures=0;

 auto expect=[&](bool ok,const char* msg){if(!ok){++failures;std::printf("FAIL %s\n",msg);}};
 expect(RenderTimeMs()>0,"available after full pair");
 clockTicks+=1200LL*10000000;
 expect(RenderTimeMs()==0,"stale estimate on 20 minute pause");
 int64_t start=clockTicks;PaceFrame(1,3);
 expect(clockTicks==start,"first resumed burst does not add a wait");
 expect(RenderTimeMs()==0,"pause discarded on first resumed burst");
 burst(32);expect(RenderTimeMs()==32,"second resumed burst estimates current work");
 g_bypassUntil.store(clockTicks+2500000);
 clockTicks+=1000000;expect(RenderTimeMs()==0,"bypassed interval");
 clockTicks=g_bypassUntil.load()+1;
 expect(RenderTimeMs()==0,"old estimate after bypass expiry");
 start=clockTicks;PaceFrame(1,3);expect(clockTicks==start && RenderTimeMs()==0,"partial bypass span discarded");
 burst(50);expect(RenderTimeMs()==50,"new complete interval after bypass");

 std::printf("resume_failures=%d\n",failures);return failures!=0;
}
'''
s=src[src.index('inline LARGE_INTEGER g_freq'):src.index('// bool sched(')]
s+=src[src.index('inline int64_t g_burstBlockQpc'):src.index('// What the provider was handed')]
s+=function('inline bool Bypassed()')+function('inline int64_t NsFromQpc(')+function('inline int64_t QpcFromNs(')
s+=src[src.index('// Median of the recent real frame periods'):src.index('inline void NoteFedFrameTime')]
s+=function('inline void PaceFrame(')
with tempfile.TemporaryDirectory() as folder:
    f=Path(folder)/'resume.cpp';f.write_text(h+s+driver);exe=f.with_suffix('')
    subprocess.run(['g++','-O2','-std=c++20','-Wall','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all',str(f),'-o',str(exe)],check=True)
    raise SystemExit(subprocess.run([str(exe)]).returncode)
