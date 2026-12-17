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

# Compile the actual timer's three methods with a synchronous readback fixture.
# Verifies the ring and tag, not GPU completion (no fence is added by the observer).
timers = root/'OptiScaler/gpu_time'
source = (timers/'GpuTime_Dx12.cpp').read_text()
ops = source[source.index("void GpuTime_Dx12::Start("):]
for file in ('dlssnr/amd/AmdBridge.cpp','dlssnr/amd/PresentExperimental.h','shaders/dlssnr/DlssNr_Dx12.cpp'):
    path = (root/'OptiScaler'/file).read_text()
    assert path.count("->StartTagged(")==1 and path.count("->ReadTicket()")==1
    assert path.index("->StartTagged(")<path.index("->ReadGpuTime(")<path.index("->ReadTicket()")
check = r"""
#include <cstdint>
#include <array>
#include <optional>
#include <cassert>
#include <cstdio>
using UINT64=uint64_t;
struct D3D12_RANGE { size_t start,end; };
struct ID3D12Device {};
struct ID3D12QueryHeap {};
struct ID3D12CommandQueue {
    int GetTimestampFrequency(UINT64 *freq){*freq=1000;return 0;}
};
struct ID3D12Resource {
    UINT64 ticks[6]{};
    bool fail=false;
    int Map(int,D3D12_RANGE* r,void **p) {
        assert(r->start+16==r->end && r->end<=sizeof(ticks));
        if(fail)return -1;
        *p=ticks;return 0;
    }
    void Unmap(int,D3D12_RANGE*) {}
};
struct ID3D12GraphicsCommandList {
    UINT64 span=0;
    unsigned count=0, resolves=0;
    void EndQuery(ID3D12QueryHeap*,int,int){++count;}
    void ResolveQueryData(ID3D12QueryHeap*,int,int pos,int n,ID3D12Resource *buf,size_t off){
        ++resolves;
        assert(n==2 && pos>=0 && pos<=4 && size_t(pos)*8==off);
        buf->ticks[pos]=10;
        buf->ticks[pos+1]=10+span;
    }
};
#define FAILED(x) ((x)<0)
#define SUCCEEDED(x) ((x)>=0)
#define D3D12_QUERY_TYPE_TIMESTAMP 1
struct ID3D12Fence { UINT64 GetCompletedValue() { return ~UINT64(0); } };   // 2.1.15: GpuTime_Dx12 knows fences
#include <gpu_time/GpuTime_Dx12.h>
ID3D12QueryHeap heap;
ID3D12Resource resource;
GpuTime_Dx12::GpuTime_Dx12(ID3D12Device*) {
    _init=true;_queryHeap=&heap;_readbackBuffer=&resource;
}
GpuTime_Dx12::~GpuTime_Dx12()=default;
""" + ops + r"""
int main(){
    ID3D12GraphicsCommandList cmd;
    ID3D12CommandQueue q;
    GpuTime_Dx12 t(nullptr);
    auto key=[](UINT64 i){return ((i%4)<<60)|i;};
    for(UINT64 i=1;i<=100000;++i){
        cmd.span=i;
        t.StartTagged(&cmd,key(i));
        if(i%13)t.End(&cmd);
        resource.fail=(i%19==0);
        auto ms=t.ReadGpuTime(&q);
        bool ok=i>2 && (i-2)%13 && !resource.fail;
        assert(ms.has_value()==ok);
        if(ok){
            assert(t.ReadTicket()==key(i-2));
            assert(*ms+0.001>double(i-2) && *ms-0.001<double(i-2));
        }
        assert(!t.ReadGpuTime(&q));
    }
    assert(cmd.resolves==100000-100000/13 && cmd.count==100000+cmd.resolves);
    std::puts("PASS 100000 tagged timer slots including aborted starts and readback errors, no extra GPU queries");
}
"""
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    for name in ('SysUtils.h','d3d12.h'):
        (p/name).write_text('#pragma once\n')
    args=['g++','-std=c++20','-O2','-Wall','-Wextra','-Werror','-I',d,'-I',str(root/'OptiScaler'),'-x','c++','-','-o',str(p/'ring')]
    if os.environ.get('SANITIZE')=='1':
        args.extend(['-no-pie','-fsanitize=address,undefined','-fno-sanitize-recover=all'])
    subprocess.run(args,input=check.encode(),check=True)
    subprocess.run([p/'ring'],check=True)
