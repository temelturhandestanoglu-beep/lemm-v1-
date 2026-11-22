from pathlib import Path
import subprocess,tempfile
r=Path(__file__).resolve().parents[1]
def function(s,sig):
 a=s.index(sig);b=s.index('{',a);e=b+1;n=1
 while n:
  n+=(s[e]=='{')-(s[e]=='}');e+=1
 return s[a:e]
s=(r/'OptiScaler/low_latency/low_latency_tech/ll_xell.cpp').read_text(encoding='utf-8-sig')
body=function(s,'void XeLL::set_sleep_mode(')
pre=r'''#include <cstdint>
#include <cassert>
struct SleepMode{bool low_latency_enabled=false,low_latency_boost=false;uint32_t minimum_interval_us=16683;};
struct xell_sleep_params_t{uint32_t bLowLatencyMode=0,minimumIntervalUs=0,bLowLatencyBoost=0;};
constexpr int XELL_RESULT_SUCCESS=0;
struct Config{struct Opt{bool value_or_default(){return false;}}ForceXeLL;static Config* Instance(){static Config c;return &c;}};
struct XeLL{bool low_latency_enabled=false,forced_mode=true;int xell_context=1,calls=0;uint32_t last_low_latency_mode=UINT32_MAX,last_minimum_interval_us=UINT32_MAX,last_low_latency_boost=UINT32_MAX;
 bool is_enabled(){return true;}int o_xellSetSleepMode(int,xell_sleep_params_t*){++calls;return -1;}void set_sleep_mode(SleepMode*);};
'''
if 'TryApplySleepMode' not in s:
 with tempfile.TemporaryDirectory() as t:
  p=Path(t);(p/'x.cpp').write_text(pre+body+'\nint main(){XeLL x;SleepMode m;x.set_sleep_mode(&m);x.set_sleep_mode(&m);assert(x.calls==2 && "failed XeLL mode must be retried, never cached as successful");}')
  subprocess.run(['g++','-std=c++20',str(p/'x.cpp'),'-o',str(p/'x')],check=True)
  subprocess.run([str(p/'x')],check=True)
