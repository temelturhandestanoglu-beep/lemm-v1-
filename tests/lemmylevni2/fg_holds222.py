"""Regression check for the 5-holds-in-10s contract. Run from a pinned repo root."""
import argparse
import csv
from pathlib import Path
import subprocess
import tempfile

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out', type=Path, required=True)
args = parser.parse_args()
root = Path.cwd()
p = root / 'tests/lemmylevni2/openfg_latency221.py'
scope = {'__file__': str(p)}
setup, sep, _ = p.read_text(encoding='utf-8').partition('with tempfile.TemporaryDirectory() as ')
assert sep
exec(compile(setup, str(p), 'exec'), scope)
cpp = scope['cpp'].split('namespace MenuCommon')[0]
part, function = scope['part'], scope['function']
opti, pacer, driver = scope['opti'], scope['pacer'], scope['driver']
ll = opti / 'low_latency/low_latency_tech'
header = (ll/'ll_antilag2.h').read_text(encoding='utf-8-sig')
base = (ll/'low_latency_tech.h').read_text(encoding='utf-8-sig')
cfg = (opti/'Config.h').read_text(encoding='utf-8-sig')

# Use public sleep and the in-game setting, not a direct al2_sleep call.
decl = (part(base,'enum class CallSpot','struct SleepParams')
        + part(base,'struct SleepMode','enum class MarkerType')
        + part(cfg,'enum class ForceReflex','enum class LFXMode'))
fields = (part(base,'CallSpot current_call_spot','bool effective_fg_state')
          + part(header,'uint32_t minimum_interval_us','const uint64_t call_spot_switch_threshold')
          + part(header,'bool is_enabled()','void get_sleep_status').replace(' override','')
          + part(header,'void set_sleep_mode','void set_marker').replace(' override',''))
cpp = cpp.replace('struct AntiLag2{',decl+'struct AntiLag2{')
cpp = cpp.replace(part(cpp,'int minimum_interval_us','HRESULT al2_sleep();'),fields)
cpp += part(driver,'void AntiLag2::set_sleep_mode','void AntiLag2::set_marker')

# Use the exact rolling median block and status reporter. The brake is off.
median = (part(pacer,'double Ms(Clock::duration d)','\n') + '\n'
          + part(pacer,'Clock::time_point _lastEvaluate','std::atomic<UINT> _slPresents')
          + 'void BrakeCheck(Clock::time_point,double){}\n'
          + 'void evaluate(){auto _readyTime=Clock::now();\n'
          + part(pacer,'if (_lastEvaluate.time_since_epoch()', '// a growth of the brake')
          + '_lastEvaluate = _readyTime;}\n'
          + 'double PacerRealInterval(){return _frameInterval;}\n')
status = ('std::mutex s_al2Mutex; std::string s_al2Why;\n'
          + function(pacer, 'void PacerAntiLagAt4X(int state, const char* why)').replace(
              'const char* why)', 'const char* why=nullptr)'))
cpp = cpp.replace(part(cpp,'int state=-1;', 'void PacerFrameStart'),status+median)
cpp = '#include <mutex>\n#include <optional>\n' + cpp
# Fake DX12 always succeeds. Record what the product actually asks it to do.
cpp = cpp.replace('bool observed=false;', 'int updates=0; bool observed=false;')
cpp = cpp.replace('limit=fps;observed=enable;Clock::time+=', '++updates;limit=fps;observed=enable;if(enable)Clock::time+=')
cpp += r'''
int main(int argc,char** argv){
 using namespace OpenFG;
 const int x=std::stoi(argv[1]), gap=std::stoi(argv[2]), delay=std::stoi(argv[3]);
 const bool opt=std::stoi(argv[4]);
 Config::Instance()->OpenFGAntiLagAt4X.on=opt;
 AntiLag2 al;
 SleepMode settings{true,false,0,false,false};
 al.set_sleep_mode(&settings);
 s_gameFrames=ReflexHooks::n=x-1;
 auto anchor=Clock::now()+256ms;
 auto frame=[&](int t,int ms){
     auto at=anchor+std::chrono::milliseconds(t);
     assert(at>=Clock::now());
     Clock::time=at;
     NoteOwnPresent(Clock::now());
     lag=ms;
     int previous=updates;
     al.sleep(std::nullopt);
     assert(updates==previous+1 && limit==0 && answer==0);
     evaluate();
     return (Clock::now()-at).count();
 };
 for(int t=-256;t<0;t+=16) frame(t,0);
 puts("x,gap_ms,delay_if_enabled_ms,opt_in,event,at_ms,median_ms,requested,sdk_answer,enable,virtual_us,status,next_enable,expected_status,expected_next_enable,updates,result");
 for(int j=1;j<=7;++j){
     int t=(j-1)*gap;
     auto median=PacerRealInterval();
     assert(median==16);
     auto elapsed=frame(t,delay);
     int eventOn=observed, code=PacerAntiLagStatus();
     frame(t+32,0);
     int next=observed;
     // Gold cases: auto off, equal to the threshold, outside window, five in window.
     bool guard=opt && delay==25 && gap<=2000;
     int want= !opt ? 0 : (guard && j>=5 ? 2 : 1);
     bool ok=code==want && next==(want==1) && eventOn==(opt && (!guard || j<=5));
     printf("%d,%d,%d,%d,%d,%d,%.0f,%d,%d,%d,%lld,%d,%d,%d,%d,%d,%s\n",x,gap,delay,opt,j,t,median,
            al.is_enabled(),answer,eventOn,(long long)elapsed,code,next,want,want==1,updates,ok?"PASS":"FAIL");
     for(int s=48;s<gap;s+=16) frame(t+s,0);
 }
}
'''
rows = []
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'probe'
    subprocess.run(['g++','-std=c++20','-I',root,'-O1','-x','c++','-','-o',exe],input=cpp,text=True,check=True)
    for x in (4,5,6):
        for gap,delay,opt in [(160,25,1),(2000,25,1),(2000,24,1),(2512,25,1),(2000,25,0)]:
            data = subprocess.check_output([exe,*map(str,(x,gap,delay,opt))],text=True)
            cases=list(csv.DictReader(data.splitlines()))
            assert len(cases)==7
            rows.extend(cases)
with args.out.open('w',encoding='utf-8',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=rows[0])
    writer.writeheader()
    writer.writerows(rows)
n=sum(r['result']=='FAIL' for r in rows)
print(f'{args.out}: {len(rows)} observations, {n} failures')
raise SystemExit(int(bool(n)))
