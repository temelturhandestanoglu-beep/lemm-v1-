"""Source event ring test. No graphics driver or log I/O required."""
from pathlib import Path
import subprocess, tempfile, sys
root=Path(__file__).resolve().parents[2] if len(sys.argv)==1 else Path(sys.argv[1]).resolve()
code=r"""
#include <cassert>
#include <string_view>
#include <cstdio>
#include <thread>
#include <atomic>
#include <type_traits>
#include <tuple>
#include <cstdint>
static std::atomic<unsigned> lines{}, bad{};
template<class... A> void capture(std::string_view format, A... args){
    if (format.find("LemmyHitch217 ")==std::string_view::npos) return;
    auto x=std::tuple(args...);
    if constexpr(sizeof...(args)>=24) {
        if (std::get<5>(x)<=std::get<4>(x) || std::get<5>(x)-std::get<4>(x)!=std::get<6>(x))++bad;
    } else ++bad;
    ++lines;
}
#include <dlssnr/FrameEvents213.h>
namespace H = DlssNr::Hitch217;
using namespace DlssNr::Events213;
int main(){
 int a=1,b=2;
 uint64_t stamp=10000;
 H::enabled=false;
 for(unsigned i=1;i<=60;i++)Source(i,&a,stamp+=51000);
 assert(!H::journal.count);
 tracks[0]={}; // opt-in is fixed for the process. Start a separate session.
 current=0;
 H::enabled=true;
 Source(1,&b,stamp+=90000);
 for(unsigned i=2;i<=1600;i++){
    stamp+=i==1200?57001:i==1201?70000:i==1301?50000:30000;
    Source(i,&b,stamp);
    Source(i,&b,stamp+1);
    const auto t=current;
    Cpu(t,Cost{111,10,11,12,13,14});
    Submitted(i,&b,stamp+151);
    if(i>2)Gpu(t-2,4.25);
 }
 assert(H::journal.count==2);
 H::Sample peak{};
 assert(H::journal.Pop(peak));
 assert(peak.before.id==1199 && peak.after.id==1200 && peak.after.gap==57001);
 assert(peak.before.gpu==4250&&peak.after.fg==151&&peak.after.alloc==12&&peak.after.gpu==4250);
 assert(peak.epoch && peak.active && peak.stream==0);
 assert(H::journal.Pop(peak) && peak.after.id==1201 && !H::journal.Pop(peak));
 Source(1,&a,stamp+=500000);
 for(unsigned i=2;i<21;++i)Source(i,&a,stamp+=i==2?55000:22000);
 assert(H::journal.Pop(peak) && !peak.active && peak.before.id==1 && peak.after.id==2);
 // A context change on resize may reuse the same owner and frame number.
 // Exclude the no-input gap. Keep a subsequent real long interval in the new epoch.
 for (uint64_t width : {1024,1920,2560,2560,1024}) {
    const auto old=tracks[0].epoch, series=H::journal.epoch[0];
    NewContext();
    Source(1,&a,stamp+=800000);
    const auto fresh=tracks[0].epoch;
    assert(fresh!=old && current && Get(current)->gap==0);
    for(unsigned i=2;i<=20;i++)Source(i,&a,stamp+=i==2?51000+width:16000);
    assert(H::journal.Pop(peak) && peak.epoch==series+1 && peak.before.id==1 && peak.after.id==2);
    assert(peak.after.gap==51000+width && !H::journal.count);
 }
 // A missing lock sample makes the interval uncertain even if no log reports are dropped.
 auto d=drops.load();
 { Try lock; Source(21,&a,stamp+=20000); }
 assert(drops.load()==d+1);
 for(unsigned i=22;i<=1021;i++)Source(i,&a,stamp+=62000);
 assert(H::journal.count==H::Capacity && H::journal.lost>800);
 auto lost=H::journal.lost;
 H::Pump(busy,drops,stamp);
 assert(lines==1 && H::journal.count==H::Capacity-1);
 H::Pump(busy,drops,stamp+1);
 assert(lines==1);
 for(unsigned i=0;i<200;++i)H::Pump(busy,drops,stamp+=120000);
 assert(lines==H::Capacity && H::journal.count==0 && H::journal.lost==lost);
 // A held gate can skip draining, never spin. NR and FG are independent streams.
 stamp+=1000;
 for(unsigned i=0;i<80;i++) {auto token=Begin(2,stamp+=60001);Cpu(token,Cost{20,1,2,3,4,5});}
 assert(H::journal.count>0);
 {Try lock; H::Pump(busy,drops,stamp+=150000);}
 assert(lines==H::Capacity);
 assert(H::journal.Pop(peak) && peak.stream==2 && !peak.after.fg && peak.after.wait==1);
 auto task=[](int* owner){
   for(unsigned i=1;i<=500000;++i){
     uint64_t now=UINT64_C(1000000000)+i*UINT64_C(51000);
     Source(i,owner,now);
     if(i%4==0)H::Pump(busy,drops,now);
   }
 };
 std::thread w(task,&a); task(&b);w.join();
 assert(!bad.load());
 std::puts("PASS trace off, unique long intervals, epoch, QPC-independent timing, slots, rate limit, overflow, 1000000 competing entries");
}
"""
with tempfile.TemporaryDirectory() as t:
    q=Path(t)
    (q/"Logger.h").write_text("#pragma once\n#define LOG_INFO(...) capture(__VA_ARGS__)\n")
    out=q/'hitch'
    subprocess.run(['g++','-std=c++20','-O2','-Wall','-Wextra','-Werror','-pthread','-no-pie','-fsanitize=address,undefined','-fno-sanitize-recover=all','-I',str(q),'-I',str(root/'OptiScaler'),'-x','c++','-','-o',str(out)],input=code.encode(),check=True)
    subprocess.run([str(out)],check=True)
