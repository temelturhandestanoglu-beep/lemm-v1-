"""Run the exact production present-spacing block with real Win32 timers and a signalled source frame."""
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[2]
overlay=(root/'OptiScaler/menu/menu_overlay_dx.cpp').read_text()
body=overlay[overlay.index('static std::atomic<DWORD> _fgGameThread'):overlay.index('void MenuOverlayDx::SpaceFrameGeneration()')]
util=(root/'OptiScaler/Util.cpp').read_text()
clock=util[util.index('double Util::MillisecondsNow()'):util.index('std::filesystem::path Util::ExePath()')]
header=r"""
#define NOMINMAX
#include <windows.h>
#include <dxgi.h>
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <thread>
#include <vector>
struct FG{UINT count=1;UINT GetInterpolatedFrameCount(){return count;}} fg;
struct State{int* currentFGSwapchain;FG* currentFG;static State& Instance(){static int ptr;static State s{&ptr,&fg};return s;}};
namespace InputCommon{bool tv_cadence_profile(){return false;}}
namespace MenuOverlayDx{void FrameGenerationPresent(bool);void SpaceFrameGenerationPresent(UINT);}
namespace Util{double MillisecondsNow();}
"""
driver=r"""
double percentile(std::vector<double> samples,double q){
 std::sort(samples.begin(),samples.end());
 return samples[size_t(std::ceil(samples.size()*q))-1];
}
int main(){
 HANDLE start=CreateEventW(nullptr,FALSE,FALSE,nullptr),done=CreateEventW(nullptr,FALSE,FALSE,nullptr);
 if(!start||!done)return 2;
 std::atomic<bool> stop=false,entered=false;
 double entry=0.,finish=0.;
 std::thread worker([&]{
   while(WaitForSingleObject(start,10000)==WAIT_OBJECT_0&&!stop.load()){
     entry=Util::MillisecondsNow();entered=true;
     MenuOverlayDx::SpaceFrameGenerationPresent(0);
     finish=Util::MillisecondsNow();SetEvent(done);
   }
 });
 _fgGameThread=GetCurrentThreadId();_fgSpacingUntilMs=Util::MillisecondsNow()+120000;
 int failures=0;std::vector<double> interrupted,spacing;
 for(int mode=0;mode<2;++mode){
  for(int fps:{5,8,12,20,30,60})for(int multiplier:{2,4,6})for(int trial=0;trial<4;++trial){
   fg.count=multiplier-1;
   const double period=1000./fps;
   // Feed deterministic capture timestamps. All generated waits and wakeups below use the OS clock.
   _fgPeriodMs=0.;_fgLastIntervalMs=0.;
   for(int i=0;i<3;++i){_fgReturnedMs=Util::MillisecondsNow()-period;MenuOverlayDx::FrameGenerationPresent(false);}
   MenuOverlayDx::SpaceFrameGenerationPresent(0);
   const double anchored=Util::MillisecondsNow();entered=false;SetEvent(start);
   double arrival=0.;
   if(mode==1){
     const double deadline=Util::MillisecondsNow()+2000.;
     while(!entered.load()&&Util::MillisecondsNow()<deadline)SwitchToThread();
     if(!entered.load())++failures;
     Sleep(1);
     arrival=Util::MillisecondsNow();MenuOverlayDx::FrameGenerationPresent(false);
     MenuOverlayDx::SpaceFrameGenerationPresent(0);
   }
   if(WaitForSingleObject(done,2000)!=WAIT_OBJECT_0){std::fprintf(stderr,"worker timeout\n");std::terminate();}
   if(mode==0)spacing.push_back(finish-anchored-period/multiplier);
   else if(arrival<finish&&entry<arrival)interrupted.push_back(finish-arrival);
  }
 }
 stop=true;SetEvent(start);worker.join();CloseHandle(start);CloseHandle(done);
 if(spacing.empty()||interrupted.empty())return 2;
 std::printf("actual_win32_waits spacing_cases=%zu target_error_ms_p50=%.3f p95=%.3f max=%.3f\n",
              spacing.size(),percentile(spacing,.50),percentile(spacing,.95),percentile(spacing,1));
 std::printf("actual_win32_interrupts eligible=%zu source_notification_to_worker_return_ms_p50=%.3f p95=%.3f max=%.3f\n",
              interrupted.size(),percentile(interrupted,.5),percentile(interrupted,.95),percentile(interrupted,1));
 return failures!=0;
}
"""
with tempfile.TemporaryDirectory() as tmp:
    file=Path(tmp)/'pacing.cpp'
    probe = driver if '_fgLastIntervalMs' in body else driver.replace('_fgLastIntervalMs=0.;', '')
    file.write_text(header+clock+body+probe)
    subprocess.run(['cl','/nologo','/std:c++20','/O2','/EHsc',str(file)],cwd=tmp,check=True)
    subprocess.run([str(file.with_suffix('.exe'))],cwd=tmp,check=True,timeout=90)
