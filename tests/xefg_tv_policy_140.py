"""Execute the generic mode priority decision and guard generated cadence updates."""
from pathlib import Path
import subprocess,tempfile
r=Path(__file__).resolve().parents[1]
s=(r/'OptiScaler/low_latency/input/input_common.cpp').read_text()
def function(sig):
 a=s.index(sig);b=s.index('{',a);e=b+1;n=1
 while n:
  n+=(s[e]=='{')-(s[e]=='}');e+=1
 return s[a:e]
pre=r'''#include <atomic>
#include <cassert>
#include <cstdint>
enum class LowLatencyMode{XeLL,Reflex};enum class LowLatencyInput{None,OptiScaler};
struct SleepMode{uint32_t minimum_interval_us=0;};
struct LowLatencyTech{SleepMode mode;LowLatencyMode output=LowLatencyMode::XeLL;int calls=0;LowLatencyMode get_mode(){return output;}void set_sleep_mode(SleepMode* p){mode=*p;++calls;}};
struct{bool scoped=false;}tv;
struct InputCommon{static inline bool legacy_input_running=false;static inline LowLatencyInput activeInput=LowLatencyInput::None;static inline SleepMode legacy_sleep_mode,gameMode;static inline std::atomic_uint32_t fps_limit_interval_us=16667;static SleepMode get_sleep_copy(LowLatencyInput){return gameMode;}static bool tv_cadence_profile(){return tv.scoped;}static void apply_sleep_mode(LowLatencyTech*);};
'''
test=r'''int main(){LowLatencyTech t;InputCommon::gameMode.minimum_interval_us=40000;InputCommon::apply_sleep_mode(&t);assert(t.mode.minimum_interval_us==40000 && "explicit game SDK cap must outrank mod interval");InputCommon::gameMode.minimum_interval_us=0;InputCommon::apply_sleep_mode(&t);assert(t.mode.minimum_interval_us==16667);tv.scoped=true;auto calls=t.calls;InputCommon::apply_sleep_mode(&t);assert(t.calls==calls);t.output=LowLatencyMode::Reflex;InputCommon::fps_limit_interval_us=0;InputCommon::gameMode.minimum_interval_us=40000;InputCommon::apply_sleep_mode(&t);assert(t.mode.minimum_interval_us==40000&&t.calls==calls+1);}
'''
provider=(r/'OptiScaler/framegen/xefg/XeFG_Dx12.cpp').read_text()
a=provider.index('    switch (Config::Instance()->FTInput.value_or_default())');b=provider.index('    // Report what the provider actually got',a)
pre+=r'''enum class FrameTimeSource{Input,Opti,Zero};
struct Config{struct{FrameTimeSource mode=FrameTimeSource::Input;FrameTimeSource value_or_default(){return mode;}}FTInput;static Config* Instance(){static Config c;return &c;}};
float sample(bool profile,FrameTimeSource source){tv.scoped=profile;Config::Instance()->FTInput.mode=source;
struct{float frameRenderTime=-1;}constData;struct{float lastFGFrameTime=33.5f;}state;double frameRenderTime=30.5;
'''+provider[a:b]+'return constData.frameRenderTime;}\n'
test=test.replace('int main(){','int main(){assert(sample(true,FrameTimeSource::Input)==0);assert(sample(false,FrameTimeSource::Input)==30.5f);assert(sample(true,FrameTimeSource::Opti)==33.5f);assert(sample(true,FrameTimeSource::Zero)==0);tv.scoped=false;')
with tempfile.TemporaryDirectory() as t:
 p=Path(t);(p/'x.cpp').write_text(pre+function('void InputCommon::apply_sleep_mode(')+test)
 subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror',str(p/'x.cpp'),'-o',str(p/'x')],check=True)
 subprocess.run([str(p/'x')],check=True)
update=function('void InputCommon::update()')
assert update.index('current_tech->set_low_latency_override')<update.index('if (tv.scoped) return;')<update.index('++presents_without_input')
assert update.index('++present_count')<update.index('if (tv.scoped) return;')
assert 'tv.serial' not in update
print('PASS actual generic game-cap priority; scoped XeLL setter guard; other backend forwarding; actual frameRenderTime Input/Opti/Zero selection; supplemental generated-counter/override boundary audit')
