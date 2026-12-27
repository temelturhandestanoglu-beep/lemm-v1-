"""Run production OpenFG timing decisions with a virtual clock and a counting AMD interface."""
from pathlib import Path
import tempfile, subprocess

root = Path(__file__).resolve().parents[2]
opti = root/'OptiScaler'
driver = (opti/'low_latency/low_latency_tech/ll_antilag2.cpp').read_text()
pacer = (opti/'framegen/openfg/OpenFG_Pacer.cpp').read_text()
overlay = (opti/'menu/menu_overlay_base.cpp').read_text()
bridge = (root/'tools/dx9-x86/bridge.h').read_text()

def part(source, start, end):
    i = source.index(start)
    return source[i:source.index(end, i)]
def function(source, start):
    return part(source,start,'\n}')+'\n}\n'
cpp = r'''
#include "tools/dx9-x86/Latency219.h"
#include <algorithm>
#include <atomic>
#include <cassert>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <string>
#include <utility>
using namespace std::chrono_literals;
using HRESULT=int;
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_TRACE_LOWLATENCY(...) ((void)0)
#define SUCCEEDED(x) ((x)>=0)
#define FAILED(x) ((x)<0)
constexpr int S_OK=0;
struct FakeClock{
 using duration=std::chrono::microseconds;
 using time_point=std::chrono::time_point<FakeClock>;
 static inline time_point time{100s};
 static time_point now(){return time;}
};
using Clock=FakeClock;
template<class...A> std::string fmtStub(A...){return "hold";}
bool observed=false;
int limit=0, lag=0, answer=0;
namespace AMD{
 namespace AntiLag2DX12{
 int Update(void*,bool enable,int fps){
  limit=fps;observed=enable;Clock::time+=std::chrono::milliseconds(lag);return answer;
 }}
 namespace AntiLag2DX11=AntiLag2DX12;
}
namespace OpenFG{
 std::atomic<int64_t> s_lastOwnPresent{0},s_lastHighPresent{0};
 std::atomic<bool> s_dynamic{false},s_installed{true},s_fed{true};
 std::atomic<uint32_t> s_gameFrames{1};
 constexpr unsigned MaxGen=5;
 unsigned from=3;
 unsigned SlOwnFrom(){return from;}
 bool PacerInstalled(){return s_installed;}
 @own@
 @recent@
 @high@
 @dynamic@
 @note@
 std::atomic<int64_t> s_lastAl2Update{0};
 std::atomic<int> s_al2State{-1};
 @status@
 int state=-1;
 void PacerAntiLagAt4X(int code,const char* why=nullptr){state=code;}
 double PacerRealInterval(){return 16;}
 void PacerFrameStart(bool){}
}
namespace ReflexHooks{unsigned n=1; unsigned dlssgFrameCountToGenerate(){return n;}}
struct Config{
 struct {bool on=false;bool value_or_default(){return on;}} OpenFGAntiLagAt4X;
 static Config* Instance(){static Config c;return &c;}
};
enum class FGOutput{XeFG,FSRFG};
struct State{
 bool openFgActive=true;
 FGOutput activeFgOutput=FGOutput::FSRFG;
 static State& Instance(){static State st;return st;}
};
struct AntiLag2{
 struct Context{bool m_pAntiLagAPI;} dx12_ctx{true},dx11_ctx{false};
 int minimum_interval_us=16667;
 bool requested=true;
 bool is_enabled(){return requested;}
 HRESULT al2_sleep();
};
@sleep@
namespace MenuCommon{bool visible=false;bool IsVisible(){return visible;}}
namespace DlssNr::Beat219 {
 int64_t at=0,lay=0;
 void Take(int64_t* freed,int64_t* ready){*freed=std::exchange(at,0);*ready=lay;}
}
@beat@
constexpr unsigned StateHold=8;
int64_t now=0;
int64_t ClockUs(){return now;}
template<class...T> void Log(T...){}
struct Rest {bool Able(){return true;} void For(int64_t t){if(t>0)now+=t;}};
struct Host {bool Tells(){return true;} bool Answered(){return false;} uint32_t Began(uint64_t){return uint32_t(now);}};
struct Bridge {
 Host host;uint64_t frame=0;struct {unsigned state;}status;
 @fields@
 @letgo@
};
int main(int argc,char** argv){
 using namespace OpenFG;
 if(argc==2){
  for(unsigned mult=2;mult<=6;++mult){
   Bridge b;b.status.state=StateHold|2|(mult<<4);
   for(int i=0;i<800;++i){
    ++b.frame;
    now=1000000+16667*i;
    bool menu=i>=250 && i<370;
    MenuCommon::visible=menu;
    int64_t at=0,ready=0;
    DlssNr::Beat219::at=now-16000;
    DlssNr::Beat219::lay=menu?0:4200;
    OptiScalerFrameBeat(&at,&ready);
    assert(!DlssNr::Beat219::at);
    b.told=uint32_t(at);b.ready=ready;
    b.LetGo(now-1100,now-600,std::exchange(b.heldFor,0));
    if(i==240)assert(b.start.Held());
    if(i==600)assert(b.start.Held() && !b.start.Remaining());
   }
   assert(b.start.Held());
   b.start.Miss();auto remaining=b.start.Remaining();assert(remaining>0);b.start.Gap();
   assert(b.start.Remaining()==remaining);
  }
  MenuCommon::visible=true;State::Instance().openFgActive=false;
  DlssNr::Beat219::at=74;DlssNr::Beat219::lay=34;
  int64_t at=0,ready=0;OptiScalerFrameBeat(&at,&ready);assert(at==74&&ready==34);
  puts("PASS OpenFG 2X-6X game/menu/game late start and unchanged XeFG beat");return 0;
 }
 assert(PacerAntiLagStatus()==-1);s_lastAl2Update=Clock::now().time_since_epoch().count();s_al2State=3;
 assert(PacerAntiLagStatus()==3);Clock::time+=3s;assert(PacerAntiLagStatus()==-1);
 AntiLag2 driver;
 for(int route=0;route<3;++route){
  s_fed=route==0;from=route==1?1u:3u;
  for(unsigned count=1;count<3;++count){
   s_gameFrames=ReflexHooks::n=count;
   for(int i=0;i<600;++i){
    Clock::time+=16667us;
    if(PacerOwnFrames()) NoteOwnPresent(Clock::now());
    driver.al2_sleep();assert(observed && limit==60);
   }
  }
 }
 s_fed=true;
 for(unsigned count=3;count<=5;++count){
  s_gameFrames=ReflexHooks::n=count;NoteOwnPresent(Clock::now());
  driver.al2_sleep();assert(!observed && limit==60);
 }
 s_gameFrames=ReflexHooks::n=1;
 for(int i=1;i<=3000;++i){
  Clock::time+=1ms;NoteOwnPresent(Clock::now());
  driver.al2_sleep();assert(observed==(i==3000));
 }
 answer=-1;driver.al2_sleep();assert(state==5);answer=0;
 driver.dx12_ctx.m_pAntiLagAPI=false;driver.al2_sleep();assert(state==5);
 driver.dx11_ctx.m_pAntiLagAPI=true;driver.al2_sleep();assert(state==3);
 driver.requested=false;driver.al2_sleep();assert(!observed && limit==60 && state==4);
 driver.requested=true;s_dynamic=true;driver.al2_sleep();assert(!observed);
 s_dynamic=false;State::Instance().openFgActive=false;driver.al2_sleep();assert(observed);
 State::Instance().openFgActive=true;
 s_gameFrames=ReflexHooks::n=3;Config::Instance()->OpenFGAntiLagAt4X.on=true;
 lag=70;driver.al2_sleep();assert(observed);driver.al2_sleep();assert(observed);
 lag=0;driver.al2_sleep();assert(!observed && state==2);
 s_gameFrames=ReflexHooks::n=1;Clock::time+=4s;driver.al2_sleep();assert(observed);
 puts("PASS 3600 OpenFG 2X/3X driver calls, 3000 transition steps, 4X-6X, dynamic, opt-in and long-hold protection, FPS cap");
}
'''
for key,value in {
    'own':function(pacer,'uint32_t PacerOwnFrames()'),
    'dynamic':part(pacer,'bool PacerDynamic()', 'uint32_t PacerDynamicMax()'),
    'recent':function(pacer,'bool PacerOwnRecently()'),
    'status':function(pacer,'int PacerAntiLagStatus()'),
    'high':function(pacer,'bool PacerHighRecently()') if 'bool PacerHighRecently()' in pacer else '',
    'note':function(pacer,'void NoteOwnPresent(') if 'void NoteOwnPresent(' in pacer else 'void NoteOwnPresent(Clock::time_point t){s_lastOwnPresent=t.time_since_epoch().count();}',
    'sleep':function(driver,'inline HRESULT AntiLag2::al2_sleep()').replace('std::chrono::steady_clock','FakeClock').replace('std::format','fmtStub'),
    'beat':function(overlay,'void OptiScalerFrameBeat('),
    'fields':part(bridge,'latency219::Start start;', '// The host starts'),
    'letgo':part(bridge,'void LetGo(', '// Collects the answer').replace('Clock()', 'ClockUs()'),
}.items():
    cpp=cpp.replace('@'+key+'@',value)
with tempfile.TemporaryDirectory() as d:
 exe=Path(d)/'latency'
 subprocess.run(['g++','-std=c++20','-I',root,'-no-pie','-fsanitize=address,undefined',
                 '-fno-sanitize-recover=all','-O1','-x','c++','-','-o',exe],input=cpp,text=True,check=True)
 runs=[subprocess.run(args).returncode for args in ([exe],[exe,'menu'])]
 assert runs==[0,0],runs
