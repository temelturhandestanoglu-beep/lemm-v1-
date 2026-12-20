"""Exercise the native DX12 menu, save, restart and both DXGI entry points without a game."""
from pathlib import Path
import subprocess
import tempfile

op = Path(__file__).resolve().parents[2] / 'OptiScaler'


def part(path, first, last, after=''):
    text = (op / path).read_text(encoding='utf-8-sig')
    i = text.index(first, text.index(after))
    return text[i:text.index(last, i)]


menu = 'menu/menu_common.cpp'
config = 'Config.cpp'
hook = 'hooks/FG_Hooks.cpp'
ffx = 'framegen/ffx/FSRFG_Dx12.cpp'
code = r'''
#include <algorithm>
#include <atomic>
#include <cassert>
#include <concepts>
#include <cstdio>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include "dlssnr/AmdMfgPolicy22.h"
template<class T> struct EnumConfig;
''' + part('State.h', 'enum class FGInput', 'enum class FGNvngxReplacement') + \
    part('OptiTypes.h', 'template <typename T> std::string EnumToCode', '\n}') + '\n}\n' + \
    part('OptiTypes.h', 'constexpr char ToLower', '\n}\n', '// Enum to String Code') + '\n}\n' + \
    part('Config.h', 'enum HasDefaultValue', 'constexpr inline int UnboundKey') + \
    part(config, 'std::string GetBoolValue(', 'template <typename T> std::string GetIntValue') + r'''
enum class API { DX9, DX11, DX12, Vulkan, OpenGL };
enum class SwapchainInteropApi { None, Dx9wDx12, Dx11wDx12 };
namespace VendorId {enum Value {Invalid=0, AMD=0x1002};}
namespace LemmyAmd22 {bool NativeWindows11(bool wine){return !wine && Windows11Version(true,10,0,26300);}}
struct State {
    API swapchainApi=API::DX12;
    SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
    bool realExclusiveFullscreen=false, isRunningOnLinux=false;
    FGInput activeFgInput=FGInput::FSRFG;
    FGOutput activeFgOutput=FGOutput::XeFG;
    bool amdMfgRequested22=false, amdFinal221=false;
    std::atomic<bool> amdProfilePending222{false}, amdFallback221{false};
    static State& Instance() { static State s; return s; }
};
struct Ini {
    std::map<std::string,std::string> data;
    void SetValue(std::string_view section,const char* key,const char* value){
        assert(section=="FrameGen"); data[key]=value;
    }
} ini;
struct Config {
    CustomOptional<enum FGInput> FGInput{FGInput::NoFG};
    CustomOptional<enum FGOutput> FGOutput{FGOutput::NoFG};
    CustomOptional<bool,SoftDefault> FGEnabled{false};
    CustomOptional<bool> DlssNrPresent{false}, ForceXeLL{false};
    static Config* Instance(){static Config c; return &c;}
    void save(){
''' + part(config, '    // Frame Generation\n    {', '        ini.SetValue("FrameGen", "OpenFGEnabled"', 'bool Config::SaveIni()') + \
    part(config, '        std::string FGInputString =', '        std::string FGNvngxReplacementString') + r'''
        }
    }
};
struct GPU {
    bool d3d12IsVkd3dProton=false,softwareAdapter=false;
    VendorId::Value vendorId=VendorId::AMD;
    unsigned deviceId=0x7550;
};
struct Option {
    bool disabled=false;
    std::string tooltip;
    void set_disabled(bool x, const char*){disabled|=x;}
};
static FGOutput click;
void PopulateCombo(const char*,CustomOptional<FGOutput>& target,const Option* options){
    if(!options[unsigned(click)].disabled) target=click;
}
void ShowTooltip(const char*){}
#define LOG_WARN(...) ((void)0)
#define LOG_INFO(...)
#define LOG_DEBUG(...)
''' + part(menu, 'static bool AmdMenuRoute221(', '// The provider owns') + r'''
void pick(FGOutput output) {
    auto& state=State::Instance(); auto config=Config::Instance();
    GPU primaryGpu;
    Option outputOptions[7], inputOptions[2];
    constexpr unsigned optiFgIndex=1;
    const bool d3d9Route=false;
    click=output;
''' + part(menu, 'auto& amdMfg = outputOptions', '// OpenFG output requirements') + \
    part(menu, '            {', '            if (showNvngxFgDowndown)', '                ShowTooltip("What backend to use instead of the real DLSSG");') + r'''
}
void restart(){
    auto* c=Config::Instance(); auto& s=State::Instance();
    *c=Config{};
    c->FGInput.set_from_config(CodeToEnum<FGInput>(ini.data.at("FGInput")));
    c->FGOutput.set_from_config(CodeToEnum<FGOutput>(ini.data.at("FGOutput")));
    c->FGEnabled.set_from_config(ini.data.at("Enabled")=="true");
    s.activeFgInput=c->FGInput.value_or_default(); s.activeFgOutput=c->FGOutput.value_or_default();
    s.amdProfilePending222=false; s.amdMfgRequested22=false;
''' + part('dllmain.cpp', '        if (State::Instance().activeFgOutput == FGOutput::AmdMfg)', '        const bool openFgOutput') + r'''
}
namespace FfxApiProxy {
    bool ready=false;
    bool IsFGReady(){return ready;}
    void InitFfxDx12(){}
}
enum class ImGuiToastType { Error };
struct Toast {ImGuiToastType type; int ms; const char* text; };
namespace ImGui {void InsertNotification(Toast){}}
bool gate(){
''' + part(hook, '    if (State::Instance().activeFgOutput == FGOutput::FSRFG', '    else if (State::Instance().activeFgOutput == FGOutput::XeFG', 'static bool CheckForFGStatus()') + r'''
    return State::Instance().activeFgOutput==FGOutput::FSRFG;
}
'''
for name in ['CreateSwapchainInternal', 'CreateSwapchain1Internal']:
    code += 'bool ' + name + '(bool _amd22){\n' + part(
        ffx, '        if (State::Instance().amdFinal221 && !_amd22)', '        OpenFG::FfxSwapchainScope',
        'bool FSRFG_Dx12::' + name + '(') + 'return true;}\n'
