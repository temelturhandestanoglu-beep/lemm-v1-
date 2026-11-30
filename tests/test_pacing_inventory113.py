#!/usr/bin/env python3
"""Execute update through Force State policy, with actual low-latency predicates and JSON."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

FIXTURE = r'''
#include <atomic>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <mutex>
#include <optional>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
#include "external/nlohmann/json.hpp"
#include "OptiScaler/framegen/StreamlineInputGeneration.h"
enum class LowLatencyMode {None,Auto,LatencyFlex,AntiLag2,XeLL,AntiLagVk,Reflex,FpsLimiter};
enum class ForceReflex {InGame,ForceDisable,ForceEnable};
enum class FGOutput {None,XeFG,DLSSG};
namespace sl {enum class DLSSGMode {eOff,eOn,eDynamic};}
template<class T>struct Option {T value;T value_or_default()const{return value;}void set_volatile_value(T next){value=next;}std::optional<T> value_for_config()const{return {};}};
struct Config {Option<std::string> LemmylevniXeFgPacing{"auto"};Option<bool> FGXeFGExtraPacing{true};Option<ForceReflex> FN_ForceReflex{ForceReflex::InGame};static Config* Instance(){static Config v;return &v;}};
// Game state and vendor/OS boundaries are fixture data. All enable predicates,
// override setters, forced-mode setter and the XeFG pacing predicate below are extracted.
struct LowLatencyTech {
 ForceReflex low_latency_override=ForceReflex::InGame;bool low_latency_enabled=true,forced_mode=false;
 virtual ~LowLatencyTech()=default;
 virtual LowLatencyMode get_mode()=0;virtual bool is_enabled()=0;virtual void set_low_latency_override(ForceReflex)=0;
 // @FORCED_MODE@
};
struct XeLL:LowLatencyTech {std::atomic_bool retirement_pending=false;
 // @XELL_METHODS@
};
struct AntiLag2:LowLatencyTech {
 // @ANTILAG_METHODS@
};
// @REFLEX_FORCE@
struct Reflex:LowLatencyTech {
 // @REFLEX_METHODS@
};
struct Fg {StreamlineInputGeneration streamlineInputGeneration;};
struct State {Fg sessions[2];Fg* fg=&sessions[0];bool reflexLimitsFps=false;FGOutput activeFgOutput=FGOutput::XeFG;sl::DLSSGMode dlssgLastSetMode=sl::DLSSGMode::eOff;unsigned dlssgDetectedInterpolationCount=0;Fg* CurrentFG(){return fg;}static State& Instance(){static State s;return s;}};
namespace XeFGPacing {bool g_enabled=true;}
namespace InputXeLL {bool native=false;unsigned limitCalls=0;bool IsNative(){return native;}bool LimitFps(uint32_t interval){++limitCalls;return interval!=0;}}
namespace FrameLimit {float fps=60;float targetFps(){return fps;}}
namespace Util {std::filesystem::path dll;std::filesystem::path DllPath(){return dll;}bool MfgUnlockerOwnsProvider(){return true;}}
namespace magic_enum {template<class T>std::string enum_name(T value){return std::to_string(static_cast<int>(value));}}
struct {std::atomic_bool scoped=false,profile=false;}tv;
struct Log {std::string format;std::vector<std::string> args;};
std::vector<Log> logs;
template<class T>std::string ToString(const T& v){std::ostringstream s;s<<v;return s.str();}
template<class... T>void LogInfo(const char* format,const T&... values){if(std::string(format).find("Zamanlayıcı envanteri")!=std::string::npos)logs.push_back({format,{ToString(values)...}});}
#define LOG_INFO(...) LogInfo(__VA_ARGS__)
struct InputCommon {
 static inline std::atomic<std::shared_ptr<LowLatencyTech>> currently_active_tech{std::make_shared<XeLL>()},xefg_xell;
 static inline unsigned present_count=0,sleepModeCalls=0,deinitCalls=0;
 static inline LowLatencyMode activeOutput=LowLatencyMode::XeLL;
 static inline std::mutex create_tech_mutex;
 static inline bool limits_fps=false;
 static bool deinit_current_tech(){++deinitCalls;currently_active_tech.store(nullptr);return true;}
 static void apply_sleep_mode(LowLatencyTech*){++sleepModeCalls;}
 static bool xefg_paced() // @XEFG_PACED@
 static void update(){
 // @UPDATE_PREFIX@
 }
};
void require(bool v,const char* why){if(!v)throw std::runtime_error(why);}
int main(int argc,char**argv){try{
 require(argc==3,"case and directory required");const std::string name=argv[1];Util::dll=std::filesystem::path(argv[2])/"OptiScaler.dll";
 if(name=="disabled-state"){
   Config::Instance()->LemmylevniXeFgPacing.value="off";InputCommon::currently_active_tech.load()->low_latency_enabled=false;FrameLimit::fps=0;tv.scoped=true;
 }else if(name=="combined-antilag"||name=="combined-reflex"){
   if(name=="combined-antilag")InputCommon::currently_active_tech.store(std::make_shared<AntiLag2>());
   else InputCommon::currently_active_tech.store(std::make_shared<Reflex>());
   InputCommon::activeOutput=InputCommon::currently_active_tech.load()->get_mode();
   InputCommon::xefg_xell.store(std::make_shared<XeLL>());
 }else if(name=="native-xell"){
   InputXeLL::native=true;InputCommon::currently_active_tech.store(nullptr);
 }else if(name=="multiframe-xell-force-disabled"||name=="dynamic-antilag-force-disabled"){
   State::Instance().activeFgOutput=FGOutput::DLSSG;
   if(name=="multiframe-xell-force-disabled")State::Instance().dlssgDetectedInterpolationCount=3;
   else {InputCommon::currently_active_tech.store(std::make_shared<AntiLag2>());InputCommon::activeOutput=LowLatencyMode::AntiLag2;State::Instance().dlssgLastSetMode=sl::DLSSGMode::eDynamic;}
 }
 const auto path=Util::dll.parent_path()/"RTXMFG-Universal.json";
 {std::ofstream f(path);f<<(name=="invalid-json"?"{bad json}":"{\"latencyPacing\":0,\"unchanged\":7}");}
 InputCommon::update();require(logs.size()==1,"session did not produce exactly one inventory line");
 const bool policyDisabled=name=="multiframe-xell-force-disabled"||name=="dynamic-antilag-force-disabled";
 if(policyDisabled){require(Config::Instance()->FN_ForceReflex.value_or_default()==ForceReflex::ForceDisable&&!InputCommon::currently_active_tech.load()->is_enabled(),"actual first-update policy did not disable the output");require(InputCommon::sleepModeCalls==1,"actual override change did not reach sleep-mode application");}
 for(const auto* field:{"XeFGPacing","latencyPacing","XeLL","AntiLag2","Reflex","FrameLimit","TvCadence"})
   require(logs[0].format.find(field)!=std::string::npos,"inventory omitted a required scheduler");
 require(logs[0].args.size()==9,"inventory values not independently observable");
 const bool disabled=name=="disabled-state";
 require(logs[0].args[0]==(disabled?"0":"1")&&logs[0].args[1]==(disabled?"off":"auto")&&logs[0].args[2]=="1","XeFG/MFG presence wrong");
 require(logs[0].args[3]==(name=="invalid-json"?"unknown":"0"),"latencyPacing was guessed or read from wrong path");
 const auto xell=disabled||policyDisabled?"off":name=="native-xell"?"native":name=="combined-antilag"||name=="combined-reflex"?"markers-only":"sleep-enabled";
 require(logs[0].args[4]==xell&&logs[0].args[5]==(name=="combined-antilag"?"1":"0")&&logs[0].args[6]==(name=="combined-reflex"?"1":"0")&&logs[0].args[7]==(disabled?"0":"60")&&logs[0].args[8]==(disabled?"1":"0"),"live low-latency inventory differs");
 for(int i=0;i<600;++i)InputCommon::update();require(logs.size()==1,"unchanged session logged every frame");
 if(name=="session-change"){
   State::Instance().fg->streamlineInputGeneration.Renew();InputCommon::update();require(logs.size()==2,"same-address renewed FG session was not inventoried");
   State::Instance().fg=&State::Instance().sessions[1];InputCommon::update();require(logs.size()==3,"new FG owner was not inventoried");
 }
 std::ifstream f(path);std::string saved((std::istreambuf_iterator<char>(f)),{});
 require(saved==(name=="invalid-json"?"{bad json}":"{\"latencyPacing\":0,\"unchanged\":7}"),"diagnostic changed user JSON");
 std::cout<<"PASS "<<name<<" lines="<<logs.size()<<" repeated_presents=600 JSON_unchanged=1 policy_disabled="<<policyDisabled<<"\n";return 0;
}catch(const std::exception&e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
'''

def definition(source, signature, body_only=False):
    start=source.index(signature);opening=source.index('{',start);depth=1;end=opening+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[opening if body_only else start:end]

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    root=a.repo.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    source=root/'OptiScaler/low_latency/input/input_common.cpp';raw=source.read_bytes();s=raw.decode()
    start=s.index('{',s.index('void InputCommon::update()'))+1
    end=s.index('    // Keep live user overrides above',start)
    inputs={source:raw};extracts={'// @UPDATE_PREFIX@':s[start:end],'// @XEFG_PACED@':definition(s,'bool InputCommon::xefg_paced()',True)}
    def read(relative):
        path=root/relative;inputs[path]=path.read_bytes();return inputs[path].decode()
    ll='OptiScaler/low_latency/low_latency_tech/'
    extracts['// @FORCED_MODE@']=definition(read(ll+'low_latency_tech.h'),'virtual void set_forced_mode')
    for marker,name in [('// @XELL_METHODS@','ll_xell.h'),('// @ANTILAG_METHODS@','ll_antilag2.h')]:
        text=read(ll+name)
        extracts[marker]='\n'.join(definition(text,signature) for signature in ['LowLatencyMode get_mode()','void set_low_latency_override(','bool is_enabled()'])
    reflex=read(ll+'ll_reflex.h')
    extracts['// @REFLEX_FORCE@']=definition(reflex,'inline ForceReflex RealReflexForceState()')
    extracts['// @REFLEX_METHODS@']='\n'.join(definition(reflex,signature) for signature in ['LowLatencyMode get_mode()','void set_low_latency_override('])+'\nbool is_enabled() override '+definition(read(ll+'ll_reflex.cpp'),'bool Reflex::is_enabled()',True)
    generated=FIXTURE
    for marker,value in extracts.items():generated=generated.replace(marker,value)
    cpp=out/'inventory.cpp';cpp.write_text(generated);exe=out/'inventory'
    command=['c++','-std=c++20','-O1','-g','-fsanitize=undefined','-fno-sanitize-recover=all','-I'+str(root),str(cpp),'-o',str(exe)]
    build=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(build.stdout+build.stderr);rows=[]
    if not build.returncode:
        for name in ['all-seven','session-change','invalid-json','disabled-state','combined-antilag','combined-reflex','native-xell','multiframe-xell-force-disabled','dynamic-antilag-force-disabled']:
            folder=out/name;folder.mkdir();r=subprocess.run([str(exe),name,str(folder)],capture_output=True,text=True,timeout=20)
            output=r.stdout+r.stderr;rows.append({'case':name,'exit_code':r.returncode,'output':output});(out/(name+'.log')).write_text(output);print(output,end='')
    else:print(build.stderr)
    passed=not build.returncode and len(rows)==9 and all(not x['exit_code'] for x in rows)
    (out/'results.json').write_text(json.dumps({'passed':passed,'compile_exit_code':build.returncode,'command':command,'cases':rows,'source_sha256':hashlib.sha256(raw).hexdigest(),'source_sha256_all':{str(path.relative_to(root)):hashlib.sha256(data).hexdigest() for path,data in inputs.items()},'source_unchanged':all(path.read_bytes()==data for path,data in inputs.items()),'extracted_body_sha256':{key:hashlib.sha256(value.encode()).hexdigest() for key,value in extracts.items()},'windows_executed':False,'gpu_executed':False},indent=2)+'\n')
    return int(not passed)
if __name__=='__main__':raise SystemExit(main())
