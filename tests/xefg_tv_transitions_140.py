from cadence_140_fixture import *
marker_branch=function('        if (tv.scoped && current_tech->get_mode()==LowLatencyMode::XeLL)')
pre=pre.replace('static void note_tv_marker(', 'static InputResult Marker(const InputContext&,const MarkerParams&);static void note_tv_marker(',1)
bodies+='\nInputResult InputCommon::Marker(const InputContext& inputContext,const MarkerParams& marker_params){auto current_tech=InputCommon::currently_active_tech.load();void* pDevice=(void*)1;'+marker_branch+'return InputResult::Ok;}\n'

# Compose the actual generic/scoped dispatch branch with the unmodified generic
# XeLL::sleep -> xell_sleep path, then the real outer cadence pre/post bodies.
def block(text,signature):
 a=text.index(signature);b=text.index('{',a);e=b+1;n=1
 while n:
  n+=(text[e]=='{')-(text[e]=='}');e+=1
 return text[a:e]
xell=(r/'OptiScaler/low_latency/low_latency_tech/ll_xell.cpp').read_text()
pre='#include <chrono>\n#include <iostream>\n#include <filesystem>\n#include <cwchar>\n#include <functional>\n#define LOG_TRACE_LOWLATENCY(...)\n#define LOG_INFO(...) ((void)0)\n'+pre
# SleepRoute now also compiles the narrow pipelined-host branch. This fixture
# represents a game's TV input, so keep that host branch off and fail loudly if
# it is entered; its positive/negative paths belong to test_bridge_xell_sleep.py.
pre=pre.replace('struct InputContext{', 'enum class LowLatencyInput{OptiScaler};struct InputContext{LowLatencyInput caller=LowLatencyInput::OptiScaler;')
pre+=r'''
bool legacy_input_running=false;SleepMode legacy_sleep_mode{};
enum class FGOutput{XeFG};
struct State{FGOutput activeFgOutput=FGOutput::XeFG;bool reflexLimitsFps=false,rtssReflexInjection=false;static State& Instance(){static State state;return state;}};
struct Config{struct Number{int value_or_default(){return 0;}};Number FramerateLimit,FGXeFGDynamicMFG;static Config* Instance(){static Config config;return &config;}};
struct Util{static bool IsDx9BridgeHost(){return false;}static auto ExePath(){return std::filesystem::path("/fixture/game.exe");}};
const wchar_t* GetCommandLineW(){assert(false&&"host branch outside TV fixture");return L"";}
void* GetModuleHandleW(const wchar_t*){assert(false&&"host branch outside TV fixture");return nullptr;}
auto GetProcAddress(void*,const char*) -> void (*)(){assert(false&&"host branch outside TV fixture");return nullptr;}
void GetPrivateProfileStringW(const wchar_t*,const wchar_t*,const wchar_t*,wchar_t*,int,const char*){assert(false&&"host branch outside TV fixture");}
int _wcsicmp(const wchar_t*,const wchar_t*){assert(false&&"host branch outside TV fixture");return 0;}
'''
pre=pre.replace('virtual ~LowLatencyTech()=default;', 'virtual ~LowLatencyTech()=default;virtual void sleep(std::optional<uint32_t>){assert(false);}')
pre=pre.replace('struct XeLL:LowLatencyTech{',r'''struct XeLL:LowLatencyTech{
 std::atomic_bool retirement_pending=false;
 bool markers_only=false,forced_mode=false;uint64_t sleep_last_id=0,simulation_start_last_id=0;void* xell_context=(void*)1;
 std::vector<uint32_t> genericIds;
 bool is_enabled(){return true;}
 std::function<int(void*,uint32_t)> o_xellSleep=[this](void* context,uint32_t id){assert(context==xell_context);++sleeps;genericIds.push_back(id);return 0;};
 void SkipBridgeSleep(uint32_t){assert(false&&"host branch outside TV fixture");}
 void sleep(std::optional<uint32_t>) override;void xell_sleep(uint32_t);
''')
pre=pre.replace('static inline SleepMode gameMode;', 'static inline std::atomic<double> last_sleep_ms=0;static InputResult SleepRoute(const InputContext&,std::optional<uint32_t>);static inline SleepMode gameMode;')
bodies+='\n'+block(xell,'void XeLL::sleep(')+'\n'+block(xell,'void XeLL::xell_sleep(')
sleepBody=function('InputResult InputCommon::sleep(')
bodies+='\nInputResult InputCommon::SleepRoute(const InputContext& inputContext,std::optional<uint32_t> frame_id){'+block(sleepBody,'if (auto current_tech = currently_active_tech.load())')+'return InputResult::Ok;}\n'

