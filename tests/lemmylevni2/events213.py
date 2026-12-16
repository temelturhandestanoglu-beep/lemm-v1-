"""Exercise the actual source/NR/dispatch trace with a delayed timer and controlled clocks."""
from pathlib import Path
import os, subprocess, tempfile

root = Path(__file__).resolve().parents[2]
code = r"""
#include <cassert>
#include <atomic>
#include <thread>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <string_view>
static std::atomic<unsigned> allocations {};
void* operator new(std::size_t n) {
    ++allocations;
    if (auto p=std::malloc(n)) return p;
    throw std::bad_alloc();
}
void operator delete(void* p) noexcept {std::free(p);}
void operator delete(void* p,std::size_t) noexcept {std::free(p);}
template<class... T> void capture(std::string_view, T...) { }
#include <dlssnr/FrameEvents213.h>
using namespace DlssNr::Events213;
using namespace DlssNr;
int main(){
    auto initial=allocations.load();
    int one=1,two=2;
    constexpr unsigned n=2880;
    uint64_t us=10000;
    Source(1,&one,us);
    Distribution b{};
    auto collect=[&](){
        auto& tr=tracks[0];
        if(!tr.pending)return;
        auto& a=tr.ready;
        for(size_t i=0;i<b.bins.size();++i)b.bins[i]+=a.bins[i];
        b.count+=a.count;b.gaps+=a.gaps;
        if(a.high.gap>b.high.gap){b.high=a.high;b.preceding=a.preceding;}
        tr.pending=false;
    };
    for(unsigned i=1;i<=n+Delay;++i){
        us+=i==800?54670:i==900?71140:i==1200?112270:28050;
        Source(i+1,&one,us);
        auto t=Begin(1,us+5);
        assert(t==current && t);
        auto u=Begin(2,us+10);
        assert(t==u);
        Cpu(t,Cost{120,1,2,3,4,5});
        Cpu(u,Cost{110,0,0,0,0,0});
        if(i>2) Gpu(t-2,3.75);
        Submitted(i+1,&two,us+20);
        assert(!Get(t)->fg);
        Submitted(i+1,&one,us+(i==1200?102680:350));
        Submitted(i+1,&one,us+140000);
        collect();
        if(i==1200)assert(Get(t)->fg==102680);
    }
    tracks[0].ready=tracks[0].window;tracks[0].pending=true; collect();
    assert(b.count==n && b.gaps==3 && b.high.id==1201 && b.high.gap==112270);
    assert(b.preceding.id==1200 && b.preceding.fg==350 && b.preceding.gpu==3750);
    assert(b.high.fg==102680 && b.high.gpu==3750 && b.high.cpu.wall==120 && b.high.cpu.alloc==3);
    assert(b.Percent(990)==28250 && b.Percent(999)==54750);
    assert(!Get(1));
    auto tag=current;
    Gpu(tag,0./0.); Gpu(tag,0); Gpu(tag,1e10);
    assert(!Get(tag)->gpu);
    auto x=Begin(1,us+150000);
    assert(x && x!=tag);
    assert(Begin(1,us+150001)!=x);
    Source(1,&two,us+300000);
    auto z=Begin(2,us+300010);
    assert(z==current && !Get(z)->gap);
    Submitted(1,&one,us+300050);
    assert(!Get(z)->fg);
    Source(1,&two,us+300075);
    assert(current==z);
    Source(2,&two,us+300200);
    assert(Begin(1,us+600300)!=current);
    assert(allocations.load()==initial);
    {
        Observer a(1);
        assert(Ticket()!=0);
        auto t=Ticket();
        {Observer nested(2);assert(Ticket()==t);}
        assert(Ticket()==t);
    }
    assert(!Ticket());
    auto stress=[&](int* owner){
        for(unsigned i=1; i<=250000; ++i){
            auto now=uint64_t(i)*33333;
            Source(i,owner,now);
            auto t=Begin(1,now+10);
            Gpu(t,0.5); Cpu(t,Cost{124,3,7,5,6,1}); Submitted(i,owner,now+1234);
        }
    };
    std::thread worker(stress,&one);
    stress(&two);
    worker.join();
    std::puts("PASS 2880 intervals, 3 unique >50ms gaps, p99/p99.9, delayed GPU tags, no heap; 500000 competing source events");
}
"""
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    (p/'Logger.h').write_text('#pragma once\n#define LOG_INFO(...) capture(__VA_ARGS__)\n')
    args=['g++','-std=c++20','-O2','-Wall','-Wextra','-Werror','-Wno-mismatched-new-delete','-pthread','-I',d,'-I',str(root/'OptiScaler'),'-x','c++','-','-o',str(p/'test')]
    if os.environ.get('SANITIZE')=='1':
        args.extend(['-no-pie','-fsanitize=address,undefined','-fno-sanitize-recover=all'])
    subprocess.run(args,input=code.encode(),check=True)
    subprocess.run([p/'test'],check=True)
