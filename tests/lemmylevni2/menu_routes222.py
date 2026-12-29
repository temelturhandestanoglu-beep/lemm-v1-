"""Compile actual startup + FG panel and visit it without input or with one explicit edit."""
from pathlib import Path
from case218 import HEAD, section
import os, subprocess, tempfile
seed=int(os.environ.get("LEMMY_AUDIT_SEED", "222"))
assert 0 <= seed < 2**64
root = Path(__file__).resolve().parents[2] / 'OptiScaler'
def read(name): return (root/name).read_text(encoding='utf-8-sig')
menu = read('menu/menu_common.cpp')
nr = read('dlssnr/DlssNr_Menu.cpp')
state = read('State.h')
header = read('Config.h')
dll = read('dllmain.cpp')
child = read('dlssnr/amd/VulkanPresentExperimental.cpp')
flow = read('dlssnr/amd/PresentExperimental.h')
identify = read('misc/IdentifyGpu.cpp')
bridge = read('framegen/openfg/OpenFG_Bridge.cpp')
hooks = read('hooks/FG_Hooks.cpp')
vk = read('hooks/Vulkan_Hooks.cpp')
selection = section(menu, '    /// FG INPUTS', '\n        if (state.openFgActive)\n        {')
code = '\n'.join((
    '#include <random>\n#include <mutex>\n#define AUDIT_SEED '+str(seed)+'ULL',
    HEAD.split('struct Ini {')[0],
    '#include <compare>\n#include <cstring>\n#include <string_view>',
    section(header, 'enum HasDefaultValue', 'constexpr inline int UnboundKey'),
    *(section(state, 'enum class '+kind+' :', '\n};')+'\n};' for kind in ('FGInput','FGOutput','FGNvngxReplacement')),
    "template<class T> struct EnumConfig;",
    section(state,'template <> struct EnumConfig<FGInput>', 'enum class FGOutput :'),
    section(state,'template <> struct EnumConfig<FGOutput>', 'enum class FGNvngxReplacement :'),
    r"""
#define LOG_INFO(...) ((void)0)
template<class... T> void consume(T&&...){}
#define LOG_WARN(...) consume(__VA_ARGS__)
#define LOG_DEBUG(...) ((void)0)
#define LOG_ERROR(...) ((void)0)
namespace spdlog {template<class... A>void warn(A...){} template<class... A>void info(A...){}}
namespace magic_enum {template<class T>int enum_name(T){return 0;}}
enum class API {NotSelected,DX9,DX11,DX12,Vulkan,OpenGL};
enum class SwapchainInteropApi {None,Dx9wDx12,Dx11wDx12};
#include "framegen/openfg/OpenFG_Route.h"
namespace MenuLocale {const char* ActiveCode(){return "tr";}}
enum class VendorId {Nvidia,AMD};
struct feature_version {int major,minor,patch;auto operator<=>(const feature_version&)const=default;};
struct IFGFeature_Vk { virtual ~IFGFeature_Vk()=default; };
struct FSRFG_Vk:IFGFeature_Vk{};
struct DLSSG_Vk:IFGFeature_Vk{};
struct Reprojection_Vk:IFGFeature_Vk{};
struct State {
    IFGFeature_Vk* currentVkFG=nullptr;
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
namespace FSR4DriverProviderVk {bool InitFg(){return false;}}
namespace StreamlineProxy {bool InitWithVulkan(){return true;}}
namespace FfxApiProxy {bool InitFfxVk(){return true;} bool IsFGReady(bool=true){return false;} void InitFfxDx12(){}}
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
int requested=-1,requestedInput=-1,displayed=-1;
bool allowOpen=false;
template<class T, class S>void PopulateCombo(const std::string& name,S& target,const std::vector<MenuOption<T>>& options) {
    if(name=="FG Input" && requestedInput>=0)target=T(requestedInput);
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
""",section(vk,'static IFGFeature_Vk* CreateFGFeature()', 'VALIDATE_HOOK(hkvkCreateWin32SurfaceKHR'),"""
namespace OpenFG {
std::mutex s_mutex; std::string s_nativeOff;bool s_vkUsed=true;
""", section(bridge,'bool VkWanted()', 'bool VkNative()'), section(bridge, 'void VkNativeFallback(', '// Caller holds s_mutex'), """
}
bool inputGate(){
""", section(hooks, '    if (State::Instance().activeFgInput == FGInput::NoFG', '    // A native Vulkan preference'), """
    return true;
}
""",
    r"""
namespace Window {
struct Guides {bool motion=true,depth=true; unsigned width=1920,height=1080;bool reset=false;};
// Run the production engine switch, warm-up counter and guide publication with a successful optical-flow dispatch.
struct Flow {
    bool lastUsedF5=true,flowCreated=true,sceneReadbackPending=true,f5WasValid=true;
    int flowFrames=15;
    struct F5{int resets=0;void Reset(){++resets;}} previous,*f5=&previous;
    Guides tick(bool usedF5) {
""", section(flow, '        if (usedF5 != lastUsedF5)', '        // 2.1.14: motion arrives'), """
        if(usedF5)return {};
""", section(flow, '        const bool valid = flowFrames++ >= 6;', '        Transition('), """
        struct Context{
            bool stopped=false,lastFlowValid=false;
            struct Motion{bool Of(bool motion){return motion;}} fgMotion;
            bool motion=true, depth=true;
            unsigned width=1920,height=1080;
            bool lastReset=false;
        } data;
        auto* context=&data;context->lastFlowValid=valid;
        Guides result{false,false,0,0};
        auto* guides=&result;
""", section(flow.split('inline bool RenderResource(')[1],'        if (guides && !context->stopped && context->lastFlowValid)','        return !context->stopped;'), """
        return result;
    }
};
struct Resource {
    Resource* operator->(){return this;}
    Resource* Get(){return this;}
    struct Desc{int Format=1;};
    Desc GetDesc(){return {};}
};
bool open=false;
bool OpenFgWanted(){return open;}
using HWND=void*;
bool fgLive=false;
namespace AmdPresentExperimental{bool childFgShown=false;int childFgOutputFps=0;}
namespace XeFGProxy{auto SetEnabled(){return [](bool,bool){};}}
constexpr int SW_SHOWNA=1,SW_HIDE=0;
int hidden=0,waits=0,released=0;
void ShowWindowAsync(HWND,int action){hidden+=action==SW_HIDE;}
struct Presenter {
    HWND window=this;
    bool enabled=true,visible=true,resetOnResume=false;
    bool Create(HWND,Resource*,Resource*,unsigned,unsigned,int,bool){window=this;return true;}
    void Release(){++released;visible=false;window=nullptr;resetOnResume=true;}
};
struct Xe:Presenter {
    bool context=true;
    unsigned previous=0,outputStart=0,outputFrames=0;
    void Idle(){++waits;}
""", section(child,'    void Show(bool show)','    bool Reached('),
     section(child,'    void Pause()', '    void Release()'), """
};
struct Open:Presenter {
""",section(child.split('struct OpenFgPresenter')[1],'    void Show(bool show)','    void Release()'), """
};
struct Frame {
    Xe fg;
    Open ofg;
    Guides fgGuides;
    bool fgPending=false,fgFailed=false,stopped=false,overlay12=true;
    int presentMode=0,VK_PRESENT_MODE_IMMEDIATE_KHR=0,overlayImage=0,overlayMemory=0;
    unsigned fgImage=0,imageIndex=1;
    struct Extent{unsigned width=1920,height=1080;} extent;
    HWND hwnd=this;
    Resource shared12,d12,queue12;
    bool CreateShared(int,int,bool){return true;}
    void submit(bool wantFg,bool background) {
        fgPending=false;
""",section(child, '        const bool openFg = wantFg && OpenFgWanted();', '        if (!Begin(out))'),"""
    }
};
int check() {
    int errors=0;
    for(bool useOpen:{true,false}) for(int lost=0;lost<5;++lost) {
        open=useOpen;
        Frame b;
        (open?b.fg.window:b.ofg.window)=nullptr;
        Presenter& w=open?static_cast<Presenter&>(b.ofg):static_cast<Presenter&>(b.fg);
        waits=hidden=released=0;
        b.submit(true,false);assert(b.fgPending && w.visible);
        // F5 to FidelityFX warm-up: skip all six missing guide frames, never replay the previous window.
        Flow engine;
        if(lost==1)b.fgGuides.motion=false;
        if(lost==2)b.fgGuides.depth=false;
        if(lost==3)b.fgGuides.width=0;
        if(lost==4)b.fgGuides.height=0;
        for(int i=1;i<=6;++i){
            if(!lost)b.fgGuides=engine.tick(false);
            b.submit(true,false);
            if(!lost && (i==1||i==6))
                std::cout<<(open?"OpenFG":"XeFG")<<" gap="<<i<<" visible="<<w.visible<<" pending="
                         <<b.fgPending<<" reset="<<w.resetOnResume<<std::endl;
            errors+=w.visible || !w.resetOnResume || b.fgPending || released || hidden!=1 || (open && waits);
        }
        b.fgGuides=lost?Guides{}:engine.tick(false);
        if(!lost)assert(engine.previous.resets==1 && engine.flowFrames==7 && !engine.sceneReadbackPending);
        b.submit(true,false);
        errors+=!b.fgPending || !w.resetOnResume || !w.window;
        w.visible=true; w.enabled=true; w.resetOnResume=false;
        b.submit(true,true);
        assert(!b.fgPending && !w.visible && w.resetOnResume);
        b.submit(true,false);assert(b.fgPending && w.window);
        b.submit(false,false);assert(!b.fgPending && !w.visible);
        b.submit(true,false);assert(b.fgPending && w.resetOnResume);
    }
    std::cout<<"Vulkan child guide gaps, focus and FG toggles, errors="<<errors<<std::endl;
    return errors;
}
}
""",
    """void draw(){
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
        assert(finalPreview==(to<0?saved:to) && s.fgSettingsChanged==(to>=0 && to!=saved));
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
    errors+=Window::check();
    // A real auto-input session loses its input on the next start. The hook must agree with both previews.
    for(bool basic:{false,true}) {
        c=Config{}; s=State{}; host=false; c.MenuBasic=basic;
        c.FGInput=FGInput::NoFG; c.FGOutput=FGOutput::XeFG; c.DlssNrPresent=true;
        start();
        assert(s.activeFgInput==FGInput::Upscaler && inputGate());
        ImGui::presentEdit=true;
        nrEdit(&c); ImGui::warnings=0; draw();
        const bool blocked=OpenFG::Pending(c,s,true).blocked;
        Config saved;
        saved.DlssNrPresent=c.DlssNrPresent.value_as_chosen();
        saved.FGInput=c.FGInput.value_as_chosen();
        saved.FGOutput=c.FGOutput.value_as_chosen();
        assert(saved.FGInput.value_as_chosen()==FGInput::NoFG && saved.FGOutput.value_as_chosen()==FGOutput::XeFG);
        assert(!*saved.DlssNrPresent.value_as_chosen());
        const bool pending=c.DlssNrPresent.value_or_default() && s.fgSettingsChanged;
        c=saved; s=State{}; start();
        std::cout<<"Auto input removed: blocked="<<blocked<<" warnings="<<ImGui::warnings
                 <<" hook="<<inputGate()<<" session off="<<(s.activeFgOutput==FGOutput::NoFG)<<std::endl;
        errors+=!blocked || !pending || ImGui::warnings!=1 || inputGate() || s.activeFgOutput!=FGOutput::NoFG;
        assert(c.FGOutput.value_as_chosen()==FGOutput::XeFG);
        nrEdit(&c);
        errors+=OpenFG::Pending(c,s,true).blocked || !s.fgSettingsChanged;
    }
    for(auto out:{FGOutput::FSRFG,FGOutput::Reprojection}) {
        auto r=OpenFG::Resolve({FGInput::NoFG,out,FGNvngxReplacement::None},API::DX12,SwapchainInteropApi::None,true);
        errors+=!r.blocked || r.output!=FGOutput::NoFG;
    }
    // Native alone needs the accepted device. Explicit Vulkan SR can back it up only with a working swapchain.
    for(bool sr:{false,true})for(bool swapRefused:{false,true}) {
        c=Config{}; s=State{}; s.swapchainApi=API::Vulkan;
        c.FGInput=FGInput::Upscaler;c.FGOutput=FGOutput::OpenFG;
        c.OpenFGVulkanNative=true;c.OpenFGVulkan=sr;
        start(); assert(OpenFG::VkWanted());
        if(swapRefused)OpenFG::VkNativeFallback("injected swapchain failure");
        else c.OpenFGVulkanNative.set_volatile_value(false);
        const auto session=OpenFG::Confirm(c,s,s.swapchainApi,true);
        const bool expected=sr && !swapRefused;
        std::cout<<"SR fallback allowed="<<sr<<" refused swapchain="<<swapRefused<<" blocked="<<session.blocked
                 <<" wanted="<<OpenFG::VkWanted()<<" active="<<s.openFgActive<<std::endl;
        errors+=session.blocked==expected || OpenFG::VkWanted()!=expected || s.openFgActive!=expected ||
                (!expected && session.reason!=OpenFG::Reason::Device);
        assert(c.OpenFGVulkanNative.value_as_chosen()==true && c.OpenFGVulkan.value_as_chosen()==sr);
        assert(OpenFG::Pending(c,s,true).path==OpenFG::Path::VkUpscaler);
    }
    c=Config{};s=State{};c.FGInput=FGInput::Upscaler;c.FGOutput=FGOutput::OpenFG;
    c.OpenFGFinalImage=true;c.DlssNrPresent=true;start();
    finalChoice=1;draw(); assert(s.fgSettingsChanged);
    finalChoice=2;draw();
    std::cout<<"Restored FinalImage pending="<<s.fgSettingsChanged<<std::endl;
    errors+=s.fgSettingsChanged;
    // Edits in another panel are still pending. Passive views do not clear the warning.
    ImGui::presentEdit=true;
    nrEdit(&c);finalChoice=1;draw();finalChoice=2;draw();
    assert(s.fgSettingsChanged);
    nrEdit(&c); assert(!s.fgSettingsChanged);
    std::mt19937_64 generator(AUDIT_SEED);
    for(int i=0;i<4096;++i) {
        const auto step=generator()%5;
        finalChoice=step<3?int(step):-1;
        if(step==3) nrEdit(&c);
        draw();
        const bool edited=c.OpenFGFinalImage.value_as_chosen()!=true || c.DlssNrPresent.value_as_chosen()!=true;
        errors+=edited!=s.fgSettingsChanged;
        assert(s.openFgActive && s.activeFgInput==FGInput::Upscaler && c.OpenFGFinalImage.value_or_default());
    }
    // Explicit OptiFG and automatic input currently map to the same route. Restoring
    // Final Image must not lose the explicit choice needed after the next restart.
    c=Config{};s=State{};host=false;
    c.FGInput=FGInput::NoFG;c.FGOutput=FGOutput::XeFG;c.DlssNrPresent=true;c.OpenFGFinalImage=true;
    start();requestedInput=int(FGInput::Upscaler);finalChoice=-1;draw();
    requestedInput=-1;finalChoice=1;draw();finalChoice=2;draw();
    std::cout<<"Explicit input still pending="<<s.fgSettingsChanged<<std::endl;
    errors+=!s.fgSettingsChanged;
    requestedInput=int(FGInput::NoFG);finalChoice=-1;draw();assert(!s.fgSettingsChanged);
    // Existing profiles may contain any input/output pair, including inputs that this API's menu hides.
    host=false;
    unsigned trials=0, stale=0, badInput=0, nativeErrors=0, noProvider=0;
    for(auto api:{API::DX9,API::DX11,API::DX12,API::Vulkan,API::OpenGL})
    for(auto interop:{SwapchainInteropApi::None,SwapchainInteropApi::Dx9wDx12,SwapchainInteropApi::Dx11wDx12})
    for(auto [input,inputName]:EnumConfig<FGInput>::mapping)
    for(auto [output,outputName]:EnumConfig<FGOutput>::mapping)
    for(bool present:{false,true})for(bool enabled:{false,true}) {
        if(interop!=SwapchainInteropApi::None && api!=API::DX12)continue;
        c=Config{};s=State{};s.swapchainApi=api;s.swapchainInteropApi=interop;
        c.FGInput=input;c.FGOutput=output;c.FGEnabled=enabled;c.DlssNrPresent=present;
        c.OpenFGVulkan=true;c.OpenFGFinalImage=true;
        start();
        const auto active=s.activeFgInput;
        // Probe the actual Vulkan provider factory before the session is committed.
        const bool allocated=api==API::Vulkan && CreateFGFeature()!=nullptr;
        const auto decision=OpenFG::Confirm(c,s,api,true);
        const auto again=OpenFG::Confirm(c,s,api,true);
        assert(again.blocked==decision.blocked && again.reason==decision.reason);
        const bool flagged=decision.blocked && (s.activeFgInput!=FGInput::NoFG || s.activeFgOutput!=FGOutput::NoFG ||
                 s.activeFgNvngx!=FGNvngxReplacement::None || s.openFgActive || c.FGEnabled.value_or_default() ||
                 c.FGInput.value_or_default()!=FGInput::NoFG || c.FGOutput.value_or_default()!=FGOutput::NoFG);
        stale+=flagged;
        const bool dx12=api==API::DX12 && interop==SwapchainInteropApi::None;
        const bool passthrough=input==FGInput::XeFG && output==FGOutput::XeFG;
        const bool xell=input==FGInput::ForceXeLL && output==FGOutput::XeFG;
        const bool dx12Input=input==FGInput::FSRFG || input==FGInput::FSRFG30 || input==FGInput::XeFG;
        if(!dx12 && dx12Input && output!=FGOutput::NoFG && !passthrough)badInput+=!decision.blocked;
        if(passthrough) nativeErrors+=!XeFGInputs::Passthrough() || s.activeFgOutput!=FGOutput::NoFG || decision.blocked;
        if(xell)nativeErrors+=s.activeFgInput!=FGInput::ForceXeLL || s.activeFgOutput!=FGOutput::XeFG ||
                              c.FGEnabled.value_or_default()!=enabled;
        if(input==FGInput::NoFG && output==FGOutput::DLSSG && !present)
            nativeErrors+=decision.blocked || s.activeFgOutput!=FGOutput::NoFG;
        if(input==FGInput::NvngxFG && output!=FGOutput::OpenFG)
            nativeErrors+=decision.blocked || s.activeFgInput!=FGInput::NvngxFG || s.activeFgOutput!=FGOutput::NoFG ||
                          s.activeFgNvngx!=FGNvngxReplacement::Nukems;
        if(api==API::Vulkan && output==FGOutput::FSRFG &&
           (input==FGInput::DLSSG || (!present && input==FGInput::Upscaler)))
            assert(allocated && !decision.blocked && s.activeFgOutput==FGOutput::FSRFG);
        if(dx12 && dx12Input && !passthrough && (output==FGOutput::XeFG || output==FGOutput::FSRFG))
            assert(!decision.blocked && s.activeFgInput==input && s.activeFgOutput==output);
        if(api==API::Vulkan && !xell && !decision.blocked && s.activeFgOutput!=FGOutput::NoFG &&
           decision.path!=OpenFG::Path::ChildXe && decision.path!=OpenFG::Path::VkChild)
            noProvider+=!allocated;
        if(!present && enabled && interop==SwapchainInteropApi::None && input==FGInput::FSRFG &&
           (output==FGOutput::XeFG || (api==API::Vulkan && output==FGOutput::FSRFG)))
            std::cout<<"legacy API="<<int(api)<<" input="<<inputName<<" output="<<outputName
                     <<" blocked="<<decision.blocked<<" active="<<int(s.activeFgOutput)
                     <<" enabled="<<c.FGEnabled.value_or_default()<<" vkCreated="<<allocated<<std::endl;
        if(api==API::Vulkan && !allocated && active!=FGInput::DLSSG && active!=FGInput::Upscaler)
            assert(!s.currentVkFG);
        assert(c.FGInput.value_as_chosen()==input && c.FGOutput.value_as_chosen()==output &&
               c.FGEnabled.value_as_chosen()==enabled && !s.fgSettingsChanged);
        delete s.currentVkFG;s.currentVkFG=nullptr;
        ++trials;
    }
    std::cout<<"Legacy sessions "<<trials<<" stale="<<stale<<" unsupported="<<badInput
             <<" unavailable Vulkan provider="<<noProvider<<" native errors="<<nativeErrors<<std::endl;
    errors+=stale+badInput+noProvider+nativeErrors;
    std::cout<<"LEMMY_AUDIT_SEED="<<AUDIT_SEED<<" 4096 edits, total decision errors="<<errors<<std::endl;
    return errors ? 1 : 0;
}
"""))
with tempfile.TemporaryDirectory() as tmp:
    exe=Path(tmp)/'routes'
    subprocess.run(['g++','-std=c++20','-O1','-Wall','-Wextra','-no-pie','-fsanitize=address,undefined',
                    '-fno-sanitize-recover=all','-I',root,'-x','c++','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
