"""Deterministic replay of the real overlay pacing entry points with a controlled OS clock."""
from pathlib import Path
import argparse,subprocess,tempfile
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--repo',type=Path,default=Path(__file__).resolve().parents[1])
root=parser.parse_args().repo
source=(root/'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
body=source[source.index('static std::atomic<DWORD> _fgGameThread'):source.index('void MenuOverlayDx::SpaceFrameGeneration()')]
h=r'''
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
namespace DlssNr::LegacyFrame{struct SourceStamp{unsigned identity=1,generation=1;bool operator==(const SourceStamp&)const=default;};}
using UINT=unsigned;using UINT64=unsigned long long;using DWORD=unsigned;using HANDLE=void*;using LONGLONG=long long;
struct LARGE_INTEGER{long long QuadPart;};
static double clockMs=1,nextMs=0,dueMs=0,overshoot=0;static bool rollover=false,inject=false,active=false;
static unsigned tid=1,count=1,checks=0;static bool tv=false;
struct FG{UINT GetInterpolatedFrameCount(){return count;}} fg;
struct State{int* currentFGSwapchain;FG* currentFG;static State& Instance(){static int ptr;static State s{&ptr,&fg};return s;}};
namespace InputCommon{bool tv_cadence_profile(){return tv;}}
namespace MenuOverlayDx{void FrameGenerationReturned(DlssNr::LegacyFrame::SourceStamp);void DiscardFrameGenerationTiming();void FrameGenerationPresent();void FrameGenerationPresent(bool);void SpaceFrameGenerationPresent(UINT);}
namespace Util{double MillisecondsNow(){return clockMs;}}
DWORD GetCurrentThreadId(){return tid;}
constexpr UINT DXGI_PRESENT_TEST=1,DXGI_PRESENT_DO_NOT_WAIT=8,CREATE_WAITABLE_TIMER_HIGH_RESOLUTION=1,TIMER_ALL_ACCESS=1;
constexpr bool FALSE=false,TRUE=true;constexpr DWORD WAIT_FAILED=~0u;
bool signalPending=false,createFails=false,waitFails=false;
HANDLE CreateEventW(void*,bool,bool,void*){return createFails?nullptr:(void*)2;}
bool SetEvent(HANDLE){signalPending=true;return true;}
bool ResetEvent(HANDLE){signalPending=false;return true;}
HANDLE CreateWaitableTimerExW(void*,void*,UINT,UINT){return (void*)1;}
void CloseHandle(HANDLE){}
bool SetWaitableTimerEx(HANDLE,LARGE_INTEGER*d,int,void*,void*,void*,int){dueMs=-d->QuadPart/10000.;return true;}
void progress(double dt){
 clockMs+=dt;
 if(inject&&!active && clockMs>=nextMs){
    active=true;inject=false;
    MenuOverlayDx::FrameGenerationPresent(false);
    if(rollover){tid=1;MenuOverlayDx::SpaceFrameGenerationPresent(0);tid=2;}
    active=false;
 }
}
void WaitForSingleObject(HANDLE,unsigned){++checks;progress(std::max(.001,dueMs)+overshoot);}
DWORD WaitForMultipleObjects(DWORD,const HANDLE*,bool,DWORD){
 if(waitFails){waitFails=false;return WAIT_FAILED;}
 ++checks;
 const double end=clockMs+std::max(.001,dueMs)+overshoot;
 if(signalPending)return 0;
 if(inject && nextMs<=end){progress(std::max(0.,nextMs-clockMs));return 0;}
 progress(end-clockMs);return 1;
}
void YieldProcessor(){++checks;progress(.01);}
'''
driver=r'''
int main(int argc,char**argv){
 int fps=std::atoi(argv[1]);count=std::atoi(argv[2])-1;int scenario=std::atoi(argv[3]);
 double period=1000./fps;_fgSpacingUntilMs=1e12;_fgGameThread=1;
 for(int f=0;f<5;f++){MenuOverlayDx::FrameGenerationPresent(true);clockMs+=period;MenuOverlayDx::FrameGenerationPresent(false);}
 const double base=clockMs;tid=1;MenuOverlayDx::SpaceFrameGenerationPresent(0);tid=2;
 if(scenario==1 || scenario==2 || scenario==8){inject=true;nextMs=base+(scenario==8?.25:2.);rollover=scenario==2;}
 if(scenario==3)tv=true;
 if(scenario==4)tid=1;
 if(scenario==7){MenuOverlayDx::FrameGenerationPresent(true);clockMs+=190;MenuOverlayDx::FrameGenerationPresent(false);tid=1;MenuOverlayDx::SpaceFrameGenerationPresent(0);tid=2;}
 if(scenario==5){MenuOverlayDx::FrameGenerationPresent(true);clockMs+=1500;MenuOverlayDx::FrameGenerationPresent(false);}
 if(scenario==9||scenario==10){createFails=scenario==9;waitFails=scenario==10;inject=true;nextMs=base+2.;}
 if(scenario==12 || scenario==13)
    MenuOverlayDx::SpaceFrameGenerationPresent(scenario==12?DXGI_PRESENT_DO_NOT_WAIT:DXGI_PRESENT_TEST);
 double t0=clockMs;MenuOverlayDx::SpaceFrameGenerationPresent(scenario==6?DXGI_PRESENT_TEST:scenario==11?DXGI_PRESENT_DO_NOT_WAIT:0);double waited=clockMs-t0;
 double expected=(scenario==0 || scenario==12 || scenario==13)?period/(count+1):scenario<=2?2.:scenario==8?.25:scenario==9||scenario==10?2.:0.;
 // A source frame can arrive between two timer wakeups (~1 ms apart).
 bool ok=std::abs(waited-expected)<(scenario==8?.06:1.05);
 if(scenario==12 || scenario==13)ok=ok && t0==base;
 std::printf("%d %u %d %.4f %.4f %d\n",fps,count+1,scenario,waited,expected,int(ok));
 return 0;
}
'''
if 'void MenuOverlayDx::FrameGenerationReturned(' in body:
    h=h.replace('MenuOverlayDx::FrameGenerationPresent(false);','MenuOverlayDx::FrameGenerationPresent();')
    driver=driver.replace('MenuOverlayDx::FrameGenerationPresent(false);','MenuOverlayDx::FrameGenerationPresent();')
    driver=driver.replace('MenuOverlayDx::FrameGenerationPresent(true);','MenuOverlayDx::FrameGenerationReturned({});')
with tempfile.TemporaryDirectory() as d:
    file=Path(d)/'spacing.cpp';file.write_text(h+body+driver);exe=file.with_suffix('')
    subprocess.run(['g++','-std=c++20','-Wall','-Werror','-O2',str(file),'-o',str(exe)],check=True)
    rows=[subprocess.check_output([str(exe),str(fps),str(m),str(s)],text=True).split()
          for fps in (5,6,8,9,10,12,15,20,30,40,60) for m in range(2,7) for s in range(7)]
    rows += [subprocess.check_output([str(exe),str(fps),str(m),"7"],text=True).split() for fps in (15,20,30,40,60) for m in range(2,7)]
    rows += [subprocess.check_output([str(exe),str(fps),str(m),str(s)],text=True).split() for fps in (10,20,30,60) for m in range(2,7) for s in (8,9,10)]
    rows += [subprocess.check_output([str(exe),str(fps),str(m),str(s)],text=True).split() for fps in (5,10,20,30,60) for m in range(2,7) for s in (11,12,13)]
for s,name in enumerate(('even-spacing','new-frame','new-frame-and-anchor','tv','game-thread','pause','test-present','isolated-hitch','source-arrives-during-timer','event-create-failure','multiwait-failure','nonblocking-present','regular-after-nonblocking','regular-after-test')):
    group=[r for r in rows if int(r[2])==s];print(name,'failures',sum(r[5]=='0' for r in group),'/',len(group))
for fps,m,s in [(5,2,0),(8,4,0),(20,3,2),(5,2,11),(10,2,12)]:
    print('example (fps,multiplier,test,wait_ms,expected_ms,pass)',next(r for r in rows if tuple(map(int,r[:3]))==(fps,m,s)))
raise SystemExit(any(r[5]=='0' for r in rows))
