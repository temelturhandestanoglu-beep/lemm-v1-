"""Run native Vulkan creation before the final-image child-window choice. No Vulkan device needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

op = Path(__file__).resolve().parents[2] / 'OptiScaler'
vk = (op / 'hooks/Vulkan_Hooks.cpp').read_text(encoding='utf-8-sig')
child = (op / 'dlssnr/amd/ChildFgSettings.h').read_text(encoding='utf-8-sig')


def section(source, first, end):
    i = source.index(first)
    return source[i:source.index(end, i)]


caller = section(vk, 'static bool IsDxgiBackedCaller(', '// The game\'s low latency calls')
create = section(vk, 'static bool NativeFsrFgRequested()', 'VALIDATE_HOOK(hkvkCreateWin32SurfaceKHR')
version = section(vk, 'VkApplicationInfo appInfo {', '    VkResult result;')
device = section(vk, 'if (!State::Instance().vulkanSkipHooks && !State::Instance().creatingD3DDevice &&\n'
                     '        getPhysicalDeviceFeatures2', '        if (fgFeatures.EnableTimelineSemaphores')
present = section(vk, 'const bool dxgiBacked = IsDxgiBackedCaller(', '        // Tick feature')
fallback = section(child, 'inline void ChildFallback221()', '// What the running presenter')
assert 'AmdPresentExperimental::ChildFallback221();' in (op / 'dlssnr/amd/VulkanPresentExperimental.cpp').read_text()
assert '(fg = CreateFGFeature())' in device and 'swapchainApi = Vulkan' in present
assert create.count(' && !state.amdFinal221') == 1

harness = r"""
#include <algorithm>
#include <atomic>
#include <cassert>
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <string>
#define LOG_DEBUG(...)
#define LOG_ERROR(...) ((void)0)
#define LOG_INFO(...)
enum class FGInput { DLSSG, Upscaler };
enum class FGOutput { FSRFG, DLSSG, XeFG, Reprojection };
enum API { DX11, OpenGL, Vulkan };
enum class SwapchainInteropApi { None, Dx11wDx12 };
struct IFGFeature_Vk {virtual ~IFGFeature_Vk()=default;};
struct FSRFG_Vk:IFGFeature_Vk {};
struct Reprojection_Vk:IFGFeature_Vk {};
struct DLSSG_Vk:IFGFeature_Vk {};
struct State {
    FGInput activeFgInput=FGInput::Upscaler;
    FGOutput activeFgOutput=FGOutput::FSRFG;
    bool amdFinal221=true, openFgActive=false, creatingD3DDevice=false, vulkanSkipHooks=false;
    IFGFeature_Vk* currentVkFG=nullptr;
    bool currentFG=false, currentFeature=false, currentFGSwapchain=false;
    SwapchainInteropApi swapchainInteropApi=SwapchainInteropApi::None;
    API swapchainApi=DX11;
    std::atomic_bool amdMfgBound22=false, amdFallback221=false;
    static State& Instance(){static State s;return s;}
};
struct Option {bool value_or_default() const {return true;}};
struct Config{
    Option OpenFGVulkanFinalImage, DlssNrPresent;
    static Config* Instance(){static Config c;return &c;}
};
static bool sdk, driver, nativeOpen;
static int probes;
namespace OpenFG {bool VkNative(){return nativeOpen;} bool VkWanted(){return nativeOpen;}}
namespace FfxApiProxy {bool InitFfxVk(){++probes;return sdk;}}
namespace FSR4DriverProviderVk {bool InitFg(){++probes;return driver;}}
namespace StreamlineProxy {bool InitWithVulkan(){return true;}}
using HMODULE = void*;
static HMODULE dllModule=nullptr;
static void* module;
void* _ReturnAddress(){return module;}
namespace Util {
HMODULE GetCallerModule(void* p){return p;}
std::string WhoIsTheCaller(void* p){return static_cast<char*>(p);}
}
void to_lower_in_place(std::string& name) {for(auto& c:name)c=std::tolower(static_cast<unsigned char>(c));}
enum : unsigned {VK_STRUCTURE_TYPE_APPLICATION_INFO=1,VK_API_VERSION_1_2=12,VK_API_VERSION_1_3=13};
struct VkApplicationInfo {unsigned type; unsigned apiVersion=0;};
@CALLER@
@CREATE@
@FALLBACK@
unsigned InstanceVersion(unsigned requested){
    VkApplicationInfo gameInfo{1,requested};
    struct {VkApplicationInfo* pApplicationInfo;} localCreateInfo{requested?&gameInfo:nullptr};
    @VERSION@
    return localCreateInfo.pApplicationInfo?localCreateInfo.pApplicationInfo->apiVersion:0;
}
bool Device(bool features){
    IFGFeature_Vk* fg=nullptr;
    auto getPhysicalDeviceFeatures2=features?&features:nullptr;
    @DEVICE@
        return true;
    }
    return false;
}
void Present(){
    @PRESENT@
    }
    ChildFallback221();
}
int main(){
    auto& s=State::Instance();
    char modules[][20]={"game.exe","DXGI.dll","D3D11.dll","d3d12.dll","d3d12core.dll","d3d10core.dll"};
    unsigned cases=0, conflicts=0;
    for(auto& name:modules) for(int mode=0;mode<7;mode++) for(unsigned mask=0;mask<32;mask++){
        module=name;
        bool native=module==modules[0], legacy=mode==0;
        s.amdFinal221=legacy;
        s.openFgActive=(mode==4||mode==5);
        nativeOpen=mode==5;
        s.activeFgOutput=mode==2?FGOutput::XeFG:mode==3?FGOutput::DLSSG:mode==6?FGOutput::Reprojection:FGOutput::FSRFG;
        auto output=s.activeFgOutput;
        s.swapchainApi=DX11;s.amdFallback221=false;
        s.creatingD3DDevice=mask&1;s.vulkanSkipHooks=mask&2;
        bool features=mask&4;sdk=mask&8;driver=mask&16;probes=0;
        const bool canPrepare=native&&!s.creatingD3DDevice&&!s.vulkanSkipHooks&&features;
        const bool fsr=(mode==1||mode==5||(legacy&&earlyGuardDisabled));
        for(unsigned version:{0u,10u,11u,12u,13u,14u}){
            unsigned expected=version;
            if(!s.creatingD3DDevice&&(fsr||mode==3||mode==4))
                expected=std::max(version,nativeOpen?13u:12u);
            assert(InstanceVersion(version)==expected);
        }
        bool selected=Device(features);
        assert(probes==(canPrepare&&fsr?2:0));
        assert(selected==(canPrepare&&(mode==3||mode==6||(fsr&&(sdk||driver)))));
        assert(selected==(s.currentVkFG!=nullptr));
        assert(output==s.activeFgOutput&&!s.amdFallback221);
        if(!s.creatingD3DDevice&&!s.vulkanSkipHooks){
            Present();Present();
            assert(s.amdFallback221==(native&&legacy));
            assert(s.activeFgOutput==(native&&legacy?FGOutput::XeFG:output));
            if(selected&&s.activeFgOutput==FGOutput::XeFG)++conflicts;
        }
        delete s.currentVkFG;s.currentVkFG=nullptr;
        ++cases;
    }
    assert(conflicts==(earlyGuardDisabled?3u:0u));
    std::printf("PASS %s: %u Vulkan profiles, %u API version checks, %u dual selections\n",
                earlyGuardDisabled?"reproduced original":"corrected",cases,cases*6,conflicts);
}
"""
for key, value in {'CALLER': caller, 'CREATE': create, 'VERSION': version, 'DEVICE': device,
                   'PRESENT': present, 'FALLBACK': fallback}.items():
    harness = harness.replace('@' + key + '@', value)
# Remove only the new predicate for the control. The rest of the startup order stays identical.
with TemporaryDirectory() as tmp:
    for earlyGuardDisabled in (True, False):
        source = harness.replace(' && !state.amdFinal221', '', 1) if earlyGuardDisabled else harness
        exe = Path(tmp) / 'vk221'
        subprocess.run(['g++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror', '-no-pie',
                        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-x', 'c++',
                        '-DearlyGuardDisabled=' + str(int(earlyGuardDisabled)), '-', '-o', exe], input=source, text=True, check=True)
        subprocess.run([exe], check=True)
