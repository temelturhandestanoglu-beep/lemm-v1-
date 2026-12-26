"""Compile the production transition and model diagnostics against controlled clocks and runtime snapshots."""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / 'OptiScaler/dlssnr'
present = (root / 'amd/PresentExperimental.h').read_text()
runtime = (root / 'backend/mochizuki_runtime/MochizukiNrRuntime.cpp').read_text()
assert 'LemmyModel220 ' in runtime and 'LemmyGrid220 ' in present
assert runtime.count('session=%llu model=%s model_size=%ux%u samples=%llu') == 2
assert present.index('gridWatch.Request(') < present.index('mochizuki->HoldPresentGrid(')
assert present.index('gridWatch.Acknowledge(') > present.index('mochizuki->SubmitOwnLists(')


def part(src, start, end):
    pos = src.index(start)
    return src[pos:src.index(end, pos)]


code = r"""
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <mutex>
#include <string>
#include <vector>
using UINT=unsigned;
using DXGI_FORMAT=int;
constexpr int DXGI_FORMAT_R8G8B8A8_UNORM=28,DXGI_FORMAT_B8G8R8A8_UNORM=87, DXGI_FORMAT_R10G10B10A2_UNORM=24;
enum class ColorTransfer { SRGB, PQ, HLG };
struct PresentOutput {
    struct Space {bool valid; ColorTransfer transfer;};
    struct Report {int format; Space space; bool initialSdr;};
    inline static Report current{};
};
namespace AmdPreSr::Foveation {
struct Grid {
    unsigned width=0,height=0,workWidth=0,workHeight=0,axis=0;
    bool operator==(const Grid&)const=default;
};
}
uint64_t ticks=100;
uint64_t GetTickCount64(){return ticks;}
unsigned GetCurrentProcessId(){return 42;}
std::vector<std::string> events;
void LOG_INFO(const char*,uint64_t,const char* event,unsigned,unsigned,unsigned,unsigned,uint64_t,uint64_t,const char* why){
    events.emplace_back(std::string(event)+" "+why);
}
""" + part(present, 'inline const char* UnsupportedNote(', 'inline void Transition(') + part(
    present, 'struct GridWatch220', 'struct Context\n{') + r"""
namespace nr {
enum class NetworkModel {SmallFp8,SilverAardwold};
struct Runtime {
    struct TimingCounters { uint64_t records,timed,accepted,late,invalid,stale,unmatched; };
    int actual=3;
    bool small_fp8_optimized(){return actual==2;}
    bool optimized(){return actual==3;}
    NetworkModel network(){return actual==1 || actual==2 ? NetworkModel::SmallFp8 : NetworkModel::SilverAardwold;}
    float average_network_ms(){return actual==3 ? 9.10f : 5.17f;}
    float average_gpu_ms(){return average_network_ms()+0.5f;}
    unsigned model_width(){return 2240;}
    unsigned model_height(){return 1344;}
    TimingCounters timing_counters(){return {104,104,100,2,1,1,0};}
};
void logf(const char* fmt,...) __attribute__((format(printf,1,2)));
void logf(const char* fmt,...){
    char line[1024];
    va_list args;
    va_start(args,fmt);
    int n=std::vsnprintf(line,sizeof line,fmt,args);
    va_end(args);
    assert(n>0 && n<int(sizeof line));
    events.emplace_back(line);
}
}
struct NetworkKey {
    bool int4=false,experimental=true,original=false;
    UINT width=2560,height=1440;
};
struct Session {
    nr::Runtime* runtime=nullptr;
    NetworkKey net;
    std::atomic<uint64_t> frames{500};
    std::mutex statsMutex;
    uint32_t gpuMsCount=98;
    uint64_t gpuMsJobs=102;
    void NetworkMs(float&,float&){}
""" + part(runtime, '    // One ID per runtime session', '        if (traceJobs)') + r"""
    }
};
int main(){
    Session a,b;
    assert(a.session220!=b.session220);
    nr::Runtime net;
    assert(a.ActiveModel()==-1);
    a.runtime=&net;
    for(int i=0;i<4;i++){net.actual=i;assert(a.ActiveModel()==i);}
    a.TraceModel("build",2,2,3,a.net,"start");
    a.LogNetworkTime("old");
    std::string tag="session="+std::to_string(a.session220);
    assert(events[0].find("building=CC_SMALL_FP8_OPTIMIZED current=CC_SILVER_AARDWOLD_OPTIMIZED")!=std::string::npos);
    assert(events.back().find(tag+" model=CC_SILVER_AARDWOLD_OPTIMIZED model_size=2240x1344 samples=100")!=std::string::npos);
    assert(events.back().find("9.10 ms")!=std::string::npos);
    net.actual=2;
    a.TraceInstalled();
    a.LogNetworkTime("new");
    assert(events.back().find(tag+" model=CC_SMALL_FP8_OPTIMIZED")!=std::string::npos);
    assert(events.back().find("5.17 ms")!=std::string::npos);
    net.actual=1;
    a.buildReason="aco_unavailable";
    a.TraceInstalled();
    a.TraceInstalled();
    unsigned fallbacks=0;
    for(auto& event:events)if(event.find("event=fallback")!=std::string::npos)++fallbacks;
    assert(fallbacks==1);
    events.clear();
    GridWatch220 g;
    using G=GridWatch220::Grid;
    G full{2560,1440,2560,1440},light{2560,1440,2240,1344},other=light;
    other.axis=1;
    for(int i=0;i<100000;i++){
        g.Request(true,full,full);g.Choice(full);g.Acknowledge(true);
    }
    assert(events.empty());
    for(int i=0;i<71;i++){
        g.Request(true,full,light);g.Choice(full);g.Acknowledge(true);ticks+=16;
    }
    assert(events.size()==2 && g.pending && g.calls==71 && !g.selected);
    g.Request(true,full,light);g.Choice(light);g.Acknowledge(false);
    assert(g.pending && events.size()==3 && g.effective==full);
    g.Request(true,light,light);g.Choice(light);g.Acknowledge(true);
    assert(!g.pending && events.size()==4 && g.effective==light && g.calls==73);
    g.Request(true,light,full);g.Choice(light);g.Request(true,light,light);
    assert(!g.pending && events.back()=="cancel reverted");
    g.Request(true,light,full);g.Request(true,light,other);
    assert(g.pending && events[events.size()-2]=="cancel superseded");
    g.Choice(other);g.Acknowledge(true);assert(g.effective==other);
    g.Request(true,other,full);g.Request(false,other,full);
    assert(!g.pending && events.back()=="cancel nr_off");
    g.Request(true,other,full);g.Request(true,{},full);
    assert(!g.pending && events.back()=="cancel resize");
    for(int prev:{28,87})assert(std::strstr(UnsupportedNote(24,prev),"8_to_10_unconfirmed"));
    assert(std::strstr(UnsupportedNote(24,0),"unknown_output"));
    for(auto transfer:{ColorTransfer::PQ,ColorTransfer::HLG,ColorTransfer::SRGB}){
        PresentOutput::current={24,{true,transfer},false};
        assert(std::strstr(UnsupportedNote(24,28),transfer==ColorTransfer::SRGB?"other_colour_space":"reason=hdr"));
    }
    puts("PASS actual model, accepted pairs, fallback, sessions, 100000 quiet frames, 71 held, current confirmation, cancellation, RGB10 reasons");
}
"""
with tempfile.TemporaryDirectory() as work:
    exe = str(Path(work) / 'diagnostics')
    subprocess.run([os.environ.get('CXX','g++'), '-std=c++20','-O1','-Wall','-Wextra','-Werror','-no-pie',
                    '-fsanitize=address,undefined','-fno-sanitize-recover=all','-x','c++','-','-o',exe],
                   input=code, text=True, check=True)
    subprocess.run([exe], check=True)
