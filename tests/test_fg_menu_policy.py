#!/usr/bin/env python3
"""Execute production menu availability/reset blocks with hardware/loader boundaries modeled."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def between(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args(); root=Path(__file__).resolve().parents[1]; out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    text=(root/'OptiScaler/menu/menu_common.cpp').read_text()
    blocks=[between(text,'    // DLSSG output requirements','    // For that one case'),
            between(text,'    // D3D9 presents generated frames','    // Unsupported FG input selected'),
            between(text,'    // Unsupported FG output selected','    if (!config->FGOutput.has_value())')]
    fsr_start=text.index('                    if (ImGui::Button(StrFmt("%s - oyunun FSR FG girişiyle')
    fsr_shortcut=text[text.index('{',fsr_start)+1:text.index('                            customFgSaveFailed',fsr_start)]
    input_policy=between(text,'    // FSRFG inputs requirements','    if (!config->FGInput.has_value())')
    reset_input=between(text,'    // Unsupported FG input selected','    // Unsupported FG output selected')
    # Preserve production order: the output policy defines the requested Daniel
    # identity before either input/output reset policy consumes it.
    blocks.insert(2,reset_input)
    shortcut_start=text.index('                    if (ImGui::Button(StrFmt("%s - OptiScaler girişiyle')
    shortcut=text[text.index('{',shortcut_start)+1:text.index('                        customFgSaveFailed',shortcut_start)]
    unit=r'''
#include <cstdint>
namespace Util { bool IsDx9BridgeHost() { return false; } }
#include <string>
#include <vector>
#include <iostream>
#define LOG_WARN(...)
enum class API { DX9,DX11,DX12,Vulkan,OpenGL };
enum class VendorId { AMD,Intel,Nvidia };
enum class SwapchainInteropApi { None,Dx9wDx12 };
enum class FGOutput { NoFG,FSRFG,DLSSG,XeFG };
enum class FGInput { NoFG,NvngxFG,DLSSG,Upscaler,FSRFG,FSRFG30 };
enum class FGNvngxReplacement { None,Custom,Daniel=6 };
namespace HostFgSwitch { struct Selection { uint32_t replacement=uint32_t(FGNvngxReplacement::Custom); }; Selection Requested(){return {};} }
namespace DanielRuntime { bool FgSelectableForRestart(){return false;} }
template<class T> struct Setting { T value{}; operator T() const {return value;} T value_or_default() const { return value; } Setting& operator=(T v) {value=v;return *this;} bool operator==(T v) const {return value==v;} bool operator!=(T v) const {return value!=v;} };
struct Config { Setting<::FGOutput> FGOutput; Setting<::FGInput> FGInput; Setting<::FGNvngxReplacement> FGNvngxReplacement; };
struct State { API swapchainApi=API::DX12; SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None; FGOutput activeFgOutput=FGOutput::DLSSG; FGInput activeFgInput=FGInput::Upscaler; bool nukemsFgFileAvailable=false,artursFgFileAvailable=false; std::string fgNvngxCustom; };
struct Option { bool disabled=false; std::string tooltip,label; void set_disabled(bool b,const std::string&) { disabled|=b; } };
struct Nvngx_FG { static inline bool customDx12=false,customVk=false; static bool isCustomAvailable(bool vulkan) { return vulkan?customVk:customDx12; } };
struct FfxApiProxy { static bool IsFGReady(bool) {return false;} };
void check(bool b,const char* message) {if(!b){std::cerr<<message<<'\n';std::exit(1);}}
int main(int argc,char** argv) {
 const std::string mode=argv[1];
 Config configValue; Config* config=&configValue; State state;
 struct {VendorId vendorId=VendorId::AMD;} primaryGpu;
 bool childWindowFinalImageFg=false,finalImageOptiFg=false;
 std::vector<Option> inputOptions(6);
 std::vector<Option> outputOptions(4);
 constexpr auto fsrfgOutputIndex=(uint32_t)FGOutput::FSRFG, xefgOutputIndex=(uint32_t)FGOutput::XeFG;
 config->FGInput=FGInput::NoFG;
 const std::string name="ANR";
 // @SHORTCUT@
 check(config->FGInput==FGInput::Upscaler && config->FGOutput==FGOutput::DLSSG && config->FGNvngxReplacement==FGNvngxReplacement::Custom,"OptiScaler shortcut selected wrong route");
 if(mode.starts_with("native-fsr")) {
   config->FGInput=mode.find("30")!=std::string::npos?FGInput::FSRFG30:FGInput::NoFG;
   const auto input=config->FGInput.value_or_default();const bool fsrInput=input==FGInput::FSRFG || input==FGInput::FSRFG30;
   // @FSR_SHORTCUT@
   state.activeFgInput=config->FGInput.value_or_default();
 }
 if(mode=="xefg-with-anr-available"){config->FGOutput=FGOutput::XeFG;config->FGNvngxReplacement=FGNvngxReplacement::None;state.activeFgOutput=FGOutput::XeFG;}
 const auto expectedInput=config->FGInput.value_or_default();
 Nvngx_FG::customDx12=mode!="missing-provider" && mode!="vk-only-on-dx12";
 Nvngx_FG::customVk=mode=="vulkan-custom" || mode=="vk-only-on-dx12";
 if(mode=="d3d9" || mode=="native-fsr-d3d9")state.swapchainApi=API::DX9;
 if(mode=="d3d9-interop"){state.swapchainApi=API::DX12;state.swapchainInteropApi=SwapchainInteropApi::Dx9wDx12;}
 if(mode=="dx11" || mode=="native-fsr-dx11")state.swapchainApi=API::DX11;
 if(mode=="vulkan-custom" || mode=="vulkan-dx-only" || mode=="native-fsr-vulkan")state.swapchainApi=API::Vulkan;
 if(mode=="intel")primaryGpu.vendorId=VendorId::Intel;
 if(mode=="nvidia")primaryGpu.vendorId=VendorId::Nvidia;
 if(mode=="final-image")finalImageOptiFg=true;
 // @INPUT_POLICY@
 // @POLICY@
 const bool valid=mode!="missing-provider" && mode!="vk-only-on-dx12" && mode!="vulkan-dx-only" && mode!="native-fsr-vulkan";
 check(mode=="xefg-with-anr-available" ? config->FGOutput==FGOutput::XeFG : valid ? config->FGOutput==FGOutput::DLSSG : config->FGOutput==FGOutput::NoFG,"menu reset availability mismatch");
 const bool invalidInput=mode=="native-fsr-d3d9" || mode=="native-fsr-dx11" || mode=="native-fsr-vulkan";
 check(config->FGInput==(invalidInput?FGInput::NoFG:expectedInput),"menu input restriction mismatch");
}
'''.replace('// @SHORTCUT@',shortcut).replace('// @FSR_SHORTCUT@',fsr_shortcut).replace('// @INPUT_POLICY@',input_policy).replace('// @POLICY@','\n'.join(blocks))
    source=out/'fg-menu.cpp';source.write_text(unit);binary=out/'fg-menu'
    command=['c++','-std=c++20','-fsanitize=undefined','-fno-sanitize-recover=all',str(source),'-o',str(binary)]
    r=subprocess.run(command,capture_output=True,text=True);(out/'compile.log').write_text(r.stdout+r.stderr)
    if r.returncode: print(r.stderr);return r.returncode
    records=[]
    for case in ['custom-only','d3d9','d3d9-interop','dx11','intel','nvidia','final-image','missing-provider','vk-only-on-dx12','vulkan-custom','vulkan-dx-only','native-fsr31','native-fsr30','native-fsr-d3d9','native-fsr-dx11','native-fsr-vulkan','xefg-with-anr-available']:
        r=subprocess.run([str(binary),case],capture_output=True,text=True)
        records.append({'case':case,'exit_code':r.returncode,'output':r.stdout+r.stderr});print(case,r.returncode,(r.stdout+r.stderr).strip())
    (out/'results.json').write_text(json.dumps({'cases':records,'production_sha256':hashlib.sha256((''.join(blocks)+shortcut+fsr_shortcut+input_policy+reset_input).encode()).hexdigest(),'windows_executed':False,'gpu_executed':False},indent=2)+'\n')
    return int(any(x['exit_code'] for x in records))
if __name__=='__main__':raise SystemExit(main())
