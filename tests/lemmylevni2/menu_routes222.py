"""Compile actual startup + FG panel and visit it without input or with one explicit edit."""
from pathlib import Path
from case218 import HEAD, section
import subprocess, tempfile
root = Path(__file__).resolve().parents[2] / 'OptiScaler'
def read(name): return (root/name).read_text(encoding='utf-8-sig')
menu = read('menu/menu_common.cpp')
nr = read('dlssnr/DlssNr_Menu.cpp')
state = read('State.h')
header = read('Config.h')
dll = read('dllmain.cpp')
child = read('dlssnr/amd/VulkanPresentExperimental.cpp')
identify = read('misc/IdentifyGpu.cpp')
selection = section(menu, '    /// FG INPUTS', '\n        if (state.openFgActive)\n        {')
code = '\n'.join((
    HEAD.split('struct Ini {')[0],
    '#include <compare>\n#include <cstring>\n#include <string_view>',
    section(header, 'enum HasDefaultValue', 'constexpr inline int UnboundKey'),
    *(section(state, 'enum class '+kind+' :', '\n};')+'\n};' for kind in ('FGInput','FGOutput','FGNvngxReplacement')),
    r"""
#define LOG_INFO(...) ((void)0)
#define LOG_WARN(...) ((void)0)
#define LOG_DEBUG(...) ((void)0)
namespace spdlog {template<class... A>void warn(A...){} template<class... A>void info(A...){}}
namespace magic_enum {template<class T>int enum_name(T){return 0;}}
enum class API {NotSelected,DX9,DX11,DX12,Vulkan,OpenGL};
enum class SwapchainInteropApi {None,Dx9wDx12,Dx11wDx12};
#include "framegen/openfg/OpenFG_Route.h"
namespace MenuLocale {const char* ActiveCode(){return "tr";}}
enum class VendorId {Nvidia,AMD};
struct feature_version {int major,minor,patch;auto operator<=>(const feature_version&)const=default;};
struct State {
    static State& Instance(){static State s;return s;}
    FGInput activeFgInput=FGInput::NoFG;
    FGOutput activeFgOutput=FGOutput::NoFG;
    FGNvngxReplacement activeFgNvngx=FGNvngxReplacement::None;
    bool openFgActive=false,fgSettingsChanged=false,nukemsFgFileAvailable=true,artursFgFileAvailable=false;
    feature_version streamlineVersion{2,1,1};
    API swapchainApi=API::DX12;
    SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
};
template<class T> struct Field {
    T value; int writes=0;
    T value_or_default() const { return value; }
    void operator=(T next) { value=next; ++writes; }
};
struct Config {
    Field<bool> ExtendedLimits{false},UpscaleRatioOverrideEnabled{false},QualityRatioOverrideEnabled{false};
    Field<float> UpscaleRatioOverrideValue{1.5f},QualityRatio_DLAA{1.f},QualityRatio_UltraQuality{1.2f},
        QualityRatio_Quality{1.5f},QualityRatio_Balanced{1.7f},QualityRatio_Performance{2.f},QualityRatio_UltraPerformance{3.f};
    static Config* Instance(){static Config c;return &c;}
    CustomOptional<::FGInput> FGInput{::FGInput::NoFG};
    CustomOptional<::FGOutput> FGOutput{::FGOutput::NoFG};
    CustomOptional<::FGNvngxReplacement> FGNvngxReplacement{::FGNvngxReplacement::Nukems};
    CustomOptional<bool> OpenFGEnabled{true},MenuBasic{false},FGEnabled{false}, DlssNrPresent{false}, OpenFGFinalImage{false},OpenFGVulkan{false},
                         OpenFGVulkanFinalImage{false},OpenFGVulkanNative{false};
};
struct GPU {VendorId vendorId=VendorId::AMD;} primaryGpu;
bool host=false,ffxInitTried=false,xefgInitTried=false;
bool GetModuleHandleW(const wchar_t* name){return !name||host;}
namespace DlssNr::Backend {bool PresentRuntimeSupported(){return true;}}
namespace FfxApiProxy {bool IsFGReady(bool=true){return false;} void InitFfxDx12(){}}
namespace XeFGProxy {void* Module(){return nullptr;}void InitXeFG(){}}
namespace XeFGInputs {bool Passthrough(){return State::Instance().activeFgInput==FGInput::XeFG &&
                                                Config::Instance()->FGOutput.value_or_default()==FGOutput::XeFG;}}
template<class T>struct MenuOption {
    T value; std::string label,tooltip=""; bool disabled=false;
    void set_disabled(bool b,const std::string&){disabled|=b;}
    void set_hidden(bool){}
};
int ImGuiTableFlags_SizingStretchSame=0,ImGuiTableFlags_SizingFixedFit=1;
int choice=-1, ratioPreview=-1, finalChoice=-1, finalPreview=-1;
void SectionTitle(const char*){}
void ShowTooltip(const char*){}
int StatusError(){return 1;}
namespace ImGui {
bool presentEdit=false;
bool Checkbox(const char* name,bool* value){
    if(presentEdit && !strncmp(name,"NR without upscaling",20)){*value=!*value;return true;}
    return false;
}
bool SliderFloat(const char*,float*,float,float,const char*){return false;}
bool Combo(const char* label,int* v,const char*){
    if(!strcmp(label,"OpenFG final image")){
        finalPreview=*v;
        if(finalChoice<0) return false;
        *v=finalChoice;
        return true;
    }
    assert(!strcmp(label,"Ratio source"));
    ratioPreview=*v;
    if(choice<0) return false;
    *v=choice;
    return true;
}
bool BeginTable(const char*,int,int){return true;}
void TableNextColumn(){} void EndTable(){} void Spacing(){}
void TextColored(int,const char*){}
int warnings=0;
void TextWrapped(const char*,const char* effect,const char* reason){
    assert(strstr(effect,"kapalı olacak") && *reason);++warnings;
}
}
int requested=-1,displayed=-1;
bool allowOpen=false;
template<class T, class S>void PopulateCombo(const std::string& name,S& target,const std::vector<MenuOption<T>>& options) {
    if (name=="FG Output") allowOpen=!options.at(int(FGOutput::OpenFG)).disabled;
    if (name=="FG Nvngx") {
        if constexpr(std::is_same_v<T,S>) displayed=int(target);
        else displayed=int(target.value_or(options[0].value));
        if(requested>=0) target=T(requested);
    }
}
void autoProvider() {
    constexpr int NV_GPU_ARCHITECTURE_AD100=100;
    struct { struct {int architecture_id=100;} nvidiaArchInfo; } gpuInfo;
""", section(identify,'            // Attempt to use real DLSSG by default on Ada+', '\n        }'),r"""
}
void start(){
""", section(dll, "        // The host that presents a 32-bit", '        // Init Kernel proxies'),
    """}
""",section(child,'bool OpenFgWanted()', '// OpenFG in the child window:'),"""
void draw(){
    auto& state=State::Instance();
    auto config=Config::Instance();
""",selection,
    r"""
    }
}
void nrEdit(Config* config){
""", section(nr,'    bool present = config->DlssNrPresent.value_as_chosen()','    HelpMarker("Runs NR on the D3D9'),r"""
}
void ratios(Config* config){
""", section(menu,'    // UPSCALE RATIO OVERRIDE', '    // Actual dimensions,'),r"""
}
int main(){
    auto& c=*Config::Instance();
    auto& s=State::Instance();
    int errors=0,checks=0;
    s.activeFgOutput=FGOutput::DLSSG;
    autoProvider();
    assert(s.activeFgNvngx==FGNvngxReplacement::None);
    assert(c.FGNvngxReplacement.value_or_default()==FGNvngxReplacement::None);
    assert(!c.FGNvngxReplacement.value_as_chosen());
    c.FGNvngxReplacement=FGNvngxReplacement::Nukems;
    autoProvider();
    assert(c.FGNvngxReplacement.value_as_chosen()==FGNvngxReplacement::Nukems);
    for(int flags=0; flags<8; ++flags) for (int edit=-1; edit<3; ++edit) {
        c=Config{};
        c.UpscaleRatioOverrideEnabled.value=flags&1;
        c.QualityRatioOverrideEnabled.value=flags&2;
        c.UpscaleRatioOverrideValue.value=(flags&4) ? 0.5f : 1.5f;
        choice=edit;
        ratios(&c);
        if (c.UpscaleRatioOverrideValue.writes!=int(edit==1 && (flags&4))) ++errors;
        if(edit<0) {
            if(c.UpscaleRatioOverrideEnabled.writes || c.QualityRatioOverrideEnabled.writes) ++errors;
            if(ratioPreview!=((flags&1)&&!(flags&4)?1:flags&2?2:0)) ++errors;
        } else if(c.UpscaleRatioOverrideEnabled.value!=(edit==1) || c.QualityRatioOverrideEnabled.value!=(edit==2)) ++errors;
    }
    std::cout<<"Ratio conflicts and edit errors "<<errors<<std::endl;
    if(errors) return 3;
    for(int saved=0;saved<3;++saved) for(int to=-1;to<3;++to) {
        host=true;
        c=Config{};s=State{};
        if(saved) c.OpenFGFinalImage=(saved==2);
        start();
        finalChoice=to;
        draw();
        assert(finalPreview==saved);
        finalChoice=-1;
        draw();
        assert(finalPreview==(to<0?saved:to) && s.fgSettingsChanged==(to>=0));
    }
    for(auto api:{API::DX9,API::DX11,API::DX12,API::Vulkan,API::OpenGL})
    for(int i=0;i<8;++i) for(int o=0;o<6;++o) for(int bit=0;bit<16;++bit) {
        c=Config{};s=State{};
        s.swapchainApi=api;
        c.FGInput=FGInput(i);
        c.FGOutput=FGOutput(o);
        c.DlssNrPresent=bool(bit&1);
        if(bit&2) c.OpenFGFinalImage=bool(bit&4);
        host=bit&8;
        start();
        if (c.OpenFGFinalImage.value_or_default()!=((bit&2)?bool(bit&4):host)) return 2;
        if ((bit&1) && i==int(FGInput::Upscaler) && o==int(FGOutput::FSRFG)) {
            assert(s.activeFgOutput==FGOutput::NoFG && s.activeFgInput==FGInput::NoFG);
            assert(c.FGOutput.value_as_chosen()==FGOutput::FSRFG && !c.FGEnabled.value_or_default());
        }
        auto before=s;
        auto in=c.FGInput.value_as_chosen();
        auto out=c.FGOutput.value_as_chosen();
        auto provider=c.FGNvngxReplacement.value_as_chosen();
        for(bool changed:{false,true}) {
            s.fgSettingsChanged=changed;
            for(int view=0;view<4;++view) {
                c.MenuBasic=bool(view&1);
                draw();
            }
            if(s.fgSettingsChanged!=changed || s.activeFgInput!=before.activeFgInput ||
               s.activeFgOutput!=before.activeFgOutput || s.activeFgNvngx!=before.activeFgNvngx ||
               s.openFgActive!=before.openFgActive || in!=c.FGInput.value_as_chosen() ||
               out!=c.FGOutput.value_as_chosen() || provider!=c.FGNvngxReplacement.value_as_chosen()) ++errors;
            ++checks;
        }
    }
    c=Config{};s=State{};host=false;
    c.FGInput=FGInput::NvngxFG;
    c.FGOutput=FGOutput::OpenFG;
    start();
    assert(s.openFgActive && s.activeFgNvngx==FGNvngxReplacement::OpenFG);
    draw();
    std::cout<<"No-input draws "<<checks*4<<" unexpected mutations "<<errors
             <<" Nvngx/OpenFG preview "<<displayed<<" warning "<<s.fgSettingsChanged<<std::endl;
    if(errors || displayed!=int(FGNvngxReplacement::OpenFG) || s.fgSettingsChanged) return 1;
    for(unsigned value:{8u,99u,UINT32_MAX}) {
        const auto invalid=OpenFG::Resolve({FGInput(value),FGOutput::OpenFG,FGNvngxReplacement::Nukems,true,true},s.swapchainApi,s.swapchainInteropApi,true);
        assert(invalid.blocked && invalid.input==FGInput::NoFG && invalid.output==FGOutput::NoFG && !invalid.open);
    }
    requested=int(FGNvngxReplacement::Nukems);
    draw();
    assert(s.fgSettingsChanged && s.openFgActive && s.activeFgNvngx==FGNvngxReplacement::OpenFG);
    start();
    assert(!s.openFgActive && s.activeFgNvngx==FGNvngxReplacement::Nukems);
    requested=-1;
    for (int final : {-1,0,1}) {
        c=Config{};s=State{};s.swapchainApi=API::Vulkan;
        c.FGInput=FGInput::Upscaler;c.FGOutput=FGOutput::OpenFG;
        c.OpenFGVulkanNative=true;c.DlssNrPresent=true;
        if(final>=0)c.OpenFGFinalImage=bool(final);
        start();
        const auto session=OpenFG::Confirm(c,s,s.swapchainApi,true);
        draw();assert(allowOpen && session.path==OpenFG::Path::VkNative && !session.blocked);
        assert(!OpenFgWanted());
        const bool native=s.openFgActive && s.activeFgOutput==FGOutput::FSRFG && s.activeFgInput==FGInput::Upscaler;
        std::cout<<"Vulkan native final="<<final<<" allowed="<<native<<std::endl;
        errors+=!native;
    }
    for(auto out:{FGOutput::OpenFG,FGOutput::FSRFG}){
        c=Config{};s=State{};
        c.FGInput=FGInput::Upscaler;c.FGOutput=out;
        start();
        ImGui::presentEdit=true;
        nrEdit(&c);
        assert(c.DlssNrPresent.value_as_chosen()==true && !c.DlssNrPresent.value_or_default());
        ImGui::warnings=0;
        draw();assert(ImGui::warnings==1 && OpenFG::Pending(c,s,true).blocked);
        std::cout<<"Only NR changed out="<<int(out)<<" warning="<<s.fgSettingsChanged<<std::endl;
        errors+=!s.fgSettingsChanged;
        assert(s.activeFgOutput==FGOutput::FSRFG && s.activeFgInput==FGInput::Upscaler);
        nrEdit(&c);
        assert(!s.fgSettingsChanged);
    }
    for(bool child:{false,true})for(bool final:{false,true})for(bool runtime:{false,true}){
        c=Config{};s=State{};s.swapchainApi=API::Vulkan;
        c.FGInput=FGInput::Upscaler;c.FGOutput=FGOutput::OpenFG;c.OpenFGVulkanNative=true;
        c.OpenFGVulkanFinalImage=child;c.OpenFGFinalImage=final;c.DlssNrPresent=true;
        start();
        c.OpenFGVulkanNative.set_volatile_value(false);
        const auto fallback=OpenFG::Confirm(c,s,s.swapchainApi,runtime);
        const bool ok=child && final && runtime;
        assert((fallback.path==OpenFG::Path::VkChild)==ok && fallback.blocked!=ok && OpenFgWanted()==ok);
        assert(c.OpenFGVulkanNative.value_as_chosen()==true && OpenFG::Pending(c,s,runtime).path==OpenFG::Path::VkNative);
    }
    unsigned routes=0;
    for(auto api:{API::DX9,API::DX11,API::DX12,API::Vulkan,API::OpenGL})
    for(auto interop:{SwapchainInteropApi::None,SwapchainInteropApi::Dx9wDx12,SwapchainInteropApi::Dx11wDx12})
    for(int mask=0;mask<32;mask++){
        if (interop!=SwapchainInteropApi::None && api!=API::DX12) continue;
        c=Config{};s=State{};s.swapchainApi=api;s.swapchainInteropApi=interop;
        c.FGInput=FGInput::Upscaler;c.FGOutput=FGOutput::OpenFG;
        c.DlssNrPresent=bool(mask&1);c.OpenFGFinalImage=bool(mask&2);
        c.OpenFGVulkan=bool(mask&4);c.OpenFGVulkanNative=bool(mask&8);c.OpenFGVulkanFinalImage=bool(mask&16);
        bool supported=api==API::Vulkan ? ((mask&1)? ((mask&8)||((mask&16)&&(mask&2))) : (mask&12)!=0) :
              (api==API::DX11||api==API::DX12) && interop!=SwapchainInteropApi::Dx9wDx12 && (!(mask&1)||(mask&2));
        start();
        if(api==API::DX11 && supported) {
            assert(OpenFG::Session(c,s,api,true).reason==OpenFG::Reason::Bridge);
            s.swapchainInteropApi=SwapchainInteropApi::Dx11wDx12;
        }
        auto actual=OpenFG::Confirm(c,s,api,true);
        ImGui::warnings=0;
        draw();
        assert(actual.blocked!=supported && s.openFgActive==supported && allowOpen==supported);
        assert(ImGui::warnings==int(!supported));
        assert(c.FGOutput.value_as_chosen()==FGOutput::OpenFG && !s.fgSettingsChanged);
        ++routes;
    }
    for(auto input:{FGInput::DLSSG,FGInput::NvngxFG})for(auto api:{API::DX9,API::DX11,API::DX12,API::Vulkan,API::OpenGL}){
        c=Config{};s=State{};s.swapchainApi=api;
        c.FGInput=input;c.FGOutput=FGOutput::OpenFG;c.DlssNrPresent=true;
        start();
        const auto route=OpenFG::Confirm(c,s,api,true);
        assert(route.blocked==(api!=API::DX12));
        assert((s.activeFgNvngx==FGNvngxReplacement::OpenFG)==(api==API::DX12));
        assert(c.FGInput.value_as_chosen()==input && c.FGOutput.value_as_chosen()==FGOutput::OpenFG);
    }
    for(int final : {-1,0,1}){
        host=true;c=Config{};s=State{};
        c.FGInput=FGInput::Upscaler;c.FGOutput=FGOutput::OpenFG;c.DlssNrPresent=true;
        if(final>=0)c.OpenFGFinalImage=bool(final);
        start();
        auto route=OpenFG::Confirm(c,s,API::DX12,true);
        assert(route.open==(final!=0) && route.blocked==(final==0));
        assert(c.OpenFGFinalImage.value_as_chosen().has_value()==(final>=0));
    }
    std::cout<<routes<<" OpenFG API/bridge choices, 8 Vulkan refusals and NR-only edits passed"<<std::endl;
    return errors ? 1 : 0;
}
"""))
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'routes'
    subprocess.run(['g++','-std=c++20','-O1','-Wall','-Wextra','-no-pie','-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all','-I',root,'-x','c++','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
