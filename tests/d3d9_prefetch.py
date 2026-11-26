"""Execute the production Bridge::Present with platform/IPC doubles.
Catches serial readback/Ack scheduling, premature shared writes, stale prefetch,
and unsafe prefetch on stage/window/device changes. No GPU timing claim.
"""
from pathlib import Path
import subprocess,tempfile
root=Path(__file__).resolve().parents[1]
s=(root/'tools/dx9-x86/bridge.h').read_text()
a=s.index('    bool Present(Device* game, Back* back, const RECT* source, const RECT* dest,')
b=s.index('\n    // Collects the answer',a)
body=s[a:b]
deadline_begin=s.index('    uint64_t IpcDeadline()');deadline_end=s.index('\n    void NativeSurface(',deadline_begin)
deadline=s[deadline_begin:deadline_end]
head=r'''
#include <cassert>
#include <cstdio>
#include <vector>
#include <string>
#include <mutex>
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <iterator>
using UINT=unsigned;using ULONGLONG=uint64_t;using HWND=void*;
struct RECT{};struct Device{};struct Back{};
#define KANE_DIAG(...) ((void)0)
using Clock=std::chrono::steady_clock;
std::vector<std::string> events; bool lostDevice=false,validSurface=true;
ULONGLONG now=2000,lastPostedDeadline=0,seenEnsureDeadline=0,captureDelay=0,prefetchDelay=0;
ULONGLONG GetTickCount64(){return now;}
constexpr UINT GameplayAnswerTimeoutMs=200,GameplaySoftMs=75,AnswerTimeoutMs=30000;
uint64_t captureLimit=0;
uint64_t Deadline(UINT timeout){return now+timeout;}
UINT Remaining(uint64_t deadline){return deadline>now?UINT(deadline-now):0;}
bool IsWindow(HWND h){return h&&validSurface;}bool IsWindowVisible(HWND){return true;}
struct Api {
 static HWND Window(Device*,HWND&){return reinterpret_cast<HWND>(1);}
 static bool Describe(Back*,UINT&w,UINT&h,uint32_t&f){w=2560;h=1440;f=21;return true;}
 static bool Lost(Device*){return lostDevice;}
 struct Stage {
  UINT width=2560,height=1440;uint32_t format=21; bool prepared=false,fail=false,shared=false,depth=false;
  bool DepthFrame(){return false;}
  void DiscardPreparedCapture(){prepared=false;}
  bool PrepareReadback(Device*,Back*,const RECT*,const RECT*,HWND){
   now+=prefetchDelay;
   if(shared||depth)return true;
   events.push_back("private-readback");prepared=!fail;return !fail;
  }
  bool Capture(Device*,Back*,const RECT*,const RECT*,HWND){
   now+=captureDelay;
   if(!prepared)events.push_back("late-readback");
   events.push_back("publish-shared");prepared=false;return true;
  }
 };
};
namespace dx9wire {struct Frame{uint64_t generation=0,id=0;UINT syncInterval=0,textCount=0;wchar_t text[32]{};};}
constexpr UINT FrameDepth=256,HostDeferred=4,FrameDeferredAck=512;enum class Kind{Frame,LifecycleFrame};
namespace FrameLifecycle{struct FrameIdentity{uint64_t session,render,present,generation;unsigned viewport;};}
struct FrameKey{uint64_t session,render,present,generation;unsigned viewport;
 static FrameKey From(const FrameLifecycle::FrameIdentity& i){return {i.session,i.render,i.present,i.generation,i.viewport};}
} nativePresentKey;
struct LifecycleFrame{dx9wire::Frame request;FrameKey key;uint64_t soft;};
template<class T> concept DepthStage=false;
struct H{int value=1;};struct Host{H pipe,process;unsigned capabilities=0;uint64_t session=123;};
struct Exchange {
 bool discarded=false;
 bool Begin(int,int,Kind,const void*,size_t,uint64_t,uint64_t soft,uint64_t hard){
  lastPostedDeadline=hard;events.push_back("post");return now<soft;
 }
 bool Posted(){return true;}
};
std::mutex typedLock;std::wstring typed;
struct Probe {
 using Device=::Device;using Back=::Back;
 enum class Link{Down,Starting,Up};Link link=Link::Up;
 Api::Stage stage;Host host;Device* device=nullptr;HWND window=reinterpret_cast<HWND>(1),surface=reinterpret_cast<HWND>(2);
 bool deferred=false,disabled=false,built=true,pipelined=true,lost=false,ackOk=true,pendingWaitCurrent=false,quarantined=false,frameAcknowledged=true,localIpcSkipped=false;
 uint64_t pending=1,generation=1,frame=1,retryAt=0,windowPresentedAt=0,activeIpcDeadline=0,pendingDeadline=0,pendingStartedAt=0;
 Exchange exchange;bool dropRequested=false, childHidden=false;uint64_t presentAttempt=0;
 bool DrainControl(uint64_t){return true;}
 void NativeSurface(bool hide){childHidden=hide;}
 Clock::time_point pendingPosted;
 struct{bool WaitForCurrentFrame(bool){return false;}} sourcePacing;
 struct{UINT typed=0;}status;
 bool Started(){return link==Link::Up;}
 bool Answer(){if(pending)events.push_back("ack");pending=0;return ackOk;}
 bool Connect(Device*){return true;}
 void Drop(){events.push_back("drop");}
 void Fault(const char*,bool=false){events.push_back("fault");}
 void Restart(const char*){events.push_back("restart");}
 bool Surface(){return true;}
 bool Ensure(Device*,UINT,UINT,uint32_t){seenEnsureDeadline=activeIpcDeadline;now+=60;events.push_back("ensure");return true;}
 UINT Interval(Device*){return 1;}
 void Log(const char*){}
'''
tail=r'''
};
int main(){
 Device dev,other;Back back;
 auto make=[&](){events.clear();now=2000;captureDelay=prefetchDelay=0;lastPostedDeadline=seenEnsureDeadline=0;lostDevice=false;validSurface=true;Probe p;p.device=&dev;return p;};
 auto has=[](const char*s){return std::find(events.begin(),events.end(),s)!=events.end();};
 auto before=[](const char*a,const char*b){return std::find(events.begin(),events.end(),a)<std::find(events.begin(),events.end(),b);};
 auto p=make();assert(p.Present(&dev,&back,nullptr,nullptr));
 if(!has("private-readback")||!before("private-readback","ack")){
  puts("FAIL: private GPU readback starts only after previous host Ack");return 1;}
 assert(before("ack","publish-shared")&&before("publish-shared","post"));
 assert(!has("late-readback"));
 assert(seenEnsureDeadline==2200&&lastPostedDeadline==2200&&p.activeIpcDeadline==0);
 for(int mode=0;mode<10;++mode){
  p=make();
  if(mode==0)p.pipelined=false;
  if(mode==1)p.pending=0;
  if(mode==2)p.built=false;
  if(mode==3)p.device=&other;
  if(mode==4)p.stage.width=1280;
  if(mode==5)p.stage.shared=true;
  if(mode==6)p.stage.depth=true;
  if(mode==7)lostDevice=true;
  if(mode==9)p.exchange.discarded=true;
  if(mode==8)p.window=reinterpret_cast<HWND>(3);
  p.Present(&dev,&back,nullptr,nullptr);
  assert(!has("private-readback"));
  assert(p.activeIpcDeadline==0);
 }
 p=make();p.ackOk=false;assert(!p.Present(&dev,&back,nullptr,nullptr));
 assert(has("private-readback")&&!has("publish-shared")&&!has("post"));
 // Re-enter on a route that cannot prefetch: stale bytes must not be reused.
 events.clear();p.ackOk=true;p.pipelined=false;
 assert(p.Present(&dev,&back,nullptr,nullptr));assert(has("late-readback"));
 p=make();p.stage.fail=true;assert(!p.Present(&dev,&back,nullptr,nullptr));
 assert(has("ack")&&has("fault")&&!has("publish-shared")&&!has("post"));
 p=make();p.quarantined=true;assert(!p.Present(&dev,&back,nullptr,nullptr));
 assert(has("drop")&&!has("private-readback")&&!has("publish-shared")&&!has("post"));
 // The stage command used 60 ms; another 16 ms of local copy cannot renew the 75 ms cut-off.
 p=make();captureDelay=16;assert(!p.Present(&dev,&back,nullptr,nullptr));
 assert(!has("post")&&!has("fault")&&p.childHidden&&now==2076);
 p=make();captureDelay=250;typed=L"x";
 assert(!p.Present(&dev,&back,nullptr,nullptr));
 assert(!has("fault")&&!has("post")&&p.pending==0&&p.frame==1&&typed==L"x"&&p.status.typed==0);
 events.clear();captureDelay=0;assert(p.Present(&dev,&back,nullptr,nullptr));
 assert(has("post")&&!has("fault")&&p.frame==2&&typed.empty()&&p.status.typed==1);
 p=make();prefetchDelay=250;assert(!p.Present(&dev,&back,nullptr,nullptr));
 assert(has("ack")&&!has("ensure")&&!has("post")&&!has("fault"));
 puts("PASS: production Bridge::Present readback/Ack ordering and failure/identity gates");
}
'''
with tempfile.TemporaryDirectory() as t:
 path=Path(t);(path/'probe.cpp').write_text(head+deadline+body+tail)
 subprocess.run(['g++','-std=c++20','-O2','-Wall','-Wextra',str(path/'probe.cpp'),'-o',str(path/'probe')],check=True)
 subprocess.run([str(path/'probe')],check=True)
