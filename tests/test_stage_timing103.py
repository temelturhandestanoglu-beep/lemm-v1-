#!/usr/bin/env python3
"""Exercise the portable production stage journal, including blocked and throwing calls."""
import argparse,json,subprocess,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);a=p.parse_args()
a.out=a.out.resolve();a.out.mkdir(parents=True,exist_ok=True)
source=r'''
#include "OptiScaler/misc/StageTiming103.h"
#include <cassert>
#include <thread>
#include <condition_variable>
#include <vector>
#include <cstdio>
using namespace Lemmylevni::Diagnostics::Stage103;
std::vector<Sample> events;
std::mutex eventsMutex;
void Sink(const Sample& s){std::lock_guard lock(eventsMutex);events.push_back(s);}
int main(){
 SetObserver(Sink);assert(Read(Kind::ProviderDestroy).phase==Phase::Unseen);
 {
  Scope running(Kind::ProviderDestroy,"fixture.destroy",123,Domain::XeFG);
  const auto state=Read(Kind::ProviderDestroy);
  assert(state.phase==Phase::Running&&!state.hasResult&&state.owner==123&&state.serial);
  std::this_thread::sleep_for(std::chrono::milliseconds(2));
  assert(Read(Kind::ProviderDestroy).elapsedMs>=1);
  running.Returned(0,true);
 }
 auto done=Read(Kind::ProviderDestroy);assert(done.phase==Phase::Returned&&done.hasResult&&done.success&&done.result==0&&done.durationMs>=1);
 const auto previousEvents=events.size();
 {Scope failed(Kind::FenceWait,"fixture.wait",456,Domain::Win32Wait);failed.Returned(258,false);failed.Returned(0,true);}
 assert(events.size()==previousEvents+2);auto fail=Read(Kind::FenceWait);assert(fail.result==258&&!fail.success);
 try{Scope throwing(Kind::HostSdk,"fixture.throw",789,Domain::NGX,Use::First);throw 9;}catch(int){}
 auto threw=Read(Kind::HostSdk);assert(threw.phase==Phase::Exception&&!threw.hasResult&&threw.use==Use::First);
 {Scope notReturned(Kind::SwapchainRelease,"fixture.unreturned",123,Domain::ComRefcount);}
 assert(Read(Kind::SwapchainRelease).phase==Phase::NotReturned&&!Read(Kind::SwapchainRelease).hasResult);
 std::mutex mutex;std::condition_variable changed;bool entered=false,finish=false;
 std::thread older([&]{Scope old(Kind::HostSdk,"fixture.blocked",111,Domain::NGX);
  {std::lock_guard lock(mutex);entered=true;}changed.notify_all();
  std::unique_lock lock(mutex);changed.wait(lock,[&]{return finish;});old.Returned(1,true);
 });
 {std::unique_lock lock(mutex);changed.wait(lock,[&]{return entered;});}
 assert(Read(Kind::HostSdk).phase==Phase::Running&&!Read(Kind::HostSdk).hasResult);
 std::uint64_t current=0;
 {Scope newer(Kind::HostSdk,"fixture.newer",222,Domain::FFX,Use::Subsequent);newer.Returned(7,false);current=Read(Kind::HostSdk).serial;}
 {std::lock_guard lock(mutex);finish=true;}changed.notify_all();older.join();
 const auto newest=Read(Kind::HostSdk);assert(newest.serial==current&&newest.owner==222&&newest.result==7&&newest.use==Use::Subsequent);
 const auto stats=Statistics(Kind::HostSdk);assert(stats.entered==3&&stats.returned==2&&stats.failed==1&&stats.exceptions==1);
 for(int i=0;i<1000;++i){Scope bounded(Kind::FenceWait,"fixture.bounded",1,Domain::Win32Wait);bounded.Returned(0,true);}
 assert(ReadAll().size()==static_cast<std::size_t>(Kind::Count));
 for(const auto& event:events)if(event.phase!=Phase::Returned)assert(!event.hasResult);
 std::puts("PASS stage journal: actual durations, running/returned failure/exception/not-returned, two events per span, concurrent latest identity and bounded snapshots");
}
'''
cpp=a.out/'stage.cpp';exe=a.out/'stage';cpp.write_text(source)
command=['g++','-std=c++20','-O1','-Wall','-Wextra','-Werror','-pthread','-I'+str(ROOT),str(cpp),'-o',str(exe)]
compiled=subprocess.run(command,capture_output=True,text=True);(a.out/'compile.log').write_text(compiled.stdout+compiled.stderr)
r=compiled if compiled.returncode else subprocess.run([str(exe)],capture_output=True,text=True,timeout=15)
(a.out/'run.log').write_text(r.stdout+r.stderr);print(r.stdout+r.stderr,end='')
if r.returncode:raise SystemExit(r.returncode)
# Execute the real Windows adapter/JSON formatter with only OS/logger boundaries
# injected. Pinned Windows TU syntax is a separate check, not this CPU fixture.
(a.out/'windows.h').write_text(r'''
#pragma once
#include <cstdint>
#include <cstdlib>
#include <cstring>
using DWORD=std::uint32_t;
struct LARGE_INTEGER{long long QuadPart;};
inline DWORD nativeLastError=7;
inline DWORD GetLastError(){return nativeLastError;}
inline void SetLastError(DWORD value){nativeLastError=value;}
inline DWORD GetEnvironmentVariableA(const char* name,char* out,DWORD size){
 nativeLastError=33;const char* value=std::getenv(name);if(!value)return 0;
 const auto n=std::strlen(value);if(n<size)std::memcpy(out,value,n+1);return static_cast<DWORD>(n);
}
inline DWORD GetCurrentProcessId(){nativeLastError=44;return 23;}
inline DWORD GetCurrentThreadId(){nativeLastError=55;return 34;}
inline bool QueryPerformanceCounter(LARGE_INTEGER* out){static long long ticks=16;out->QuadPart=++ticks;nativeLastError=66;return true;}
''')
(a.out/'SysUtils.h').write_text('#pragma once\n#define LOG_INFO(format,payload) Capture(payload)\n')
win=a.out/'native.cpp';binary=a.out/'native'
win.write_text(r'''
#include <cstdio>
void Capture(const char*);
#define _WIN32 1
#include "OptiScaler/misc/StageTiming103.h"
#include <cassert>
void Capture(const char* text){std::puts(text);SetLastError(77);}
int main(){
 using namespace Lemmylevni::Diagnostics::Stage103;
 {
  NativeScope scope(Kind::ProviderDestroy,"fixture.\"\\\n",123,Domain::XeFG,Use::First);
  assert(GetLastError()==7);
  SetLastError(19);scope.Returned(0,true);assert(GetLastError()==19);
 }
 const auto sample=Read(Kind::ProviderDestroy);
 assert(sample.phase==Phase::Returned && sample.pid==23 && sample.threadId==34);
 assert(sample.qpcStart==17 && sample.qpcEnd==18 && GetLastError()==19);
}
''')
wincommand=['g++','-std=c++20','-O1','-Wall','-Wextra','-Werror','-I'+str(a.out),'-I'+str(ROOT),str(win),'-o',str(binary)]
wc=subprocess.run(wincommand,capture_output=True,text=True);(a.out/'native-compile.log').write_text(wc.stdout+wc.stderr)
if wc.returncode:print(wc.stderr);raise SystemExit(wc.returncode)
for flag in ('0','1'):
 wr=subprocess.run([str(binary)],capture_output=True,text=True,env={**os.environ,'LEMMYLEVNI_STABILITY_TRACE':flag},timeout=10)
 (a.out/('native-'+flag+'.log')).write_text(wr.stdout+wr.stderr)
 if wr.returncode:print(wr.stdout+wr.stderr);raise SystemExit(wr.returncode)
 records=[json.loads(line) for line in wr.stdout.splitlines()]
 assert len(records)==(2 if flag=='1' else 0)
 if records:
  start,end=records
  assert start['phase']=='running' and start['qpcStart']==17 and start['qpcEnd'] is None and start['durationMs'] is None
  assert start['nativeResult'] is None and start['success'] is None
  assert end['phase']=='returned' and end['qpcEnd']==18 and end['durationMs']>=0 and end['nativeResult']==0 and end['success'] is True
  assert start['spanId']==end['spanId'] and start['pid']==23 and start['threadId']==34
  assert start['site']=='fixture."\\' and start['owner']=='0x7b'
  assert start['firstUse'] is True and end['firstUse'] is True
print('PASS Windows adapter with injected OS/logger boundary: opt-in start/end JSON, escaped site, platform QPC/PID/thread and preserved last-error')
(a.out/'results.json').write_text(json.dumps(dict(passed=True,compile_command=command,native_adapter_compile=wincommand,
 physical_gpu=False,windows_executed=False,native_adapter='production formatter/platform adapter with injected OS boundary'),indent=2)+'\n')