code += r'''
int main(){
    auto* c=Config::Instance(); auto& s=State::Instance();
    // Cronos 2.0.0.0, build 26300, 1002:7550. Old 2.2.1 INI used FSRFG, XeFG and Enabled=false.
    c->FGInput=FGInput::FSRFG; c->FGOutput=FGOutput::XeFG; c->FGEnabled=false;
    pick(FGOutput::AmdMfg); c->save();
    assert(ini.data.at("FGOutput")=="AmdMfg");
    assert(ini.data.at("FGInput")=="Upscaler" && ini.data.at("Enabled")=="true");
    assert(!c->FGEnabled.value_or_default() && s.activeFgOutput==FGOutput::XeFG && s.activeFgInput==FGInput::FSRFG);
    restart();
    assert(s.amdMfgRequested22 && !s.amdFinal221 && c->FGEnabled.value_or_default());
    assert(s.activeFgInput==FGInput::Upscaler && s.activeFgOutput==FGOutput::FSRFG);
    c->FGEnabled=false; pick(FGOutput::AmdMfg); c->save();
    assert(ini.data.at("Enabled")=="false");
    for (int i=0;i<4096;i++) for(auto source:{FGInput::NoFG,FGInput::Upscaler,FGInput::DLSSG,
                                              FGInput::FSRFG,FGInput::FSRFG30,FGInput::XeFG}) {
        s.amdMfgRequested22=false; s.activeFgInput=source; s.activeFgOutput=FGOutput::XeFG;
        *c=Config{}; c->FGInput=source; c->FGOutput=FGOutput::XeFG;
        if (i%3) c->FGEnabled=(i%3==1);
        c->save(); const auto original=ini.data;
        pick(FGOutput::AmdMfg); c->save(); c->save();
        assert(ini.data.at("FGInput")=="Upscaler" && ini.data.at("Enabled")=="true");
        assert(s.activeFgInput==source && s.activeFgOutput==FGOutput::XeFG);
        assert(c->FGEnabled.value_or_default()==(i%3==1));
        pick(FGOutput::XeFG); c->save(); assert(ini.data==original);
    }
    for (int b=0;b<16;b++){
        s.activeFgOutput=FGOutput::FSRFG;
        s.amdMfgRequested22=b&1; s.amdFinal221=s.amdMfgRequested22 && (b&2);
        FfxApiProxy::ready=b&4;
        const bool dedicated=s.amdMfgRequested22 && (b&8);
        assert(gate()==(s.amdMfgRequested22 || FfxApiProxy::ready));
        const bool allowed=dedicated || (!s.amdFinal221 && FfxApiProxy::ready);
        assert(CreateSwapchainInternal(dedicated)==allowed);
        assert(CreateSwapchain1Internal(dedicated)==allowed);
    }
    std::puts("PASS Cronos DX12 selection, save and restart, disabled AMD, 24576 cancellations, 32 provider gates");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    exe = Path(tmp) / 'cronos222'
    subprocess.run(['g++', '-std=c++23', '-Wall', '-Wextra', '-Werror', '-O1', '-no-pie',
                    '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-I', str(op), '-x', 'c++',
                    '-', '-o', str(exe)], input=code, text=True, check=True)
    subprocess.run([str(exe)], check=True)