else:
 bodies='\n'.join(function(s,sig) for sig in ['void XeLL::set_sleep_mode(', 'void XeLL::InvalidateCheckedMode(', 'bool XeLL::HasAcceptedInterval(', 'XeLL::CheckedResult XeLL::TryApplySleepMode(', 'XeLL::CheckedResult XeLL::TrySleep(', 'XeLL::CheckedResult XeLL::TryMarker(', 'TvCadence::Quality XeLL::CheckedQuality('])
 pre=r'''#include "OptiScaler/misc/TvCadence.h"
#include <cassert>
#include <mutex>
#include <atomic>
#include <functional>
using xell_result_t=int;using xell_context_handle_t=void*;using IUnknown=void;using xell_latency_marker_type_t=int;
constexpr int XELL_RESULT_SUCCESS=0,XELL_RESULT_ERROR_UNKNOWN=-1;
constexpr int XELL_SIMULATION_START=0,XELL_SIMULATION_END=1,XELL_RENDERSUBMIT_START=2,XELL_RENDERSUBMIT_END=3,XELL_PRESENT_START=4,XELL_PRESENT_END=5;
struct SleepMode{bool low_latency_enabled=true,low_latency_boost=false;uint32_t minimum_interval_us=16683;};
struct MarkerParams{uint64_t frame_id;unsigned marker_type;};
struct xell_sleep_params_t{uint32_t bLowLatencyMode=0,minimumIntervalUs=0,bLowLatencyBoost=0;};
struct Config{struct Opt{bool value_or_default(){return false;}}ForceXeLL;static Config* Instance(){static Config c;return &c;}};
struct XeLL{
 std::atomic_bool retirement_pending=false;
 struct CheckedResult{int result=-1;bool called=false,currentEpoch=false;bool accepted()const{return currentEpoch&&result==0;}};
 std::mutex checked_mutex;uint64_t checked_epoch=1,checked_mode_epoch=0;bool checked_busy=false;std::optional<uint32_t> checked_last_sleep;TvCadence::Evidence checked_evidence;
 bool low_latency_enabled=false,forced_mode=true,markers_only=false;void* xell_context=(void*)1;
 uint32_t last_low_latency_mode=UINT32_MAX,last_minimum_interval_us=UINT32_MAX,last_low_latency_boost=UINT32_MAX;
 bool is_enabled(){return true;}
 std::function<int(void*,xell_sleep_params_t*)> o_xellSetSleepMode;
 std::function<int(void*,uint32_t)> o_xellSleep;
 std::function<int(void*,uint32_t,int)> o_xellAddMarkerData;
 void set_sleep_mode(SleepMode*);void InvalidateCheckedMode();bool HasAcceptedInterval(uint32_t);CheckedResult TryApplySleepMode(const SleepMode&);CheckedResult TrySleep(uint32_t);CheckedResult TryMarker(void*,const MarkerParams&);TvCadence::Quality CheckedQuality(uint32_t);
};
'''
 test=r'''int main(){XeLL x;SleepMode m;int modes=0,sleeps=0,markers=0;bool fail=true;
 x.o_xellSetSleepMode=[&](void*,xell_sleep_params_t*){++modes;return fail?-1:0;};
 x.o_xellSleep=[&](void*,uint32_t id){assert(id==0||id==42||id==43);++sleeps;return fail?-1:0;};
 x.o_xellAddMarkerData=[&](void*,uint32_t id,int){++markers;assert(x.CheckedQuality(id)!=TvCadence::Quality::SdkAccepted);return fail?-1:0;};
 x.set_sleep_mode(&m);x.set_sleep_mode(&m);assert(modes==2);assert(!x.TrySleep(0).called);fail=false;
 assert(x.TryApplySleepMode(m).called);assert(x.TryApplySleepMode(m).accepted()&&!x.TryApplySleepMode(m).called);assert(modes==3);assert(x.HasAcceptedInterval(16683));assert(!x.HasAcceptedInterval(40000));
 assert(x.TrySleep(0).accepted());assert(!x.TrySleep(0).called);assert(sleeps==1);
 for(unsigned n=0;n<6;++n)assert(x.TryMarker((void*)1,{0,n}).accepted());assert(markers==6);assert(x.CheckedQuality(0)==TvCadence::Quality::SdkAccepted);
 x.InvalidateCheckedMode();assert(x.CheckedQuality(0)==TvCadence::Quality::Missing);assert(!x.TrySleep(42).called);assert(!x.HasAcceptedInterval(16683));x.TryApplySleepMode(m);fail=true;
 assert(x.TrySleep(42).called);assert(!x.TrySleep(42).called);assert(x.CheckedQuality(42)==TvCadence::Quality::Missing);
 fail=false;assert(x.TrySleep(43).accepted());for(unsigned n=0;n<6;++n){fail=n==2;x.TryMarker((void*)1,{43,n});}assert(x.CheckedQuality(43)==TvCadence::Quality::Missing);
 fail=false;x.InvalidateCheckedMode();x.o_xellSetSleepMode=[&](void*,xell_sleep_params_t*){x.InvalidateCheckedMode();return 0;};assert(!x.TryApplySleepMode(m).accepted());assert(!x.TrySleep(42).called);
 }
'''
 with tempfile.TemporaryDirectory() as t:
  p=Path(t);(p/'x.cpp').write_text(pre+bodies+test)
  subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-Wno-misleading-indentation','-I',str(r),str(p/'x.cpp'),'-o',str(p/'x')],check=True)
  subprocess.run([str(p/'x')],check=True,timeout=10)
 print('PASS actual checked XeLL setter retry/cache, duplicate sleep, ID zero, failed sleep/marker, pending phase and callback epoch invalidation')
