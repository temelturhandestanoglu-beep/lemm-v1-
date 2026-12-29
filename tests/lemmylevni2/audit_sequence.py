"""Independent event oracle for the actual meter. No clocks, sleeps, games or perf claims."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
seed = int(os.environ.get('LEMMY_AUDIT_SEED', '222'))
phase = int(os.environ.get('LEMMY_AUDIT_PHASE', '1'))
if not (0 <= seed < 2**64 and phase in (1, 2, 3)):
    raise ValueError('seed or phase')
program = r"""
#include <misc/Benchmark222.h>
#include <cstdio>
#include <cstdlib>
#include <random>
using namespace LemmyBench222;
int main(int argc,char** argv) {
    if(argc!=3) return 2;
    const int phase = std::atoi(argv[1]);
    std::mt19937_64 gen(std::strtoull(argv[2],nullptr,10));
    Meter m; Samples s;
    unsigned accepted=0,rejected=0; Ticket stale=0;
    const int runs=phase==3 ? 4096 : 512;
    for(int n=0;n<runs;++n){
        const int failure=n%8;
        const bool modelFirst=(gen()&1)!=0;
        const Source src=(n&1)?Source::Xe:Source::Base;
        const unsigned inputs=phase==3 ? 9001 : 901;
        const unsigned shift=1+(gen()%(inputs-2));
        const Ticket base=1+(gen()%1000000);
        const unsigned width=std::array<unsigned,4>{1920,2560,3440,3840}[gen()%4];
        const unsigned path=gen()%3;
        if(!m.Begin(src,1,false,false,true))return 3;
        const auto id=m.Token();
        m.Model(id,100,true,false,1,width,1080,path,base);
        for(unsigned i=0;i<inputs;i++) {
            Tick t=100+Settle+i*(Duration/(inputs-1));
            bool hit=i==shift;
            auto present=[&]{m.Add(id,src,&m,t,src==Source::Xe?1:0,2);};
            auto result=[&]{
                if(hit && failure==1)return;
                if(hit && failure==7)m.Reject(id);
                auto input=base+i+1;
                if(hit && failure==2)input--;
                if(hit && failure==3)input++;
                if(hit && failure==4)input=0;
                m.Model(id,t,true,(gen()&3)==0,hit&&failure==5?2:1,
                        width+(hit&&failure==6?1:0),1080,path,input);
            };
            if(modelFirst){result();present();}else{present();result();}
            if(hit)m.Reject(stale);
        }
        stale=id;
        if(!m.Finish(&s))return 4;
        const auto actual=s.Summarize();
        if(actual.count+1!=inputs || actual.usable!=(failure==0)) {
            std::fprintf(stderr,"trial=%d shift=%u failure=%d accepted=%d\n",n,shift,failure,actual.usable);
            return 5;
        }
        if(actual.usable)accepted++;else rejected++;
    }
    if(!accepted||!rejected)return 6;
    std::printf("PASS source audit phase=%d seed=%s valid=%u invalid=%u\n",phase,argv[2],accepted,rejected);
}
"""
with tempfile.TemporaryDirectory() as folder:
    exe = Path(folder)/'audit'
    subprocess.run([os.environ.get('CXX','g++'),'-std=c++20','-Wall','-Wextra','-Werror','-O2',
                    '-I', str(root/'OptiScaler'), '-x','c++','-','-o',exe],input=program,text=True,check=True)
    subprocess.run([exe,str(phase),str(seed)],check=True,timeout=180)
