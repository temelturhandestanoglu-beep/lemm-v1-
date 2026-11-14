"""Fixed-seed callback replay with an independent rolling median and timeouts."""
from pathlib import Path
import argparse,subprocess,tempfile
import ast
p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);a=p.parse_args();repo=a.repo.resolve()
test=repo/'tests/test_xefg_pacing158.py'
wrapper=test.read_text().split('with tempfile.TemporaryDirectory() as d:')[0]
import sys
sys.argv=[str(test),'--repo',str(repo)];ns={'__file__':str(test)};exec(wrapper,ns)
driver=r'''
#include <random>
int main(int argc,char**argv){
 uint64_t seed=std::strtoull(argv[1],nullptr,10);
 std::mt19937_64 rng(seed);g_freq.QuadPart=1000000000;
 alignas(16) uint8_t ctx[1024]{},burst[64]{};
 g_schedNative=[](void*,void*,uint8_t,void*,uint32_t){clockTicks+=scheduledWait;return true;};
 g_ringSnapshot=[](void*,void*)->void*{return nullptr;};
 std::vector<int64_t> paired;int64_t last=0,blocked=0;
 unsigned resets=0,estimates=0,fail=0,wallCount=0,schedCount=0;double elapsed=0;
 for(unsigned f=0;f<80000;f++){
   if(f && rng()%977==0)clockTicks+=1200000000000LL;
   if(f && rng()%499==0)g_bypassUntil=clockTicks+250000000;
   if(clockTicks<=g_bypassUntil){clockTicks=g_bypassUntil+1;}
   uint64_t count=2+rng()%4;
   std::memcpy(burst+8,&count,sizeof(count));
   double expected=0;
   if(last<=g_bypassUntil || clockTicks-last>g_freq.QuadPart){paired.clear();++resets;}
   else{
     auto work=clockTicks-last-blocked;
     if(work<=0)return 4;
     if(paired.size()==15)paired.erase(paired.begin());paired.push_back(work);
     auto sorted=paired;std::sort(sorted.begin(),sorted.end());expected=sorted[sorted.size()/2]/1.e6;++estimates;
   }
   last=clockTicks;bool wall=rng()%2==0;blocked=0;
   for(uint64_t index=1; index<=count; index++){
     clockTicks+=index>1?rng()%900000:0;
     int64_t start=clockTicks;
     if(wall){PaceFrame(index,count);++wallCount;}
     else if(index<count){scheduledWait=rng()%20000001;ScheduleFrame(ctx,burst,index);++schedCount;}
     blocked+=clockTicks-start;
     if(index==1 && std::abs(RenderTimeMs()-expected)>0.00001)++fail;
   }
   int64_t real=5000000+rng()%180000000;clockTicks+=real;elapsed+=real/1.e9;
 }
 std::printf("seed=%llu source_frames=80000 median_checks=%u resets=%u wall_calls=%u scheduler_calls=%u simulated_work_seconds=%.0f failures=%u\n",(unsigned long long)seed,estimates,resets,wallCount,schedCount,elapsed,fail);return fail!=0;
}
'''
code=ns['h']+ns['globals_']+'constexpr int RingOffset=4,BurstGateOffset=0;uint8_t* g_ring=nullptr;\n'+ns['funcs']+ns['fn']('inline void PaceFrame(')+ns['fn']('inline void ScheduleFrame(')+driver
with tempfile.TemporaryDirectory() as d:
    file=Path(d)/'soak.cpp';file.write_text(code);exe=file.with_suffix('')
    subprocess.run(['g++','-std=c++20','-fsanitize=address,undefined','-fno-sanitize-recover=all','-O2',str(file),'-o',str(exe)],check=True)
    for s in (123,456,789,20261114):
        subprocess.run([str(exe),str(s)],check=True,timeout=60)