test=r"""
void markers(uint32_t id){for(unsigned p=0;p<6;++p)InputCommon::note_tv_marker({}, {id,p},true);}
int main(int argc,char** argv){assert(argc==2);auto x=std::make_shared<XeLL>();InputCommon::currently_active_tech=x;
 TvCadence::Input i{};i.native2x=true;i.width=3840;i.height=2160;i.forceVsync=true;i.syncInterval=1;i.explicitCap=60;i.display=TvCadence::Rate{60000,1001};InputContext game;
 auto boundary=[&]{return InputCommon::begin_tv_cadence(i,11,7);};std::string which=argv[1];
 if(which=="first_entry"||which=="reentry"||which=="entry_no_sleep"||which=="entry_retry"||which=="reentry_retry") {
  if(which=="reentry"||which=="reentry_retry") {auto prior=boundary();InputCommon::end_tv_cadence(prior,true);prior=boundary();InputCommon::end_tv_cadence(prior,true);i.explicitCap=0;prior=boundary();InputCommon::end_tv_cadence(prior,true);assert(!InputCommon::tv_cadence_owns_cap());i.explicitCap=60;}
  const auto cpuBefore=FrameLimit::sleeps;
  if(which!="entry_no_sleep") {InputCommon::SleepRoute(game,7);assert(x->genericIds==std::vector<uint32_t>{7}&&x->sleep_last_id==7);}
  auto entry=boundary();const auto entryEpoch=tv.epoch;
  if(which=="entry_retry"||which=="reentry_retry") {
   InputCommon::end_tv_cadence(entry,false);assert(FrameLimit::sleeps==cpuBefore);
   entry=boundary();InputCommon::end_tv_cadence(entry,false);assert(FrameLimit::sleeps==cpuBefore);
   entry=boundary();assert(tv.epoch==entryEpoch&&x->genericIds==std::vector<uint32_t>{7}&&!tv.inputFrame);
  }
  InputCommon::end_tv_cadence(entry,true);InputCommon::end_tv_cadence(entry,true);
  assert(FrameLimit::sleeps==cpuBefore && "first/re-entered TV Present cannot add CPU sleep after possible generic delay");
  assert(tv.sourceTech.lock()==x&&tv.sourceEpoch==7&&!tv.inputFrame&&tv.quality==TvCadence::Quality::Missing);
  auto fresh=boundary();InputCommon::end_tv_cadence(fresh,true);InputCommon::end_tv_cadence(fresh,true);
  assert(FrameLimit::sleeps==cpuBefore+1 && "next fresh real frame must regain its CPU limiter exactly once");
  const auto slept=x->sleeps;InputCommon::SleepRoute(game,8);assert(x->sleeps==slept&&FrameLimit::sleeps==cpuBefore+1);
  std::cout<<which<<": generic sleeps="<<x->genericIds.size()<<", entry CPU waits=0, fresh CPU waits=1\n";
  return 0;
 }
 auto t=boundary();InputCommon::end_tv_cadence(t,true);
 assert(tv.plan.owner==TvCadence::Owner::Cpu);InputCommon::tv_sleep(game,x,1);markers(1);t=boundary();
 assert(tv.plan.owner==TvCadence::Owner::XeLL);
 if(which=="reset_marker") {x->during=[] {InputCommon::reset_tv_cadence();};InputCommon::Marker(game,{2,0});assert(tv.markerNext==0 && "late SDK marker completion cannot become new-epoch evidence");}
 if(which=="reset_cpu") {tv.failedSleep=true;t=boundary();InputCommon::reset_tv_cadence();InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==0 && "old CPU deadline cannot survive resize/context invalidation");}
 if(which=="same_slot") {InputCommon::tv_sleep(game,x,2);InputCommon::tv_sleep(game,x,3);assert(x->sleeps==1 && "distinct IDs cannot add a second sleep to the same real slot");}
 if(which=="failed_sleep") {x->failSleep=true;InputCommon::tv_sleep(game,x,2);assert(x->sleeps==1);t=boundary();InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==0 && "failed pre-simulation sleep cannot add CPU sleep after that same frame Present");t=boundary();InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==1);}
 if(which=="exit_after_sleep") {InputCommon::tv_sleep(game,x,2);i.dynamic=true;t=boundary();assert(InputCommon::tv_cadence_owns_cap() && "exit frame must suppress generic CPU after actual XeLL sleep");t=boundary();assert(!InputCommon::tv_cadence_owns_cap());}
 if(which=="external_after_cpu") {i.gameSleepFresh=false;tv.failedSleep=true;t=boundary();InputCommon::end_tv_cadence(t,true);assert(FrameLimit::sleeps==1);InputCommon::gameMode.minimum_interval_us=40000;InputCommon::tv_sleep(game,x,2);assert(x->sleeps==0 && "game cap handoff cannot duplicate already-owned CPU interval");}
}
"""
with tempfile.TemporaryDirectory() as t:
 p=Path(t);(p/'x.cpp').write_text(pre+'#include <string>\n'+bodies+test)
 subprocess.run(['g++','-std=c++20','-Wall','-Wextra','-Werror','-I',str(r),str(p/'x.cpp'),'-o',str(p/'x')],check=True)
 failed=[]
 for case in ['first_entry','reentry','entry_no_sleep','entry_retry','reentry_retry','reset_marker','reset_cpu','same_slot','failed_sleep','exit_after_sleep','external_after_cpu']:
  result=subprocess.run([str(p/'x'),case],capture_output=True,text=True,timeout=10)
  print(case,result.returncode,result.stdout.strip(),result.stderr.strip())
  if result.returncode:failed.append(case)
 assert not failed,failed
print('PASS actual ownership transition regressions')
