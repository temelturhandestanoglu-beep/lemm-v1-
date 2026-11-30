#!/usr/bin/env python3
"""Execute ANR shortcut/config roundtrips, output/dependency routers and native FSR dispatch bodies."""
import argparse, hashlib, json, subprocess
from pathlib import Path
from test_custom_fg_runtime import block


def compose(root):
    read=lambda file:(root/'OptiScaler'/file).read_text()
    menu=read('menu/menu_common.cpp');state=read('State.h');types=read('OptiTypes.h');config=read('Config.cpp');hooks=read('hooks/FG_Hooks.cpp')
    enums=state[state.index('enum class FGInput'):state.index('enum class WorkingMode')]
    mappings=types[types.index('template <typename T> std::string EnumToCode'):]
    mappings=mappings[:mappings.index('\n}',mappings.index('template <typename T> T CodeToEnum'))+2]
    shortcuts={}
    for key,marker in [('opti','if (ImGui::Button(StrFmt("%s - OptiScaler girişiyle'),('native','if (ImGui::Button(StrFmt("%s kullan (XeMFG yerine)'),('fsr','if (ImGui::Button(StrFmt("%s - oyunun FSR FG girişiyle')]:
        body=block(menu,marker);body=body[body.index('{')+1:body.rindex('}')]
        shortcuts[key]=body[:body.index('LOG_INFO')]
    xefg=block(menu,'if (ImGui::Button("XeMFG\'ye dön##customfg"))')
    xefg=xefg[xefg.index('{')+1:xefg.rindex('}')];shortcuts['xefg']=xefg[:xefg.index('LOG_INFO')]
    daniel_opti=block(menu,'if (ImGui::Button("Daniel DLSS MFG##quickfg"))');shortcuts['daniel-opti']=daniel_opti[daniel_opti.index('{')+1:daniel_opti.rindex('}')]
    daniel_fsr=block(menu,'if (ImGui::Button("Daniel - oyunun FSR FG girişiyle##danielfsr"))');shortcuts['daniel-fsr']=daniel_fsr[daniel_fsr.index('{')+1:daniel_fsr.rindex('}')]
    boot=read('dllmain.cpp')
    boot_identity='\n'.join(line.strip() for line in boot.splitlines() if line.strip().startswith(('State::Instance().activeFgInput = Config::Instance()->FGInput.value_or_default();','State::Instance().activeFgOutput = Config::Instance()->FGOutput.value_or_default();','State::Instance().activeFgNvngx = Config::Instance()->FGNvngxReplacement.value_or_default();','State::Instance().activeFgNvngxCustom = State::Instance().fgNvngxCustom;')))
    selection_save=block(menu,'auto saveFgSelection =')+';'
    save=config[config.index('        std::string FGInputString ='):config.index('        std::optional<int> ftInput;',config.index('        std::string FGInputString ='))]
    # The pacing key is saved in the later XeFG section. Retain that exact
    # statement as well so the added option roundtrip exercises real persistence.
    pacing_save=config.index('        ini.SetValue("FrameGen", "LemmylevniXeFgPacing",')
    save+='\n'+config[pacing_save:config.index(';',pacing_save)+1]
    load=config[config.index('            FGInput.set_from_config'):config.index('\n\n            if',config.index('                    State::Instance().fgNvngxCustom ='))]
    status=block(hooks,'static bool CheckForFGStatus()')
    router=block(hooks,'    if (State::Instance().currentFG == nullptr)')
    dispatch=read('inputs/FfxApi_Dx12.cpp')
    dispatch=block(dispatch[dispatch.index('ffxReturnCode_t ffxDispatch_Dx12('):],'    if (type == FFXStructType::SwapchainDX12 || type == FFXStructType::FG)')
    adapter=read('inputs/FG/FfxApi_Dx12_FG.cpp');adapter=adapter[adapter.index('ffxReturnCode_t ffxDispatch_Dx12FG('):];adapter=block(adapter,'    if (desc->type == FFX_API_DISPATCH_DESC_TYPE_FRAMEGENERATION)')
    unit=r'''
#include <cstdint>
namespace Util { bool IsDx9BridgeHost() { return false; } }
#include <string>
#include <string_view>
#include <optional>
#include <filesystem>
#include <map>
#include <mutex>
#include <algorithm>
#include <iostream>
#include <cstring>
#define LOG_INFO(...)
#define LOG_DEBUG(...)
#define LOG_ERROR(...)
#define LOG_WARN(...)
template<class T>struct EnumConfig;
// @ENUMS@
// @MAPPINGS@
template<class T>struct Setting {T value{}; T value_or_default() const{return value;} std::optional<T> value_for_config()const{return value;} void set_from_config(T v){value=v;} void set_from_config(std::optional<T>v){if(v)value=*v;} void set_volatile_value(T v){value=v;} Setting&operator=(T v){value=v;return *this;} };
struct FakeFG {virtual ~FakeFG()=default; int reset=-1,width=-1,height=-1; int GetIndexWillBeDispatched(){return 0;} int GetIndex(){return 0;} void SetInterpolationPos(int,int,int){} void SetInterpolationRect(int w,int h,int){width=w;height=h;} void SetReset(int r,int){reset=r;} void*GetResource(int){return nullptr;} template<class T>void SetResource(T*){} };
struct FSRFG_Dx12:FakeFG{};struct XeFG_Dx12:FakeFG{};struct DLSSG_Dx12:FakeFG{};struct Reprojection_Dx12:FakeFG{};
struct State {::FGInput activeFgInput=FGInput::NoFG; ::FGOutput activeFgOutput=FGOutput::NoFG; ::FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::None; bool gameDlssgNative=false; FakeFG*currentFG=nullptr; std::string fgNvngxCustom,activeFgNvngxCustom; struct {struct{int Width=1,Height=1;}BufferDesc;}currentSwapchainDesc; static State&Instance(){static State s;return s;} };
std::map<std::string,std::string>saved;
struct Ini {void SetValue(const char*,const char*k,const char*v){saved[k]=v;}}ini;
struct Config {Setting<::FGInput>FGInput;Setting<::FGOutput>FGOutput;Setting<::FGNvngxReplacement>FGNvngxReplacement;Setting<std::string>LemmylevniXeFgPacing{"auto"};Setting<std::filesystem::path>DanielMfgRuntimePath,DanielMfgDataPath;struct DanielPaths{std::filesystem::path runtime,data;};DanielPaths DanielMfgPaths()const{return {DanielMfgRuntimePath.value_or_default(),DanielMfgDataPath.value_or_default()};}Setting<bool>FSRFGSkipDispatchForHudless;static Config*Instance(){static Config c;return &c;}bool SaveIni();void Load();};
Config*Instance(){return Config::Instance();}
// Modeled INI boundary matches Config::readString's optional lowercase argument
// and case-insensitive "auto" sentinel; the Load/Save bodies below are production code.
std::optional<std::string>readString(const char*,const char*k,bool lowercase=false){auto f=saved.find(k);if(f==saved.end())return std::nullopt;auto lower=f->second;std::ranges::transform(lower,lower.begin(),ToLower);if(lower=="auto")return std::nullopt;return lowercase?lower:f->second;}
std::optional<std::wstring>readWString(const char*section,const char*key){return readString(section,key).transform([](const std::string&v){return std::wstring(v.begin(),v.end());});}
std::string wstring_to_string(const std::wstring&v){return {v.begin(),v.end()};}
int lstrcmpiA(const char*a,const char*b){std::string x=a,y=b;std::ranges::transform(x,x.begin(),ToLower);std::ranges::transform(y,y.begin(),ToLower);return x.compare(y);}
bool Config::SaveIni(){// @SAVE@
return true;}
void Config::Load(){// @LOAD@
}
// This fixture covers non-host routes that save for the next start. The actual
// host queue/apply/persist path is exercised by test_host_fg_switch.py.
namespace HostFgSwitch {bool SaveSelection(){return Config::Instance()->SaveIni();}}
// @SELECTION_SAVE@
void optiShortcut(){auto*config=Config::Instance();auto&state=State::Instance();std::string name="ANR";bool customFgSaveFailed=false,customFgSaved=false;// @OPTI@
}
void nativeShortcut(){auto*config=Config::Instance();auto&state=State::Instance();std::string name="ANR";bool customFgSaveFailed=false,customFgSaved=false;// @NATIVE@
}
void fsrShortcut(){auto*config=Config::Instance();auto&state=State::Instance();std::string name="ANR";bool customFgSaveFailed=false,customFgSaved=false;const auto input=config->FGInput.value_or_default();const bool fsrInput=input==FGInput::FSRFG || input==FGInput::FSRFG30;// @FSR@
}
void xefgShortcut(){auto*config=Config::Instance();auto&state=State::Instance();bool customFgSaveFailed=false,customFgSaved=false;// @XEFG@
}
void danielOptiShortcut(){auto*config=Config::Instance();auto&state=State::Instance();bool customFgSaveFailed=false,customFgSaved=false;// @DANIEL_OPTI@
}
void danielFsrShortcut(){auto*config=Config::Instance();auto&state=State::Instance();bool customFgSaveFailed=false,customFgSaved=false;// @DANIEL_FSR@
}
bool streamlineReady=true;
struct FfxApiProxy {static void InitFfxDx12(){}static bool IsFGReady(){return true;}static int D3D12_Dispatch(void*,void*){return 77;}};
struct XeFGProxy{static bool InitXeFG(){return true;}};
struct StreamlineProxy{static bool LoadStreamline(){return streamlineReady;}};
enum class ImGuiToastType{Error};namespace ImGui {struct Toast{ImGuiToastType t;int duration;const char*text;};void InsertNotification(Toast){}}
// @STATUS@
void route(){// @ROUTER@
}
using ffxReturnCode_t=int;using ffxContext=int;constexpr int PASSTHRU_RETURN_CODE=-99,FFX_API_RETURN_OK=0,FFX_API_DISPATCH_DESC_TYPE_FRAMEGENERATION=1;
enum class FFXStructType{SwapchainDX12,FG,Other};
struct ffxDispatchDescHeader{int type=1;};
struct ffxDispatchDescFrameGeneration:ffxDispatchDescHeader{int frameID=1;bool reset=true;struct{int left=0,top=0,width=1920,height=1080;}generationRect;struct{void*resource=nullptr;int state=0;}presentColor;void*commandList=nullptr;};
bool _fgCallbackCalled=false;int IndexForFrameId(int){return 0;}using UINT=unsigned;using ID3D12GraphicsCommandList=void;using ID3D12Resource=void;using FfxApiResourceState=int;int GetD3D12State(int i){return i;}
struct FG_ResourceType{static constexpr int HudlessColor=0;};struct FG_ResourceValidity{static constexpr int ValidNow=1;};struct Dx12Resource{void*cmdList;void*resource;int height,state,type,validity,width,top,left,frameIndex;};
int ffxDispatch_Dx12FG(ffxContext*context,ffxDispatchDescHeader*desc){auto&s=State::Instance();auto*fg=s.currentFG;// @ADAPTER@
return -88;}
int dispatchNative(ffxContext*context,ffxDispatchDescHeader*desc){const auto type=FFXStructType::FG;// @DISPATCH@
return -88;}
void check(bool b,const char*s){if(!b){std::cerr<<s<<'\n';std::exit(1);}}
int main(int argc,char**argv){std::string mode=argv[1];auto*config=Config::Instance();auto&state=State::Instance();
 if(mode=="pacing-option-load"){
  config->Load();check(config->LemmylevniXeFgPacing.value_or_default()=="auto","missing pacing key changed the production default");
  for(const auto&raw:{"on","off","AUTO","ON","OFF","invalid"}){
   saved.clear();saved["LemmylevniXeFgPacing"]=raw;*config=Config{};config->Load();
   const std::string expected=std::string(raw)=="ON"||std::string(raw)=="on"?"on":std::string(raw)=="OFF"||std::string(raw)=="off"?"off":"auto";
   check(config->LemmylevniXeFgPacing.value_or_default()==expected,"actual pacing Load lost lowercase/default/invalid handling");
   check(config->FGInput.value_or_default()==FGInput::NoFG&&config->FGOutput.value_or_default()==FGOutput::NoFG&&config->FGNvngxReplacement.value_or_default()==FGNvngxReplacement::None,"pacing-only Load changed FG route");
   config->SaveIni();check(saved["LemmylevniXeFgPacing"]==expected,"actual pacing Save changed the value");
  }
  return 0;
 }
 if(mode=="daniel-opti"||mode=="daniel-fsr31"||mode=="daniel-fsr30"){
  state.activeFgInput=FGInput::Upscaler;state.activeFgOutput=FGOutput::XeFG;state.activeFgNvngx=FGNvngxReplacement::None;
  const auto expected=mode=="daniel-opti"?FGInput::Upscaler:mode=="daniel-fsr31"?FGInput::FSRFG:FGInput::FSRFG30;
  if(mode=="daniel-fsr30")config->FGInput=FGInput::FSRFG30;
  if(mode=="daniel-opti")danielOptiShortcut();else danielFsrShortcut();
  check(config->FGInput.value_or_default()==expected&&config->FGOutput.value_or_default()==FGOutput::DLSSG&&config->FGNvngxReplacement.value_or_default()==FGNvngxReplacement::Daniel,"Daniel menu input/output selection lost");
  check(state.activeFgOutput==FGOutput::XeFG&&state.activeFgNvngx==FGNvngxReplacement::None,"Daniel selected before restart changed active provider");
  check(saved["FGNvngxReplacement"]=="Daniel"&&saved["FGInput"]==EnumToCode(expected)&&saved["FGOutput"]=="DLSSG","Daniel requested route was not saved exactly");
  *config=Config{};state.fgNvngxCustom.clear();config->Load();
  // @BOOT_IDENTITY@
  check(state.activeFgInput==expected&&state.activeFgOutput==FGOutput::DLSSG&&state.activeFgNvngx==FGNvngxReplacement::Daniel&&state.activeFgNvngxCustom.empty(),"Daniel boot lost selected input or provider identity");
  check(CheckForFGStatus(),"Daniel existing DLSSG dependency path rejected supported route");route();check(dynamic_cast<DLSSG_Dx12*>(state.currentFG)!=nullptr,"Daniel selected wrong output implementation");delete state.currentFG;return 0;
 }
 if(mode=="xefg-anr-xefg-roundtrip"){
  const auto restart=[&]{delete state.currentFG;state.currentFG=nullptr;*config=Config{};state.fgNvngxCustom.clear();config->Load();state.activeFgInput=config->FGInput.value_or_default();state.activeFgOutput=config->FGOutput.value_or_default();state.activeFgNvngx=config->FGNvngxReplacement.value_or_default();check(CheckForFGStatus(),"saved engine failed dependency admission");route();};
  xefgShortcut();restart();check(dynamic_cast<XeFG_Dx12*>(state.currentFG)&&config->FGOutput.value_or_default()==FGOutput::XeFG,"initial XeMFG route not retained");
  optiShortcut();restart();check(dynamic_cast<DLSSG_Dx12*>(state.currentFG)&&config->FGNvngxReplacement.value_or_default()==FGNvngxReplacement::Custom&&state.fgNvngxCustom=="ANR","ANR alternative route not selected after restart");
  streamlineReady=false;xefgShortcut();restart();check(dynamic_cast<XeFG_Dx12*>(state.currentFG)&&saved["FGOutput"]=="XeFG"&&config->FGNvngxReplacement.value_or_default()==FGNvngxReplacement::None&&state.fgNvngxCustom.empty(),"return to XeMFG lost saved engine or depended on ANR/Streamline");delete state.currentFG;return 0;
 }
 if(mode=="native-dlss")nativeShortcut();else if(mode=="native-fsr31")fsrShortcut();else if(mode=="native-fsr30"){config->FGInput=FGInput::FSRFG30;fsrShortcut();}else optiShortcut();
 const auto expectedInput=config->FGInput.value_or_default();const auto expectedOutput=config->FGOutput.value_or_default();
 check(expectedInput==(mode=="native-dlss"?FGInput::NvngxFG:mode=="native-fsr31"?FGInput::FSRFG:mode=="native-fsr30"?FGInput::FSRFG30:FGInput::Upscaler),"shortcut input mismatch");
 check(saved["FGNvngxReplacement"]=="ANR","custom name not saved");
 *config=Config{};state.fgNvngxCustom.clear();config->Load();
 check(config->FGInput.value_or_default()==expectedInput && config->FGOutput.value_or_default()==expectedOutput && config->FGNvngxReplacement.value_or_default()==FGNvngxReplacement::Custom && state.fgNvngxCustom=="ANR","restart config roundtrip lost route");
 state.activeFgInput=expectedInput;state.activeFgOutput=expectedOutput;state.activeFgNvngx=config->FGNvngxReplacement.value_or_default();
 if(mode=="missing-streamline")streamlineReady=false;
 const bool ready=CheckForFGStatus();
 if(mode=="missing-streamline"){check(!ready && state.activeFgOutput==FGOutput::NoFG && state.activeFgNvngx==FGNvngxReplacement::None,"missing Streamline did not fail closed");return 0;}
 if(mode=="native-dlss"){check(!ready && state.activeFgNvngx==FGNvngxReplacement::Custom,"native route lost provider");return 0;}
 check(ready,"ANR output dependency router rejected valid route");route();check(dynamic_cast<DLSSG_Dx12*>(state.currentFG)!=nullptr,"ANR output selected wrong FG implementation");
 if(mode=="native-fsr31"){
  ffxContext context=1;ffxDispatchDescFrameGeneration desc;check(dispatchNative(&context,&desc)==0,"native FSR dispatch bypassed adapter");
  check(state.currentFG->reset==1 && state.currentFG->width==1920 && state.currentFG->height==1080,"FSR adapter lost reset/resize");
  desc.reset=false;desc.generationRect.width=2560;desc.generationRect.height=1440;check(dispatchNative(&context,&desc)==0 && state.currentFG->reset==0 && state.currentFG->width==2560,"FSR adapter resize failed");
 }
 delete state.currentFG;
}
'''
    replacements={'ENUMS':enums,'MAPPINGS':mappings,'SAVE':save,'LOAD':load,'SELECTION_SAVE':selection_save,'OPTI':shortcuts['opti'],'NATIVE':shortcuts['native'],'FSR':shortcuts['fsr'],'XEFG':shortcuts['xefg'],'STATUS':status,'ROUTER':router,'DISPATCH':dispatch,'ADAPTER':adapter,'DANIEL_OPTI':shortcuts['daniel-opti'],'DANIEL_FSR':shortcuts['daniel-fsr'],'BOOT_IDENTITY':boot_identity}
    for k,v in replacements.items():unit=unit.replace('// @'+k+'@',v)
    return unit, replacements


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    root=Path(__file__).resolve().parents[1];out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    unit, replacements = compose(root)
    source=out/'anr-routes.cpp';source.write_text(unit);binary=out/'anr-routes'
    cmd=['c++','-std=c++23','-fsanitize=undefined','-fno-sanitize-recover=all',str(source),'-o',str(binary)]
    r=subprocess.run(cmd,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr)
    if r.returncode:print(r.stderr);return r.returncode
    records=[]
    for case in ['daniel-opti','daniel-fsr31','daniel-fsr30','opti','native-dlss','native-fsr31','native-fsr30','missing-streamline','xefg-anr-xefg-roundtrip','pacing-option-load']:
        r=subprocess.run([str(binary),case],capture_output=True,text=True);records.append({'case':case,'exit_code':r.returncode,'output':r.stdout+r.stderr});print(case,r.returncode,(r.stdout+r.stderr).strip())
    (out/'results.json').write_text(json.dumps({'cases':records,'production_sha256':{k:hashlib.sha256(v.encode()).hexdigest()for k,v in replacements.items()},'gpu_executed':False,'windows_executed':False,'modeled_boundaries':['INI storage','non-host selection save (host lifecycle covered by test_host_fg_switch.py)','Streamline load status','native graphics types','FG resource setters']},indent=2)+'\n')
    return int(any(x['exit_code']for x in records))
if __name__=='__main__':raise SystemExit(main())
