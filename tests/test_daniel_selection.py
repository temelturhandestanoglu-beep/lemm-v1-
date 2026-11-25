#!/usr/bin/env python3
"""CPU regression for real config, host-switch, trace/report code; no GPU claims."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--mutations',action='store_true');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
r=Path(__file__).resolve().parents[1]
read=lambda n:(r/'OptiScaler'/n).read_text()
def block(s,marker):
    b=s.index('{',s.index(marker));e=b+1;d=1
    while d:d+=(s[e]=='{')-(s[e]=='}');e+=1
    return s[b:e]
state=read('State.h');enum='enum class FGNvngxReplacement : uint32_t'+block(state,'enum class FGNvngxReplacement')+';'
# Missing enum is a deliberate first-stage failure, before compiling a fixture.
assert re.search(r'\bDaniel\s*=\s*6\b',enum),'Daniel must append stable serialized value 6'
config=read('Config.cpp');menu=read('menu/menu_common.cpp')
parse_start=config.index('            const bool canUseNvngxReplacement')
parse_end=config.index('            if (auto forceXell',parse_start)
save_start=config.index('        std::string FGNvngxReplacementString = "auto";')
save_end=config.index('        std::optional<int> ftInput;',save_start)
settings=re.sub(r'^#.*$', '', read('framegen/HostFgSwitchSettings.h'),flags=re.M)
unit=r'''
#include <cassert>
#include <cstdint>
#include <string>
#include <optional>
#include <filesystem>
#include <algorithm>
#include <vector>
#define LOG_WARN(...)
#define LOG_INFO(...)
#define _stricmp strcasecmp
#include <strings.h>
#include <framegen/HostFgSwitch.h>
#include <diagnostics/FrameDropReport.h>
#define lstrcmpiA strcasecmp
std::string wstring_to_string(const std::wstring&s){return {s.begin(),s.end()};}
@ENUM@
enum class FGInput {NoFG,Upscaler,NvngxFG,DLSSG,FSRFG,FSRFG30};enum class FGOutput{NoFG,FSRFG,DLSSG,XeFG};
template<class T>struct Option{std::optional<T> v;T value_or_default()const{return v.value_or(T{});}auto value_for_config()const{return v;}void set_from_config(T x){v=x;}void set_from_config(std::optional<T> x){v=x;}Option&operator=(T x){v=x;return *this;}bool operator==(T x)const{return value_or_default()==x;}bool operator!=(T x)const{return !(*this==x);}friend bool operator==(T x,const Option&y){return y==x;}};
struct State{FGInput activeFgInput=FGInput::Upscaler;FGOutput activeFgOutput=FGOutput::XeFG;FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::None;std::string fgNvngxCustom,activeFgNvngxCustom;bool externalFrameGeneration=false;static State&Instance(){static State s;return s;}};
struct Config{Option<::FGInput>FGInput;Option<::FGOutput>FGOutput;Option<::FGNvngxReplacement>FGNvngxReplacement;Option<std::filesystem::path>DanielMfgRuntimePath,DanielMfgDataPath;std::mutex _danielMfgPathsMutex;struct DanielPaths{std::filesystem::path runtime,data;};DanielPaths DanielMfgPaths()const{return {DanielMfgRuntimePath.value_or_default(),DanielMfgDataPath.value_or_default()};}int saves=0;static Config*Instance(){static Config c;return &c;}static Config*InstanceStatic(){return Instance();}bool SaveIni(){++saves;return true;}};
@SETTINGS@
struct UiOption{bool disabled=true;std::string label;};
FGNvngxReplacement nextUiChoice;
void PopulateCombo(const char*,FGNvngxReplacement& value,const std::vector<int>&){value=nextUiChoice;}
namespace ImGui {
bool disabled = false;
void BeginDisabled(bool value) { disabled = value; }
bool Button(const char*) { return !disabled; }
void EndDisabled() { disabled = false; }
}
struct Roundtrip:Config{static Config*Instance(){return current;}static inline Config*current;std::string selected="Daniel",saved,savedRuntime,savedData;std::optional<std::string>readString(const char*,const char*){return selected;}std::optional<std::wstring>readWString(const char*,const char* key){return std::string(key)=="RuntimePath"?L"C:/Daniel/runtime.dll":L"C:/Daniel/Data";}struct Ini{Roundtrip*owner;void SetValue(const char* section,const char* key,const char* value){if(std::string(key)=="FGNvngxReplacement")owner->saved=value;else if(std::string(key)=="RuntimePath")owner->savedRuntime=value;else if(std::string(key)=="DataPath")owner->savedData=value;}}ini{this};void Parse(){@PARSE@}void Save(){@SAVE@}};
int main(){unsigned stateGeneration=1;
static_assert(int(FGNvngxReplacement::None)==0&&int(FGNvngxReplacement::Nukems)==1&&int(FGNvngxReplacement::Arturs)==2&&int(FGNvngxReplacement::FFX)==3&&int(FGNvngxReplacement::Combo)==4&&int(FGNvngxReplacement::Custom)==5&&int(FGNvngxReplacement::Daniel)==6);
Roundtrip c;c.current=&c;c.FGInput=FGInput::Upscaler;c.FGOutput=FGOutput::DLSSG;State::Instance().fgNvngxCustom="old-folder";c.Parse();assert(c.FGNvngxReplacement.value_or_default()==FGNvngxReplacement::Daniel);assert(State::Instance().fgNvngxCustom.empty());c.Save();assert(c.saved=="Daniel");assert(c.savedRuntime=="C:/Daniel/runtime.dll"&&c.savedData=="C:/Daniel/Data");Roundtrip c2;c2.current=&c2;c2.FGInput=FGInput::Upscaler;c2.FGOutput=FGOutput::DLSSG;c2.selected=c.saved;c2.Parse();assert(c2.FGNvngxReplacement.value_or_default()==FGNvngxReplacement::Daniel);assert(c2.DanielMfgRuntimePath.value_or_default()==std::filesystem::path(L"C:/Daniel/runtime.dll"));assert(c2.DanielMfgDataPath.value_or_default()==std::filesystem::path(L"C:/Daniel/Data"));
Roundtrip off;off.current=&off;off.FGInput=FGInput::NoFG;off.FGOutput=FGOutput::NoFG;off.Parse();assert(off.FGNvngxReplacement.value_or_default()==FGNvngxReplacement::Daniel);
auto* config=Config::Instance();auto& state=State::Instance();HostFgSwitch::Selection xe{uint32_t(FGInput::Upscaler),uint32_t(FGOutput::XeFG),0,{}};auto daniel=xe;daniel.output=uint32_t(FGOutput::DLSSG);daniel.replacement=6;auto anr=daniel;anr.replacement=5;anr.custom="ANR";
HostFgSwitch::Control.Observe(1,1);assert(HostFgSwitch::Supported(xe));assert(HostFgSwitch::Supported(anr));assert(!HostFgSwitch::Supported(daniel));HostFgSwitch::SetActive(xe);HostFgSwitch::RestoreSettings(daniel);assert(!HostFgSwitch::CanApply());assert(HostFgSwitch::SaveSelection());assert(HostFgSwitch::Selected()==daniel&&HostFgSwitch::Current()==xe&&config->saves==1);HostFgSwitch::SetActive(daniel);HostFgSwitch::RestoreSettings(xe);assert(!HostFgSwitch::CanApply());assert(HostFgSwitch::SaveSelection());assert(HostFgSwitch::Current()==daniel);auto inactiveDaniel=daniel;inactiveDaniel.output=uint32_t(FGOutput::NoFG);HostFgSwitch::SetActive(inactiveDaniel);HostFgSwitch::RestoreSettings(xe);assert(!HostFgSwitch::CanApply());HostFgSwitch::SetActive(xe);HostFgSwitch::RestoreSettings(anr);assert(HostFgSwitch::CanApply());
HostFgSwitch::RestoreSettings(xe);assert(HostFgSwitch::Control.Queue(xe,anr));HostFgSwitch::RestoreSettings(daniel);assert(HostFgSwitch::SaveSelection());assert(!HostFgSwitch::Control.Take());
HostFgSwitch::RestoreSettings(xe);assert(HostFgSwitch::Control.Queue(xe,anr));auto inFlight=HostFgSwitch::Control.Take();assert(inFlight&&HostFgSwitch::Control.Busy());HostFgSwitch::RestoreSettings(daniel);assert(HostFgSwitch::SaveSelection());HostFgSwitch::SetActive(anr);HostFgSwitch::RestoreSettings(anr);assert(HostFgSwitch::SaveCommittedSelection(true));assert(HostFgSwitch::Selected()==daniel&&HostFgSwitch::Current()==anr);HostFgSwitch::RestoreSettings(anr);const auto savesBeforeRollback=config->saves;assert(!HostFgSwitch::SaveCommittedSelection(false));assert(HostFgSwitch::Selected()==daniel&&config->saves==savesBeforeRollback+1);HostFgSwitch::Control.Finish(*inFlight,HostFgSwitch::Status::Applied);HostFgSwitch::RestoreSettings(xe);assert(HostFgSwitch::Requested()==xe);
// Execute production custom-ID mapping for two custom folders and the Daniel enum.
std::vector<std::string>customFgs{"A","B"};std::vector<int>nvngxOptions;constexpr unsigned fgNvngxCustomIndex=@BASE@;
auto isActiveCustomFg=[&](const std::string&name){return config->FGNvngxReplacement==FGNvngxReplacement::Custom&&state.fgNvngxCustom==name;};
auto nvngxCombo=[&](const char*label)@COMBO@;
nextUiChoice=FGNvngxReplacement(fgNvngxCustomIndex);nvngxCombo("choice");assert(config->FGNvngxReplacement==FGNvngxReplacement::Custom&&state.fgNvngxCustom=="A");
nextUiChoice=FGNvngxReplacement(fgNvngxCustomIndex+1);nvngxCombo("choice");assert(config->FGNvngxReplacement==FGNvngxReplacement::Custom&&state.fgNvngxCustom=="B");
nextUiChoice=FGNvngxReplacement::Daniel;nvngxCombo("choice");assert(config->FGNvngxReplacement==FGNvngxReplacement::Daniel&&state.fgNvngxCustom.empty());
// Execute actual unsupported-route guards, comparing Daniel retention to normal fallback.
for(bool danielSelected:{false,true}){config->FGInput=FGInput::Upscaler;config->FGOutput=FGOutput::DLSSG;state.activeFgInput=FGInput::Upscaler;state.activeFgOutput=FGOutput::DLSSG;
std::vector<UiOption>inputOptions(4),outputOptions(4);const auto currentInputIndex=uint32_t(state.activeFgInput);const auto currentOutputIndex=uint32_t(state.activeFgOutput);
@INPUT_GUARD@
@OUTPUT_GUARD@
assert(config->FGInput==(danielSelected?FGInput::Upscaler:FGInput::NoFG));assert(config->FGOutput==(danielSelected?FGOutput::DLSSG:FGOutput::NoFG));}
// Reviewed boundary regression: generic dropdown supersedes an unconsumed live request.
HostFgSwitch::RestartChoice.reset();HostFgSwitch::Control.Observe(10,1);HostFgSwitch::SetActive(anr);HostFgSwitch::RestoreSettings(anr);assert(HostFgSwitch::Control.Queue(anr,xe));
nextUiChoice=FGNvngxReplacement::Daniel;nvngxCombo("choice");bool settingsSaveFailed=false;
@GLOBAL_SAVE@
auto oldPending=HostFgSwitch::Control.Take();if(oldPending){HostFgSwitch::RestoreSettings(oldPending->before);HostFgSwitch::Control.Finish(*oldPending,HostFgSwitch::Status::Stale);(void)HostFgSwitch::SaveCommittedSelection(false);}assert(HostFgSwitch::Selected()==daniel&&!settingsSaveFailed);
// The same global Save boundary retains a latched choice during temporary host settings.
HostFgSwitch::RestartChoice.reset();HostFgSwitch::Control.Observe(11,1);HostFgSwitch::SetActive(anr);HostFgSwitch::RestoreSettings(anr);assert(HostFgSwitch::Control.Queue(anr,xe));auto busy=HostFgSwitch::Control.Take();assert(busy);nextUiChoice=FGNvngxReplacement::Daniel;nvngxCombo("choice");HostFgSwitch::RestoreSettings(anr);
@GLOBAL_SAVE@
assert(HostFgSwitch::Selected()==daniel);HostFgSwitch::RestoreSettings(anr);HostFgSwitch::Control.Finish(*busy,HostFgSwitch::Status::Stale);(void)HostFgSwitch::SaveCommittedSelection(false);assert(HostFgSwitch::Selected()==daniel);
// Preserve each supported input through generic Daniel selection, without live activation.
for(auto input:{FGInput::Upscaler,FGInput::FSRFG,FGInput::FSRFG30}){HostFgSwitch::RestartChoice.reset();HostFgSwitch::Control.Observe(12+uint32_t(input),1);HostFgSwitch::SetActive(xe);HostFgSwitch::RestoreSettings(xe);config->FGInput=input;config->FGOutput=FGOutput::DLSSG;nextUiChoice=FGNvngxReplacement::Daniel;nvngxCombo("choice");@GLOBAL_SAVE@ assert(config->FGInput==input&&HostFgSwitch::Requested().input==uint32_t(input)&&HostFgSwitch::Current()==xe);}
// ANR quick choice must resolve the shipped provider, regardless of enumeration order.
for(auto names:std::vector<std::vector<std::string>>{{"Other replacement","Apex Neural Rendering FG"},{"Apex Neural Rendering FG","Other replacement"},{"Other replacement"}}){customFgs=names;HostFgSwitch::RestartChoice.reset();HostFgSwitch::Control.Observe(30+names.size(),++stateGeneration);HostFgSwitch::SetActive(xe);HostFgSwitch::RestoreSettings(xe);bool customFgSaveFailed=false,customFgSaved=false;auto saveFgSelection=[] {return HostFgSwitch::SaveSelection();};@ANR_LOOKUP@ @ANR_BUTTON@ auto request=HostFgSwitch::Control.Take();if(names.size()==2){assert(request&&request->requested.custom=="Apex Neural Rendering FG");HostFgSwitch::Control.Finish(*request,HostFgSwitch::Status::Applied);}else assert(!request&&HostFgSwitch::Selected()==xe);}
for (const bool danielRouteSupported : {true,false}) {
    const bool danielFilesAvailable=false;
    HostFgSwitch::RestartChoice.reset();
    HostFgSwitch::Control.Observe(40,++stateGeneration);
    HostFgSwitch::SetActive(xe);
    HostFgSwitch::RestoreSettings(xe);
    bool customFgSaveFailed=false,customFgSaved=false;
    auto saveFgSelection=[] {return HostFgSwitch::SaveSelection();};
    const auto previousSaves=config->saves;
    @DANIEL_BUTTON@
    assert(HostFgSwitch::Current()==xe && !HostFgSwitch::Control.Take());
    assert(HostFgSwitch::Selected()==(danielRouteSupported?daniel:xe) && "D3D can save Daniel for next launch before assets are available");
    assert(customFgSaved==danielRouteSupported && !customFgSaveFailed);
    assert(config->saves==previousSaves+int(danielRouteSupported));
}
using namespace Lemmylevni::Telemetry::FrameDrop;Recorder trace;trace.StartSession(0);Frame f;f.owner=1;f.providerContext=2;f.source=3;f.generation=4;f.provider=Provider::Daniel;f.sequence=1;f.atMs=10;f.fgRequested=true;f.visibleAccepted=true;f.sdkFps=120;f.sdkObservedAt=10;f.cpuTotalMs=1;f.sdkResultKnown=true;f.sdkResult=0;f.danielEvalKnown=true;f.danielEvalSucceeded=true;trace.Observe(f);f.sequence=2;f.atMs=20;f.sdkResult=-1;f.danielEvalSucceeded=false;trace.Observe(f);auto snapshot=trace.FinishSessionAndRead(30);assert(snapshot.session.providerMask==8);assert(snapshot.session.danielObservations==1&&snapshot.session.danielMinFps==120);assert(snapshot.session.anrObservations==0&&snapshot.session.anrUnknown==0&&snapshot.session.xeUnknown==0);assert(snapshot.session.danielEvalSuccess==1&&snapshot.session.danielEvalError==1&&snapshot.session.danielRequested==2);auto json=Lemmylevni::Diagnostics::FrameDropJson(snapshot);assert(json["son_kareler"][0]["saglayici"]=="Daniel DLSS MFG");assert(json["oyun_testi"]["toplamlar"].contains("daniel_benzersiz_hiz_gozlemi"));assert(json["oyun_testi"]["toplamlar"]["daniel_degerlendirme_basarili"]==1);assert(json["oyun_testi"]["toplamlar"]["daniel_uretilen_kare"].is_null());assert(json["oyun_testi"]["toplamlar"]["daniel_sunulan_kare"].is_null());assert(json["son_kareler"][0]["daniel_uretilen_kare"].is_null());auto text=Lemmylevni::Diagnostics::GameTestText(json["oyun_testi"]);assert(text.find("Daniel DLSS MFG")!=std::string::npos);assert(!json["oyun_testi"]["temiz_ornek"].get<bool>());
Recorder rate;rate.StartSession(0);for(unsigned i=1;i<=200;++i){f.sequence=i;f.atMs=i*10;f.sdkObservedAt=f.atMs;rate.Observe(f);}auto rates=rate.Read(2001);assert(rates.sdkFps==120&&rates.session.danielObservations==200&&rates.session.anrObservations==0);
}
'''
# Keep actual path parse/save in the fixture; only unrelated helpers are stubbed.
unit=unit.replace('@ENUM@',enum).replace('@SETTINGS@',settings).replace('@PARSE@',config[parse_start:parse_end]).replace('@SAVE@',config[save_start:save_end])
# Read UI IDs from production and exercise two folders plus Daniel.
base=int(re.search(r'fgNvngxCustomIndex\s*=\s*(\d+)',menu)[1]);assert base>=100
assert len({6,base,base+1})==3
assert 'FGNvngxReplacement::Daniel' in menu
assert '!danielSelected &&' in menu,'unsupported path must preserve requested Daniel'
assert 'DanielRuntime::FgSelectableForRestart()' in menu and 'DanielRuntime::Status()' in menu
assert 'DanielRuntime::Load' not in menu
assert 'set_disabled(danielSelected && !danielRouteSupported' in menu,'Daniel DLSSG route must remain visibly disabled without a presenter'
unit=unit.replace('@BASE@',str(base)).replace('@COMBO@',block(menu,'auto nvngxCombo =')).replace('@GLOBAL_SAVE@',block(menu,'if (ImGui::Button("Save Settings"))')).replace('@ANR_BUTTON@',block(menu,'if (ImGui::Button("ANR##quickfg"))'))
quick_button=menu.index('if (ImGui::Button("Daniel DLSS MFG##quickfg"))')
quick_begin=menu.rindex('ImGui::BeginDisabled(',0,quick_button)
quick_end=menu.index('ImGui::EndDisabled();',quick_button)+len('ImGui::EndDisabled();')
unit=unit.replace('@DANIEL_BUTTON@',menu[quick_begin:quick_end])
lookup=''
if 'const auto anrQuickProvider =' in menu:
    start=menu.index('const auto anrQuickProvider =');lookup=menu[start:menu.index('});',start)+3]
unit=unit.replace('@ANR_LOOKUP@',lookup)
for token,marker in [('@INPUT_GUARD@','if (!danielSelected && config->FGInput != FGInput::NoFG'),('@OUTPUT_GUARD@','if (!danielSelected && config->FGOutput != FGOutput::NoFG')]:
    begin=menu.index(marker);end=menu.index('{',begin)
    unit=unit.replace(token,menu[begin:end]+block(menu,marker))
source=a.out/'selection.cpp';source.write_text(unit)
binary=a.out/'selection'
subprocess.run(['c++','-std=c++23','-pthread','-I'+str(r/'OptiScaler'),str(source),'-o',str(binary)],check=True)
subprocess.run([str(binary)],check=True)
records=[dict(case='production',exit_code=0)]
if a.mutations:
    mutants={
        'custom-id-collision':('constexpr unsigned fgNvngxCustomIndex=100;','constexpr unsigned fgNvngxCustomIndex=5;'),
        'preference-reset':('!danielSelected && ',''),
        'live-leave-daniel':('current.replacement!=uint32_t(FGNvngxReplacement::Daniel)&&','true&&'),
        'config-daniel-as-custom':('FGNvngxReplacement.set_from_config(FGNvngxReplacement::Daniel);','FGNvngxReplacement.set_from_config(FGNvngxReplacement::Custom);'),
    }
    for name,(old,new) in mutants.items():
        assert old in unit,name
        source=a.out/(name+'.cpp');source.write_text(unit.replace(old,new));binary=a.out/name
        compile=subprocess.run(['c++','-std=c++23','-pthread','-I'+str(r/'OptiScaler'),str(source),'-o',str(binary)],capture_output=True,text=True)
        assert compile.returncode==0,compile.stderr
        result=subprocess.run([str(binary)],capture_output=True,text=True)
        (a.out/(name+'.log')).write_text(result.stdout+result.stderr)
        assert result.returncode!=0 and 'Assertion' in result.stderr,name
        records.append(dict(case=name,expected_negative=True,exit_code=result.returncode))
        print('PASS rejected mutation:',name)
(a.out/'results.json').write_text(json.dumps(dict(cases=records,gpu_executed=False,windows_executed=False,
    source_sha256={n:hashlib.sha256(read(n).encode()).hexdigest() for n in ['State.h','Config.cpp','menu/menu_common.cpp','framegen/HostFgSwitchSettings.h','telemetry/FrameDropTrace.h','diagnostics/FrameDropReport.h','diagnostics/GameTestReport.h']}),indent=2)+'\n')
print('PASS: real config roundtrip, two custom IDs, restart boundary, preference retention, distinct Daniel trace/report; CPU only')
