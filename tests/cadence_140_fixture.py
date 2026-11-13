"""Production cadence extraction and OS/provider doubles shared by focused CPU tests."""
from pathlib import Path
import subprocess,tempfile
r=Path(__file__).resolve().parents[1]
s=(r/'OptiScaler/low_latency/input/input_common.cpp').read_text()
def function(sig):
 a=s.index(sig);b=s.index('{',a);e=b+1;n=1
 while n:
  n+=(s[e]=='{')-(s[e]=='}');e+=1
 return s[a:e]
a=s.index('namespace\n{\nstruct TvState');b=s.index('bool InputCommon::tv_cadence_profile',a)
bodies=s[a:b]+'\n'.join(function(sig) for sig in ['const char* InputCommon::tv_cadence_diagnostic','bool InputCommon::tv_cadence_profile','bool InputCommon::tv_cadence_owns_cap','void InputCommon::reset_tv_cadence','uint64_t InputCommon::begin_tv_cadence','void InputCommon::end_tv_cadence','void InputCommon::note_tv_marker','std::optional<InputResult> InputCommon::tv_sleep'])
pre=r'''#include "OptiScaler/misc/TvCadence.h"
#include <cassert>
#include <memory>
#include <atomic>
#include <mutex>
#include <functional>
#include <utility>
#include <vector>
struct LARGE_INTEGER{long long QuadPart;};uint64_t clockTicks=0;void QueryPerformanceCounter(LARGE_INTEGER* p){p->QuadPart=clockTicks;}void QueryPerformanceFrequency(LARGE_INTEGER* p){p->QuadPart=10000000;}
struct SleepMode{bool low_latency_enabled=true;uint32_t minimum_interval_us=0;};
enum class LowLatencyMode{None,XeLL,Reflex};enum class InputResult{Ok,GenericError};
struct MarkerParams{uint64_t frame_id;unsigned marker_type;};
struct InputContext{bool localContext=false,noFrameId=false;};
struct LowLatencyTech{virtual ~LowLatencyTech()=default;LowLatencyMode get_mode(){return LowLatencyMode::XeLL;}};
struct XeLL:LowLatencyTech{
 struct CheckedResult{int result=-1;bool called=false;bool accepted()const{return result==0;}};
 unsigned sleeps=0;bool failMode=false,failClear=false,failSleep=false;std::vector<unsigned> modes;std::function<void()> during;
 bool HasAcceptedInterval(uint32_t interval){return !modes.empty()&&modes.back()==interval&&!failMode;}
 CheckedResult TryApplySleepMode(const SleepMode& m){modes.push_back(m.minimum_interval_us);if(during){auto f=std::exchange(during,{});f();}return {(failMode||(failClear&&m.minimum_interval_us==0))?-1:0,true};}
 CheckedResult TryMarker(void*,const MarkerParams&){if(during){auto f=std::exchange(during,{});f();}return {0,true};}
 TvCadence::Quality CheckedQuality(uint32_t){return TvCadence::Quality::Missing;}
 CheckedResult TrySleep(uint32_t){++sleeps;return {failSleep?-1:0,true};}void InvalidateCheckedMode(){}
};
struct FrameLimit{static inline unsigned sleeps=0;static void sleepUntilQpc(uint64_t d,uint64_t){++sleeps;clockTicks=d;}};
struct InputCommon{
 static inline std::atomic<std::shared_ptr<LowLatencyTech>> currently_active_tech;
 static inline SleepMode gameMode;static inline unsigned activeInput=0;static inline LowLatencyMode activeOutput=LowLatencyMode::XeLL;
 static inline bool xefg_uses_output_xell=true;static inline std::atomic_uint64_t last_present_start_frame_id=0;static inline std::atomic_uint32_t fps_limit_interval_us=0;
 static SleepMode get_sleep_copy(unsigned){return gameMode;}
 static void note_tv_marker(const InputContext&,const MarkerParams&,bool,TvCadence::Quality,uint64_t);
 static void note_tv_marker(const InputContext&,const MarkerParams&,bool,TvCadence::Quality=TvCadence::Quality::Missing);
 static const char* tv_cadence_diagnostic();static bool tv_cadence_profile();static bool tv_cadence_owns_cap();static void reset_tv_cadence();
 static uint64_t begin_tv_cadence(TvCadence::Input,uintptr_t,uint64_t);static void end_tv_cadence(uint64_t,bool);
 static std::optional<InputResult> tv_sleep(const InputContext&,const std::shared_ptr<LowLatencyTech>&,std::optional<uint32_t>);
};
'''

bodies+="\nvoid InputCommon::note_tv_marker(const InputContext& input,const MarkerParams& marker,bool accepted,TvCadence::Quality quality){note_tv_marker(input,marker,accepted,quality,tv.epoch); }\n"
